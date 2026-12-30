"""Scene assembly: build the complete model from a parameter set.

``build_model`` is deterministic: identical parameters always yield identical
element identifiers, volumes and fingerprints, which is what makes the
published artefacts reproducible bit for bit.
"""

from __future__ import annotations

from ..kernel.solid import Solid
from ..kernel.vec import Vec3
from ..params import GridParams, ProjectParams
from . import envelope, floors, megaframe, monument, ornament, scene_actors, tod, transit
from .entity import Assembly, Element, IdFactory, Model
from .heritage import bracket_node, shengqi_lift


def bracket_nodes(g: GridParams) -> tuple[tuple[int, int], ...]:
    """Every perimeter column head — a continuous bracket course at the eave."""
    return tuple(
        (ix, iy)
        for ix in range(g.bays_long + 1)
        for iy in range(g.bays_wide + 1)
        if ix in (0, g.bays_long) or iy in (0, g.bays_wide)
    )


#: default-grid bracket positions (kept for backwards compatibility)
BRACKET_NODES: tuple[tuple[int, int], ...] = bracket_nodes(GridParams())

ASSEMBLY_ORDER: tuple[str, ...] = ("A-01", "A-02", "A-03", "A-04", "A-05",
                                   "A-06", "A-07", "A-08", "A-09", "A-10",
                                   "A-11", "A-12", "A-13", "A-14")


def build_brackets(params: ProjectParams, ids: IdFactory) -> Assembly:
    """A-05 遗产转译节点 — 8 bracket sets cast in steel at the eave columns."""
    g, lv = params.grid, params.levels
    asm = Assembly("A-05", "遗产转译节点", "Heritage translation nodes")
    for ix, iy in bracket_nodes(g):
        x, y = g.node_xy(ix, iy)
        z = lv.roof_eave + shengqi_lift(ix, iy, g, params.heritage)
        outward = Vec3(0.0, -1.0 if iy == 0 else 1.0, 0.0)
        parts = bracket_node(params.heritage.fen_mm, Vec3(x, y, z), outward)
        solids: list[Solid] = [part.solid for part in parts]
        asm.add(Element(
            id=ids.next("BH"),
            name_zh=f"斗拱转译铸钢节点 X{ix:02d}/Y{iy:02d}",
            name_en=f"Bracket-set cast node X{ix:02d}/Y{iy:02d}",
            ifc_class="IfcDiscreteAccessory",
            level="L4",
            material_key="G20Mn5",
            solids=solids,
            tags=("heritage", "cast-node", "斗拱"),
            reference="营造法式 卷四·大木作制度一 / EN 10340",
            note="按材分制比例 1:1 放大，"
                 f"1 分 = {params.heritage.fen_mm:.0f} mm，"
                 f"共 {len(parts)} 个铸件",
        ))
    return asm


def build_model(params: ProjectParams | None = None) -> Model:
    p = params or ProjectParams()
    ids = IdFactory(p.project_code)
    root = Assembly("A-00", p.project_name_zh, p.project_name_en)
    for builder in (megaframe.build, floors.build, envelope.build,
                    transit.build, build_brackets, ornament.build,
                    monument.build_podium, monument.build_portal,
                    tod.build_commercial, tod.build_residential,
                    tod.build_public, tod.build_slow, tod.build_ecology,
                    scene_actors.build_scene):
        root.add_child(builder(p, ids))
    return Model(
        params=p,
        root=root,
        metadata={
            "fingerprint": p.fingerprint(),
            "unit": "mm",
            "tolerance_class": p.tolerance_class,
            "generator": "megatransit.scene.build_model",
            "assembly_order": list(ASSEMBLY_ORDER),
        },
    )


__all__ = ["build_model", "build_brackets", "BRACKET_NODES", "ASSEMBLY_ORDER"]
