"""A-02 悬挂楼板体系 — suspended composite decks.

Each deck is a 24 x 24 m composite cassette hung from the transfer truss one
storey above (hanger rods Ø120, S355).  Nothing lands on the platform level, so
the 220 m station hall below stays column-free — the megastructure promise,
resolved as a transportation requirement.
"""

from __future__ import annotations

from ..kernel.solid import Solid, box, cylinder
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory

#: deck levels and the truss level they hang from
DECKS: tuple[tuple[str, str, str], ...] = (
    ("L1", "concourse", "L2"),
    ("L2", "mezzanine", "L3"),
    ("L3", "sky", "L4"),
)


def build(params: ProjectParams, ids: IdFactory) -> Assembly:
    g, f, lv = params.grid, params.frame, params.levels
    asm = Assembly("A-02", "悬挂楼板体系", "Suspended deck system")

    inset = 300.0  # keeps the truss top chord readable in the model
    # 巨门洞: the three central bays are voided from grade to +27 m, so the
    # decks are interrupted there — the portal must read as a real opening,
    # not as a painted rectangle.
    axis_bay = g.bays_long // 2
    gate_lo = axis_bay - params.aesthetic.gate_bays // 2
    gate_hi = axis_bay + params.aesthetic.gate_bays // 2
    for level_code, field, _host in DECKS:
        z = getattr(lv, field)
        for ix in range(g.bays_long):
            for iy in range(g.bays_wide):
                if gate_lo <= ix <= gate_hi:
                    continue
                x0, y0 = g.node_xy(ix, iy)
                x1, y1 = g.node_xy(ix + 1, iy + 1)
                slab = box(
                    x0 + inset, y0 + inset, z - f.slab_t_mm,
                    (x1 - x0) - 2 * inset, (y1 - y0) - 2 * inset, f.slab_t_mm,
                    label=f"slab-{level_code}-{ix}-{iy}",
                )
                asm.add(Element(
                    id=ids.next("SL"),
                    name_zh=f"{level_code} 组合楼板 X{ix:02d}/Y{iy:02d}",
                    name_en=f"{level_code} composite deck X{ix:02d}/Y{iy:02d}",
                    ifc_class="IfcSlab",
                    level=level_code,
                    material_key="C40",
                    solids=[slab],
                    tags=("secondary", "deck"),
                    reference="EN 1994-1-1",
                    note="压型钢板组合楼板，板厚 180 mm",
                ))

        # -- hanger rods ---------------------------------------------------
        host_z = z + (lv.concourse - lv.platform)   # truss one storey above
        rods: list[Solid] = []
        for ix in range(0, g.bays_long + 1, 2):
            x, _ = g.node_xy(ix, 0)
            for sign in (-1, 1):
                y = sign * (g.width_mm / 2.0 - 1_500.0)
                rods.append(cylinder(Vec3(x, y, z), host_z - f.truss_depth_mm - z,
                                     f.hanger_d_mm / 2.0, segments=12,
                                     label="hanger-rod"))
        asm.add(Element(
            id=ids.next("HR"),
            name_zh=f"{level_code} 悬挂吊杆",
            name_en=f"{level_code} hanger rods Ø{f.hanger_d_mm:.0f}",
            ifc_class="IfcTendon",
            level=level_code,
            material_key="S355",
            solids=rods,
            tags=("primary", "suspension"),
            reference="EN 1993-1-11",
            note="吊点与 N-02 吊杆节点对应",
        ))

    return asm


__all__ = ["build", "DECKS"]
