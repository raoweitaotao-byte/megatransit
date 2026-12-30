"""Embodied carbon (A1-A3) from the model's own mass take-off.

The point of computing this from the geometry rather than from a benchmark is
that any parameter change (plate thickness, roof cassette, platform build-up)
immediately shows up in the carbon figure — which is what makes the project
useful as a design instrument rather than a poster.
"""

from __future__ import annotations

from ..model import materials
from ..model.entity import Model
from ..params import ProjectParams

#: benchmark band for a large-span rail interchange, kgCO2e/m2 (A1-A3)
BENCHMARK_LOW = 400.0
BENCHMARK_HIGH = 900.0


def _rows(mass_by_material: dict[str, float]) -> tuple[list[dict[str, object]], float]:
    rows: list[dict[str, object]] = []
    total = 0.0
    for key, mass_kg in mass_by_material.items():
        material = materials.get(key)
        carbon_t = mass_kg * material.gwp_kg_per_kg / 1000.0  # kg x kgCO2e/kg -> t
        total += carbon_t
        rows.append({
            "material": key,
            "name_zh": material.name_zh,
            "mass_t": round(mass_kg / 1000.0, 1),
            "gwp_kg_per_kg": material.gwp_kg_per_kg,
            "carbon_t": round(carbon_t, 1),
            "share": 0.0,
        })
    shares = [round(row["carbon_t"] / total, 4) if total else 0.0 for row in rows]
    if shares:
        # rounding must not break the mass balance the report prints
        shares[0] = round(shares[0] + (1.0 - sum(shares)), 4)
    for row, share in zip(rows, shares, strict=True):
        row["share"] = share
    rows.sort(key=lambda r: -r["carbon_t"])
    return rows, total


def run(params: ProjectParams, model: Model) -> dict[str, object]:
    hub_mass: dict[str, float] = {}
    tod_mass: dict[str, float] = {}
    for element in model.elements:
        target = tod_mass if element.zone else hub_mass
        target[element.material_key] = target.get(element.material_key, 0.0) + element.mass_kg

    rows, total = _rows(hub_mass)
    tod_rows, tod_total = _rows(tod_mass)

    gfa = params.gross_floor_area_m2
    intensity = total * 1000.0 / gfa
    steel_carbon = next((r["carbon_t"] for r in rows if r["material"] == "S355"), 0.0)

    tod_gfa = params.tod_floor_area_m2
    tod_intensity = tod_total * 1000.0 / tod_gfa if tod_gfa else 0.0

    return {
        "total_t_co2e": round(total, 1),
        "intensity_kg_m2": round(intensity, 1),
        "benchmark_kg_m2": [BENCHMARK_LOW, BENCHMARK_HIGH],
        "within_benchmark": BENCHMARK_LOW <= intensity <= BENCHMARK_HIGH,
        "steel_share": round(steel_carbon / total, 3) if total else 0.0,
        "by_material": rows,
        "district": {
            "total_t_co2e": round(tod_total, 1),
            "floor_area_m2": round(tod_gfa, 1),
            "intensity_kg_m2": round(tod_intensity, 1),
            "by_material": tod_rows,
            "ratio_to_hub": round(tod_intensity / intensity, 3) if intensity else 0.0,
            "note": "毛坯街区：只有结构骨架与薄膜，无幕墙与屋面板",
        },
        "reduction_options": [
            "主桁架弦杆由 40 mm 板改为 30 mm + 加劲肋，可减钢约 8%",
            "S355 改用 EAF 电炉钢（GWP 0.7 kg/kg），可减碳约 26%",
            "明间采光带由 ETFE 改为 PTFE 膜材，A1-A3 降低约 1 200 t",
            "楼板采用再生骨料混凝土，A1-A3 降低约 4%",
        ],
        "notes": "GWP 取值来自 worldsteel 2020 / ICE v3 行业均值，执行阶段应替换为产品 EPD",
    }
