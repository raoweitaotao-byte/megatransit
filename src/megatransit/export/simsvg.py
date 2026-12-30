"""Animated plan drawings for the dynamic simulation (self-contained SVG).

Two deliverables, both plain SVG so they open anywhere:

* :func:`render_animation` — 180 s looping film.  Each agent is a shape driven by
  a single ``<animateMotion>`` along the trajectory recorded by the simulation;
  no JavaScript, no external assets.
* :func:`render_frames` — four time slices laid out as a 2 x 2 plate for print,
  which is what a traffic engineer would actually annotate.

The background is drawn from :class:`ProjectParams` (roads, crossings, blocks),
so if a shop bay or the bus apron moves, the film moves with it.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from ..params import ProjectParams

#: animation window (s) — matches the track sampling in the engine
WINDOW_S = 180.0

_AGENT_STYLE: dict[str, tuple[str, float, float]] = {
    # kind: (colour, radius px, stroke px)
    "pedestrian": ("#C0563F", 3.4, 0.8),
    "car": ("#3F4A5A", 0.0, 0.0),
    "bus": ("#25384A", 0.0, 0.0),
    "bike": ("#E6703D", 2.6, 0.6),
    "dog": ("#8A6A4F", 2.8, 0.6),
    "bird": ("#4E6B4F", 2.2, 0.0),
}

_BLOCK_FILL = {
    "TRA": "#428094",
    "COM": "#D1A857",
    "RES": "#A86157",
    "PUB": "#9EAD7A",
    "PED": "#E6703D",
    "ECO": "#577A5C",
}


class _Frame:
    """World (mm) to screen (px) transform with a fitted extent."""

    def __init__(self, width: float, height: float, margin: float = 26.0) -> None:
        self.w, self.h, self.m = width, height, margin
        self.x0, self.x1 = -232_000.0, 232_000.0
        self.y0, self.y1 = 48_000.0, 182_000.0
        self.scale = min((width - 2 * margin) / (self.x1 - self.x0),
                         (height - 2 * margin) / (self.y1 - self.y0))
        self.ox = margin + ((width - 2 * margin)
                            - (self.x1 - self.x0) * self.scale) / 2.0
        self.oy = margin + ((height - 2 * margin)
                            - (self.y1 - self.y0) * self.scale) / 2.0

    def sx(self, x: float) -> float:
        return self.ox + (x - self.x0) * self.scale

    def sy(self, y: float) -> float:
        return self.h - self.oy - (y - self.y0) * self.scale

    def rect(self, x0: float, y0: float, x1: float, y1: float) -> str:
        return (f'x="{self.sx(min(x0, x1)):.1f}" y="{self.sy(max(y0, y1)):.1f}" '
                f'width="{abs(x1 - x0) * self.scale:.1f}" '
                f'height="{abs(y1 - y0) * self.scale:.1f}"')


def _base(p: ProjectParams, f: _Frame) -> list[str]:
    t, g = p.tod, p.grid
    out = [f'<rect x="0" y="0" width="{f.w:.0f}" height="{f.h:.0f}" fill="#F7F4ED"/>']

    def block(x0: float, y0: float, x1: float, y1: float, zone: str,
              opacity: float = 0.16) -> None:
        out.append(f'<rect {f.rect(x0, y0, x1, y1)} fill="{_BLOCK_FILL[zone]}" '
                   f'fill-opacity="{opacity}" stroke="{_BLOCK_FILL[zone]}" '
                   'stroke-opacity="0.45" stroke-width="1"/>')

    # 绿带与广场
    belt = t.street_offset_mm + t.street_width_mm / 2.0 + t.shop_depth_mm \
        + t.green_depth_mm / 2.0
    for side in (1, -1):
        block(-t.res_length_mm / 2.0, side * belt - t.green_depth_mm / 2.0,
              t.res_length_mm / 2.0, side * belt + t.green_depth_mm / 2.0, "ECO")
        block(-g.length_mm / 2.0, side * g.width_mm / 2.0,
              g.length_mm / 2.0,
              side * (g.width_mm / 2.0 + t.plaza_depth_mm), "PUB", 0.14)
    # 枢纽
    block(-g.length_mm / 2.0, -g.width_mm / 2.0, g.length_mm / 2.0,
          g.width_mm / 2.0, "TRA", 0.22)
    # 商铺、住宅
    for side in (1, -1):
        for offset in (t.street_offset_mm - t.street_width_mm / 2.0 - t.shop_depth_mm / 2.0,
                       t.street_offset_mm + t.street_width_mm / 2.0 + t.shop_depth_mm / 2.0):
            block(-t.shop_length_mm / 2.0, side * offset - t.shop_depth_mm / 2.0,
                  t.shop_length_mm / 2.0, side * offset + t.shop_depth_mm / 2.0, "COM")
        for i in range(t.res_blocks_per_side):
            x0 = -t.res_length_mm / 2.0 + i * (t.res_block_len_mm + t.res_block_gap_mm)
            block(x0, side * t.res_offset_mm, x0 + t.res_block_len_mm,
                  side * (t.res_offset_mm + t.res_block_depth_mm), "RES")
    # 公交站与自行车库
    block(t.bus_centre_x_mm - t.bus_canopy_len_mm / 2.0,
          t.bus_centre_y_mm - t.bus_canopy_wid_mm / 2.0,
          t.bus_centre_x_mm + t.bus_canopy_len_mm / 2.0,
          t.bus_centre_y_mm + t.bus_canopy_wid_mm / 2.0, "TRA", 0.12)
    block(t.bike_centre_x_mm - t.bike_hub_len_mm / 2.0,
          g.width_mm / 2.0 + t.plaza_depth_mm,
          t.bike_centre_x_mm + t.bike_hub_len_mm / 2.0,
          g.width_mm / 2.0 + t.plaza_depth_mm + t.bike_hub_depth_mm, "PED", 0.12)

    # 车道
    lane_y = g.width_mm / 2.0 + 14_000.0
    for y in (lane_y - 2_000.0, lane_y + 2_000.0):
        out.append(f'<rect {f.rect(-g.length_mm / 2.0 + 12_000.0, y - 2_000.0, g.length_mm / 2.0 - 12_000.0, y + 2_000.0)} '
                   'fill="#6E7378" fill-opacity="0.55"/>')
    out.append(f'<rect {f.rect(t.bus_centre_x_mm - 39_000.0, t.bus_centre_y_mm - 2_000.0, t.bus_centre_x_mm + 39_000.0, t.bus_centre_y_mm + 2_000.0)} '
               'fill="#6E7378" fill-opacity="0.55"/>')
    out.append(f'<rect {f.rect(-210_000.0, t.bike_lane_offset_mm - 2_000.0, 210_000.0, t.bike_lane_offset_mm + 2_000.0)} '
               'fill="#E6703D" fill-opacity="0.30"/>')

    # 人行横道
    for x in (-46_000.0, 46_000.0):
        for i in range(7):
            y = lane_y - 3_000.0 + i * 900.0
            out.append(f'<rect {f.rect(x - 2_000.0, y, x + 2_000.0, y + 500.0)} '
                       'fill="#FBFAF6" stroke="#B9B4A6" stroke-width="0.4"/>')
    for i in range(7):
        y = t.bus_centre_y_mm - 3_000.0 + i * 900.0
        out.append(f'<rect {f.rect(136_000.0, y, 140_000.0, y + 500.0)} '
                   'fill="#FBFAF6" stroke="#B9B4A6" stroke-width="0.4"/>')

    # 标注
    labels = [
        (-g.length_mm / 2.0, g.width_mm / 2.0 + 6_000.0, "交通枢纽 / rail hall", "TRA"),
        (0.0, lane_y + 8_000.0, "落客车道 / drop-off", "TRA"),
        (t.bus_centre_x_mm, t.bus_centre_y_mm + 28_000.0, "公交首末站 / bus", "TRA"),
        (-t.shop_length_mm / 2.0 - 2_000.0, t.street_offset_mm, "商业街", "COM"),
        (0.0, belt, "生态绿带", "ECO"),
        (0.0, t.res_offset_mm + t.res_block_depth_mm + 4_000.0, "居住板楼", "RES"),
    ]
    for x, y, text, zone in labels:
        out.append(f'<text x="{f.sx(x):.1f}" y="{f.sy(y):.1f}" '
                   f'font-family="Inter, Noto Sans SC, sans-serif" font-size="10.5" '
                   f'fill="{_BLOCK_FILL[zone]}" letter-spacing="0.04em">'
                   f'{escape(text)}</text>')
    return out


def _legend(f: _Frame) -> list[str]:
    items = [("行人 / pedestrian", "pedestrian"), ("小汽车 / car", "car"),
             ("公交 / bus", "bus"), ("骑行 / cycle", "bike"),
             ("犬 / dog", "dog"), ("鸟 / bird", "bird")]
    x = f.w - 236.0
    y = f.h - 26.0
    out = ['<g font-family="Inter, Noto Sans SC, sans-serif" font-size="10.5" '
           'fill="#3C444C">']
    for i, (label, kind) in enumerate(reversed(items)):
        cx = x + (i % 3) * 78.0
        cy = y - (i // 3) * 16.0
        colour = _AGENT_STYLE[kind][0]
        if kind in ("car", "bus"):
            width = 10.0 if kind == "car" else 14.0
            out.append(f'<rect x="{cx:.1f}" y="{cy - 3.5:.1f}" width="{width}" '
                       f'height="7" rx="1.4" fill="{colour}"/>')
        else:
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.2" fill="{colour}"/>')
        out.append(f'<text x="{cx + 16.0:.1f}" y="{cy + 3.4:.1f}">{escape(label)}</text>')
    out.append("</g>")
    return out


def _group(tracks: list[dict[str, object]], f: _Frame, loop: bool) -> list[str]:
    by_id: dict[str, list[tuple[float, float, float]]] = {}
    kinds: dict[str, str] = {}
    for sample in tracks:
        key = str(sample["id"])
        by_id.setdefault(key, []).append(
            (float(sample["t"]), float(sample["x"]), float(sample["y"])))
        kinds[key] = str(sample["kind"])
    out: list[str] = []
    for key, points in by_id.items():
        if len(points) < 2:
            continue
        points.sort()
        path = "M" + "L".join(f"{f.sx(x):.1f} {f.sy(y):.1f}"
                              for _t, x, y in points)
        kind = kinds[key]
        colour, radius, stroke = _AGENT_STYLE.get(kind, ("#666", 3.0, 0.5))
        if kind in ("car", "bus"):
            length = 15.0 if kind == "bus" else 9.0
            width = 5.2 if kind == "bus" else 4.4
            shape = (f'<rect x="{-length / 2:.1f}" y="{-width / 2:.1f}" '
                     f'width="{length:.1f}" height="{width:.1f}" rx="1.4" '
                     f'fill="{colour}" fill-opacity="0.92"/>')
            motion = (f'<animateMotion dur="{WINDOW_S:.0f}s" repeatCount="indefinite" '
                      f'rotate="auto" path="{path}"/>')
        else:
            shape = (f'<circle r="{radius:.1f}" fill="{colour}" '
                     f'fill-opacity="0.92" stroke="#FFFFFF" '
                     f'stroke-width="{stroke:.1f}"/>')
            motion = (f'<animateMotion dur="{WINDOW_S:.0f}s" '
                      f'repeatCount="indefinite" path="{path}"/>')
        if not loop:
            motion = ""
        out.append(f'<g>{shape}{motion}</g>')
    return out


def render_animation(params: ProjectParams, tracks: list[dict[str, object]],
                     width: float = 1200.0, height: float = 430.0,
                     caption: str = "") -> str:
    f = _Frame(width, height)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" '
           f'height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}">']
    out += _base(params, f)
    out += _group(tracks, f, loop=True)
    out += _legend(f)
    out.append('<text x="26" y="24" font-family="Inter, Noto Sans SC, sans-serif" '
               'font-size="13" letter-spacing="0.12em" fill="#1E2429">'
               'MEGATRANSIT · TOD 交通场景动态仿真 180 s</text>')
    out.append('<text x="26" y="42" font-family="Inter, Noto Sans SC, sans-serif" '
               'font-size="10" fill="#5B646D">IDM 跟驰 · 社会力行人 · 信号/让行 · 犬只逃避'
               '　（SVG 原生动画，可直接在浏览器播放）</text>')
    if caption:
        out.append(f'<text x="{width - 26:.0f}" y="{height - 10:.0f}" '
                   'text-anchor="end" font-family="Inter, Noto Sans SC, sans-serif" '
                   f'font-size="10" fill="#7A828A">{escape(caption)}</text>')
    out.append("</svg>")
    return "".join(out)


def render_frames(params: ProjectParams, tracks: list[dict[str, object]],
                  width: float = 1200.0, height: float = 780.0,
                  times: tuple[float, ...] = (0.0, 60.0, 120.0, 178.0),
                  caption: str = "") -> str:
    cols, rows = 2, 2
    gap = 16.0
    panel_w = (width - gap * (cols + 1)) / cols
    panel_h = (height - gap * (rows + 1) - 26.0) / rows
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" '
           f'height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}">',
           f'<rect width="{width:.0f}" height="{height:.0f}" fill="#F7F4ED"/>']
    # 每个面板单独取帧
    by_id: dict[str, list[tuple[float, float, float]]] = {}
    kinds: dict[str, str] = {}
    for sample in tracks:
        key = str(sample["id"])
        by_id.setdefault(key, []).append(
            (float(sample["t"]), float(sample["x"]), float(sample["y"])))
        kinds[key] = str(sample["kind"])
    for index, moment in enumerate(times):
        col, row = index % cols, index // cols
        px = gap + col * (panel_w + gap)
        py = 26.0 + gap + row * (panel_h + gap)
        f = _Frame(panel_w, panel_h, margin=12.0)
        out.append(f'<g transform="translate({px:.1f},{py:.1f})">')
        out.append(f'<rect x="0" y="0" width="{panel_w:.1f}" height="{panel_h:.1f}" '
                   'fill="#FFFFFF" stroke="#DCD6C8"/>')
        out += _base(params, f)
        for key, points in by_id.items():
            best = min(points, key=lambda item: abs(item[0] - moment))
            if abs(best[0] - moment) > 6.0:
                continue
            kind = kinds[key]
            colour, radius, _stroke = _AGENT_STYLE.get(kind, ("#666", 3.0, 0.5))
            if kind in ("car", "bus"):
                out.append(f'<rect x="{f.sx(best[1]) - 3.5:.1f}" '
                           f'y="{f.sy(best[2]) - 2:.1f}" width="7" height="4" '
                           f'rx="1" fill="{colour}"/>')
            else:
                out.append(f'<circle cx="{f.sx(best[1]):.1f}" cy="{f.sy(best[2]):.1f}" '
                           f'r="{radius * 0.9:.1f}" fill="{colour}"/>')
        out.append(f'<text x="10" y="16" font-family="Inter, Noto Sans SC, sans-serif" '
                   f'font-size="11" fill="#1E2429">t = {moment:.0f} s</text>')
        out.append("</g>")
    out.append(f'<text x="16" y="{height - 8:.1f}" '
               'font-family="Inter, Noto Sans SC, sans-serif" font-size="10.5" '
               'fill="#5B646D">四帧切片 · 行人过街与车辆让行 · 颜色对应图例</text>')
    out.append("</svg>")
    return "".join(out)


__all__ = ["render_animation", "render_frames"]
