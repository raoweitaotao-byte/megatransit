"""A-03 围护与屋面 — 举折 roof and curtain wall.

The roof is generated from :func:`megatransit.model.heritage.juzhe_profile`:
six rafter segments per slope with a geometric progression of gradients
(ratio 1.25), so the eave is almost flat while the ridge is steep.  Each
segment carries eleven 24 m cassettes; the central bay (明间) becomes a
three-layer ETFE skylight on the axis, the remaining bays are insulated metal
cassettes.  That mix is what lets the envelope performance module demonstrate a
code-compliant area-weighted U-value while keeping the axial light slot.
"""

from __future__ import annotations

import math

from ..kernel.solid import Solid, beam, box, hexahedron
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory
from .heritage import juzhe_profile

#: U-values of the two roof build-ups (W/m2K), used by the envelope analysis.
ROOF_U_METAL = 0.19     # 250 mm insulated aluminium cassette
ROOF_U_ETFE = 2.10      # three-layer ETFE cushion, low-e
WALL_U = 1.40           # triple glazing + aluminium mullions


def cassette(x0: float, x1: float, ya: float, za: float,
             yb: float, zb: float, thickness: float,
             label: str = "cassette") -> Solid:
    """One roof cassette lying on the rafter line (ya,za)-(yb,zb)."""
    if yb < ya:
        ya, yb, za, zb = yb, ya, zb, za
    dy, dz = yb - ya, zb - za
    length = math.hypot(dy, dz)
    if length < 1e-6:
        raise ValueError("degenerate roof cassette")
    # downward normal in the Y-Z plane
    ny, nz = dz / length, -dy / length
    top = [
        Vec3(x0, ya, za), Vec3(x1, ya, za),
        Vec3(x1, yb, zb), Vec3(x0, yb, zb),
    ]
    bottom = [Vec3(p.x, p.y + ny * thickness, p.z + nz * thickness) for p in top]
    return hexahedron(bottom, top, label=label)


def build(params: ProjectParams, ids: IdFactory) -> Assembly:
    g, lv, heritage = params.grid, params.levels, params.heritage
    asm = Assembly("A-03", "围护与屋面", "Envelope and roof")

    half_span = g.width_mm / 2.0
    profile = juzhe_profile(half_span, heritage.roof_rise_mm,
                            heritage.roof_segments, heritage.roof_slope_ratio)
    base = lv.roof_eave
    axis_bay = g.bays_long // 2

    # -- roof cassettes ----------------------------------------------------
    for side in (1, -1):
        for k in range(len(profile) - 1):
            (y0, z0), (y1, z1) = profile[k], profile[k + 1]
            for bay in range(g.bays_long):
                x0, _ = g.node_xy(bay, 0)
                x1, _ = g.node_xy(bay + 1, 0)
                skylight = bay == axis_bay
                thickness = 60.0 if skylight else params.frame.roof_shell_t_mm
                solid = cassette(x0, x1, side * y0, base + z0,
                                 side * y1, base + z1, thickness,
                                 label=f"roof-{k}-{bay}")
                asm.add(Element(
                    id=ids.next("RF"),
                    name_zh=("明间采光屋面板" if skylight else "金属保温屋面板")
                    + f" 第{k + 1}折/{bay + 1}间",
                    name_en=("ETFE skylight cassette" if skylight
                             else "Insulated metal roof cassette")
                    + f" fold {k + 1} / bay {bay + 1}",
                    ifc_class="IfcSlab",
                    level="L4",
                    material_key="ETFE" if skylight else "ROOF",
                    solids=[solid],
                    tags=("secondary", "roof", "举折"),
                    reference="营造法式 卷五·举折",
                    note=f"举折第 {k + 1} 段，坡度 {abs((z1 - z0) / (y1 - y0)):.3f}",
                ))

    # -- rafters (椽) per grid line ---------------------------------------
    for ix in range(g.bays_long + 1):
        x, _ = g.node_xy(ix, 0)
        rafters: list[Solid] = []
        for side in (1, -1):
            for k in range(len(profile) - 1):
                (y0, z0), (y1, z1) = profile[k], profile[k + 1]
                rafters.append(beam(
                    Vec3(x, side * y0, base + z0 + 250.0),
                    Vec3(x, side * y1, base + z1 + 250.0),
                    400.0, 600.0, label=f"rafter-{k}",
                ))
        asm.add(Element(
            id=ids.next("RB"),
            name_zh=f"檐椽/槫 X{ix:02d}",
            name_en=f"Rafter line X{ix:02d}",
            ifc_class="IfcMember",
            level="L4",
            material_key="GL28h",
            solids=rafters,
            tags=("secondary", "roof-structure"),
            reference="营造法式 卷五·椽",
        ))

    # -- ridge purlin ------------------------------------------------------
    x_min, _ = g.node_xy(0, 0)
    x_max, _ = g.node_xy(g.bays_long, 0)
    ridge = beam(Vec3(x_min, 0.0, base + heritage.roof_rise_mm + 300.0),
                 Vec3(x_max, 0.0, base + heritage.roof_rise_mm + 300.0),
                 900.0, 700.0, label="ridge-purlin")
    asm.add(Element(
        id=ids.next("RG"),
        name_zh="脊槫",
        name_en="Ridge purlin",
        ifc_class="IfcBeam",
        level="L4",
        material_key="GL28h",
        solids=[ridge],
        tags=("secondary", "roof-structure"),
        reference="营造法式 卷五·栋",
    ))

    # -- eave fascia -------------------------------------------------------
    fascia: list[Solid] = []
    for side in (1, -1):
        fascia.append(box(x_min, side * half_span - 60.0, base - 600.0,
                          x_max - x_min, 120.0, 700.0, label="fascia"))
    asm.add(Element(
        id=ids.next("FS"),
        name_zh="封檐板",
        name_en="Eave fascia",
        ifc_class="IfcPlate",
        level="L4",
        material_key="ALU",
        solids=fascia,
        tags=("secondary", "envelope"),
    ))

    # -- façade: glazed plinth (L1) + metal-clad body with ribbon glazing ----
    # This is not decoration: a 100 % glazed envelope cannot satisfy the opaque
    # wall limit of GB 50189, so L2/L3 carry insulated spandrels with a 2.4 m
    # ribbon window.  The window-to-wall ratio lands at ~0.52, inside the 0.70
    # limit, which is what the environment module verifies.
    for level_code, field in (("L1", "concourse"), ("L2", "mezzanine"),
                              ("L3", "sky")):
        z_top = getattr(lv, field) - 200.0
        z_bot = z_top - 8_400.0
        if level_code == "L1":
            bands = [(z_bot, z_top, "GLASS")]
        else:
            bands = [(z_bot, z_bot + 6_000.0, "ROOF"),
                     (z_bot + 6_000.0, z_top, "GLASS")]
        for z0, z1, material_key in bands:
            glass = material_key == "GLASS"
            for side in (1, -1):
                y = side * (half_span - 40.0) - 20.0
                panel = box(x_min, y, z0, x_max - x_min, 40.0, z1 - z0,
                            label="facade-long")
                asm.add(Element(
                    id=ids.next("CW"),
                    name_zh=(f"{level_code} 长向{'幕墙' if glass else '保温墙板'}"
                             f"（{'南' if side > 0 else '北'}）"),
                    name_en=(f"{level_code} long façade "
                             + ("curtain wall" if glass else "insulated cladding")),
                    ifc_class="IfcCurtainWall" if glass else "IfcWall",
                    level=level_code,
                    material_key=material_key,
                    solids=[panel],
                    tags=("secondary", "envelope",
                          "transparent" if glass else "opaque"),
                    reference="EN 13830" if glass else "EN 14509",
                    note=("超白三玻两腔，U_g = 1.4 W/(m2K)" if glass
                          else "铝镁锰保温夹芯墙板 200 mm，U = 0.19 W/(m2K)"),
                ))
            for side in (1, -1):
                x = side * (g.length_mm / 2.0 - 40.0) - 20.0
                panel = box(x, -half_span, z0, 40.0, g.width_mm, z1 - z0,
                            label="facade-short")
                asm.add(Element(
                    id=ids.next("CW"),
                    name_zh=(f"{level_code} 山墙{'幕墙' if glass else '保温墙板'}"
                             f"（{'东' if side > 0 else '西'}）"),
                    name_en=(f"{level_code} gable façade "
                             + ("curtain wall" if glass else "insulated cladding")),
                    ifc_class="IfcCurtainWall" if glass else "IfcWall",
                    level=level_code,
                    material_key=material_key,
                    solids=[panel],
                    tags=("secondary", "envelope",
                          "transparent" if glass else "opaque"),
                    reference="EN 13830" if glass else "EN 14509",
                ))

    return asm


__all__ = ["build", "cassette", "ROOF_U_METAL", "ROOF_U_ETFE", "WALL_U"]
