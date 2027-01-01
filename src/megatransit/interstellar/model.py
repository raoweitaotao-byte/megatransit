"""2225 星际 TOD 巨构：可计算的运力、时间、能量与安全校核。

这一层不画建筑，只回答四个问题：泊位够不够、人能不能在 15 分钟内登船、
电够不够、万一出事跑不跑得掉。所有结论都由参数推导，改一个数就能看见后果。
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class ConceptParams:
    """一套 2225 年的基准标定（可按年份/城市替换）。"""

    year: int = 2225
    # -- 场地 ---------------------------------------------------------------
    park_area_ha: float = 42.0
    heritage_forest_ha: float = 11.0
    platform_area_ha: float = 18.0
    grid_mm: float = 48_000.0
    height_limit_m: float = 320.0
    main_span_m: float = 240.0
    steel_kg_m2: float = 320.0
    # -- 星际泊位 -----------------------------------------------------------
    berths_pax: int = 10
    berths_cargo: int = 4
    turnaround_min: float = 75.0
    launch_windows: int = 8
    pax_per_flight: int = 120
    # -- 客流 ---------------------------------------------------------------
    daily_riders: int = 78_000
    interstellar_pax_day: int = 5_600
    peak_hour_pax: int = 1_150
    peak_hour_total: int = 6_200
    # -- 时间预算 -----------------------------------------------------------
    walk_distance_m: float = 380.0
    walk_speed_mps: float = 1.25
    vertical_s: float = 90.0
    checkpoint_service_s: float = 22.0
    checkpoint_lanes: int = 12
    security_min: float = 4.0
    time_target_p90_min: float = 15.0
    # -- 接驳 ---------------------------------------------------------------
    rail_lines: int = 3
    rail_headway_s: float = 90.0
    rail_capacity_per_train: int = 300
    # -- 能源 ---------------------------------------------------------------
    propellant_t_per_flight: float = 90.0
    synthesis_mwh_per_t: float = 9.0
    plant_fusion_mw: float = 1_200.0
    plant_pv_mw: float = 400.0
    peak_launch_mw: float = 380.0
    storage_h: float = 4.0
    # -- 安全 ---------------------------------------------------------------
    egress_min: float = 8.0
    debris_sector_deg: float = 22.5
    residential_in_sector: bool = False
    # -- 弹射 ---------------------------------------------------------------
    catapult_m: float = 3_200.0
    catapult_g: float = 3.2


@dataclass
class ConceptResult:
    kpis: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)
    flights: list = field(default_factory=list)
    params: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(c["pass"] for c in self.checks)


def _flights(p: ConceptParams) -> list[dict]:
    """一个发射窗口内各泊位的作业甘特（分钟）。"""
    fuel = p.turnaround_min * 0.56
    load = p.turnaround_min * 0.24
    rows = []
    for i in range(p.berths_pax):
        rows.append({
            "berth": f"P-{i + 1:02d}",
            "phases": [
                {"name": "加注", "start": 0.0, "end": round(fuel, 1)},
                {"name": "装载", "start": round(fuel, 1),
                 "end": round(fuel + load, 1)},
                {"name": "检查", "start": round(fuel + load, 1),
                 "end": round(p.turnaround_min, 1)},
            ],
        })
    return rows


def evaluate(p: ConceptParams | None = None) -> ConceptResult:
    p = p or ConceptParams()

    capacity_flights = p.berths_pax * p.launch_windows
    demand_flights = math.ceil(p.interstellar_pax_day / p.pax_per_flight)
    capacity_pax = capacity_flights * p.pax_per_flight
    utilisation = demand_flights / capacity_flights

    lane_throughput = 3600.0 / p.checkpoint_service_s * 0.85
    lanes_needed = math.ceil(p.peak_hour_pax / lane_throughput)

    walk_s = p.walk_distance_m / p.walk_speed_mps
    p50_min = (walk_s + p.vertical_s + p.security_min * 60.0) / 60.0
    p90_min = p50_min * 1.18

    rail_capacity = (p.rail_lines * 3600.0 / p.rail_headway_s
                     * p.rail_capacity_per_train)
    rail_margin = rail_capacity / p.peak_hour_total

    energy_per_flight = p.propellant_t_per_flight * p.synthesis_mwh_per_t
    energy_day = energy_per_flight * demand_flights
    load_mw = energy_day / 24.0
    plant_mw = p.plant_fusion_mw + p.plant_pv_mw
    self_sufficiency = plant_mw / load_mw
    storage_mwh = p.peak_launch_mw * p.storage_h

    steel_t = p.platform_area_ha * 10_000.0 * p.steel_kg_m2 / 1000.0
    green_ratio = (p.park_area_ha - p.platform_area_ha) / p.park_area_ha
    g_force = p.catapult_g
    catapult_v = math.sqrt(2.0 * p.catapult_g * 9.81 * p.catapult_m)

    kpis = {
        "capacity_flights_day": capacity_flights,
        "demand_flights_day": demand_flights,
        "capacity_pax_day": capacity_pax,
        "berth_utilisation": round(utilisation, 3),
        "checkpoint_lanes_needed": lanes_needed,
        "boarding_p50_min": round(p50_min, 1),
        "boarding_p90_min": round(p90_min, 1),
        "rail_capacity_pph": int(rail_capacity),
        "rail_margin": round(rail_margin, 2),
        "energy_per_flight_mwh": round(energy_per_flight, 1),
        "energy_day_gwh": round(energy_day / 1000.0, 1),
        "load_mw": round(load_mw, 1),
        "plant_mw": round(plant_mw, 1),
        "self_sufficiency": round(self_sufficiency, 3),
        "storage_mwh": round(storage_mwh, 1),
        "steel_t": round(steel_t),
        "green_ratio": round(green_ratio, 3),
        "catapult_exit_ms": round(catapult_v),
        "catapult_g": g_force,
        "propellant_t_day": round(p.propellant_t_per_flight * demand_flights),
    }

    checks = [
        {"name": "登船时间 p90", "achieved": kpis["boarding_p90_min"],
         "target": p.time_target_p90_min, "unit": "min",
         "pass": kpis["boarding_p90_min"] <= p.time_target_p90_min,
         "reference": "住区最远点 → 登船厅全流程"},
        {"name": "泊位利用率", "achieved": kpis["berth_utilisation"],
         "target": "0.15–0.60", "unit": "",
         "pass": 0.15 <= utilisation <= 0.60,
         "reference": "低于 15% 不经济，高于 60% 无检修余量"},
        {"name": "安检通道", "achieved": p.checkpoint_lanes,
         "target": lanes_needed, "unit": "条",
         "pass": p.checkpoint_lanes >= lanes_needed,
         "reference": "单通道 139 人/h（分布式预安检后复核）"},
        {"name": "磁浮接驳能力", "achieved": int(rail_capacity),
         "target": p.peak_hour_total, "unit": "人/h",
         "pass": rail_capacity >= p.peak_hour_total * 1.2,
         "reference": "三线 90 s 间隔，留 20% 余量"},
        {"name": "电力自给率", "achieved": kpis["self_sufficiency"],
         "target": 0.95, "unit": "",
         "pass": self_sufficiency >= 0.95,
         "reference": "推进剂现场制备为连续负荷"},
        {"name": "碎片走廊避让", "achieved": "否" if p.residential_in_sector else "是",
         "target": "是", "unit": "",
         "pass": not p.residential_in_sector,
         "reference": f"居住区不在 {p.debris_sector_deg:.1f}° 发射扇区内"},
        {"name": "紧急疏散", "achieved": p.egress_min, "target": 8.0,
         "unit": "min", "pass": p.egress_min <= 8.0,
         "reference": "任一单点故障工况"},
    ]

    return ConceptResult(kpis=kpis, checks=checks, flights=_flights(p),
                         params=asdict(p))
