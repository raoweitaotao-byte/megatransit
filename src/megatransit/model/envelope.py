"""A-03 围护与屋面 — 重檐举折屋面、翼角、脊饰与幕墙。

The envelope carries the monumentality of the scheme:

* **上檐** — a 举折 rafter line of eight folds (ratio 1.25) lifted to a 16 m
  rise, extended 5.4 m beyond the column line (出檐) and closed by a 正脊 with
  two 鸱尾 made from stacked rail sections.
* **下檐** — a skirt roof at +27 m (重檐) that wraps the building one storey
  below the main eave, so the silhouette reads as two stacked roofs instead of
  one folded plate.
* **翼角** — four corner assemblies where the hip rafters sweep 2.8 m above the
  eave line, the "如翚斯飞" gesture Lin Huiyin drew at 佛光寺.
* **檐下高窗 (L4)** — an opaque/glazed clerestory band between the two roofs;
  it is also what keeps the window-to-wall ratio and the opaque U-value inside
  GB 50189 (the analysis module re-checks both).
"""

from __future__ import annotations

import math

from ..kernel.solid import Solid, beam, box, hexahedron
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory
from .heritage import chiwei_curve, eave_extension, juzhe_profile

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


def _long_span(length_mm: float, gate_half: float) -> list[tuple[float, float]]:
    """X ranges of the long façade, split around the 巨门洞."""
    x_min, x_max = -length_mm / 2.0, length_mm / 2.0
    if gate_half <= 0:
        return [(x_min, x_max)]
    return [(x_min, -gate_half), (gate_half, x_max)]


def build(params: ProjectParams, ids: IdFactory) -> Assembly:
    g, lv, heritage, ae = params.grid, params.levels, params.heritage, params.aesthetic
    asm = Assembly("A-03", "围护与屋面", "Envelope and roof")

    half_span = g.width_mm / 2.0
    base = lv.roof_eave
    axis_bay = g.bays_long // 2
    x_min, _x_max = g.node_xy(0, 0)[0], g.node_xy(g.bays_long, 0)[0]
    gate_half = ae.gate_bays / 2.0 * g.bay_mm

    profile = eave_extension(
        juzhe_profile(half_span, heritage.roof_rise_mm,
                      heritage.roof_segments, heritage.roof_slope_ratio),
        ae.upper_eave_overhang_mm,
    )
    eave_z = base + profile[-1][1]
    eave_y = half_span + ae.upper_eave_overhang_mm

    # -- 1. 上檐屋面 -------------------------------------------------------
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
                    note=f"举折第 {k + 1}/{len(profile) - 1} 段，"
                         f"坡度 {abs((z1 - z0) / (y1 - y0)):.3f}",
                ))

    # -- 2. 椽 (rafters) ---------------------------------------------------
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

    # -- 3. 飞椽 + 连檐（出檐段的密集小椽，屋面质感的关键） -----------------
    fly_step = ae.fly_rafter_step_mm
    count = max(2, int(round(g.length_mm / fly_step)))
    eave_slope = abs((profile[-1][1] - profile[-2][1]) / (profile[-1][0] - profile[-2][0]))
    for side in (1, -1):
        solids: list[Solid] = []
        for i in range(count):
            x = x_min + (i + 0.5) * (g.length_mm / count)
            y_out = eave_y
            y_in = eave_y - ae.fly_rafter_len_mm
            z_out = base + profile[-1][1] - (y_out - y_in) * eave_slope
            z_in = base + profile[-1][1]
            solids.append(beam(Vec3(x, side * y_in, z_in + 180.0),
                               Vec3(x, side * y_out, z_out + 180.0),
                               140.0, 180.0, label="fly-rafter"))
        asm.add(Element(
            id=ids.next("FR"),
            name_zh=f"飞椽与连檐（{'南' if side > 0 else '北'}檐）",
            name_en="Fly rafters and eave purlin",
            ifc_class="IfcMember",
            level="L4",
            material_key="GL28h",
            solids=solids,
            tags=("secondary", "roof-detail", "飞椽"),
            reference="营造法式 卷五·飞子",
            note=f"间距 {fly_step:.0f} mm，出挑 {ae.fly_rafter_len_mm:.0f} mm，共 {count} 根",
        ))

    # -- 4. 封檐板 ---------------------------------------------------------
    fascia: list[Solid] = []
    for side in (1, -1):
        fascia.append(box(x_min, side * eave_y - 60.0, eave_z - 900.0,
                          g.length_mm, 120.0, 1_000.0, label="fascia"))
    for side in (1, -1):
        fascia.append(box(side * (g.length_mm / 2.0) - 60.0, -eave_y, eave_z - 900.0,
                          120.0, 2.0 * eave_y, 1_000.0, label="fascia-gable"))
    asm.add(Element(
        id=ids.next("FS"),
        name_zh="封檐板与檐口滴水",
        name_en="Eave fascia and drip",
        ifc_class="IfcPlate",
        level="L4",
        material_key="ALU",
        solids=fascia,
        tags=("secondary", "envelope"),
    ))

    # -- 5. 正脊 + 鸱尾 ---------------------------------------------------
    ridge_z = base + heritage.roof_rise_mm
    ridge = box(x_min + ae.chiwei_height_mm * 0.6, -900.0, ridge_z,
                g.length_mm - 2 * ae.chiwei_height_mm * 0.6, 1_800.0,
                ae.ridge_height_mm, label="ridge")
    asm.add(Element(
        id=ids.next("RG"),
        name_zh="正脊",
        name_en="Main ridge",
        ifc_class="IfcBeam",
        level="L4",
        material_key="ROOF",
        solids=[ridge],
        tags=("secondary", "roof-detail", "正脊"),
        reference="营造法式 卷五·栋",
        note=f"脊高 {ae.ridge_height_mm:.0f} mm，通长 {g.length_mm:.0f} mm",
    ))

    chiwei: list[Solid] = []
    curve = chiwei_curve(ae.chiwei_height_mm, ae.chiwei_height_mm / 3.0, 9)
    for side in (1, -1):
        x_end = side * (g.length_mm / 2.0 - ae.chiwei_height_mm * 0.6)
        for i in range(len(curve) - 1):
            (_, z0), (depth1, z1) = curve[i], curve[i + 1]
            width = max(80.0, depth1)
            x_inner = x_end if side > 0 else x_end - width
            chiwei.append(box(x_inner, -300.0, ridge_z + z0, width, 600.0, z1 - z0,
                              label="chiwei"))
    asm.add(Element(
        id=ids.next("CW"),
        name_zh="鸱尾（钢轨断面叠合）",
        name_en="Chiwei ridge-end ornament (stacked rail sections)",
        ifc_class="IfcDiscreteAccessory",
        level="L4",
        material_key="S355",
        solids=chiwei,
        tags=("heritage", "ornament", "鸱尾"),
        reference="梁思成《图像中国建筑史》佛光寺东大殿鸱尾",
        note=f"高 {ae.chiwei_height_mm:.0f} mm，由 {len(chiwei)} 段钢轨断面渐缩叠合",
    ))

    # -- 6. 翼角（角梁 + 翼角椽 + 翘角） -----------------------------------
    upturn_zone = 2.0 * g.bay_mm
    corner_solids: list[Solid] = []
    for sx in (1, -1):
        for sy in (1, -1):
            cx = sx * (g.length_mm / 2.0)
            cy = sy * eave_y
            cz = eave_z
            tip = Vec3(cx - sx * 3_200.0, cy - sy * 3_200.0, cz + ae.eave_upturn_mm)
            # 角梁: three segments following the upturn curve
            prev = Vec3(cx, cy, cz - 1_200.0)
            for i in range(1, 4):
                t = i / 3.0
                nxt = Vec3(cx - sx * 3_200.0 * t, cy - sy * 3_200.0 * t,
                           cz - 1_200.0 + (ae.eave_upturn_mm + 1_200.0) * t ** 0.8)
                corner_solids.append(beam(prev, nxt, 420.0, 700.0, label="corner-beam"))
                prev = nxt
            # 翼角椽: fan of short rafters radiating from the corner
            for i in range(7):
                t = (i + 1) / 8.0
                corner_solids.append(beam(
                    Vec3(cx - sx * 6_000.0 * t, cy - sy * 6_000.0 * t,
                         cz + 600.0 + ae.eave_upturn_mm * t * t),
                    Vec3(cx - sx * (6_000.0 * t + 900.0), cy - sy * (6_000.0 * t + 900.0),
                         cz + 300.0 + ae.eave_upturn_mm * t * t),
                    180.0, 260.0, label="wing-rafter",
                ))
            corner_solids.append(box(tip.x - 300.0, tip.y - 300.0, tip.z - 200.0,
                                     600.0, 600.0, 600.0, label="corner-tip"))
    asm.add(Element(
        id=ids.next("EC"),
        name_zh="翼角（角梁/翼角椽/翘角）",
        name_en="Corner upturn assembly",
        ifc_class="IfcMember",
        level="L4",
        material_key="GL28h",
        solids=corner_solids,
        tags=("heritage", "roof-detail", "起翘"),
        reference="营造法式 卷五·角梁 / 梁思成 1937 佛光寺测绘",
        note=f"四角各起翘 {ae.eave_upturn_mm:.0f} mm，翼角区 {upturn_zone:.0f} mm",
    ))

    # -- 7. 下檐（重檐）----------------------------------------------------
    le_z = ae.lower_eave_z_mm
    le_out = ae.lower_eave_overhang_mm
    le_profile = [(0.0, 0.0), (le_out * 0.45, -540.0),
                  (le_out * 0.78, -1_180.0), (le_out, -1_720.0)]
    for side in (1, -1):
        for k in range(len(le_profile) - 1):
            (d0, z0), (d1, z1) = le_profile[k], le_profile[k + 1]
            for bay in range(g.bays_long):
                x0, _ = g.node_xy(bay, 0)
                x1, _ = g.node_xy(bay + 1, 0)
                solid = cassette(x0, x1, side * (half_span - 40.0 + d0), le_z + z0,
                                 side * (half_span - 40.0 + d1), le_z + z1,
                                 180.0, label=f"lower-roof-{k}-{bay}")
                asm.add(Element(
                    id=ids.next("LR"),
                    name_zh=f"下檐屋面板 第{k + 1}段/{bay + 1}间",
                    name_en=f"Lower eave cassette {k + 1}/{bay + 1}",
                    ifc_class="IfcSlab",
                    level="L3",
                    material_key="ROOF",
                    solids=[solid],
                    tags=("secondary", "roof", "重檐"),
                    reference="营造法式 卷五·重檐",
                    note=f"下檐标高 {le_z:.0f} mm，出挑 {le_out:.0f} mm",
                ))
        # 下檐椽
        le_rafters: list[Solid] = []
        for ix in range(g.bays_long + 1):
            x, _ = g.node_xy(ix, 0)
            for k in range(len(le_profile) - 1):
                (d0, z0), (d1, z1) = le_profile[k], le_profile[k + 1]
                le_rafters.append(beam(
                    Vec3(x, side * (half_span - 40.0 + d0), le_z + z0 + 200.0),
                    Vec3(x, side * (half_span - 40.0 + d1), le_z + z1 + 200.0),
                    280.0, 420.0, label="lower-rafter"))
        asm.add(Element(
            id=ids.next("LB"),
            name_zh=f"下檐椽（{'南' if side > 0 else '北'}）",
            name_en="Lower eave rafters",
            ifc_class="IfcMember",
            level="L3",
            material_key="GL28h",
            solids=le_rafters,
            tags=("secondary", "roof-structure", "重檐"),
            reference="营造法式 卷五·椽",
        ))

    # -- 8. 檐下高窗 L4 ---------------------------------------------------
    z_top = lv.roof_eave - 200.0
    bands = [(z_top - 6_000.0, z_top - 1_200.0, "ROOF"),
             (z_top - 1_200.0, z_top, "GLASS")]
    for z0, z1, material_key in bands:
        glass = material_key == "GLASS"
        for side in (1, -1):
            y = side * (half_span - 40.0) - 20.0
            for xa, xb in _long_span(g.length_mm, gate_half if z1 <= ae.gate_height_mm else 0.0):
                panel = box(xa, y, z0, xb - xa, 40.0, z1 - z0, label="facade-l4")
                asm.add(Element(
                    id=ids.next("CW"),
                    name_zh=(f"L4 檐下{'高窗' if glass else '保温墙板'}"
                             f"（{'南' if side > 0 else '北'}）"),
                    name_en=f"L4 clerestory {'glazing' if glass else 'cladding'}",
                    ifc_class="IfcCurtainWall" if glass else "IfcWall",
                    level="L4",
                    material_key=material_key,
                    solids=[panel],
                    tags=("secondary", "envelope",
                          "transparent" if glass else "opaque"),
                    reference="EN 13830" if glass else "EN 14509",
                ))
        for side in (1, -1):
            x = side * (g.length_mm / 2.0 - 40.0) - 20.0
            panel = box(x, -half_span, z0, 40.0, g.width_mm, z1 - z0, label="facade-l4")
            asm.add(Element(
                id=ids.next("CW"),
                name_zh=f"L4 山墙{'高窗' if glass else '保温墙板'}",
                name_en=f"L4 gable {'glazing' if glass else 'cladding'}",
                ifc_class="IfcCurtainWall" if glass else "IfcWall",
                level="L4",
                material_key=material_key,
                solids=[panel],
                tags=("secondary", "envelope",
                      "transparent" if glass else "opaque"),
                reference="EN 13830" if glass else "EN 14509",
            ))

    # -- 9. 立面：L1 通高玻璃 + L2/L3 分带 ---------------------------------
    # A 100 % glazed envelope cannot satisfy the opaque wall limit of GB 50189,
    # so L2/L3 carry insulated spandrels with a 2.4 m ribbon window.  The
    # window-to-wall ratio lands near 0.52, inside the 0.70 limit, which is what
    # the environment module verifies.
    for level_code, field in (("L1", "concourse"), ("L2", "mezzanine"),
                              ("L3", "sky")):
        z_top_b = getattr(lv, field) - 200.0
        z_bot_b = z_top_b - 8_400.0
        if level_code == "L1":
            level_bands = [(z_bot_b, z_bot_b + 4_200.0, "ROOF"),
                           (z_bot_b + 4_200.0, z_top_b, "GLASS")]
        else:
            level_bands = [(z_bot_b, z_bot_b + 6_000.0, "ROOF"),
                           (z_bot_b + 6_000.0, z_top_b, "GLASS")]
        for z0, z1, material_key in level_bands:
            glass = material_key == "GLASS"
            for side in (1, -1):
                y = side * (half_span - 40.0) - 20.0
                for xa, xb in _long_span(g.length_mm, gate_half):
                    panel = box(xa, y, z0, xb - xa, 40.0, z1 - z0, label="facade-long")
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

    # -- 10. 幕墙竖挺与横梁（立面韵律）-------------------------------------
    module = ae.mullion_module_mm
    columns = max(2, int(round(g.length_mm / module)))
    mullions: list[Solid] = []
    for side in (1, -1):
        y = side * (half_span - 40.0) - 20.0
        for i in range(columns + 1):
            x = x_min + i * (g.length_mm / columns)
            if abs(x) < gate_half - 1.0:
                continue
            mullions.append(box(x - 70.0, y - 60.0, 0.0, 140.0, 140.0,
                                lv.roof_eave - 200.0, label="mullion"))
    rows = max(2, int(round(g.width_mm / module)))
    for side in (1, -1):
        x = side * (g.length_mm / 2.0 - 40.0) - 20.0
        for i in range(rows + 1):
            y = -half_span + i * (g.width_mm / rows)
            mullions.append(box(x - 60.0, y - 70.0, 0.0, 140.0, 140.0,
                                lv.roof_eave - 200.0, label="mullion-gable"))
    asm.add(Element(
        id=ids.next("MU"),
        name_zh="幕墙竖挺",
        name_en="Façade mullions",
        ifc_class="IfcMember",
        level="L1-L4",
        material_key="ALU",
        solids=mullions,
        tags=("ornament", "envelope", "rhythm"),
        reference="EN 13830",
        note=f"按 {module:.0f} mm 材分制模数排布，共 {len(mullions)} 根",
    ))

    transoms: list[Solid] = []
    for z in (lv.concourse - 200.0, lv.mezzanine - 200.0, lv.sky - 200.0,
              lv.roof_eave - 200.0):
        for side in (1, -1):
            y = side * (half_span - 40.0) - 20.0
            for xa, xb in _long_span(g.length_mm, gate_half):
                transoms.append(box(xa, y - 70.0, z - 120.0, xb - xa, 140.0, 240.0,
                                    label="transom"))
    asm.add(Element(
        id=ids.next("TM"),
        name_zh="幕墙横梁",
        name_en="Façade transoms",
        ifc_class="IfcMember",
        level="L1-L4",
        material_key="ALU",
        solids=transoms,
        tags=("ornament", "envelope"),
        reference="EN 13830",
    ))

    return asm


__all__ = ["build", "cassette", "ROOF_U_METAL", "ROOF_U_ETFE", "WALL_U"]
