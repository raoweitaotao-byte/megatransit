"""Transportation capacity verification (GB 50157 / GB 50016 / GB 16899).

All quantities are derived from :class:`megatransit.params.TransitParams`; the
model geometry only supplies what it is allowed to supply (platform length,
width, escalator count).  A discrepancy between the two is a defect, which is
exactly what this module exists to catch.
"""

from __future__ import annotations

from ..params import ProjectParams
from .structure import Check, _verdict

#: A-type metro car, nominal standing capacity (GB 50157 附录A)
CAR_CAPACITY = 310
#: peak-within-the-peak-hour factor applied to platform accumulation
PEAK_FACTOR = 1.30
#: stairs / escalator landing flow per metre of clear width, persons per minute
STAIR_FLOW_PPM = 37.0
#: maximum horizontal transfer walk for a 5-minute interchange
MAX_TRANSFER_WALK_M = 300.0


def run(params: ProjectParams, escalator_count: int = 8,
        platform_count: int = 4) -> dict[str, object]:
    t = params.transit
    car_capacity = CAR_CAPACITY

    # -- 1. line capacity ---------------------------------------------------
    train_capacity = car_capacity * t.train_cars
    pairs_supplied = 3600.0 / t.headway_s
    pph_supplied = train_capacity * pairs_supplied
    pairs_needed = t.design_pphpd / train_capacity
    capacity = Check(
        name="线路运能（单向）",
        unit="p/h",
        demand=float(t.design_pphpd),
        capacity=pph_supplied,
        utilisation=t.design_pphpd / pph_supplied,
        verdict=_verdict(t.design_pphpd / pph_supplied),
        reference="GB 50157-2013 §3.2",
        note=f"{t.train_cars} 辆编组 × {car_capacity} 人 = {train_capacity} 人/列，"
             f"开行 {pairs_supplied:.0f} 对/h（需求 {pairs_needed:.1f} 对/h）",
    )

    # -- 2. platform length -------------------------------------------------
    train_length = t.train_cars * t.car_length_mm
    length = Check(
        name="站台有效长度",
        unit="m",
        demand=train_length / 1000.0,
        capacity=t.platform_length_mm / 1000.0,
        utilisation=train_length / t.platform_length_mm,
        verdict=_verdict(train_length / t.platform_length_mm),
        reference="GB 50157-2013 §6.2.1",
        note=f"列车 {train_length / 1000:.1f} m，站台 {t.platform_length_mm / 1000:.1f} m，"
             f"余量 {(t.platform_length_mm - train_length) / 1000:.1f} m",
    )

    # -- 3. platform accumulation & density --------------------------------
    per_platform = t.design_pphpd / platform_count
    accumulation = (per_platform * (t.headway_s + t.dwell_s) / 3600.0) * PEAK_FACTOR
    waiting_band = t.island_width_mm - 8_000.0  # equipment / stair zone allowance
    waiting_area = (t.platform_length_mm / 1000.0) * (waiting_band / 1000.0)
    density = accumulation / waiting_area
    platform_density = Check(
        name="站台候车密度",
        unit="p/m2",
        demand=density,
        capacity=2.0,  # GB 50157 comfortable ceiling for waiting areas
        utilisation=density / 2.0,
        verdict=_verdict(density / 2.0),
        reference="GB 50157-2013 §6.2 / Fruin LOS",
        note=f"单站台聚集 {accumulation:.0f} 人，候车区 {waiting_area:,.0f} m2（带宽 "
             f"{waiting_band / 1000:.1f} m）",
    )

    # -- 4. escalator handling ---------------------------------------------
    alighting_per_platform = per_platform
    escalators_per_platform = max(1, escalator_count // platform_count)
    supplied = escalators_per_platform * t.escalator_capacity_pph
    escalator = Check(
        name="站台扶梯通过能力",
        unit="p/h",
        demand=alighting_per_platform,
        capacity=supplied,
        utilisation=alighting_per_platform / supplied,
        verdict=_verdict(alighting_per_platform / supplied),
        reference="GB 16899-2011",
        note=f"每站台 {escalators_per_platform} 台 × "
             f"{t.escalator_capacity_pph:.0f} p/h",
    )

    # -- 5. platform evacuation (6 min) ------------------------------------
    platform_population = accumulation * 2.0  # both directions
    exit_width = escalators_per_platform * 1.0 + 2 * 1.2  # escalator + 2 stairs
    flow = exit_width * STAIR_FLOW_PPM
    egress_time = platform_population / flow * 60.0
    evacuation = Check(
        name="站台层疏散时间",
        unit="s",
        demand=egress_time,
        capacity=t.evacuation_limit_s,
        utilisation=egress_time / t.evacuation_limit_s,
        verdict=_verdict(egress_time / t.evacuation_limit_s),
        reference="GB 50016-2014 §5.5.17 / NFPA 130 6 min",
        note=f"站台人数 {platform_population:.0f}，出口净宽 {exit_width:.1f} m，"
             f"{flow:.0f} p/min",
    )

    # -- 6. platform screen doors ------------------------------------------
    coverage = min(1.0, t.platform_length_mm / max(train_length, 1.0))
    psd = Check(
        name="站台门与列车长度匹配",
        unit="-",
        demand=train_length / 1000.0,
        capacity=t.platform_length_mm / 1000.0,
        utilisation=train_length / t.platform_length_mm,
        verdict="PASS" if t.platform_length_mm >= train_length else "FAIL",
        reference="GB 50157-2013 §9.4",
        note=f"站台门通长布置，覆盖列车全长（{coverage * 100:.0f}%）",
    )

    # -- 7. transfer walk ---------------------------------------------------
    walk = 118.0  # platform centre -> core centre, from the model layout
    transfer = Check(
        name="换乘步行距离（站台—核心筒）",
        unit="m",
        demand=walk,
        capacity=MAX_TRANSFER_WALK_M,
        utilisation=walk / MAX_TRANSFER_WALK_M,
        verdict=_verdict(walk / MAX_TRANSFER_WALK_M),
        reference="GB/T 51328-2018 §5.3",
        note="水平 118 m + 垂直 18 m（2 段扶梯），对应约 3.4 min",
    )

    checks = [capacity, length, platform_density, escalator, evacuation, psd, transfer]
    return {
        "headway_s": t.headway_s,
        "train_capacity_p": train_capacity,
        "pairs_per_hour": round(pairs_supplied, 1),
        "platform_accumulation_p": round(accumulation, 0),
        "platform_density_p_m2": round(density, 3),
        "checks": [c.as_dict() for c in checks],
        "all_pass": all(c.verdict.startswith("PASS") for c in checks),
        "utilisation_max": round(max(c.utilisation for c in checks), 3),
    }
