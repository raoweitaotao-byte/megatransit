"""A-09 … A-13 TOD 生态圈 — the district that turns a station into a city.

三条原则贯穿全部构件，并且都能被审核器反查：

1. **毛坯（raw shell）**：只出柱、梁、板、核心筒、栏板与遮阳薄板，不做实体
   幕墙。街区里没有一块屋面板、没有一片幕墙玻璃，体量因此可以被看穿；屋面
   与雨棚只用薄膜（ETFE）与格栅，属于"轻质覆盖"而不是"封闭外壳"。
2. **轻（lightness）**：钢柱 300–500 mm，混凝土板 160–200 mm，梁高 700 mm，
   连廊板 250 mm。所有构件都能用两个人抬得动的一段一段拼起来——这是"未完成
   装修"的构造前提。
3. **分色（zoning）**：每个功能区一个颜色（:mod:`megatransit.model.zones`），
   渲染器按 :attr:`Element.zone` 取色，报告按同一张表出图例。

总平面按轨道方向排布：轨行区占 ``|y| < 60 m`` 并从短向进出，所以 TOD 街区只向
南北展开，东西两端留给轨行区与公交首末站。由内向外依次是：站前广场 → 自行车
道 → 两层商铺 → 24 m 步行街 → 两层商铺 → 28 m 生态绿带 → 十层板楼。
"""

from __future__ import annotations

import math

from ..kernel.solid import Solid, beam, box, cylinder, hexahedron
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory

#: 商铺柱在进深方向的内缩，避免柱子与栏板、板边共面
INSET_MM = 300.0
#: 每级踏步高 / 宽（连廊楼梯，GB 50352 公共建筑踏步上限 150/300 的放宽版）
STEP_RISE_MM = 180.0
STEP_TREAD_MM = 300.0
#: 楼梯每跑级数与休息平台
STEPS_PER_FLIGHT = 25
LANDING_MM = 1_500.0


# ---------------------------------------------------------------------------
# 通用骨架工具
# ---------------------------------------------------------------------------
def _columns(xs: list[float], ys: list[float], z0: float, z1: float,
             size: float, label: str) -> list[Solid]:
    return [box(x - size / 2.0, y - size / 2.0, z0, size, size, z1 - z0,
                label=label) for x in xs for y in ys]


def _rail(line_start: Vec3, line_end: Vec3, height: float,
          post: float, gap: float, rail: float) -> list[Solid]:
    """A run of balustrade: posts at ``gap`` plus a continuous top rail."""
    axis = line_end - line_start
    length = axis.length
    count = max(1, int(length // gap))
    solids: list[Solid] = []
    for i in range(count + 1):
        t = i / count
        p = line_start + axis * t
        solids.append(box(p.x - post / 2.0, p.y - post / 2.0, p.z,
                          post, post, height, label="rail-post"))
    solids.append(beam(Vec3(line_start.x, line_start.y, line_start.z + height - rail),
                       Vec3(line_end.x, line_end.y, line_end.z + height - rail),
                       rail, rail, label="handrail"))
    # 中栏杆：一半高度处再一道，独柱扶手不成立
    solids.append(beam(Vec3(line_start.x, line_start.y, line_start.z + height * 0.55),
                       Vec3(line_end.x, line_end.y, line_end.z + height * 0.55),
                       rail * 0.6, rail * 0.6, label="mid-rail"))
    return solids


# ---------------------------------------------------------------------------
# A-09 商业配套
# ---------------------------------------------------------------------------
def build_commercial(p: ProjectParams, ids: IdFactory) -> Assembly:
    """Four two-storey shop bars lining a 24 m pedestrian street.

    The bars are pure frame: columns every 8 m, 700 mm deep beams, 200 mm slabs,
    a 1.1 m parapet, and one 120 x 600 mm shading fin per bay on the street
    side.  There is no infill, so from the street you read the structure of the
    building next to you — the "unfinished" expression that keeps 264 m of
    frontage from becoming a wall.
    """
    t = p.tod
    asm = Assembly("A-09", "商业配套", "Commercial frontage")
    half_len = t.shop_length_mm / 2.0
    z_top = t.shop_storeys * t.shop_storey_h_mm

    for side in (1, -1):
        for row, offset in (("内", t.street_offset_mm - t.street_width_mm / 2.0
                             - t.shop_depth_mm / 2.0),
                            ("外", t.street_offset_mm + t.street_width_mm / 2.0
                             + t.shop_depth_mm / 2.0)):
            y_centre = side * offset
            y0 = y_centre - t.shop_depth_mm / 2.0
            y1 = y_centre + t.shop_depth_mm / 2.0
            # 街面：内排朝步行街的一侧在远离中轴方向，外排在靠近中轴方向
            inner = offset < t.street_offset_mm
            street_edge = side * (offset + t.shop_depth_mm / 2.0 * (1 if inner else -1))

            xs = [-half_len + i * t.shop_bay_mm for i in range(t.shop_bays + 1)]
            frame: list[Solid] = []
            frame += _columns(xs, [y0 + INSET_MM, y1 - INSET_MM], 0.0, z_top,
                              t.shop_column_mm, "shop-column")
            for level in range(1, t.shop_storeys + 1):
                z = level * t.shop_storey_h_mm
                # 纵梁（两道）+ 每柱线一道横梁，梁底与板底平齐
                for y in (y0 + INSET_MM, y1 - INSET_MM):
                    frame.append(box(-half_len, y - t.shop_beam_w_mm / 2.0,
                                     z - t.shop_beam_d_mm, 2.0 * half_len,
                                     t.shop_beam_w_mm, t.shop_beam_d_mm,
                                     label="shop-beam-long"))
                for x in xs:
                    frame.append(box(x - t.shop_beam_w_mm / 2.0, y0, z - t.shop_beam_d_mm,
                                     t.shop_beam_w_mm, t.shop_depth_mm,
                                     t.shop_beam_d_mm, label="shop-beam-cross"))
            # 街面竖向遮阳：每开间一片，从地面到檐口，薄到可以看穿
            for x in xs[:-1]:
                x_fin = x + t.shop_bay_mm / 2.0
                y_fin = street_edge + math.copysign(t.fin_depth_mm / 2.0, street_edge)
                frame.append(box(x_fin - t.fin_w_mm / 2.0,
                                 y_fin - t.fin_depth_mm / 2.0, 0.0,
                                 t.fin_w_mm, t.fin_depth_mm, z_top,
                                 label="shop-fin"))
            asm.add(Element(
                id=ids.next("SC"),
                name_zh=f"商铺骨架（{'南' if side > 0 else '北'}侧{row}排）",
                name_en=f"Shop frame, {row} row, {'south' if side > 0 else 'north'} side",
                ifc_class="IfcColumn",
                level="L1",
                material_key="C40",
                solids=frame,
                tags=("tod", "commercial", "frame", "毛坯"),
                reference="GB 50010 / GB 50016",
                note=f"{t.shop_bays} 开间 x {t.shop_bay_mm / 1000:.0f} m，"
                     f"清水混凝土梁柱，无填充墙",
                zone="COM",
            ))

            slabs = [box(-half_len, y0, level * t.shop_storey_h_mm - t.shop_slab_t_mm,
                         2.0 * half_len, t.shop_depth_mm, t.shop_slab_t_mm,
                         label="shop-slab")
                     for level in range(1, t.shop_storeys + 1)]
            asm.add(Element(
                id=ids.next("SS"),
                name_zh=f"商铺楼板（{row}排）",
                name_en="Shop floor plates",
                ifc_class="IfcSlab",
                level="L1",
                material_key="C30",
                solids=slabs,
                tags=("tod", "commercial", "slab", "毛坯"),
                reference="EN 1992-1-1",
                note=f"{t.shop_storeys} 层 x {t.shop_length_mm / 1000:.0f} m，"
                     f"板厚 {t.shop_slab_t_mm:.0f} mm",
                zone="COM",
            ))

            parapet = [
                box(-half_len, y0, z_top, 2.0 * half_len, 200.0, t.shop_parapet_mm,
                    label="shop-parapet-s"),
                box(-half_len, y1 - 200.0, z_top, 2.0 * half_len, 200.0,
                    t.shop_parapet_mm, label="shop-parapet-n"),
                box(-half_len, y0, z_top, 200.0, t.shop_depth_mm, t.shop_parapet_mm,
                    label="shop-parapet-w"),
                box(half_len - 200.0, y0, z_top, 200.0, t.shop_depth_mm,
                    t.shop_parapet_mm, label="shop-parapet-e"),
            ]
            asm.add(Element(
                id=ids.next("SP"),
                name_zh="商铺屋面栏板",
                name_en="Shop roof parapet",
                ifc_class="IfcRailing",
                level="L1",
                material_key="C30",
                solids=parapet,
                tags=("tod", "commercial", "parapet", "毛坯"),
                reference="GB 50352 §6.7",
                note=f"高 {t.shop_parapet_mm:.0f} mm，屋面即街区公共露台",
                zone="COM",
            ))
    return asm


# ---------------------------------------------------------------------------
# A-10 居住功能
# ---------------------------------------------------------------------------
def _res_block_origin(p: ProjectParams, index: int) -> float:
    t = p.tod
    span = t.res_block_len_mm + t.res_block_gap_mm
    return -t.res_length_mm / 2.0 + index * span


def build_residential(p: ProjectParams, ids: IdFactory) -> Assembly:
    """Ten-storey slabs over open pilotis — 架空底层 as the district's ground.

    Each block is 48 x 15 m, ten 3 m storeys above a 4.5 m void.  Only the
    perimeter columns, the 6 x 6 m core, the slabs and a 1.1 m balcony parapet
    are modelled: the flats themselves are left empty, so every block reads as
    an occupied skeleton rather than a rendered block of flats.
    """
    t = p.tod
    asm = Assembly("A-10", "居住功能", "Residential blocks")
    top = t.res_ground_h_mm + t.res_storeys * t.res_storey_h_mm
    bay = t.res_bay_mm
    bays = max(2, int(round(t.res_block_len_mm / bay)))
    bay_len = t.res_block_len_mm / bays

    for side in (1, -1):
        for index in range(t.res_blocks_per_side):
            x0 = _res_block_origin(p, index)
            x1 = x0 + t.res_block_len_mm
            y0 = side * t.res_offset_mm
            y1 = side * (t.res_offset_mm + t.res_block_depth_mm)
            if y1 < y0:
                y0, y1 = y1, y0

            xs = [x0 + i * bay_len for i in range(bays + 1)]
            frame = _columns(xs, [y0 + 300.0, y1 - 300.0], 0.0, top,
                             t.res_column_mm, "res-column")
            for level in range(1, t.res_storeys + 1):
                z = t.res_ground_h_mm + (level - 1) * t.res_storey_h_mm
                for y in (y0 + 300.0, y1 - 300.0):
                    frame.append(box(x0, y - 160.0, z - 500.0, x1 - x0, 320.0, 500.0,
                                     label="res-beam-long"))
            asm.add(Element(
                id=ids.next("RF"),
                name_zh=f"板楼框架 X{index + 1:02d}/Y{'南北'[side < 0]}",
                name_en="Residential frame",
                ifc_class="IfcColumn",
                level="L2",
                material_key="C40",
                solids=frame,
                tags=("tod", "residential", "frame", "毛坯"),
                reference="GB 50010 / GB 50011",
                note=f"{t.res_block_len_mm / 1000:.0f} x "
                     f"{t.res_block_depth_mm / 1000:.0f} m，柱距 {bay_len / 1000:.1f} m",
                zone="RES",
            ))

            hw = t.res_core_mm / 2.0
            cx = (x0 + x1) / 2.0
            cy = (y0 + y1) / 2.0
            w = t.res_core_wall_mm
            core = [
                box(cx - hw, cy - hw, 0.0, t.res_core_mm, w, top, label="core-wall"),
                box(cx - hw, cy + hw - w, 0.0, t.res_core_mm, w, top, label="core-wall"),
                box(cx - hw, cy - hw + w, 0.0, w, t.res_core_mm - 2 * w, top,
                    label="core-wall"),
                box(cx + hw - w, cy - hw + w, 0.0, w, t.res_core_mm - 2 * w, top,
                    label="core-wall"),
            ]
            asm.add(Element(
                id=ids.next("RC"),
                name_zh="板楼核心筒（楼梯/电梯）",
                name_en="Residential core",
                ifc_class="IfcWall",
                level="L2",
                material_key="C40",
                solids=core,
                tags=("tod", "residential", "core"),
                reference="GB 50016 §5.5",
                note=f"{t.res_core_mm / 1000:.0f} x {t.res_core_mm / 1000:.0f} m，"
                     f"壁厚 {w:.0f} mm",
                zone="RES",
            ))

            slabs = [box(x0, y0, t.res_ground_h_mm + (level - 1) * t.res_storey_h_mm
                         - t.res_slab_t_mm, x1 - x0, y1 - y0, t.res_slab_t_mm,
                         label="res-slab")
                     for level in range(1, t.res_storeys + 1)]
            asm.add(Element(
                id=ids.next("RS"),
                name_zh="板楼标准层楼板",
                name_en="Residential floor plates",
                ifc_class="IfcSlab",
                level="L2",
                material_key="C30",
                solids=slabs,
                tags=("tod", "residential", "slab", "毛坯"),
                reference="EN 1992-1-1",
                note=f"{t.res_storeys} 层，板厚 {t.res_slab_t_mm:.0f} mm，"
                     f"底层架空 {t.res_ground_h_mm:.1f} m",
                zone="RES",
            ))

            parapets: list[Solid] = []
            for level in range(1, t.res_storeys + 1):
                z = t.res_ground_h_mm + (level - 1) * t.res_storey_h_mm
                parapets.append(box(x0, y0, z, x1 - x0, t.res_parapet_t_mm,
                                    t.res_parapet_mm, label="res-parapet"))
                parapets.append(box(x0, y1 - t.res_parapet_t_mm, z, x1 - x0,
                                    t.res_parapet_t_mm, t.res_parapet_mm,
                                    label="res-parapet"))
            asm.add(Element(
                id=ids.next("RP"),
                name_zh="板楼阳台栏板",
                name_en="Balcony parapets",
                ifc_class="IfcRailing",
                level="L2",
                material_key="C30",
                solids=parapets,
                tags=("tod", "residential", "parapet", "毛坯"),
                reference="GB 50352 §6.7",
                note="每层两道通长栏板，阳台不设填充墙",
                zone="RES",
            ))
    return asm


# ---------------------------------------------------------------------------
# A-11 公共空间
# ---------------------------------------------------------------------------
def _sunken_court(p: ProjectParams, ids: IdFactory, asm: Assembly,
                  cx: float, cy: float) -> None:
    t = p.tod
    depth = t.sunken_depth_mm
    lx, ly = t.sunken_len_mm / 2.0, t.sunken_wid_mm / 2.0
    w = t.sunken_wall_mm
    walls = [
        box(cx - lx, cy - ly, -depth, t.sunken_len_mm, w, depth, label="court-wall"),
        box(cx - lx, cy + ly - w, -depth, t.sunken_len_mm, w, depth, label="court-wall"),
        box(cx - lx, cy - ly + w, -depth, w, 2 * ly - 2 * w, depth, label="court-wall"),
        box(cx + lx - w, cy - ly + w, -depth, w, 2 * ly - 2 * w, depth,
            label="court-wall"),
    ]
    asm.add(Element(
        id=ids.next("CT"),
        name_zh="下沉庭院挡土墙",
        name_en="Sunken court retaining walls",
        ifc_class="IfcWall",
        level="L0",
        material_key="C40",
        solids=walls,
        tags=("tod", "public", "sunken-court"),
        reference="GB 50007 / GB 50400",
        note=f"下沉 {depth / 1000:.1f} m，{t.sunken_len_mm / 1000:.0f} x "
             f"{t.sunken_wid_mm / 1000:.0f} m，兼作雨水调蓄",
        zone="PUB",
    ))

    steps = t.sunken_depth_mm / t.sunken_step_mm
    tiers: list[Solid] = []
    for i in range(3):
        z = -depth + (i + 1) * t.sunken_step_mm
        tiers.append(box(cx - lx + w, cy + ly - w - (i + 1) * 500.0,
                         -depth, t.sunken_len_mm - 2 * w, 500.0,
                         z + depth, label="court-terrace"))
    asm.add(Element(
        id=ids.next("CQ"),
        name_zh="下沉庭院台阶与座阶",
        name_en="Sunken court terraces",
        ifc_class="IfcStairFlight",
        level="L0",
        material_key="STONE",
        solids=tiers,
        tags=("tod", "public", "terrace"),
        reference="GB 50352 §6.6",
        note=f"{int(round(steps))} 级座阶，每级 500 mm 宽，可坐可走",
        zone="PUB",
    ))

    asm.add(Element(
        id=ids.next("CW"),
        name_zh="下沉庭院雨水花园",
        name_en="Sunken court rain garden",
        ifc_class="IfcSlab",
        level="L0",
        material_key="WATER",
        solids=[box(cx - lx + w + 600.0, cy - ly + w + 600.0, -depth,
                    t.sunken_len_mm - 2 * w - 1_200.0,
                    t.sunken_wid_mm - 2 * w - 1_200.0, t.water_t_mm,
                    label="rain-garden")],
        tags=("tod", "public", "water"),
        reference="GB 50400 §4",
        note="调蓄 + 蒸发降温，溢流接入市政雨水管",
        zone="PUB",
    ))

    rail = []
    rail += _rail(Vec3(cx - lx, cy - ly, 0.0), Vec3(cx + lx, cy - ly, 0.0),
                  t.skywalk_rail_z_mm, t.skywalk_post_mm, 3_000.0,
                  t.skywalk_rail_mm)
    rail += _rail(Vec3(cx - lx, cy + ly, 0.0), Vec3(cx + lx, cy + ly, 0.0),
                  t.skywalk_rail_z_mm, t.skywalk_post_mm, 3_000.0,
                  t.skywalk_rail_mm)
    asm.add(Element(
        id=ids.next("CR"),
        name_zh="下沉庭院临边栏杆",
        name_en="Sunken court balustrade",
        ifc_class="IfcRailing",
        level="L0",
        material_key="ALU",
        solids=rail,
        tags=("tod", "public", "railing"),
        reference="GB 50352 §6.7.3",
        note="临空 1.1 m 栏杆，立杆间距 3 m",
        zone="PUB",
    ))


def build_public(p: ProjectParams, ids: IdFactory) -> Assembly:
    """Station forecourts, four sunken courts, two membranes and the bus terminal.

    The forecourt is the seam between the hall and the district: paving at
    grade, courts cut 6 m below it, and two 36 x 12 m ETFE canopies that give
    the approach a roof without giving it a wall.
    """
    g, t = p.grid, p.tod
    asm = Assembly("A-11", "公共空间", "Public realm")
    half_len = g.length_mm / 2.0
    y_start = g.width_mm / 2.0

    for side in (1, -1):
        y0 = side * y_start if side > 0 else -(y_start + t.plaza_depth_mm)
        asm.add(Element(
            id=ids.next("PP"),
            name_zh=f"站前广场铺装（{'北' if side > 0 else '南'}）",
            name_en="Station forecourt paving",
            ifc_class="IfcCovering",
            level="L0",
            material_key="STONE",
            solids=[box(-half_len, y0, 0.0, g.length_mm, t.plaza_depth_mm, 80.0,
                        label="plaza-paving")],
            tags=("tod", "public", "plaza"),
            reference="GB 50352 / GB 50763",
            note=f"{g.length_mm / 1000:.0f} x {t.plaza_depth_mm / 1000:.0f} m，"
                 "无高差无障碍通行",
            zone="PUB",
        ))

    for sx in (1, -1):
        for sy in (1, -1):
            _sunken_court(p, ids, asm, sx * t.sunken_x_mm, sy * t.sunken_y_mm)

    # -- 站前风雨连廊（薄膜，无墙） ---------------------------------------
    for sx in (1, -1):
        cx = sx * 110_000.0
        cy = y_start + t.plaza_depth_mm * 0.5 + 3_000.0
        z = t.canopy_z_mm
        frame: list[Solid] = []
        hx, hy = t.canopy_len_mm / 2.0, t.canopy_wid_mm / 2.0
        for dx in (-1, 1):
            for dy in (-1, 1):
                frame.append(box(cx + dx * (hx - 400.0) - 150.0,
                                 cy + dy * (hy - 400.0) - 150.0, 0.0,
                                 300.0, 300.0, z, label="canopy-column"))
        for dy in (-1, 1):
            frame.append(box(cx - hx, cy + dy * hy - 100.0, z - 500.0,
                             t.canopy_len_mm, 200.0, 500.0, label="canopy-beam"))
        for i in range(5):
            x = cx - hx + (i + 0.5) * t.canopy_len_mm / 5.0
            frame.append(box(x - 80.0, cy - hy, z - 500.0, 160.0,
                             t.canopy_wid_mm, 500.0, label="canopy-purlin"))
        asm.add(Element(
            id=ids.next("CF"),
            name_zh="站前风雨连廊钢架",
            name_en="Forecourt canopy frame",
            ifc_class="IfcColumn",
            level="L1",
            material_key="S355",
            solids=frame,
            tags=("tod", "public", "canopy", "毛坯"),
            reference="EN 1993-1-1",
            note=f"{t.canopy_len_mm / 1000:.0f} x {t.canopy_wid_mm / 1000:.0f} m，"
                 f"柱高 {z / 1000:.1f} m",
            zone="PUB",
        ))
        asm.add(Element(
            id=ids.next("CM"),
            name_zh="站前连廊 ETFE 膜",
            name_en="Forecourt ETFE membrane",
            ifc_class="IfcCovering",
            level="L1",
            material_key="ETFE",
            solids=[box(cx - hx, cy - hy, z, t.canopy_len_mm, t.canopy_wid_mm,
                        t.canopy_membrane_t_mm, label="canopy-membrane")],
            tags=("tod", "public", "membrane", "轻质"),
            reference="EN 15619 / ETFE cushion",
            note="单层气枕，透光率 90%，自重 0.7 kg/m²",
            zone="PUB",
        ))

    # -- 公交首末站 --------------------------------------------------------
    bx, by = t.bus_centre_x_mm, t.bus_centre_y_mm
    bay_half = t.bus_bay_len_mm / 2.0
    start = by - (t.bus_bays - 1) * t.bus_bay_pitch_mm / 2.0
    islands = [box(bx - bay_half, start + i * t.bus_bay_pitch_mm
                   - t.bus_bay_wid_mm / 2.0, 0.0,
                   t.bus_bay_len_mm, t.bus_bay_wid_mm, 200.0, label="bus-island")
               for i in range(t.bus_bays)]
    asm.add(Element(
        id=ids.next("BT"),
        name_zh="公交首末站站台（6 泊位）",
        name_en="Bus terminal islands (6 bays)",
        ifc_class="IfcSlab",
        level="L0",
        material_key="C30",
        solids=islands,
        tags=("tod", "transit", "bus"),
        reference="CJJ/T 15-2011",
        note=f"{t.bus_bays} 泊位，{t.bus_bay_len_mm / 1000:.0f} m 车位，"
             f"间距 {t.bus_bay_pitch_mm / 1000:.1f} m",
        zone="TRA",
    ))

    chx, chy = t.bus_canopy_len_mm / 2.0, t.bus_canopy_wid_mm / 2.0
    frame = []
    for dx in (-1, 1):
        for dy in (-1, 1):
            frame.append(cylinder(Vec3(bx + dx * (chx - 1_500.0),
                                       by + dy * (chy - 1_500.0), 0.0),
                                  t.bus_canopy_z_mm, t.bus_column_d_mm / 2.0,
                                  segments=12, label="bus-column"))
    for dy in (-1, 1):
        frame.append(beam(Vec3(bx - chx, by + dy * (chy - 400.0), t.bus_canopy_z_mm - 700.0),
                          Vec3(bx + chx, by + dy * (chy - 400.0), t.bus_canopy_z_mm - 700.0),
                          300.0, 700.0, label="bus-girder"))
    for i in range(7):
        y = by - chy + (i + 0.5) * t.bus_canopy_wid_mm / 7.0
        frame.append(beam(Vec3(bx - chx, y, t.bus_canopy_z_mm - 450.0),
                          Vec3(bx + chx, y, t.bus_canopy_z_mm - 450.0),
                          180.0, 450.0, label="bus-purlin"))
    asm.add(Element(
        id=ids.next("BF"),
        name_zh="公交雨棚钢架",
        name_en="Bus canopy frame",
        ifc_class="IfcColumn",
        level="L1",
        material_key="S355",
        solids=frame,
        tags=("tod", "transit", "bus", "canopy", "毛坯"),
        reference="EN 1993-1-1",
        note=f"{t.bus_canopy_len_mm / 1000:.0f} x "
             f"{t.bus_canopy_wid_mm / 1000:.0f} m，柱高 "
             f"{t.bus_canopy_z_mm / 1000:.1f} m",
        zone="TRA",
    ))
    asm.add(Element(
        id=ids.next("BM"),
        name_zh="公交雨棚膜面",
        name_en="Bus canopy membrane",
        ifc_class="IfcCovering",
        level="L1",
        material_key="ETFE",
        solids=[box(bx - chx, by - chy, t.bus_canopy_z_mm,
                    t.bus_canopy_len_mm, t.bus_canopy_wid_mm,
                    t.canopy_membrane_t_mm, label="bus-membrane")],
        tags=("tod", "transit", "membrane", "轻质"),
        reference="EN 15619",
        note="膜面遮雨不遮光，候车区白天无需照明",
        zone="TRA",
    ))
    return asm


# ---------------------------------------------------------------------------
# A-12 慢行系统
# ---------------------------------------------------------------------------
def _skywalk_link(p: ProjectParams, ids: IdFactory, asm: Assembly,
                  x_mm: float, y_from: float, y_to: float, label_zh: str) -> None:
    t = p.tod
    z = t.skywalk_z_mm
    length = abs(y_to - y_from)
    count = max(1, int(math.ceil(length / 24_000.0)))
    step = (y_to - y_from) / count
    width = t.skywalk_width_mm
    solids: list[Solid] = []
    for i in range(count):
        y0 = y_from + i * step
        solids.append(box(x_mm - width / 2.0, min(y0, y0 + step), z - t.skywalk_deck_t_mm,
                          width, abs(step), t.skywalk_deck_t_mm, label="deck"))
    for i in range(count + 1):
        y = y_from + i * step
        solids.append(box(x_mm - t.skywalk_column_mm / 2.0,
                          y - t.skywalk_column_mm / 2.0, 0.0,
                          t.skywalk_column_mm, t.skywalk_column_mm,
                          z - t.skywalk_deck_t_mm, label="skywalk-column"))
    rails: list[Solid] = []
    for side in (-1, 1):
        x_edge = x_mm + side * (width / 2.0 - t.skywalk_post_mm / 2.0)
        rails += _rail(Vec3(x_edge, y_from, z), Vec3(x_edge, y_to, z),
                       t.skywalk_rail_z_mm, t.skywalk_post_mm,
                       t.skywalk_post_gap_mm, t.skywalk_rail_mm)
    asm.add(Element(
        id=ids.next("SW"),
        name_zh=label_zh,
        name_en="Skywalk link",
        ifc_class="IfcSlab",
        level="L1",
        material_key="C40",
        solids=solids,
        tags=("tod", "slow", "skywalk", "毛坯"),
        reference="GB 50763 / GB 50010",
        note=f"宽 {width / 1000:.1f} m，标高 +{z / 1000:.1f} m，"
             f"每 24 m 落柱，全长 {length / 1000:.0f} m；清水混凝土板桥",
        zone="PED",
    ))
    asm.add(Element(
        id=ids.next("SG"),
        name_zh=f"{label_zh}栏杆",
        name_en="Skywalk balustrade",
        ifc_class="IfcRailing",
        level="L1",
        material_key="ALU",
        solids=rails,
        tags=("tod", "slow", "skywalk", "railing"),
        reference="GB 50352 §6.7.3",
        note="1.1 m 铝合金栏杆，立杆间距 6 m，可看穿",
        zone="PED",
    ))


def _stair(p: ProjectParams, ids: IdFactory, asm: Assembly,
           x_mm: float, y_mm: float, side: int) -> None:
    """Two-flight stair from the +9 m deck down to the forecourt."""
    t = p.tod
    z = t.skywalk_z_mm
    rise = z / (2 * STEPS_PER_FLIGHT)
    run = STEP_TREAD_MM
    solids: list[Solid] = []
    y = y_mm + side * 600.0
    for flight in range(2):
        for i in range(STEPS_PER_FLIGHT):
            y0 = y + side * i * run
            z0 = z - (flight * STEPS_PER_FLIGHT + i + 1) * rise
            solids.append(box(x_mm - t.skywalk_width_mm / 2.0 + 300.0, min(y0, y0 + side * run),
                              z0, t.skywalk_width_mm - 600.0, run, rise,
                              label="stair-tread"))
        y += side * STEPS_PER_FLIGHT * run
        z0 = z - (flight + 1) * STEPS_PER_FLIGHT * rise
        solids.append(box(x_mm - t.skywalk_width_mm / 2.0, min(y, y + side * LANDING_MM),
                          z0 - 120.0, t.skywalk_width_mm, LANDING_MM, 120.0,
                          label="stair-landing"))
        y += side * LANDING_MM
    asm.add(Element(
        id=ids.next("ST"),
        name_zh="连廊人行楼梯",
        name_en="Skywalk stair",
        ifc_class="IfcStairFlight",
        level="L1",
        material_key="S355",
        solids=solids,
        tags=("tod", "slow", "stair", "毛坯"),
        reference="GB 50352 §6.6",
        note=f"两跑 {STEPS_PER_FLIGHT} 级，踏步 {STEP_RISE_MM:.0f}/{STEP_TREAD_MM:.0f} mm",
        zone="PED",
    ))


def build_slow(p: ProjectParams, ids: IdFactory) -> Assembly:
    """The slow-mobility network: skywalk ring, bike lanes and the bike hub."""
    g, t = p.grid, p.tod
    asm = Assembly("A-12", "慢行系统", "Slow-mobility network")

    for sx in (1, -1):
        x = sx * t.skywalk_half_len_mm
        for sy in (1, -1):
            _skywalk_link(p, ids, asm, x, sy * g.width_mm / 2.0,
                          sy * t.res_offset_mm,
                          f"连廊跨街段（{'东' if sx > 0 else '西'}"
                          f"{'北' if sy > 0 else '南'}）")
            _stair(p, ids, asm, x, sy * g.width_mm / 2.0, sy)

    for sy in (1, -1):
        x_from, x_to = -t.skywalk_half_len_mm, t.skywalk_half_len_mm
        z = t.skywalk_z_mm
        width = t.skywalk_width_mm
        solids: list[Solid] = []
        count = max(1, int(math.ceil((x_to - x_from) / 24_000.0)))
        step = (x_to - x_from) / count
        for i in range(count):
            x0 = x_from + i * step
            solids.append(box(x0, sy * t.street_offset_mm - width / 2.0,
                              z - t.skywalk_deck_t_mm, abs(step), width,
                              t.skywalk_deck_t_mm, label="deck"))
        for i in range(count + 1):
            x = x_from + i * step
            solids.append(box(x - t.skywalk_column_mm / 2.0,
                              sy * t.street_offset_mm - t.skywalk_column_mm / 2.0,
                              0.0, t.skywalk_column_mm, t.skywalk_column_mm,
                              z - t.skywalk_deck_t_mm, label="skywalk-column"))
        rails: list[Solid] = []
        for edge in (-1, 1):
            y_edge = sy * t.street_offset_mm + edge * (width / 2.0 - t.skywalk_post_mm / 2.0)
            rails += _rail(Vec3(x_from, y_edge, z), Vec3(x_to, y_edge, z),
                           t.skywalk_rail_z_mm, t.skywalk_post_mm,
                           t.skywalk_post_gap_mm, t.skywalk_rail_mm)
        asm.add(Element(
            id=ids.next("SD"),
            name_zh=f"商业街二层连廊（{'北' if sy > 0 else '南'}）",
            name_en="Second-level street deck",
            ifc_class="IfcSlab",
            level="L1",
            material_key="C40",
            solids=solids,
            tags=("tod", "slow", "skywalk", "毛坯"),
            reference="GB 50763 / GB 50010",
            note=f"{(x_to - x_from) / 1000:.0f} m 连续连廊，与商铺屋面同高；清水混凝土板桥",
            zone="PED",
        ))
        asm.add(Element(
            id=ids.next("SH"),
            name_zh=f"商业街连廊栏杆（{'北' if sy > 0 else '南'}）",
            name_en="Street deck balustrade",
            ifc_class="IfcRailing",
            level="L1",
            material_key="ALU",
            solids=rails,
            tags=("tod", "slow", "skywalk", "railing"),
            reference="GB 50352 §6.7.3",
            note="1.1 m 铝合金栏杆，立杆间距 6 m",
            zone="PED",
        ))

    # -- 自行车道（含虚线标线） -------------------------------------------
    lane_half = g.length_mm / 2.0 + 78_000.0
    for sy in (1, -1):
        y = sy * t.bike_lane_offset_mm
        solids = [box(-lane_half, y - t.bike_lane_w_mm / 2.0, 0.0,
                      2.0 * lane_half, t.bike_lane_w_mm, t.bike_lane_t_mm,
                      label="bike-lane")]
        pitch = t.bike_dash_mm + t.bike_dash_gap_mm
        count = int((2.0 * lane_half) // pitch)
        for i in range(count):
            x = -lane_half + i * pitch
            solids.append(box(x, y - 40.0, t.bike_lane_t_mm, t.bike_dash_mm, 80.0,
                              20.0, label="bike-dash"))
        asm.add(Element(
            id=ids.next("BL"),
            name_zh=f"自行车道（{'北' if sy > 0 else '南'}）",
            name_en="Cycle lane",
            ifc_class="IfcSlab",
            level="L0",
            material_key="C30",
            solids=solids,
            tags=("tod", "slow", "cycle"),
            reference="GB 50688 / CJJ 37",
            note=f"宽 {t.bike_lane_w_mm / 1000:.1f} m，双向，彩色铺装 + 虚线分隔",
            zone="PED",
        ))

    # -- 自行车库 ----------------------------------------------------------
    bx = t.bike_centre_x_mm
    by = g.width_mm / 2.0 + t.plaza_depth_mm + t.bike_hub_depth_mm / 2.0
    hx, hy = t.bike_hub_len_mm / 2.0, t.bike_hub_depth_mm / 2.0
    top = 2.0 * t.bike_hub_storey_h_mm
    frame = []
    for ix in range(0, 7):
        for iy in range(0, 4):
            x = bx - hx + ix * t.bike_hub_len_mm / 6.0
            y = by - hy + iy * t.bike_hub_depth_mm / 3.0
            frame.append(box(x - 150.0, y - 150.0, 0.0, 300.0, 300.0, top,
                             label="bike-column"))
    asm.add(Element(
        id=ids.next("BK"),
        name_zh="自行车库骨架",
        name_en="Cycle hub frame",
        ifc_class="IfcColumn",
        level="L1",
        material_key="C40",
        solids=frame,
        tags=("tod", "slow", "cycle-hub", "毛坯"),
        reference="GB 50010",
        note=f"{t.bike_hub_len_mm / 1000:.0f} x {t.bike_hub_depth_mm / 1000:.0f} m，"
             f"两层 {t.bike_hub_storey_h_mm / 1000:.1f} m",
        zone="PED",
    ))
    decks = [box(bx - hx, by - hy, level * t.bike_hub_storey_h_mm - 180.0,
                 t.bike_hub_len_mm, t.bike_hub_depth_mm, 180.0, label="bike-deck")
             for level in (1, 2)]
    asm.add(Element(
        id=ids.next("BD"),
        name_zh="自行车库楼板",
        name_en="Cycle hub decks",
        ifc_class="IfcSlab",
        level="L1",
        material_key="C40",
        solids=decks,
        tags=("tod", "slow", "cycle-hub", "毛坯"),
        reference="EN 1992-1-1",
        note="两层停车，坡道接入自行车道",
        zone="PED",
    ))
    racks: list[Solid] = []
    for i in range(t.bike_racks):
        x = bx - hx + 800.0 + (i % 12) * 4_800.0
        y = by - hy + 3_000.0 + (i // 12) * 12_000.0
        racks.append(box(x, y, 0.0, 60.0, 1_600.0, 900.0, label="rack-upright"))
        racks.append(box(x, y + 1_540.0, 0.0, 60.0, 60.0, 900.0, label="rack-upright"))
        racks.append(box(x, y + 40.0, 850.0, 60.0, 1_520.0, 60.0, label="rack-rail"))
    asm.add(Element(
        id=ids.next("BR"),
        name_zh="自行车停车架",
        name_en="Cycle racks",
        ifc_class="IfcFurnishingElement",
        level="L0",
        material_key="ALU",
        solids=racks,
        tags=("tod", "slow", "cycle-hub"),
        reference="CJJ/T 15-2011",
        note=f"{t.bike_racks} 组车位，双层停放",
        zone="PED",
    ))
    return asm


# ---------------------------------------------------------------------------
# A-13 生态景观
# ---------------------------------------------------------------------------
def _planter_ring(x0: float, y0: float, x1: float, y1: float, z: float,
                  w: float, h: float) -> list[Solid]:
    return [
        box(x0, y0, z, x1 - x0, w, h, label="planter"),
        box(x0, y1 - w, z, x1 - x0, w, h, label="planter"),
        box(x0, y0 + w, z, w, y1 - y0 - 2 * w, h, label="planter"),
        box(x1 - w, y0 + w, z, w, y1 - y0 - 2 * w, h, label="planter"),
    ]


def build_ecology(p: ProjectParams, ids: IdFactory) -> Assembly:
    """Green belts, roof gardens and tree groves — the eco closure of the loop.

    The green belt is not a lawn: it is a 28 m deep bioretention strip that
    receives the forecourt runoff, with tree groves shading the cycle lane.  Roof
    gardens sit on both shop and housing roofs, so the district's "fifth façade"
    is planted rather than tiled.
    """
    t = p.tod
    asm = Assembly("A-13", "生态景观", "Green infrastructure")

    belt_centre = t.street_offset_mm + t.street_width_mm / 2.0 + t.shop_depth_mm \
        + t.green_depth_mm / 2.0
    half_len = t.res_length_mm / 2.0
    for side in (1, -1):
        y_centre = side * belt_centre
        asm.add(Element(
            id=ids.next("GB"),
            name_zh=f"生态绿带（{'北' if side > 0 else '南'}）",
            name_en="Bioretention green belt",
            ifc_class="IfcCovering",
            level="L0",
            material_key="C30",
            solids=[box(-half_len, y_centre - t.green_depth_mm / 2.0, 0.0,
                        2.0 * half_len, t.green_depth_mm, 100.0,
                        label="green-belt")],
            tags=("tod", "ecology", "green-belt"),
            reference="GB 50400 / 海绵城市",
            note=f"进深 {t.green_depth_mm / 1000:.0f} m，下凹 100 mm 蓄渗",
            zone="ECO",
        ))
        asm.add(Element(
            id=ids.next("GW"),
            name_zh="生物滞留带蓄水面",
            name_en="Bioretention basin",
            ifc_class="IfcSlab",
            level="L0",
            material_key="WATER",
            solids=[box(-half_len + 4_000.0,
                        y_centre - 2_000.0, 0.0, 2.0 * half_len - 8_000.0,
                        4_000.0, t.water_t_mm, label="basin")],
            tags=("tod", "ecology", "water"),
            reference="GB 50400 §4",
            note="调蓄容积按 24 h 降雨 30 mm 计",
            zone="ECO",
        ))

    # -- 树阵：4 组，每组 t.trees 株 -------------------------------------
    crown_r = t.tree_crown_d_mm / 2.0
    for side in (1, -1):
        for sx in (1, -1):
            cx = sx * 62_000.0
            cy = side * belt_centre
            solids: list[Solid] = []
            cols = 4
            for i in range(t.trees):
                px = cx + ((i % cols) - (cols - 1) / 2.0) * 9_000.0
                py = cy + ((i // cols) - 1.0) * 7_000.0
                solids.append(cylinder(Vec3(px, py, 100.0), t.tree_trunk_h_mm,
                                       t.tree_trunk_d_mm / 2.0, segments=8,
                                       label="tree-trunk"))
                bottom = [Vec3(px - crown_r, py - crown_r, t.tree_trunk_h_mm + 100.0),
                          Vec3(px + crown_r, py - crown_r, t.tree_trunk_h_mm + 100.0),
                          Vec3(px + crown_r, py + crown_r, t.tree_trunk_h_mm + 100.0),
                          Vec3(px - crown_r, py + crown_r, t.tree_trunk_h_mm + 100.0)]
                top = [Vec3(px + (pt.x - px) * 0.35, py + (pt.y - py) * 0.35,
                            t.tree_trunk_h_mm + t.tree_crown_h_mm) for pt in bottom]
                solids.append(hexahedron(bottom, top, label="tree-crown"))
            asm.add(Element(
                id=ids.next("TR"),
                name_zh=f"行道树阵（{'北' if side > 0 else '南'}"
                        f"{'东' if sx > 0 else '西'}）",
                name_en="Tree grove",
                ifc_class="IfcBuildingElementProxy",
                level="L0",
                material_key="FOLIAGE",
                solids=solids,
                tags=("tod", "ecology", "tree"),
                reference="CJJ 75-97",
                note=f"{t.trees} 株，冠幅 {t.tree_crown_d_mm / 1000:.1f} m，"
                     "遮荫自行车道",
                zone="ECO",
            ))

    # -- 屋顶花园：商铺 4 个屋面 + 板楼 8 个屋面 --------------------------
    for side in (1, -1):
        for offset in (t.street_offset_mm - t.street_width_mm / 2.0 - t.shop_depth_mm / 2.0,
                       t.street_offset_mm + t.street_width_mm / 2.0 + t.shop_depth_mm / 2.0):
            y_centre = side * offset
            y0 = y_centre - t.shop_depth_mm / 2.0
            z = t.shop_storeys * t.shop_storey_h_mm
            asm.add(Element(
                id=ids.next("RG"),
                name_zh="商铺屋顶花园",
                name_en="Shop roof garden",
                ifc_class="IfcCovering",
                level="L2",
                material_key="C30",
                solids=_planter_ring(-t.shop_length_mm / 2.0 + 500.0, y0 + 500.0,
                                     t.shop_length_mm / 2.0 - 500.0,
                                     y0 + t.shop_depth_mm - 500.0, z,
                                     t.planter_w_mm, t.planter_h_mm),
                tags=("tod", "ecology", "roof-garden"),
                reference="GB 50368 / JGJ 155",
                note="周长式种植槽，屋面雨水就地消纳",
                zone="ECO",
            ))

    for side in (1, -1):
        for index in range(t.res_blocks_per_side):
            x0 = _res_block_origin(p, index)
            y0 = side * t.res_offset_mm
            z = t.res_ground_h_mm + t.res_storeys * t.res_storey_h_mm
            asm.add(Element(
                id=ids.next("RH"),
                name_zh="板楼屋顶花园",
                name_en="Housing roof garden",
                ifc_class="IfcCovering",
                level="L3",
                material_key="C30",
                solids=_planter_ring(x0 + 600.0, y0 + 600.0,
                                     x0 + t.res_block_len_mm - 600.0,
                                     y0 + t.res_block_depth_mm - 600.0, z,
                                     t.planter_w_mm, t.planter_h_mm),
                tags=("tod", "ecology", "roof-garden"),
                reference="GB 50368 / JGJ 155",
                note="每户可及屋面菜园，兼作保温层保护",
                zone="ECO",
            ))
    return asm


__all__ = [
    "build_commercial", "build_residential", "build_public",
    "build_slow", "build_ecology",
]
