"""Environmental performance: envelope U-values, daylight, acoustics, cooling.

Every formula is a recognised simplified method, stated next to the function
that implements it, because a performance table without a method is an opinion
rather than an engineering document.
"""

from __future__ import annotations

import math

from ..model.envelope import ROOF_U_ETFE, ROOF_U_METAL
from ..model.heritage import juzhe_profile
from ..params import ProjectParams
from .structure import Check, _verdict

#: glazing U-value, W/(m2K) — triple low-e unit as modelled
GLASS_U = 1.40
#: opaque spandrel U-value (200 mm insulated sandwich panel), W/(m2K)
SPANDREL_U = 0.19
#: storey glazing height and spandrel height, m
RIBBON_H = 2.40
SPANDREL_H = 6.00
PLINTH_H = 8.40


def roof_areas(params: ProjectParams) -> dict[str, float]:
    """Split the roof into insulated-metal and skylight area (m2)."""
    g, heritage = params.grid, params.heritage
    half = g.width_mm / 2.0
    profile = juzhe_profile(half, heritage.roof_rise_mm,
                            heritage.roof_segments, heritage.roof_slope_ratio)
    bay_share = 1.0 / (g.bays_long or 1)  # one bay of eleven is the skylight
    length = g.length_mm / 1000.0
    metal = etfe = 0.0
    for k in range(len(profile) - 1):
        (y0, z0), (y1, z1) = profile[k], profile[k + 1]
        band = math.hypot(y1 - y0, z1 - z0) / 1000.0 * length * 2.0
        etfe += band * bay_share
        metal += band * (1.0 - bay_share)
    return {"metal_m2": metal, "skylight_m2": etfe, "total_m2": metal + etfe}


def facade_areas(params: ProjectParams) -> dict[str, float]:
    """Glazed and opaque façade areas following the modelled banding."""
    g = params.grid
    perimeter = 2.0 * ((g.length_mm + g.width_mm) / 1000.0)
    plinth = perimeter * PLINTH_H                      # L1, fully glazed
    ribbon = 2 * perimeter * RIBBON_H                  # L2 + L3 ribbon windows
    spandrel = 2 * perimeter * SPANDREL_H              # L2 + L3 metal cladding
    return {
        "glass_m2": plinth + ribbon,
        "opaque_m2": spandrel,
        "perimeter_m": perimeter,
        "window_wall_ratio": (plinth + ribbon) / (plinth + ribbon + spandrel),
    }


def u_values(params: ProjectParams) -> dict[str, object]:
    areas = roof_areas(params)
    faces = facade_areas(params)
    u_roof = (areas["metal_m2"] * ROOF_U_METAL
              + areas["skylight_m2"] * ROOF_U_ETFE) / areas["total_m2"]
    env = params.environment
    wwr = faces["window_wall_ratio"]
    checks = [
        Check("屋面平均传热系数", "W/(m2K)", u_roof, env.u_limit_roof,
              u_roof / env.u_limit_roof, _verdict(u_roof / env.u_limit_roof),
              "GB 50189-2015 表4.2.2",
              f"金属屋面 {ROOF_U_METAL} / ETFE {ROOF_U_ETFE}，采光占比 "
              f"{areas['skylight_m2'] / areas['total_m2'] * 100:.1f}%"),
        Check("幕墙玻璃传热系数", "W/(m2K)", GLASS_U, env.u_limit_glass,
              GLASS_U / env.u_limit_glass, _verdict(GLASS_U / env.u_limit_glass),
              "GB 50189-2015 表4.2.2", "三玻两腔 + 断热铝框，SHGC 0.32"),
        Check("非透明外墙传热系数", "W/(m2K)", SPANDREL_U, env.u_limit_wall,
              SPANDREL_U / env.u_limit_wall, _verdict(SPANDREL_U / env.u_limit_wall),
              "GB 50189-2015 表4.2.2", "200 mm 保温夹芯墙板"),
        Check("各立面窗墙面积比", "-", wwr, 0.70, wwr / 0.70,
              _verdict(wwr / 0.70), "GB 50189-2015 §3.3",
              f"玻璃 {faces['glass_m2']:,.0f} m2 / 围护 {faces['glass_m2'] + faces['opaque_m2']:,.0f} m2"),
    ]
    weighted = ((faces["glass_m2"] * GLASS_U + faces["opaque_m2"] * SPANDREL_U)
                / (faces["glass_m2"] + faces["opaque_m2"]))
    return {
        "roof_area_m2": round(areas["total_m2"], 1),
        "skylight_m2": round(areas["skylight_m2"], 1),
        "skylight_ratio": round(areas["skylight_m2"] / areas["total_m2"], 4),
        "glass_area_m2": round(faces["glass_m2"], 1),
        "opaque_area_m2": round(faces["opaque_m2"], 1),
        "u_roof": round(u_roof, 3),
        "u_glass": GLASS_U,
        "u_opaque": SPANDREL_U,
        "u_facade_weighted": round(weighted, 3),
        "window_wall_ratio": round(wwr, 3),
        "checks": [c.as_dict() for c in checks],
        "all_pass": all(c.verdict.startswith("PASS") for c in checks),
    }


def daylight_factor(params: ProjectParams) -> dict[str, object]:
    """Average daylight factor, BRE Digest 309 simplified formula.

    DF = T · W · θ / (A · (1 - R²))   [%]
    T visible transmittance, W glazing area (m2), θ visible sky angle (deg),
    A total interior surface area (m2), R mean reflectance.
    """
    g = params.grid
    floor = g.length_mm / 1000.0 * g.width_mm / 1000.0
    height = 9.0
    glazing = facade_areas(params)["perimeter_m"] * PLINTH_H
    total_surface = (2 * floor
                     + 2 * (g.length_mm / 1000.0) * height
                     + 2 * (g.width_mm / 1000.0) * height)
    t_vis, theta, reflectance = 0.62, 68.0, 0.45
    df = t_vis * glazing * theta / (total_surface * (1 - reflectance**2))
    target = params.environment.daylight_target_pct
    check = Check("换乘大厅平均采光系数", "%", df, target,
                  target / df if df else 0.0,
                  "PASS" if df >= target else "FAIL",
                  "BRE Digest 309 / GB 50033-2013",
                  f"玻璃 {glazing:,.0f} m2，内表面 {total_surface:,.0f} m2")
    return {
        "df_percent": round(df, 2),
        "target_percent": target,
        "pass": df >= target,
        "check": check.as_dict(),
        "method": "DF = T·W·θ / (A·(1-R²))",
    }


def reverberation(params: ProjectParams, treated: bool = True) -> dict[str, object]:
    """Sabine reverberation time of the interchange hall.

    A bare glass-and-steel hall is notoriously live; the treated case lines the
    whole roof soffit with a perforated acoustic deck (αw 0.75) and adds
    6 000 m2 of class-A baffles, which is the realistic design answer.
    """
    g, lv = params.grid, params.levels
    volume = ((g.length_mm / 1000.0) * (g.width_mm / 1000.0)
              * (lv.concourse - lv.platform) / 1000.0)
    floor = (g.length_mm / 1000.0) * (g.width_mm / 1000.0)
    walls = 2 * ((g.length_mm + g.width_mm) / 1000.0) * 9.0
    absorption = floor * 0.05 + walls * 0.06
    absorption += floor * (0.75 if treated else 0.15)   # roof soffit
    if treated:
        absorption += 6_000.0 * 0.85                     # acoustic baffles
    rt = 0.161 * volume / absorption
    target = params.environment.rt_target_s
    check = Check("换乘大厅中频混响时间", "s", rt, target,
                  rt / target,
                  "PASS" if rt <= target else "FAIL",
                  "Sabine / GB/T 50121-2005",
                  f"V={volume:,.0f} m3，吸声量 {absorption:,.0f} m2 Sabine"
                  + ("（含屋面吸声内衬 + 6 000 m2 吸声体）" if treated
                     else "（未处理）"))
    return {
        "rt_s": round(rt, 2),
        "target_s": target,
        "treated": treated,
        "pass": rt <= target,
        "check": check.as_dict(),
        "volume_m3": round(volume, 1),
        "absorption_m2": round(absorption, 1),
    }


def cooling_load(params: ProjectParams) -> dict[str, float]:
    """设计冷负荷，面积指标法（方案阶段）。"""
    g = params.grid
    floor = (g.length_mm / 1000.0) * (g.width_mm / 1000.0)
    total = floor * 4
    index = 120.0  # W/m2, station concourse with high occupancy
    return {
        "conditioned_area_m2": round(total, 1),
        "index_w_m2": index,
        "design_load_kw": round(total * index / 1000.0, 1),
    }


def run(params: ProjectParams) -> dict[str, object]:
    u = u_values(params)
    df = daylight_factor(params)
    rt_treated = reverberation(params, treated=True)
    rt_bare = reverberation(params, treated=False)
    cooling = cooling_load(params)
    checks = list(u["checks"]) + [df["check"], rt_treated["check"]]
    return {
        "envelope": u,
        "daylight": df,
        "acoustics": {"treated": rt_treated, "bare": rt_bare},
        "cooling": cooling,
        "checks": checks,
        "all_pass": all(c["verdict"].startswith("PASS") for c in checks),
    }
