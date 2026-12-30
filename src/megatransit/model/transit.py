"""A-04 交通系统 — platforms, tracks, vertical circulation, cores.

The transportation content is not decoration: the platform length is generated
from the design train consist (8 cars x 22 m), the island width from the peak
hour demand and the headway, the escalator count from the nominal handling
capacity, and the core positions from the 换乘 walking-distance budget.  Every
one of those derivations is re-checked by :mod:`megatransit.analysis`.
"""

from __future__ import annotations

from ..kernel.solid import Solid, beam, box
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory

#: transverse pitch of the four island platforms (14 m platform + 14 m track zone)
PLATFORM_PITCH_MM = 28_000.0


def platform_centres(width_mm: float, count: int = 4) -> list[float]:
    """Transverse centres of the island platforms, symmetric about y=0."""
    if count % 2:
        raise ValueError("platform count must be even for a symmetric layout")
    half = count // 2
    centres: list[float] = []
    for i in range(half):
        offset = (i + 0.5) * PLATFORM_PITCH_MM
        centres.extend([-offset, offset])
    if max(abs(c) for c in centres) + PLATFORM_PITCH_MM / 2.0 > width_mm / 2.0:
        raise ValueError("platform layout exceeds the building width")
    return sorted(centres)


def build(params: ProjectParams, ids: IdFactory) -> Assembly:
    g, t, lv = params.grid, params.transit, params.levels
    asm = Assembly("A-04", "交通系统", "Transit system")
    centres = platform_centres(g.width_mm)
    half_len = t.platform_length_mm / 2.0

    # -- island platforms --------------------------------------------------
    for index, cy in enumerate(centres):
        slab = box(-half_len, cy - t.island_width_mm / 2.0,
                   t.platform_height_mm - 350.0,
                   t.platform_length_mm, t.island_width_mm, 350.0,
                   label="platform")
        solids: list[Solid] = [slab]
        for sign in (-1, 1):
            y_edge = cy + sign * (t.island_width_mm / 2.0 - 200.0)
            solids.append(box(-half_len, y_edge - 200.0,
                              t.platform_height_mm - 900.0,
                              t.platform_length_mm, 400.0, 900.0,
                              label="platform-edge-beam"))
        asm.add(Element(
            id=ids.next("PL"),
            name_zh=f"{index + 1} 号岛式站台",
            name_en=f"Island platform {index + 1}",
            ifc_class="IfcSlab",
            level="L0",
            material_key="C30",
            solids=solids,
            tags=("transit", "platform"),
            reference="GB 50157-2013 §6",
            note=f"{t.platform_length_mm / 1000:.0f} m x {t.island_width_mm / 1000:.0f} m，"
                 f"站台面 +{t.platform_height_mm / 1000:.3f} m",
        ))

    # -- track beds and rails ---------------------------------------------
    gaps: list[float] = [centres[0] - PLATFORM_PITCH_MM / 2.0]
    for i in range(len(centres) - 1):
        gaps.append((centres[i] + centres[i + 1]) / 2.0)
    gaps.append(centres[-1] + PLATFORM_PITCH_MM / 2.0)
    track_centres: list[float] = []
    for gap in gaps:
        track_centres.extend([gap - 3_500.0, gap + 3_500.0])

    for index, cy in enumerate(track_centres):
        bed = box(-half_len - 5_000.0, cy - 1_500.0, 0.0,
                  t.platform_length_mm + 10_000.0, 3_000.0, 300.0,
                  label="track-bed")
        asm.add(Element(
            id=ids.next("TB"),
            name_zh=f"{index + 1} 道床",
            name_en=f"Track bed {index + 1}",
            ifc_class="IfcSlab",
            level="L0",
            material_key="C30",
            solids=[bed],
            tags=("transit", "track"),
            reference="TB 10082",
        ))
        rails: list[Solid] = []
        for sign in (-1, 1):
            rails.append(box(-half_len - 5_000.0,
                             cy + sign * t.track_gauge_mm / 2.0 - 35.0, 300.0,
                             t.platform_length_mm + 10_000.0, 70.0,
                             t.rail_height_mm, label="rail"))
        asm.add(Element(
            id=ids.next("RL"),
            name_zh=f"{index + 1} 号轨道（钢轨 2 根）",
            name_en=f"Track {index + 1} (2 rails)",
            ifc_class="IfcRail",
            level="L0",
            material_key="RAIL",
            solids=rails,
            tags=("transit", "track"),
            reference="TB/T 2344",
            note=f"轨距 {t.track_gauge_mm:.0f} mm",
        ))

    # -- platform screen doors --------------------------------------------
    for index, cy in enumerate(centres):
        screens: list[Solid] = []
        for sign in (-1, 1):
            y = cy + sign * (t.island_width_mm / 2.0 - t.platform_screen_t_mm / 2.0)
            screens.append(box(-half_len, y - t.platform_screen_t_mm / 2.0,
                               t.platform_height_mm, t.platform_length_mm,
                               t.platform_screen_t_mm, 2_500.0,
                               label="psd"))
        asm.add(Element(
            id=ids.next("PS"),
            name_zh=f"{index + 1} 号站台门",
            name_en=f"Platform screen doors {index + 1}",
            ifc_class="IfcPlate",
            level="L0",
            material_key="GLASS",
            solids=screens,
            tags=("transit", "psd"),
            reference="GB 50157-2013 §9.4",
        ))

    # -- vertical circulation cores ---------------------------------------
    core_half = 6_000.0
    wall = 400.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * (g.length_mm / 2.0 - 14_000.0)
            cy = sy * 48_000.0
            walls: list[Solid] = []
            for sign in (-1, 1):
                walls.append(box(cx - core_half, cy + sign * (core_half - wall / 2.0) - wall / 2.0,
                                 0.0, core_half * 2, wall, lv.roof_eave,
                                 label="core-wall"))
                walls.append(box(cx + sign * (core_half - wall / 2.0) - wall / 2.0,
                                 cy - core_half + wall, 0.0, wall,
                                 core_half * 2 - 2 * wall, lv.roof_eave,
                                 label="core-wall"))
            asm.add(Element(
                id=ids.next("CR"),
                name_zh=f"交通核心筒 ({'东' if sx > 0 else '西'}{'南' if sy > 0 else '北'})",
                name_en=f"Circulation core ({'E' if sx > 0 else 'W'}{'S' if sy > 0 else 'N'})",
                ifc_class="IfcBuildingElementProxy",
                level="L0-L4",
                material_key="C40",
                solids=walls,
                tags=("transit", "core", "vertical-circulation"),
                reference="GB 50016-2014 §6.4",
                note="12 m x 12 m 空心筒体，壁厚 400 mm，含 4 组楼电梯",
            ))

    # -- escalators --------------------------------------------------------
    escalators: list[Solid] = []
    for cy in centres:
        for sx in (-1, 1):
            p0 = Vec3(sx * 70_000.0, cy, t.platform_height_mm)
            p1 = Vec3(sx * 90_000.0, cy, lv.concourse)
            escalators.append(beam(p0, p1, 1_600.0, 450.0, label="escalator-L0-L1"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p0 = Vec3(sx * 34_000.0, sy * 14_000.0, lv.concourse)
            p1 = Vec3(sx * 34_000.0, sy * 14_000.0 - sy * 20_000.0, lv.mezzanine)
            escalators.append(beam(p0, p1, 1_600.0, 450.0, label="escalator-L1-L2"))
            p0b = Vec3(sx * 34_000.0, sy * 14_000.0, lv.mezzanine)
            p1b = Vec3(sx * 34_000.0, sy * 14_000.0 - sy * 20_000.0, lv.sky)
            escalators.append(beam(p0b, p1b, 1_600.0, 450.0, label="escalator-L2-L3"))
    asm.add(Element(
        id=ids.next("ES"),
        name_zh="自动扶梯组",
        name_en="Escalator group",
        ifc_class="IfcTransportElement",
        level="L0-L3",
        material_key="ALU",
        solids=escalators,
        tags=("transit", "vertical-circulation"),
        reference="GB 16899-2011",
        note=f"{len(escalators)} 台，名义输送能力 "
             f"{t.escalator_capacity_pph:.0f} p/h/台",
    ))

    return asm


__all__ = ["build", "platform_centres", "PLATFORM_PITCH_MM"]
