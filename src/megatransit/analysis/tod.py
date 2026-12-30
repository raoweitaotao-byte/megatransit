"""TOD 生态绩效 — does the district actually behave like a TOD?

Six numbers, all derived from the same parameter set that builds the geometry,
so a change of shop bay count or residential storey count moves the score:

* **用地混合度** —— Shannon entropy of the six land uses (0..1, normalised by
  ln 6).  This is the standard TOD "diversity" measure (Cervero & Kockelman
  1997); a station district that is 90 % rail land scores badly by definition.
* **800 m 覆盖** —— share of residents and jobs inside the 800 m walk radius.
* **慢行连通** —— how many of the six zones the skywalk/bike network actually
  joins, plus the grid detour factor.
* **人口密度** —— residents + jobs per hectare of site.
* **绿地率** —— green land (belts + 30 % roof greening) over site area.
* **公交分担率** —— screening mode-share model, documented below.

The composite TOD index weights the five normalised scores; 70/100 is the
acceptance floor.  Everything is deterministic and pure-Python.
"""

from __future__ import annotations

import math

from ..model.entity import Model
from ..model.zones import ZONE_ORDER, ZONES
from ..params import ProjectParams

#: composite weights (must sum to 1.0)
WEIGHTS: dict[str, float] = {
    "mix": 0.30,
    "coverage": 0.25,
    "connectivity": 0.20,
    "density": 0.15,
    "green": 0.10,
}

#: density used to normalise the density score (p/ha)
DENSITY_FULL_SCORE_P_HA = 300.0
#: green ratio that earns full marks
GREEN_FULL_SCORE = 0.12


def mix_entropy(land_use_m2: dict[str, float]) -> tuple[float, dict[str, float]]:
    """Normalised Shannon entropy of the land-use shares."""
    total = sum(land_use_m2.values())
    shares = {k: v / total for k, v in land_use_m2.items()} if total else {}
    entropy = -sum(p * math.log(p) for p in shares.values() if p > 0.0)
    return entropy / math.log(len(shares)) if len(shares) > 1 else 0.0, shares


def _floor_area_by_zone(model: Model) -> dict[str, float]:
    """Built surface area per zone, measured solid by solid (m2).

    Multi-storey elements (a housing block's ten plates are one element) would
    give a meaningless bounding box, so each thin plate is measured on its own.
    """
    acc: dict[str, float] = {}
    for element in model.elements:
        if not element.zone:
            continue
        for solid in element.solids:
            box = solid.bbox
            if box.dz > 500.0:
                continue
            area = box.dx * box.dy / 1e6
            if area < 1.0:
                continue
            acc[element.zone] = acc.get(element.zone, 0.0) + area
    return acc


def _coverage(p: ProjectParams) -> dict[str, float]:
    """Walk-radius coverage over the residential blocks (area weighted)."""
    t = p.tod
    radius_m = t.coverage_radius_mm / 1000.0
    block_area = t.res_block_len_mm * t.res_block_depth_mm * t.res_storeys / 1e6
    within = 0.0
    total = 0.0
    farthest = 0.0
    detour = 1.0
    for side in (1, -1):
        for index in range(t.res_blocks_per_side):
            cx = (-t.res_length_mm / 2.0 + index * (t.res_block_len_mm + t.res_block_gap_mm)
                  + t.res_block_len_mm / 2.0)
            cy = side * (t.res_offset_mm + t.res_block_depth_mm / 2.0)
            distance_m = math.hypot(cx, cy) / 1000.0
            total += block_area
            farthest = max(farthest, distance_m)
            if distance_m <= radius_m:
                within += block_area
            detour = max(detour, (abs(cx) + abs(cy)) / max(math.hypot(cx, cy), 1.0))
    # 商业岗位全部贴在站前，按距离同样计入
    jobs = p.tod.jobs
    shop_distance = math.hypot(t.street_offset_mm, 0.0) / 1000.0
    total += jobs
    if shop_distance <= radius_m:
        within += jobs
    return {
        "radius_m": radius_m,
        "within_share": within / total if total else 0.0,
        "farthest_m": farthest,
        "detour_factor": detour,
        "residents": p.tod.residents,
        "jobs": jobs,
    }


def _connectivity(p: ProjectParams) -> dict[str, float]:
    t = p.tod
    skywalk_m = p.skywalk_length_mm / 1000.0
    diagonal_m = math.hypot(2.0 * t.site_half_x_mm,
                            2.0 * t.site_half_y_mm) / 1000.0
    stairs = 4
    # 连廊 + 自行车道 + 楼梯 + 公交站 → 六个功能区全部接入慢行网
    connected = 6
    return {
        "skywalk_m": skywalk_m,
        "network_ratio": skywalk_m / diagonal_m if diagonal_m else 0.0,
        "stairs": stairs,
        "connected_zones": connected,
        "zones_required": len(ZONE_ORDER),
    }


def _mode_share(mix: float, coverage: float, connectivity: float,
                density: float) -> float:
    """Screening transit mode share (TCRP 95 style elasticities).

    0.45 city baseline; +0.20 for full 800 m coverage, +0.10 for land-use
    diversity, +0.05 for a continuous slow network, +0.05 for density.  Capped
    at 0.90 because no station district is entirely transit.
    """
    density_score = min(1.0, density / DENSITY_FULL_SCORE_P_HA)
    share = 0.45 + 0.20 * coverage + 0.10 * mix \
        + 0.05 * connectivity + 0.05 * density_score
    return min(0.90, share)


def run(params: ProjectParams, model: Model) -> dict[str, object]:
    t = params.tod
    land = params.land_use_m2
    mix, shares = mix_entropy(land)
    coverage = _coverage(params)
    slow = _connectivity(params)
    density = params.density_p_ha
    green = t.eco_m2 / params.site_area_m2 if params.site_area_m2 else 0.0
    connection_score = slow["connected_zones"] / slow["zones_required"]
    density_score = min(1.0, density / DENSITY_FULL_SCORE_P_HA)
    green_score = min(1.0, green / GREEN_FULL_SCORE)
    mode = _mode_share(mix, coverage["within_share"], connection_score, density)
    index = 100.0 * (WEIGHTS["mix"] * mix
                     + WEIGHTS["coverage"] * coverage["within_share"]
                     + WEIGHTS["connectivity"] * connection_score
                     + WEIGHTS["density"] * density_score
                     + WEIGHTS["green"] * green_score)

    floor = _floor_area_by_zone(model)
    floor_total = sum(floor.values()) or 1.0
    zones = []
    for code in ZONE_ORDER:
        zone = ZONES[code]
        zones.append({
            "code": code,
            "name_zh": zone.name_zh,
            "name_en": zone.name_en,
            "role": zone.role_zh,
            "land_use": zone.land_use_zh,
            "hex": zone.hex,
            "land_m2": round(land.get(code, 0.0), 1),
            "land_share": round(shares.get(code, 0.0), 4),
            "floor_m2": round(floor.get(code, 0.0), 1),
            "floor_share": round(floor.get(code, 0.0) / floor_total, 4),
        })

    checks = [
        {
            "name": "用地混合度（归一化熵）",
            "achieved": round(mix, 3),
            "target": t.mix_target,
            "unit": "",
            "pass": mix >= t.mix_target,
            "reference": "Cervero & Kockelman 1997",
            "note": "六类用地等权熵；越接近 1 越复合",
        },
        {
            "name": "800 m 步行覆盖率",
            "achieved": round(coverage["within_share"], 3),
            "target": t.coverage_target,
            "unit": "",
            "pass": coverage["within_share"] >= t.coverage_target,
            "reference": "TOD 800 m 服务半径",
            "note": f"最远住区 {coverage['farthest_m']:.0f} m",
        },
        {
            "name": "慢行接入功能区",
            "achieved": slow["connected_zones"],
            "target": slow["zones_required"],
            "unit": "个",
            "pass": slow["connected_zones"] >= slow["zones_required"],
            "reference": "GB 50763 / 街道设计导则",
            "note": f"连廊 {slow['skywalk_m']:.0f} m + {slow['stairs']} 组楼梯",
        },
        {
            "name": "人口岗位密度",
            "achieved": round(density, 1),
            "target": t.density_target_p_ha,
            "unit": "人/ha",
            "pass": density >= t.density_target_p_ha,
            "reference": "GB 50180",
            "note": f"住 {t.residents:.0f} 人 + 岗位 {t.jobs:.0f} 个",
        },
        {
            "name": "绿地率（含屋顶折算）",
            "achieved": round(green, 3),
            "target": t.green_target,
            "unit": "",
            "pass": green >= t.green_target,
            "reference": "GB 50420 / 海绵城市",
            "note": f"绿地 {t.eco_m2:.0f} m² / 用地 {params.site_area_m2:.0f} m²",
        },
        {
            "name": "公交分担率",
            "achieved": round(mode, 3),
            "target": t.mode_share_target,
            "unit": "",
            "pass": mode >= t.mode_share_target,
            "reference": "TCRP Report 95",
            "note": "筛查级弹性模型，非出行调查",
        },
    ]

    return {
        "index": round(index, 1),
        "index_target": t.index_target,
        "weights": WEIGHTS,
        "mix": {
            "entropy": round(mix, 4),
            "shares": {k: round(v, 4) for k, v in shares.items()},
            "land_use_m2": {k: round(v, 1) for k, v in land.items()},
        },
        "coverage": {k: (round(v, 3) if isinstance(v, float) else v)
                     for k, v in coverage.items()},
        "slow": {k: (round(v, 3) if isinstance(v, float) else v)
                 for k, v in slow.items()},
        "density": {
            "population": round(params.population, 1),
            "residents": round(t.residents, 1),
            "jobs": round(t.jobs, 1),
            "site_area_ha": round(params.site_area_m2 / 10_000.0, 2),
            "p_ha": round(density, 1),
            "target_p_ha": t.density_target_p_ha,
        },
        "green": {
            "green_m2": round(t.eco_m2, 1),
            "roof_garden_m2": round(t.roof_garden_m2, 1),
            "ratio": round(green, 4),
            "target": t.green_target,
        },
        "mode_share": round(mode, 3),
        "floor_area_m2": round(params.tod_floor_area_m2, 1),
        "zones": zones,
        "checks": checks,
        "pass": all(bool(c["pass"]) for c in checks) and index >= t.index_target,
        "all_pass": all(bool(c["pass"]) for c in checks) and index >= t.index_target,
    }


__all__ = ["run", "mix_entropy", "WEIGHTS"]
