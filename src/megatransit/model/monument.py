"""A-07 台基 · 角楼 · 巨门洞 — the monumental base and the skyline towers.

Three gestures turn the hall from a large shed into a monument:

* **台基 (socle)** — a three-tier stone base that hugs the façade and steps up
  at the portal, so the 264 m hall visibly sits on something instead of the
  glazing meeting the ground.
* **角楼 (corner towers)** — four 12 m square towers rising 12 m above the
  ridge, so the skyline steps instead of ending in a single line.
* **巨门洞 (axial portal)** — the three central bays are cut away from grade to
  +27 m and framed by a 2.4 m deep steel portal, which is what makes the
  approach axis legible from 500 m away.
"""

from __future__ import annotations

from ..kernel.solid import Solid, box, hexahedron
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory


def _base_blocks(p: ProjectParams, out: float, dz: float, z0: float,
                 label: str) -> list[Solid]:
    """Socle band hugging the façade (a ring, not a filled plinth).

    A filled plinth of this footprint would be 60 000 m³ of stone; the band is
    what a 台基 actually is — a stepped stone edge — and it keeps the reported
    mass honest.
    """
    g, ae = p.grid, p.aesthetic
    gate_half = ae.gate_bays / 2.0 * g.bay_mm
    xo = g.length_mm / 2.0 + out
    yo = g.width_mm / 2.0 + out
    t = out
    parts: list[Solid] = []
    for side in (1, -1):
        y0 = side * yo - (t if side > 0 else 0.0)
        for xa, xb in ((-xo, -gate_half), (gate_half, xo)):
            parts.append(box(xa, y0, z0, xb - xa, t, dz, label=f"{label}-long"))
    # 短向不设台基：六条轨道从山墙端进出，石砌基座会把轨行区封死。
    return parts


def build_podium(p: ProjectParams, ids: IdFactory) -> Assembly:
    g, ae = p.grid, p.aesthetic
    asm = Assembly("A-07", "台基与角楼", "Socle and corner towers")
    h, ring = ae.podium_height_mm, ae.podium_ring_mm
    if h <= 0:
        return asm

    # -- 须弥座三段：下枋外挑 / 束腰内收 / 上枋外挑 -------------------------
    tiers = [(0.0, h * 0.32, +260.0), (h * 0.32, h * 0.68, 0.0),
             (h * 0.68, h, +180.0)]
    solids: list[Solid] = []
    for z0, z1, extra in tiers:
        solids += _base_blocks(p, ring + extra, z1 - z0, z0, "socle")
    asm.add(Element(
        id=ids.next("PD"),
        name_zh="台基（须弥座三段）",
        name_en="Socle (three-tier sumeru base)",
        ifc_class="IfcFooting",
        level="L0",
        material_key="STONE",
        solids=solids,
        tags=("ornament", "podium", "台基"),
        reference="营造法式 卷三·石作制度 / GB 50007",
        note=f"总高 {h:.0f} mm，外扩 {ring:.0f} mm，三段线脚收分",
    ))

    # -- 门洞两侧巨阶 ------------------------------------------------------
    steps: list[Solid] = []
    gate_half = ae.gate_bays / 2.0 * g.bay_mm
    risers = ae.podium_steps
    dz = h / risers
    tread = 900.0
    for side in (1, -1):
        edge = side * (g.width_mm / 2.0 + ring)
        for i in range(risers):
            z0 = h - (i + 1) * dz
            run = (risers - i) * tread
            y0 = edge if side > 0 else edge - run
            steps.append(box(-gate_half, y0, z0, 2.0 * gate_half, run, dz,
                             label="grand-stair"))
    asm.add(Element(
        id=ids.next("GS"),
        name_zh="门前巨阶",
        name_en="Grand stair at the portal",
        ifc_class="IfcStairFlight",
        level="L0",
        material_key="STONE",
        solids=steps,
        tags=("ornament", "podium", "stair"),
        reference="GB 50352 §6.6",
        note=f"{risers} 级，踏面 {tread:.0f} mm，总高 {h:.0f} mm",
    ))

    # -- 角楼 -------------------------------------------------------------
    tw, th = ae.tower_w_mm, ae.tower_h_mm
    roof_ridge = ae.ridge_z_mm
    shaft_top = roof_ridge + th - 4_800.0
    for sx in (1, -1):
        for sy in (1, -1):
            cx = sx * (g.length_mm / 2.0 - tw / 2.0 - 2_400.0)
            cy = sy * (g.width_mm / 2.0 - tw / 2.0 - 2_400.0)
            hw = tw / 2.0
            body: list[Solid] = []
            for dx in (-1, 1):
                for dy in (-1, 1):
                    body.append(box(cx + dx * hw - 350.0, cy + dy * hw - 350.0,
                                    p.levels.roof_eave - 2_000.0, 700.0, 700.0,
                                    shaft_top - p.levels.roof_eave + 2_000.0,
                                    label="tower-post"))
            for z0, z1 in ((p.levels.roof_eave - 500.0, shaft_top - 3_600.0),
                           (shaft_top - 1_500.0, shaft_top)):
                dz_t = z1 - z0
                body.append(box(cx - hw, cy + hw - 260.0, z0, tw, 260.0, dz_t,
                                label="tower-clad-n"))
                body.append(box(cx - hw, cy - hw, z0, tw, 260.0, dz_t,
                                label="tower-clad-s"))
                gap = hw * 0.45
                body.append(box(cx - hw, cy - hw + 260.0, z0, hw - gap,
                                2.0 * hw - 520.0, dz_t, label="tower-clad-w"))
                body.append(box(cx + gap, cy - hw + 260.0, z0, hw - gap,
                                2.0 * hw - 520.0, dz_t, label="tower-clad-e"))
            asm.add(Element(
                id=ids.next("TW"),
                name_zh=f"角楼楼身 X{'东' if sx > 0 else '西'}/Y{'北' if sy > 0 else '南'}",
                name_en="Corner tower shaft",
                ifc_class="IfcBuildingStorey",
                level="L4",
                material_key="ROOF",
                solids=body,
                tags=("ornament", "tower", "角楼"),
                reference="营造法式 卷四·楼阁",
                note=f"12 m 方形角楼，楼身高至 {shaft_top:.0f} mm",
            ))

            # 四坡攒尖顶：底方 + 收分顶面
            cap: list[Solid] = []
            eave_ring = 900.0
            xe, ye = hw + eave_ring, hw + eave_ring
            z_apex = 4_800.0
            bottom = [Vec3(cx - xe, cy - ye, shaft_top), Vec3(cx + xe, cy - ye, shaft_top),
                      Vec3(cx + xe, cy + ye, shaft_top), Vec3(cx - xe, cy + ye, shaft_top)]
            top_scale = 0.22
            top = [Vec3(cx + (pt.x - cx) * top_scale, cy + (pt.y - cy) * top_scale,
                        shaft_top + z_apex) for pt in bottom]
            cap.append(hexahedron(bottom, top, label="tower-cap"))
            cap.append(box(cx - 320.0, cy - 320.0, shaft_top + z_apex - 120.0,
                           640.0, 640.0, 2_600.0, label="tower-finial"))
            asm.add(Element(
                id=ids.next("TC"),
                name_zh="角楼攒尖顶与宝顶",
                name_en="Corner tower pyramidal cap and finial",
                ifc_class="IfcRoof",
                level="L4",
                material_key="ROOF",
                solids=cap,
                tags=("ornament", "tower", "攒尖"),
                reference="营造法式 卷五·攒尖",
            ))
    return asm


def build_portal(p: ProjectParams, ids: IdFactory) -> Assembly:
    """巨门洞 — the axial portal frame across the three central bays."""
    g, ae = p.grid, p.aesthetic
    asm = Assembly("A-08", "巨门洞", "Axial portal")
    gate_half = ae.gate_bays / 2.0 * g.bay_mm
    gh = ae.gate_height_mm
    depth = 2_000.0
    half_w = g.width_mm / 2.0

    solids: list[Solid] = []
    for side in (1, -1):
        y0 = side * half_w - depth / 2.0
        for sx in (1, -1):
            solids.append(box(sx * gate_half - depth / 2.0, y0, 0.0,
                              depth, depth, gh, label="portal-jamb"))
        solids.append(box(-gate_half, y0, gh, 2.0 * gate_half, depth, 2_400.0,
                          label="portal-lintel"))
        solids.append(box(-gate_half - 700.0, y0 - 300.0, gh + 2_400.0,
                          2.0 * gate_half + 1_400.0, depth + 600.0, 700.0,
                          label="portal-architrave"))
    asm.add(Element(
        id=ids.next("PG"),
        name_zh="巨门洞钢框（柱/楣/额枋）",
        name_en="Portal steel frame",
        ifc_class="IfcMember",
        level="L0-L3",
        material_key="S355",
        solids=solids,
        tags=("primary", "portal", "门洞"),
        reference="EN 1993-1-1 / 营造法式 卷四·门",
        note=f"净宽 {2 * gate_half:.0f} mm，净高 {gh:.0f} mm，三层通高",
    ))

    band: list[Solid] = []
    for side in (1, -1):
        y0 = side * half_w - depth / 2.0
        band.append(box(-gate_half, y0 - 40.0, gh - 500.0, 2.0 * gate_half,
                        depth + 80.0, 200.0, label="portal-light"))
    asm.add(Element(
        id=ids.next("PL"),
        name_zh="门楣光带",
        name_en="Portal light band",
        ifc_class="IfcLightFixture",
        level="L3",
        material_key="ALU",
        solids=band,
        tags=("ornament", "portal"),
        reference="GB 50034",
    ))
    return asm


__all__ = ["build_podium", "build_portal"]
