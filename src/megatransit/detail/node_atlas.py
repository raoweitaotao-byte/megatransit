"""构造节点大样图集 — the detail atlas (N-01 … N-06).

Six 1:X details, each generated from the same parameters that generate the 3-D
model, so a change to a plate thickness or a bracket module shows up in the
drawing set as well.  Every sheet carries an ISO 7200 title block and a graphic
scale bar derived from the declared scale.
"""

from __future__ import annotations

from ..params import ProjectParams
from .drawing import DrawingSet, Sheet

META = {
    "project": "格构通衢 · 巨构交通综合体  MEGATRANSIT",
    "author": "MEGATRANSIT / ZJU-TP-01",
    "date": "2026-12",
    "tolerance": "ISO 2768-m",
    "revision": "Rev. A",
}


def _new_sheet(params: ProjectParams, no: str, title: str, subtitle: str,
               scale_label: str) -> Sheet:
    sheet = Sheet(title=title, drawing_no=no, scale_label=scale_label)
    sheet.frame({**META, "title": title, "subtitle": subtitle,
                 "drawing_no": no, "scale": scale_label})
    sheet.text(20.0, 285.0, f"{params.project_name_zh}  |  {params.project_code}",
               3.0, "text")
    sheet.text(20.0, 280.0, f"参数指纹 {params.fingerprint()}", 2.4, "text")
    return sheet


def n01_column_truss(params: ProjectParams) -> Sheet:
    """N-01 巨柱—转换桁架铸钢节点（竖剖）."""
    f = params.frame
    sheet = _new_sheet(params, "N-01", "巨柱—转换桁架铸钢节点",
                       "Mega column / transfer truss cast node", "1:20")
    sheet.set_transform(110.0, 60.0, 0.05)
    w, t = f.column_w_mm, f.column_plate_mm
    hw = w / 2.0

    # column shaft
    sheet.rect(-hw, 0, hw, 1500, "cut")
    sheet.rect(-hw + t, 0, hw - t, 1500, "visible")
    for sign in (-1, 1):
        x0, x1 = sign * hw, sign * (hw - t)
        sheet.hatch_rect(min(x0, x1), 0, max(x0, x1), 1500, 90.0, 45.0)
    # cast node block with 45 degree chamfers
    node_w, node_h = 2_600.0, 700.0
    hn = node_w / 2.0
    chamfer = 150.0
    sheet.polyline([
        (-hn, 1500.0), (hn, 1500.0), (hn, 1500.0 + node_h - chamfer),
        (hn - chamfer, 1500.0 + node_h), (-hn + chamfer, 1500.0 + node_h),
        (-hn, 1500.0 + node_h - chamfer),
    ], "cut", closed=True)
    sheet.hatch_rect(-hn, 1500.0, hn, 1500.0 + node_h, 70.0, 45.0)
    # chord
    cw, ch = f.chord_w_mm, f.chord_h_mm
    sheet.rect(-cw / 2.0, 2200.0, cw / 2.0, 2200.0 + ch, "cut")
    sheet.rect(-cw / 2.0 + 40.0, 2200.0 + 40.0, cw / 2.0 - 40.0,
               2200.0 + ch - 40.0, "visible")
    # web plate of the truss coming in at 45 degrees
    sheet.polyline([(-cw / 2.0, 2500.0), (-cw / 2.0 - 900.0, 3400.0)], "visible")
    # bolts through the flange connection
    for sign in (-1, 1):
        sheet.bolt(sign * 320.0, 2200.0, 36.0)
    sheet.line(-hw - 300.0, 2200.0, hw + 300.0, 2200.0, "centre")

    sheet.dim_h(-hw, hw, 0.0, offset=-420.0)
    sheet.dim_h(-hn, hn, 2200.0, offset=380.0, label=f"{node_w:.0f}")
    sheet.dim_v(1500.0, 2200.0, hn, offset=260.0)
    sheet.dim_h(-hw, -hw + t, 600.0, offset=-160.0, label=f"{t:.0f}")
    sheet.leader(-hw + t, 900.0, 1_900.0, 1_100.0, "焊接箱形柱 60 mm 板")
    sheet.leader(300.0, 1850.0, 1_900.0, 1_700.0, "G20Mn5 铸钢节点")
    sheet.leader(150.0, 2450.0, 1_900.0, 2_400.0, "桁架下弦 □900×600")
    sheet.leader(320.0, 2230.0, -1_900.0, 2_500.0, "M36 10.9 级高强螺栓")
    sheet.weld(-hw + t, 1500.0, 60.0, "6")
    sheet.scale_bar(20.0, 24.0, 1.0)
    sheet.text(20.0, 40.0, "注：铸钢节点按 EN 10340，焊缝全熔透二级，"
                           "柱顶侧脚 1/100 已在模型中计入。", 2.6, "text")
    return sheet


def n02_hanger(params: ProjectParams) -> Sheet:
    """N-02 悬挂楼板吊杆节点（竖剖）."""
    f = params.frame
    sheet = _new_sheet(params, "N-02", "悬挂楼板吊杆节点",
                       "Suspended deck hanger node", "1:10")
    sheet.set_transform(90.0, 70.0, 0.10)
    d = f.hanger_d_mm
    sheet.rect(0.0, 0.0, 900.0, f.slab_t_mm, "cut")          # slab
    sheet.hatch_rect(0.0, 0.0, 900.0, f.slab_t_mm, 40.0, 45.0)
    sheet.rect(0.0, 0.0, 400.0, 900.0, "cut")                # edge beam
    sheet.hatch_rect(0.0, 0.0, 400.0, 900.0, 40.0, 135.0)
    rod_x = 700.0
    sheet.rect(rod_x - d / 2.0, f.slab_t_mm, rod_x + d / 2.0, 3_100.0, "cut")
    sheet.rect(rod_x - d, 240.0, rod_x + d, 360.0, "visible")   # fork
    sheet.bolt(rod_x, 300.0, 60.0)
    sheet.rect(rod_x - 260.0, f.slab_t_mm - 20.0, rod_x + 260.0,
               f.slab_t_mm + 20.0, "visible")                   # bearing plate
    sheet.line(rod_x, 3_100.0, rod_x, 3_400.0, "centre")
    sheet.text(rod_x + 90.0, 3_320.0, "至转换桁架下弦", 2.4, "text")

    sheet.dim_v(0.0, f.slab_t_mm, 0.0, offset=-260.0)
    sheet.dim_v(0.0, 900.0, 0.0, offset=-520.0)
    sheet.dim_h(rod_x - d / 2.0, rod_x + d / 2.0, 330.0, offset=-140.0)
    sheet.leader(rod_x, 1_800.0, 1_250.0, 1_900.0, f"吊杆 Ø{d:.0f} S355")
    sheet.leader(200.0, 600.0, 1_250.0, 700.0, "边梁 400×900")
    sheet.leader(300.0, 90.0, 1_250.0, 120.0, "组合楼板 180 mm")
    sheet.weld(rod_x + 260.0, f.slab_t_mm, 40.0, "8")
    sheet.scale_bar(20.0, 24.0, 0.5)
    return sheet


def n03_bracket(params: ProjectParams) -> Sheet:
    """N-03 斗拱转译铸钢节点（正立面，按材分制生成）."""
    from ..model.heritage import CAI_FEN_TABLE

    h = params.heritage
    fen = h.fen_mm
    sheet = _new_sheet(params, "N-03", "斗拱转译铸钢节点",
                       "Bracket set re-read as cast steel (cai-fen module)",
                       "1:10")
    sheet.set_transform(70.0, 120.0, 0.10)

    def part_rect(key: str, cx: float, z0: float,
                  lx_key: str = "长",
                  ly_key: str | None = None) -> tuple[float, float, float, float]:
        dims = CAI_FEN_TABLE[key]
        if ly_key is None:
            ly_key = "广" if "广" in dims else "高"
        half = dims[lx_key] * fen / 2.0
        return (cx - half, z0, cx + half, z0 + dims[ly_key] * fen)

    # 栌斗 (capital block)
    x0, y0, x1, y1 = part_rect("栌斗", 0.0, 0.0)
    sheet.rect(x0, y0, x1, y1, "cut")
    sheet.hatch_rect(x0, y0, x1, y1, 50.0, 45.0)
    # 华拱 (cantilever arm, 足材)
    x0, y0, x1, y1 = part_rect("华拱", 0.0, CAI_FEN_TABLE["栌斗"]["高"] * fen)
    sheet.rect(x0, y0, x1, y1, "cut")
    sheet.hatch_rect(x0, y0, x1, y1, 50.0, 45.0)
    # 慢拱 + 令拱 (second tier)
    z2 = y1
    x0, y0, x1, y1 = part_rect("慢拱", 0.0, z2)
    sheet.rect(x0, y0, x1, y1, "cut")
    sheet.hatch_rect(x0, y0, x1, y1, 50.0, -45.0)
    # 散斗
    for sx in (-28.0, 28.0):
        x0, y0, x1, y1 = part_rect("散斗", sx * fen, z2 + 15.0 * fen,
                                   "长", "高")
        sheet.rect(x0, y0, x1, y1, "visible")
    # 耍头
    z3 = z2 + CAI_FEN_TABLE["慢拱"]["广"] * fen
    x0, y0, x1, y1 = part_rect("耍头", 0.0, z3)
    sheet.rect(x0, y0, x1, y1, "cut")
    sheet.hatch_rect(x0, y0, x1, y1, 50.0, 45.0)
    # 下昂 (inclined lever)
    ang = CAI_FEN_TABLE["下昂"]
    ax0, az0 = 20.0 * fen, z3 + ang["广"] * fen
    ax1, az1 = ax0 + ang["长"] * fen, az0 - ang["垂"] * fen
    sheet.polyline([(ax0, az0), (ax1, az1), (ax1, az1 - ang["广"] * fen * 0.75),
                    (ax0, az0 - ang["广"] * fen * 0.75)], "cut", closed=True)

    # 材分制 grid on the accent layer
    sheet.line(-60.0 * fen, -20.0, -60.0 * fen, 90.0 * fen, "accent")
    for k in range(0, 90, 15):
        sheet.line(-62.0 * fen, k * fen, -58.0 * fen, k * fen, "accent")
    sheet.text(-70.0 * fen, 45.0 * fen, "材分制 15 分/材", 2.6, "accent")

    total_h = (CAI_FEN_TABLE["栌斗"]["高"] + CAI_FEN_TABLE["华拱"]["广"]
               + CAI_FEN_TABLE["慢拱"]["广"] + CAI_FEN_TABLE["耍头"]["广"])
    sheet.dim_v(0.0, total_h * fen, 46.0 * fen, offset=200.0)
    sheet.dim_h(-36.0 * fen, 36.0 * fen, 0.0, offset=-260.0, label=f"{32 * fen:.0f}")
    sheet.dim_h(ax0, ax1, az0, offset=420.0)
    sheet.leader(0.0, 10.0 * fen, -60.0 * fen, 60.0 * fen, "栌斗 方 32 分")
    sheet.leader(0.0, 30.0 * fen, 55.0 * fen, 26.0 * fen, "华拱 长 72 分 / 广 21 分")
    sheet.leader(0.0, 55.0 * fen, 55.0 * fen, 52.0 * fen, "慢拱 长 92 分 / 广 15 分")
    sheet.leader(0.0, 75.0 * fen, 55.0 * fen, 74.0 * fen, "耍头 广 21 分")
    sheet.leader(ax1 * 0.8, az1 + 300.0, 40.0 * fen, 95.0 * fen, "下昂 垂 45 分")
    sheet.text(20.0, 45.0, f"1 分 = {fen:.0f} mm   1 材 = {h.cai_mm:.0f} mm   "
                           f"明间加广 ×{h.bay_widening:.2f}", 2.8, "text")
    sheet.text(20.0, 40.0, "注：构件长广比例严格取自《营造法式》卷四，"
                           "仅材分模数按巨构尺度放大。", 2.6, "text")
    sheet.scale_bar(20.0, 24.0, 0.5)
    return sheet


def n04_eave(params: ProjectParams) -> Sheet:
    """N-04 屋面举折与檐口构造（1:500 剖面 + 1:10 檐口）."""
    from ..model.heritage import juzhe_profile

    g, _lv, h = params.grid, params.levels, params.heritage
    sheet = _new_sheet(params, "N-04", "屋面举折与檐口构造",
                       "Juzhe roof profile and eave build-up", "1:500 / 1:10")
    # -- full section, 1:500
    sheet.set_transform(40.0, 165.0, 0.002)
    profile = juzhe_profile(g.width_mm / 2.0, h.roof_rise_mm,
                            h.roof_segments, h.roof_slope_ratio)
    for side in (1, -1):
        pts = [(side * y, z) for y, z in profile]
        sheet.polyline(pts, "cut")
        for y, z in pts:
            sheet.line(side * y, z - 120.0, side * y, z + 120.0, "centre")
    sheet.line(-62_000.0, 0.0, 62_000.0, 0.0, "centre")
    sheet.dim_h(-60_000.0, 60_000.0, -1_800.0, offset=-1_400.0)
    sheet.dim_v(0.0, h.roof_rise_mm, 64_000.0, offset=1_600.0, label=f"{h.roof_rise_mm:.0f}")
    sheet.text(-58_000.0, 14_500.0, f"举折 {h.roof_segments} 段，斜率递增比 "
                                    f"{h.roof_slope_ratio:.2f}", 2.6, "text")
    sheet.text(-58_000.0, 11_000.0, "檐口 36.000 / 屋脊 48.000", 2.6, "text")

    # -- eave detail, 1:10
    sheet.set_transform(60.0, 60.0, 0.10)
    sheet.rect(0.0, 0.0, 2_500.0, 250.0, "cut")          # roof cassette
    sheet.hatch_rect(0.0, 0.0, 2_500.0, 250.0, 45.0, 45.0)
    sheet.rect(0.0, -600.0, 400.0, 0.0, "cut")           # fascia
    sheet.hatch_rect(0.0, -600.0, 400.0, 0.0, 40.0, 135.0)
    sheet.rect(900.0, -600.0, 1_300.0, 0.0, "cut")       # ridge-side purlin
    sheet.hatch_rect(900.0, -600.0, 1_300.0, 0.0, 40.0, 45.0)
    sheet.rect(1_700.0, -400.0, 1_900.0, 0.0, "visible")  # rafter
    sheet.line(0.0, -600.0, 0.0, 900.0, "centre")
    sheet.dim_v(-600.0, 0.0, 0.0, offset=-180.0)
    sheet.dim_h(0.0, 2_500.0, 250.0, offset=330.0)
    sheet.leader(400.0, -300.0, 2_400.0, -1_200.0, "封檐板 3 mm 铝板")
    sheet.leader(1_100.0, -300.0, 2_400.0, -700.0, "檐槫 GL28h 400×600")
    sheet.leader(1_800.0, 60.0, 2_400.0, 700.0, "隔热屋面板 250 mm")
    sheet.scale_bar(20.0, 24.0, 0.5)
    return sheet


def n05_facade(params: ProjectParams) -> Sheet:
    """N-05 幕墙—楼板连接（水平剖 + 竖剖）."""
    f = params.frame
    sheet = _new_sheet(params, "N-05", "幕墙—楼板连接节点",
                       "Curtain wall to slab edge connection", "1:5")
    sheet.set_transform(70.0, 80.0, 0.20)
    sheet.rect(0.0, 0.0, 700.0, f.slab_t_mm, "cut")
    sheet.hatch_rect(0.0, 0.0, 700.0, f.slab_t_mm, 18.0, 45.0)
    sheet.rect(600.0, 0.0, 700.0, 900.0, "cut")            # upstand
    sheet.hatch_rect(600.0, 0.0, 700.0, 900.0, 18.0, 135.0)
    sheet.rect(760.0, -200.0, 800.0, 1_400.0, "cut")       # glass
    sheet.line(780.0, -200.0, 780.0, 1_400.0, "centre")
    sheet.rect(700.0, 400.0, 760.0, 520.0, "visible")      # bracket
    sheet.rect(680.0, 520.0, 720.0, 1_400.0, "visible")    # mullion
    sheet.bolt(730.0, 460.0, 40.0)

    sheet.dim_h(600.0, 800.0, -200.0, offset=-120.0)
    sheet.dim_v(0.0, f.slab_t_mm, 0.0, offset=-160.0)
    sheet.leader(780.0, 1_100.0, 1_100.0, 1_250.0, "三玻两腔 40 mm")
    sheet.leader(690.0, 900.0, 1_100.0, 950.0, "断热铝型材立柱")
    sheet.leader(730.0, 460.0, 1_100.0, 620.0, "可调支座 + M16 锚栓")
    sheet.leader(650.0, 90.0, 1_100.0, 150.0, "楼板边梁")
    sheet.text(20.0, 42.0, "注：幕墙系统 U_g = 1.4 W/(m2K)，"
                           "支座三向可调 ±25 mm。", 2.6, "text")
    sheet.scale_bar(20.0, 24.0, 0.2)
    return sheet


def n06_platform(params: ProjectParams) -> Sheet:
    """N-06 站台边缘与轨道（横剖）."""
    t = params.transit
    sheet = _new_sheet(params, "N-06", "站台边缘与轨道构造",
                       "Platform edge, screen doors and track", "1:20")
    sheet.set_transform(80.0, 70.0, 0.05)
    sheet.rect(0.0, t.platform_height_mm - 350.0, 14_000.0,
               t.platform_height_mm, "cut")
    sheet.hatch_rect(0.0, t.platform_height_mm - 350.0, 14_000.0,
                     t.platform_height_mm, 90.0, 45.0)
    sheet.rect(0.0, t.platform_height_mm - 900.0, 400.0,
               t.platform_height_mm, "cut")                    # edge beam
    sheet.hatch_rect(0.0, t.platform_height_mm - 900.0, 400.0,
                     t.platform_height_mm, 80.0, 135.0)
    sheet.rect(-480.0, t.platform_height_mm, -360.0,
               t.platform_height_mm + 2_500.0, "cut")          # PSD
    sheet.rect(-1_500.0, 0.0, 1_500.0, 300.0, "cut")           # track bed
    sheet.hatch_rect(-1_500.0, 0.0, 1_500.0, 300.0, 90.0, 45.0)
    for sign in (-1, 1):
        x = sign * t.track_gauge_mm / 2.0
        sheet.rect(x - 35.0, 300.0, x + 35.0, 300.0 + t.rail_height_mm, "cut")
    sheet.line(-1_600.0, 0.0, 2_600.0, 0.0, "centre")
    sheet.dim_h(-t.track_gauge_mm / 2.0, t.track_gauge_mm / 2.0, 300.0,
                offset=-420.0)
    sheet.dim_v(0.0, t.platform_height_mm, 2_200.0, offset=300.0)
    sheet.dim_h(-480.0, 0.0, t.platform_height_mm + 2_500.0,
                offset=260.0, label="120")
    sheet.leader(-400.0, t.platform_height_mm + 1_800.0, 3_200.0,
                 t.platform_height_mm + 2_100.0, "站台门 120 mm 玻璃")
    sheet.leader(200.0, t.platform_height_mm - 200.0, 3_200.0,
                 t.platform_height_mm + 900.0, "站台板 350 + 边梁 900")
    sheet.leader(0.0, 400.0, 3_200.0, 200.0, "钢轨 U71Mn 60 kg/m")
    sheet.leader(0.0, 150.0, 3_200.0, -350.0, "道床 C30")
    sheet.text(20.0, 42.0, f"注：站台面 +{t.platform_height_mm / 1000:.3f}，"
                           f"轨距 {t.track_gauge_mm:.0f} mm，"
                           f"站台门通长 {t.platform_length_mm / 1000:.0f} m。", 2.6, "text")
    sheet.scale_bar(20.0, 24.0, 1.0)
    return sheet


def build_atlas(params: ProjectParams) -> DrawingSet:
    return DrawingSet([
        n01_column_truss(params),
        n02_hanger(params),
        n03_bracket(params),
        n04_eave(params),
        n05_facade(params),
        n06_platform(params),
    ])


__all__ = ["build_atlas", "n01_column_truss", "n02_hanger", "n03_bracket",
           "n04_eave", "n05_facade", "n06_platform"]
