"""A-01 巨构主体框架 — the mega super-frame.

Structural concept
------------------
A 12 x 6 grid of 2.4 m square welded-box mega columns (60 mm plate) carries four
4.8 m deep transfer trusses — at +9.000, +18.000, +27.000 and +36.000.  Every
intermediate deck is *suspended* from the truss above it, so the ground plane
stays free: this is the classic megastructure device (Yona Friedman, Kisho
Kurokawa, Archigram) used here for a transit reason — the platform level must be
column-free over its full 220 m length.

Two Song devices are folded into the frame (see :mod:`megatransit.model.heritage`):
``侧脚`` gives every column head an inward lean of 1/100 of its height, and
``生起`` lifts the perimeter column heads towards the corners in 60 mm steps.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..kernel.solid import Solid, beam, box, built_up_member, hexahedron
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory
from .heritage import lean_offset, shengqi_lift

#: storey codes used by the truss levels
TRUSS_LEVELS: tuple[tuple[str, str], ...] = (
    ("L1", "concourse"),
    ("L2", "mezzanine"),
    ("L3", "sky"),
    ("L4", "roof_eave"),
)


@dataclass(frozen=True)
class TrussLine:
    start: Vec3
    end: Vec3
    level: str
    index: int


def truss_members(start: Vec3, end: Vec3, depth: float,
                  chord_w: float = 900.0, chord_h: float = 600.0,
                  web_w: float = 400.0, panels: int = 3,
                  chord_plate: float = 40.0,
                  label: str = "truss") -> list[Solid]:
    """Transfer truss: 2 welded-box chords + 2 verticals + 3 diagonals.

    ``start``/``end`` are top-chord nodes (at deck level); the truss hangs
    ``depth`` below them, which is what makes the decks read as suspended.
    Chords are built up from 40 mm plate, so the steel take-off is a plate mass,
    not the mass of a solid billet.
    """
    if panels < 2:
        raise ValueError("a truss needs at least 2 panels")
    down = Vec3(0.0, 0.0, -depth)
    top0, top1 = start, end
    bot0, bot1 = start + down, end + down
    members = built_up_member(top0, top1, chord_w, chord_h, chord_plate,
                              label=f"{label}-top-chord")
    members += built_up_member(bot0, bot1, chord_w, chord_h, chord_plate,
                               label=f"{label}-bottom-chord")

    def at(t: float, z_offset: float) -> Vec3:
        p = start.lerp(end, t)
        return Vec3(p.x, p.y, p.z + z_offset)

    for i in range(1, panels):
        t = i / panels
        members.append(beam(at(t, -depth), at(t, 0.0), web_w, web_w,
                            label=f"{label}-post-{i}"))
    for i in range(panels):
        t0, t1 = i / panels, (i + 1) / panels
        if i % 2 == 0:
            p0, p1 = at(t0, -depth), at(t1, 0.0)
        else:
            p0, p1 = at(t0, 0.0), at(t1, -depth)
        members.append(beam(p0, p1, web_w, web_w, label=f"{label}-diag-{i}"))
    return members


def _column(p: ProjectParams, ix: int, iy: int) -> list[Solid]:
    """One mega column: four 60 mm plates, leaning inward by 侧脚."""
    g, f, heritage = p.grid, p.frame, p.heritage
    x, y = g.node_xy(ix, iy)
    perimeter = ix in (0, g.bays_long) or iy in (0, g.bays_wide)
    top_z = p.levels.roof_eave
    if perimeter:
        top_z += shengqi_lift(ix, iy, g, heritage)
    dx, dy = lean_offset(x, y, top_z, heritage)
    w, t = f.column_w_mm, f.column_plate_mm
    hw = w / 2.0
    plates = {
        "flange-a": (-hw, -hw, w, t),
        "flange-b": (-hw, hw - t, w, t),
        "web-a": (-hw, -hw + t, t, w - 2 * t),
        "web-b": (hw - t, -hw + t, t, w - 2 * t),
    }
    solids: list[Solid] = []
    for name, (ox, oy, sw, sh) in plates.items():
        base = [
            Vec3(x + ox, y + oy, 0.0),
            Vec3(x + ox + sw, y + oy, 0.0),
            Vec3(x + ox + sw, y + oy + sh, 0.0),
            Vec3(x + ox, y + oy + sh, 0.0),
        ]
        head = [Vec3(pt.x + dx, pt.y + dy, top_z) for pt in base]
        solids.append(hexahedron(base, head, label=f"column-{name}"))
    return solids


def build(params: ProjectParams, ids: IdFactory) -> Assembly:
    g, f, lv = params.grid, params.frame, params.levels
    asm = Assembly("A-01", "巨构主体框架", "Mega superframe")

    # -- 1. mega columns ---------------------------------------------------
    for ix in range(g.bays_long + 1):
        for iy in range(g.bays_wide + 1):
            x, y = g.node_xy(ix, iy)
            asm.add(Element(
                id=ids.next("MC"),
                name_zh=f"巨柱 X{ix:02d}/Y{iy:02d}",
                name_en=f"Mega column X{ix:02d}/Y{iy:02d}",
                ifc_class="IfcColumn",
                level="L0-L4",
                material_key="S355",
                solids=_column(params, ix, iy),
                tags=("primary", "megaframe", "侧脚"),
                reference="EN 10025-2 / EN 1090-2 EXC3",
                note="2.4 m 焊接箱形柱，板厚 60 mm，柱头内倾 1/100",
            ))

    # -- 1b. column bases: 靴板 + 加劲肋 -----------------------------------
    base_solids: list[Solid] = []
    hw = f.column_w_mm / 2.0
    plate_t, rib_l, rib_h, rib_t = 80.0, 700.0, 800.0, 40.0
    for ix in range(g.bays_long + 1):
        for iy in range(g.bays_wide + 1):
            x, y = g.node_xy(ix, iy)
            base_solids.append(box(x - hw - 200.0, y - hw - 200.0, 0.0,
                                   f.column_w_mm + 400.0, f.column_w_mm + 400.0,
                                   plate_t, label="base-plate"))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if dx:
                    base_solids.append(box(
                        x + dx * hw - (rib_l if dx < 0 else 0.0),
                        y - rib_t / 2.0, plate_t, rib_l, rib_t, rib_h,
                        label="base-rib"))
                else:
                    base_solids.append(box(
                        x - rib_t / 2.0,
                        y + dy * hw - (rib_l if dy < 0 else 0.0),
                        plate_t, rib_t, rib_l, rib_h, label="base-rib"))
    asm.add(Element(
        id=ids.next("BP"),
        name_zh="巨柱柱脚靴板与加劲肋",
        name_en="Column base plates and stiffeners",
        ifc_class="IfcPlate",
        level="L0",
        material_key="S355",
        solids=base_solids,
        tags=("primary", "connection", "柱脚"),
        reference="EN 1993-1-8 / EN 1090-2",
        note="80 mm 靴板 + 四面 40 mm 加劲肋，柱脚刚接",
    ))

    # -- 2. transfer trusses ----------------------------------------------
    long_lines = list(range(0, g.bays_long + 1, f.truss_grid_step))
    if long_lines[-1] != g.bays_long:
        long_lines.append(g.bays_long)
    wide_lines = list(range(0, g.bays_wide + 1, f.truss_grid_step))
    if wide_lines[-1] != g.bays_wide:
        wide_lines.append(g.bays_wide)

    for level_code, field in TRUSS_LEVELS:
        z = getattr(lv, field)
        # longitudinal trusses (span along +X)
        for iy in wide_lines:
            for ix in range(g.bays_long):
                x0, y = g.node_xy(ix, iy)
                x1, _ = g.node_xy(ix + 1, iy)
                solids = truss_members(
                    Vec3(x0, y, z), Vec3(x1, y, z), f.truss_depth_mm,
                    f.chord_w_mm, f.chord_h_mm, f.web_w_mm, 3,
                    label=f"LT{level_code}-{ix}-{iy}",
                )
                asm.add(Element(
                    id=ids.next("TR"),
                    name_zh=f"纵向转换桁架 {level_code} X{ix:02d}/Y{iy:02d}",
                    name_en=f"Longitudinal transfer truss {level_code} X{ix:02d}/Y{iy:02d}",
                    ifc_class="IfcBeam",
                    level=level_code,
                    material_key="S355",
                    solids=solids,
                    tags=("primary", "transfer-truss"),
                    reference="EN 1993-1-1",
                    note=f"桁高 {f.truss_depth_mm:.0f} mm，三节间",
                ))
        # transverse trusses (span along +Y)
        for ix in long_lines:
            for iy in range(g.bays_wide):
                x, y0 = g.node_xy(ix, iy)
                _, y1 = g.node_xy(ix, iy + 1)
                solids = truss_members(
                    Vec3(x, y0, z), Vec3(x, y1, z), f.truss_depth_mm,
                    f.chord_w_mm, f.chord_h_mm, f.web_w_mm, 3,
                    label=f"TT{level_code}-{ix}-{iy}",
                )
                asm.add(Element(
                    id=ids.next("TR"),
                    name_zh=f"横向转换桁架 {level_code} X{ix:02d}/Y{iy:02d}",
                    name_en=f"Transverse transfer truss {level_code} X{ix:02d}/Y{iy:02d}",
                    ifc_class="IfcBeam",
                    level=level_code,
                    material_key="S355",
                    solids=solids,
                    tags=("primary", "transfer-truss"),
                    reference="EN 1993-1-1",
                ))

    # -- 3. perimeter X-bracing (diagrid reading of the façade) -----------
    brace_solids: list[Solid] = []
    for iy in (0, g.bays_wide):
        for ix in (0, 1, g.bays_long - 2, g.bays_long - 1):
            x0, y = g.node_xy(ix, iy)
            x1, _ = g.node_xy(ix + 1, iy)
            z0, z1 = lv.platform + 300.0, lv.concourse
            brace_solids.append(beam(Vec3(x0, y, z0), Vec3(x1, y, z1),
                                     f.brace_w_mm, f.brace_w_mm, label="brace-a"))
            brace_solids.append(beam(Vec3(x1, y, z0), Vec3(x0, y, z1),
                                     f.brace_w_mm, f.brace_w_mm, label="brace-b"))
    asm.add(Element(
        id=ids.next("BR"),
        name_zh="端跨交叉支撑",
        name_en="End-bay X bracing",
        ifc_class="IfcMember",
        level="L0-L1",
        material_key="S355",
        solids=brace_solids,
        tags=("primary", "lateral-system"),
        reference="EN 1993-1-1 §6.4",
    ))

    # -- 4. eave ring beam with 生起 ---------------------------------------
    ring: list[Solid] = []
    for iy in (0, g.bays_wide):
        for ix in range(g.bays_long):
            x0, y = g.node_xy(ix, iy)
            x1, _ = g.node_xy(ix + 1, iy)
            z0 = lv.roof_eave + shengqi_lift(ix, iy, g, params.heritage)
            z1 = lv.roof_eave + shengqi_lift(ix + 1, iy, g, params.heritage)
            ring += built_up_member(Vec3(x0, y, z0), Vec3(x1, y, z1),
                                    f.chord_w_mm, f.chord_h_mm, 40.0,
                                    label="eave-ring")
    for ix in (0, g.bays_long):
        for iy in range(g.bays_wide):
            x, y0 = g.node_xy(ix, iy)
            _, y1 = g.node_xy(ix, iy + 1)
            z0 = lv.roof_eave + shengqi_lift(ix, iy, g, params.heritage)
            z1 = lv.roof_eave + shengqi_lift(ix, iy + 1, g, params.heritage)
            ring += built_up_member(Vec3(x, y0, z0), Vec3(x, y1, z1),
                                    f.chord_w_mm, f.chord_h_mm, 40.0,
                                    label="eave-ring")
    asm.add(Element(
        id=ids.next("ER"),
        name_zh="檐口圈梁（生起）",
        name_en="Eave ring beam with shengqi lift",
        ifc_class="IfcBeam",
        level="L4",
        material_key="S355",
        solids=ring,
        tags=("primary", "生起"),
        reference="营造法式 卷五·檐",
        note="檐口逐间生起 60 mm，角柱较中柱高 300 mm",
    ))

    return asm


__all__ = ["build", "truss_members", "TrussLine", "TRUSS_LEVELS"]
