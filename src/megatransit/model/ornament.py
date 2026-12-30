"""A-06 交通专业装饰与细部 — transit ornament and detailing.

Ornament in a station is never appliqué: every family in this assembly carries
transport information.  The full-height platform screen doors refine the A-04
screen wall into 4 m door modules, the tactile strip is the single continuous
guidance line on the platform, the catenary portals and signal masts make the
track technology legible above the trains, and the L3 sky concourse is clad in
extruded **rail sections** — the building's signature ornament is the rail
itself, so the architecture is literally made of its own railway.

Every module is read from ``params.aesthetic`` (:class:`AestheticParams`) and
every position from :mod:`megatransit.model.transit`, so a change of platform
length, island width or catenary pitch propagates without touching this file.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..kernel.profile import circle
from ..kernel.solid import Solid, beam, box, solid_along
from ..kernel.vec import UNIT_X, Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory
from .transit import PLATFORM_PITCH_MM, platform_centres

#: 轨道中心相对道床间隙中心的横向偏移（与 A-04 一致）
TRACK_OFFSET_MM = 3_500.0
#: 道床面标高
TRACK_BED_TOP_MM = 300.0

# -- 全高屏蔽门 -------------------------------------------------------------
#: 标准门单元宽度：220 m 站台 = 55 樘
DOOR_MODULE_MM = 4_000.0
DOOR_JAMB_W_MM = 100.0
DOOR_LEAF_T_MM = 40.0
DOOR_HEAD_H_MM = 200.0
DOOR_LIGHT_H_MM = 60.0
DOOR_SILL_GAP_MM = 100.0

# -- 盲道 -------------------------------------------------------------------
TACTILE_SETBACK_MM = 500.0
TACTILE_RAISE_MM = 20.0

# -- 接触网门架 -------------------------------------------------------------
CATENARY_POST_W_MM = 300.0
#: 接触线至轨面净高
CATENARY_CLEAR_MM = 5_000.0
#: 承力索至横梁下弦底
WIRE_CLEAR_MM = 400.0
WIRE_D_MM = 40.0

# -- 信号机 -----------------------------------------------------------------
SIGNAL_H_MM = 3_500.0
SIGNAL_HEAD_H_MM = 1_100.0
SIGNAL_LAMP_GAP_MM = 30.0
#: 信号机柱立在道床外侧
SIGNAL_SETBACK_MM = 2_000.0

# -- 导视塔 -----------------------------------------------------------------
PYLON_W_MM = 900.0
PYLON_H_MM = 4_200.0
PYLON_PLATES = 4
PYLON_PLATE_PITCH_MM = 600.0
PYLON_PLATE_BASE_MM = 800.0

# -- 站台座椅 ---------------------------------------------------------------
BENCH_L_MM = 4_000.0
BENCH_COUNT = 12
BENCH_D_MM = 500.0
BENCH_SEAT_T_MM = 80.0
BENCH_SEAT_H_MM = 450.0
BENCH_BACK_H_MM = 400.0
BENCH_BACK_T_MM = 60.0
BENCH_LEG_W_MM = 100.0

# -- 钢轨断面遮阳百叶 -------------------------------------------------------
#: 简化钢轨断面：轨底 150 / 轨腰 40 / 轨头 70，总高取 transit.rail_height_mm
RAIL_FOOT_W_MM = 150.0
RAIL_WEB_W_MM = 40.0
RAIL_HEAD_W_MM = 70.0
#: 断面沿竖向挤出长度
LOUVER_H_MM = 900.0
#: 百叶带顶距下檐的距离
LOUVER_DROP_MM = 400.0

# -- 客流流线铜条地雕 -------------------------------------------------------
INLAY_T_MM = 8.0
INLAY_SEGMENTS = 7
INLAY_BULGE = 0.05


@dataclass(frozen=True)
class FlowTarget:
    """一条流线嵌条的起止点（L1 地面坐标，mm）。"""

    start: Vec3
    end: Vec3


def track_centres(width_mm: float) -> list[float]:
    """Transverse centres of every running track (two per track zone, as A-04)."""
    centres = platform_centres(width_mm)
    gaps = [centres[0] - PLATFORM_PITCH_MM / 2.0]
    gaps += [(centres[i] + centres[i + 1]) / 2.0 for i in range(len(centres) - 1)]
    gaps.append(centres[-1] + PLATFORM_PITCH_MM / 2.0)
    tracks: list[float] = []
    for gap in gaps:
        tracks.extend([gap - TRACK_OFFSET_MM, gap + TRACK_OFFSET_MM])
    return tracks


# ---------------------------------------------------------------------------
# 1. 全高屏蔽门
# ---------------------------------------------------------------------------
def screen_door_edge(*, y_line_mm: float, z_mm: float, length_mm: float,
                     screen_h_mm: float, depth_mm: float,
                     label: str = "psd") -> tuple[list[Solid], list[Solid]]:
    """One platform edge of full-height screen doors.

    Returns ``(leaves, frame)``: 40 mm sliding leaves and the welded frame —
    jambs, a 200 mm head rail and its continuous light band.  Glass and
    aluminium are two IFC entities, hence two lists.
    """
    count = max(1, int(round(length_mm / DOOR_MODULE_MM)))
    module_mm = length_mm / count
    half_d = depth_mm / 2.0
    pitch = (module_mm - DOOR_JAMB_W_MM) / 2.0
    leaf_w = pitch - 10.0
    leaf_h = screen_h_mm - DOOR_LIGHT_H_MM - DOOR_SILL_GAP_MM
    leaf_z = z_mm + DOOR_SILL_GAP_MM
    x_start = -length_mm / 2.0

    leaves: list[Solid] = []
    frame: list[Solid] = []
    for i in range(count):
        x0 = x_start + i * module_mm
        frame.append(box(x0, y_line_mm - half_d, leaf_z, DOOR_JAMB_W_MM, depth_mm,
                         leaf_h, label=f"{label}-jamb"))
        xa = x0 + DOOR_JAMB_W_MM
        # 两扇滑动门分别贴门框内、外皮，互不穿插
        leaves.append(box(xa, y_line_mm - half_d, leaf_z, leaf_w, DOOR_LEAF_T_MM,
                          leaf_h, label=f"{label}-leaf-in"))
        leaves.append(box(xa + pitch, y_line_mm, leaf_z, leaf_w, DOOR_LEAF_T_MM,
                          leaf_h, label=f"{label}-leaf-out"))
    frame.append(box(x_start + length_mm - DOOR_JAMB_W_MM, y_line_mm - half_d,
                     leaf_z, DOOR_JAMB_W_MM, depth_mm, leaf_h,
                     label=f"{label}-jamb-end"))
    # 门楣（200 mm）+ 连续灯带
    frame.append(box(x_start, y_line_mm - DOOR_HEAD_H_MM / 2.0, z_mm + screen_h_mm,
                     length_mm, DOOR_HEAD_H_MM, DOOR_HEAD_H_MM,
                     label=f"{label}-head"))
    frame.append(box(x_start, y_line_mm - half_d,
                     z_mm + screen_h_mm - DOOR_LIGHT_H_MM,
                     length_mm, depth_mm, DOOR_LIGHT_H_MM,
                     label=f"{label}-light-band"))
    return leaves, frame


# ---------------------------------------------------------------------------
# 2. 导视塔
# ---------------------------------------------------------------------------
def wayfinding_pylon(params: ProjectParams, x_mm: float, y_mm: float,
                     facing: int) -> list[Solid]:
    """900 x 900 mm post carrying four stacked sign plates."""
    z = params.transit.platform_height_mm
    solids: list[Solid] = [
        box(x_mm - PYLON_W_MM / 2.0, y_mm - PYLON_W_MM / 2.0, z,
            PYLON_W_MM, PYLON_W_MM, PYLON_H_MM, label="pylon-post"),
    ]
    plate_x = x_mm + facing * (PYLON_W_MM / 2.0 + 30.0)
    for i in range(PYLON_PLATES):
        plate_z = z + PYLON_PLATE_BASE_MM + i * PYLON_PLATE_PITCH_MM
        solids.append(box(plate_x - 30.0, y_mm - 600.0, plate_z, 60.0, 1_200.0,
                          500.0, label=f"pylon-plate-{i + 1}"))
    return solids


# ---------------------------------------------------------------------------
# 3. 盲道
# ---------------------------------------------------------------------------
def tactile_strip(x0_mm: float, length_mm: float, y_mm: float,
                  width_mm: float, z_mm: float) -> Solid:
    """One guidance strip segment, raised above the platform finish."""
    return box(x0_mm, y_mm - width_mm / 2.0, z_mm, length_mm, width_mm,
               TACTILE_RAISE_MM, label="tactile-strip")


# ---------------------------------------------------------------------------
# 4. 接触网门架
# ---------------------------------------------------------------------------
def catenary_portal(params: ProjectParams, x_mm: float, track_y_mm: float,
                    step_mm: float) -> list[Solid]:
    """300 mm posts + lattice cross-beam + one 40 mm messenger wire segment."""
    t, f = params.transit, params.frame
    wire_z = TRACK_BED_TOP_MM + t.rail_height_mm + CATENARY_CLEAR_MM
    chord_z0 = wire_z + WIRE_CLEAR_MM
    chord_z1 = chord_z0 + f.chord_h_mm
    half = TRACK_OFFSET_MM - CATENARY_POST_W_MM / 2.0
    ya, yb = track_y_mm - half, track_y_mm + half
    post_h = chord_z1 - TRACK_BED_TOP_MM

    solids: list[Solid] = []
    for name, y in (("a", ya), ("b", yb)):
        solids.append(box(x_mm - CATENARY_POST_W_MM / 2.0,
                          y - CATENARY_POST_W_MM / 2.0, TRACK_BED_TOP_MM,
                          CATENARY_POST_W_MM, CATENARY_POST_W_MM, post_h,
                          label=f"catenary-post-{name}"))
    # 格构横梁：上下弦 + 斜撑 + 竖杆
    solids.append(beam(Vec3(x_mm, ya, chord_z0), Vec3(x_mm, yb, chord_z0),
                       CATENARY_POST_W_MM, CATENARY_POST_W_MM,
                       label="catenary-chord-bottom"))
    solids.append(beam(Vec3(x_mm, ya, chord_z1), Vec3(x_mm, yb, chord_z1),
                       CATENARY_POST_W_MM, CATENARY_POST_W_MM,
                       label="catenary-chord-top"))
    solids.append(beam(Vec3(x_mm, ya, chord_z0), Vec3(x_mm, yb, chord_z1),
                       200.0, 200.0, label="catenary-diagonal"))
    solids.append(beam(Vec3(x_mm, track_y_mm, chord_z0),
                       Vec3(x_mm, track_y_mm, chord_z1), 200.0, 200.0,
                       label="catenary-post-mid"))
    # 承力索：沿轨道方向的 Ø40 圆杆
    solids.append(solid_along(circle(WIRE_D_MM / 2.0, 10),
                              Vec3(x_mm, track_y_mm, wire_z), UNIT_X, step_mm,
                              label="messenger-wire"))
    return solids


# ---------------------------------------------------------------------------
# 5. 信号机
# ---------------------------------------------------------------------------
def signal_mast(params: ProjectParams, x_mm: float, track_y_mm: float,
                facing: int) -> list[Solid]:
    """3.5 m mast with a three-aspect head facing the approaching train."""
    head_h = SIGNAL_HEAD_H_MM
    mast_h = SIGNAL_H_MM - head_h
    lamp_h = (head_h - 2.0 * SIGNAL_LAMP_GAP_MM) / 3.0
    solids: list[Solid] = [
        box(x_mm - 100.0, track_y_mm - 100.0, 0.0, 200.0, 200.0, mast_h,
            label="signal-mast"),
    ]
    head_x = x_mm - facing * 20.0
    for i in range(3):
        lamp_z = mast_h + i * (lamp_h + SIGNAL_LAMP_GAP_MM)
        solids.append(box(head_x - 120.0, track_y_mm - 160.0, lamp_z, 240.0,
                          320.0, lamp_h, label=f"signal-lamp-{i + 1}"))
    return solids


# ---------------------------------------------------------------------------
# 6. 站台座椅
# ---------------------------------------------------------------------------
def bench(params: ProjectParams, x_mm: float, y_mm: float) -> list[Solid]:
    """4 m bench: seat + back + two legs."""
    z = params.transit.platform_height_mm
    half_l = BENCH_L_MM / 2.0
    seat_z = z + BENCH_SEAT_H_MM - BENCH_SEAT_T_MM
    back_y = y_mm + BENCH_D_MM / 2.0 - BENCH_BACK_T_MM
    solids: list[Solid] = [
        box(x_mm - half_l, y_mm - BENCH_D_MM / 2.0, seat_z, BENCH_L_MM,
            BENCH_D_MM, BENCH_SEAT_T_MM, label="bench-seat"),
        box(x_mm - half_l, back_y, seat_z + BENCH_SEAT_T_MM, BENCH_L_MM,
            BENCH_BACK_T_MM, BENCH_BACK_H_MM, label="bench-back"),
    ]
    for sign in (-1, 1):
        leg_x = x_mm + sign * (half_l - 300.0)
        solids.append(box(leg_x - BENCH_LEG_W_MM / 2.0, y_mm - 200.0, z,
                          BENCH_LEG_W_MM, 400.0,
                          BENCH_SEAT_H_MM - BENCH_SEAT_T_MM, label="bench-leg"))
    return solids


# ---------------------------------------------------------------------------
# 7. 钢轨断面遮阳百叶
# ---------------------------------------------------------------------------
def louver_fin(params: ProjectParams, x_mm: float, y_root_mm: float, side: int,
               z_mm: float) -> list[Solid]:
    """One fin: the rail profile laid flat in plan and extruded 900 mm up.

    轨底贴近幕墙，轨腰过渡，轨头朝外——把钢轨断面“钉”在立面上。
    """
    total = params.transit.rail_height_mm
    foot_h = total * 0.17
    head_h = total * 0.26
    web_h = total - foot_h - head_h
    y_foot = y_root_mm + side * foot_h
    y_web = y_root_mm + side * (foot_h + web_h)
    y_head = y_root_mm + side * total

    def band(half_w: float, y_a: float, y_b: float, name: str) -> Solid:
        y0, y1 = (y_a, y_b) if y_a < y_b else (y_b, y_a)
        return box(x_mm - half_w, y0, z_mm, 2.0 * half_w, y1 - y0, LOUVER_H_MM,
                   label=f"louver-{name}")

    return [
        band(RAIL_FOOT_W_MM / 2.0, y_root_mm, y_foot, "foot"),
        band(RAIL_WEB_W_MM / 2.0, y_foot, y_web, "web"),
        band(RAIL_HEAD_W_MM / 2.0, y_web, y_head, "head"),
    ]


# ---------------------------------------------------------------------------
# 8. 客流流线铜条地雕
# ---------------------------------------------------------------------------
def _quadratic(p0: Vec3, p1: Vec3, p2: Vec3, t: float) -> Vec3:
    return p0 * ((1.0 - t) ** 2) + p1 * (2.0 * (1.0 - t) * t) + p2 * (t ** 2)


def flow_ribbon(start: Vec3, end: Vec3, z_mm: float, width_mm: float,
                segments: int = INLAY_SEGMENTS,
                bulge: float = INLAY_BULGE) -> list[Solid]:
    """A flat copper-coloured inlay band following a gentle quadratic curve."""
    span = Vec3(end.x - start.x, end.y - start.y, 0.0)
    length = span.length
    if length <= 0.0:
        raise ValueError("flow ribbon needs two distinct ends")
    normal = Vec3(-span.y / length, span.x / length, 0.0)
    control = start.lerp(end, 0.5) + normal * (bulge * length)
    points = [_quadratic(start, control, end, i / segments)
              for i in range(segments + 1)]
    solids: list[Solid] = []
    for i in range(segments):
        a = Vec3(points[i].x, points[i].y, z_mm)
        b = Vec3(points[i + 1].x, points[i + 1].y, z_mm)
        solids.append(beam(a, b, width_mm, INLAY_T_MM,
                           label=f"flow-inlay-{i + 1}"))
    return solids


def flow_targets(params: ProjectParams) -> list[FlowTarget]:
    """Four ribbons: 长向巨门洞两端的四个入口 -> 东、西两组核心筒。"""
    g, ae, lv = params.grid, params.aesthetic, params.levels
    gate_half = ae.gate_bays / 2.0 * g.bay_mm
    core_inset = 14_000.0   # 与 transit.build 的核心筒定位一致
    core_y = 48_000.0
    z = lv.concourse
    targets: list[FlowTarget] = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            start = Vec3(sx * (gate_half - 3_000.0),
                         sy * (g.width_mm / 2.0 - 3_000.0), z)
            end = Vec3(sx * (g.length_mm / 2.0 - core_inset), sy * core_y, z)
            targets.append(FlowTarget(start, end))
    return targets


def build(params: ProjectParams, ids: IdFactory) -> Assembly:
    """组装 A-06：八个交通装饰族，全部尺寸由参数集派生。"""
    g, t, lv, f = params.grid, params.transit, params.levels, params.frame
    ae = params.aesthetic
    asm = Assembly("A-06", "交通专业装饰与细部", "Transit ornament and detailing")
    centres = platform_centres(g.width_mm)
    half_len = t.platform_length_mm / 2.0
    top_z = t.platform_height_mm

    # -- 1. 全高屏蔽门 -----------------------------------------------------
    modules = int(round(t.platform_length_mm / DOOR_MODULE_MM))
    for index, cy in enumerate(centres):
        leaves: list[Solid] = []
        frame: list[Solid] = []
        for sign in (-1, 1):
            # 贴 A-04 站台门内侧安装，两者不再相嵌
            y_line = cy + sign * (t.island_width_mm / 2.0
                                  - 1.5 * t.platform_screen_t_mm)
            edge_leaves, edge_frame = screen_door_edge(
                y_line_mm=y_line, z_mm=top_z, length_mm=t.platform_length_mm,
                screen_h_mm=ae.screen_h_mm, depth_mm=t.platform_screen_t_mm,
            )
            leaves += edge_leaves
            frame += edge_frame
        asm.add(Element(
            id=ids.next("PD"),
            name_zh=f"{index + 1} 号站台全高屏蔽门",
            name_en=f"Full-height platform screen doors {index + 1}",
            ifc_class="IfcDoor",
            level="L0",
            material_key="GLASS",
            solids=leaves,
            tags=("ornament", "transit", "psd"),
            reference="GB 50157-2013 §9.4 站台门",
            note=f"两侧各 {modules} 樘 4 m 门单元，{DOOR_LEAF_T_MM:.0f} mm 滑动门扇，"
                 f"门高 {ae.screen_h_mm:.0f} mm",
        ))
        asm.add(Element(
            id=ids.next("PF"),
            name_zh=f"{index + 1} 号站台屏蔽门框与门楣灯带",
            name_en=f"Screen door frames and continuous light band {index + 1}",
            ifc_class="IfcMember",
            level="L0",
            material_key="ALU",
            solids=frame,
            tags=("ornament", "transit", "psd-frame"),
            reference="GB 50034-2013 照明 / GB 50157-2013 §9.4",
            note=f"{DOOR_HEAD_H_MM:.0f} mm 门楣内嵌 {DOOR_LIGHT_H_MM:.0f} mm "
                 "连续灯带，兼作站台导向照明",
        ))

    # -- 2. 导视塔 ---------------------------------------------------------
    for index, cy in enumerate(centres):
        for sign in (-1, 1):
            asm.add(Element(
                id=ids.next("WP"),
                name_zh=f"{index + 1} 号站台{'东' if sign > 0 else '西'}端导视塔",
                name_en=f"Wayfinding pylon, platform {index + 1} "
                        f"{'east' if sign > 0 else 'west'} end",
                ifc_class="IfcSign",
                level="L0",
                material_key="RAIL",
                solids=wayfinding_pylon(params, sign * (half_len - 3_000.0),
                                        cy, sign),
                tags=("ornament", "transit", "wayfinding"),
                reference="GB/T 51223-2017 公共建筑标识系统技术规范",
                note=f"{PYLON_W_MM:.0f} x {PYLON_W_MM:.0f} mm 柱身，"
                     f"{PYLON_PLATES} 块叠置标识板",
            ))

    # -- 3. 盲道 -----------------------------------------------------------
    strip_len = t.platform_length_mm / 2.0
    for index, cy in enumerate(centres):
        strips: list[Solid] = []
        for sign in (-1, 1):
            y = cy + sign * (t.island_width_mm / 2.0 - TACTILE_SETBACK_MM
                             - ae.tactile_w_mm / 2.0)
            for k in range(2):
                strips.append(tactile_strip(-half_len + k * strip_len, strip_len,
                                            y, ae.tactile_w_mm, top_z))
        asm.add(Element(
            id=ids.next("TG"),
            name_zh=f"{index + 1} 号站台盲道",
            name_en=f"Tactile guidance strip, platform {index + 1}",
            ifc_class="IfcBuildingElementProxy",
            level="L0",
            material_key="STONE",
            solids=strips,
            tags=("ornament", "transit", "accessibility"),
            reference="GB 50763-2012 无障碍设计规范",
            note=f"沿站台边缘内侧 {TACTILE_SETBACK_MM:.0f} mm 通长，"
                 f"宽 {ae.tactile_w_mm:.0f} mm，"
                 f"高出站台面 {TACTILE_RAISE_MM:.0f} mm",
        ))

    # -- 4. 接触网门架 -----------------------------------------------------
    step = ae.catenary_step_mm
    portals = int(round(t.platform_length_mm / step)) + 1
    for index, cy in enumerate(track_centres(g.width_mm)):
        solids = []
        for i in range(portals):
            solids += catenary_portal(params, -half_len + i * step, cy, step)
        asm.add(Element(
            id=ids.next("CT"),
            name_zh=f"{index + 1} 道接触网门架",
            name_en=f"Catenary portal frames, track {index + 1}",
            ifc_class="IfcMember",
            level="L0",
            material_key="S355",
            solids=solids,
            tags=("ornament", "transit", "catenary"),
            reference="TB 10009 / EN 50119 接触网",
            note=f"{portals} 榀，间距 {step / 1000.0:.1f} m，"
                 f"承力索 Ø{WIRE_D_MM:.0f} mm",
        ))

    # -- 5. 信号机 ---------------------------------------------------------
    for index, cy in enumerate(track_centres(g.width_mm)):
        sig_y = cy - SIGNAL_SETBACK_MM if cy > 0 else cy + SIGNAL_SETBACK_MM
        for sign in (-1, 1):
            asm.add(Element(
                id=ids.next("SG"),
                name_zh=f"{index + 1} 道信号机（{'东' if sign > 0 else '西'}端）",
                name_en=f"Signal mast, track {index + 1} "
                        f"{'east' if sign > 0 else 'west'} end",
                ifc_class="IfcSign",
                level="L0",
                material_key="S355",
                solids=signal_mast(params, sign * (half_len + 2_500.0), sig_y,
                                   sign),
                tags=("ornament", "transit", "signalling"),
                reference="TB 10007-2017 铁路信号设计规范",
                note=f"{SIGNAL_H_MM / 1000.0:.1f} m 信号机柱，三显示灯组",
            ))

    # -- 6. 站台座椅 -------------------------------------------------------
    bench_pitch = t.platform_length_mm / BENCH_COUNT
    for index, cy in enumerate(centres):
        seats: list[Solid] = []
        for i in range(BENCH_COUNT):
            seats += bench(params, -half_len + (i + 0.5) * bench_pitch, cy)
        asm.add(Element(
            id=ids.next("BN"),
            name_zh=f"{index + 1} 号站台座椅",
            name_en=f"Platform benches, platform {index + 1}",
            ifc_class="IfcFurniture",
            level="L0",
            material_key="GL28h",
            solids=seats,
            tags=("ornament", "transit", "bench"),
            reference="GB 50763-2012 §3 无障碍坐凳 / GB 50157-2013 §6",
            note=f"{BENCH_COUNT} 组，每组 {BENCH_L_MM / 1000.0:.0f} m，"
                 f"间距 {bench_pitch / 1000.0:.1f} m",
        ))

    # -- 7. 钢轨断面遮阳百叶 -----------------------------------------------
    foil = ae.mullion_module_mm / 2.0
    fins = int(g.length_mm // foil)
    louver_z = lv.sky - LOUVER_DROP_MM - LOUVER_H_MM
    for side in (1, -1):
        y_root = side * g.width_mm / 2.0
        solids = []
        for i in range(fins):
            x = -g.length_mm / 2.0 + (i + 0.5) * foil
            near = min(abs(x - g.node_xy(ix, 0)[0])
                       for ix in range(g.bays_long + 1))
            if near < f.column_w_mm / 2.0 + RAIL_FOOT_W_MM / 2.0:
                continue    # 避让巨柱
            solids += louver_fin(params, x, y_root, side, louver_z)
        asm.add(Element(
            id=ids.next("LV"),
            name_zh=f"L3 空中连廊{'南' if side > 0 else '北'}向钢轨断面遮阳百叶",
            name_en=f"Rail-section louver screen, L3 sky concourse "
                    f"{'south' if side > 0 else 'north'} façade",
            ifc_class="IfcMember",
            level="L3",
            material_key="RAIL",
            solids=solids,
            tags=("ornament", "transit", "louver"),
            reference="TB/T 2344 钢轨断面 / EN 13659 遮阳装置",
            note=f"{len(solids) // 3} 片竖向遮阳翼，间距 {foil / 1000.0:.1f} m，"
                 f"轨底 {RAIL_FOOT_W_MM:.0f} / 轨腰 {RAIL_WEB_W_MM:.0f} / "
                 f"轨头 {RAIL_HEAD_W_MM:.0f}，竖向挤出 {LOUVER_H_MM:.0f} mm",
        ))

    # -- 8. 客流流线铜条地雕 -----------------------------------------------
    inlay: list[Solid] = []
    for target in flow_targets(params):
        inlay += flow_ribbon(target.start, target.end,
                             lv.concourse + INLAY_T_MM / 2.0, ae.flow_inlay_w_mm)
    asm.add(Element(
        id=ids.next("FI"),
        name_zh="L1 换乘大厅客流流线铜条地雕",
        name_en="Passenger-flow inlay, L1 concourse",
        ifc_class="IfcBuildingElementProxy",
        level="L1",
        material_key="ALU",
        solids=inlay,
        tags=("ornament", "transit", "flow-inlay"),
        reference="GB/T 51223-2017 导向标识",
        note=f"4 条铜色嵌条，宽 {ae.flow_inlay_w_mm:.0f} mm，每条 {INLAY_SEGMENTS} 段"
             "拟合曲线，自长向巨门洞四角汇入东、西两组核心筒",
    ))

    return asm


__all__ = [
    "build",
    "FlowTarget",
    "flow_targets",
    "track_centres",
    "screen_door_edge",
    "wayfinding_pylon",
    "tactile_strip",
    "catenary_portal",
    "signal_mast",
    "bench",
    "louver_fin",
    "flow_ribbon",
    "TRACK_OFFSET_MM",
]
