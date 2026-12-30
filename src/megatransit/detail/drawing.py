"""A minimal 2-D drawing model with ISO 128 line work and ISO 7200 title block.

Entities are authored in **sheet millimetres** (A3 = 420 x 297).  A node drawing
first sets a model-to-sheet transform (``set_transform``), so the geometry inside
a detail can be written in real building millimetres at the declared scale —
which is what makes the printed scale bar truthful.

Outputs: DXF R12 (ASCII, universally readable) and SVG (for the report).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

#: ISO 128 line groups: (lineweight mm, colour ACI)
LAYER_STYLES: dict[str, tuple[float, int]] = {
    "cut": (0.50, 7),        # 剖切轮廓
    "visible": (0.35, 7),    # 可见轮廓
    "hidden": (0.25, 8),     # 不可见轮廓
    "centre": (0.18, 1),     # 中心线
    "dim": (0.18, 3),        # 尺寸线
    "hatch": (0.13, 9),      # 填充
    "text": (0.25, 2),       # 文字
    "frame": (0.70, 7),      # 图框
    "accent": (0.35, 5),     # 强调（彩画/遗产要素）
}

SHEET_A3 = (420.0, 297.0)


@dataclass
class Sheet:
    width: float = SHEET_A3[0]
    height: float = SHEET_A3[1]
    title: str = ""
    drawing_no: str = ""
    scale_label: str = "1:20"
    entities: list[dict[str, object]] = field(default_factory=list)
    _ox: float = 0.0
    _oy: float = 0.0
    _s: float = 1.0

    # -- transform ---------------------------------------------------------
    def set_transform(self, ox: float, oy: float, scale: float) -> None:
        self._ox, self._oy, self._s = ox, oy, scale

    def reset_transform(self) -> None:
        self.set_transform(0.0, 0.0, 1.0)

    def xy(self, x: float, y: float) -> tuple[float, float]:
        return (self._ox + x * self._s, self._oy + y * self._s)

    # -- primitives --------------------------------------------------------
    def line(self, x1: float, y1: float, x2: float, y2: float,
             layer: str = "visible") -> None:
        a, b = self.xy(x1, y1), self.xy(x2, y2)
        self.entities.append({"type": "line", "a": a, "b": b, "layer": layer})

    def polyline(self, points: list[tuple[float, float]], layer: str = "visible",
                 closed: bool = False) -> None:
        pts = [self.xy(x, y) for x, y in points]
        if closed and pts:
            pts.append(pts[0])
        for i in range(len(pts) - 1):
            self.entities.append({"type": "line", "a": pts[i], "b": pts[i + 1],
                                  "layer": layer})

    def rect(self, x0: float, y0: float, x1: float, y1: float,
             layer: str = "visible") -> None:
        self.polyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, closed=True)

    def circle(self, cx: float, cy: float, r: float, layer: str = "visible",
               segments: int = 32) -> None:
        centre = self.xy(cx, cy)
        radius = r * self._s
        self.entities.append({"type": "circle", "c": centre, "r": radius,
                              "layer": layer})

    def hatch_rect(self, x0: float, y0: float, x1: float, y1: float,
                   spacing: float = 60.0, angle_deg: float = 45.0,
                   layer: str = "hatch") -> None:
        """Clip a set of parallel lines to an axis-aligned rectangle.

        Work is done in the rotated (u, v) frame of the hatch direction, which
        reduces the clip to a scan of v-constants against the four edges.
        """
        if spacing <= 0:
            raise ValueError("hatch spacing must be positive")
        a = math.radians(angle_deg)
        c, s = math.cos(a), math.sin(a)
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        uv = [(x * c + y * s, -x * s + y * c) for x, y in corners]
        vmin = min(v for _, v in uv)
        vmax = max(v for _, v in uv)
        if vmax - vmin > 1e6:
            return
        steps = int(math.ceil((vmax - vmin) / spacing)) + 1
        for k in range(steps):
            offset = vmin + k * spacing
            hits: list[float] = []
            for i in range(4):
                u0, v0 = uv[i]
                u1, v1 = uv[(i + 1) % 4]
                if abs(v1 - v0) < 1e-12:
                    continue
                if (v0 - offset) * (v1 - offset) <= 0:
                    t = (offset - v0) / (v1 - v0)
                    hits.append(u0 + (u1 - u0) * t)
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                ua, ub = hits[i], hits[i + 1]
                self.line(ua * c - offset * s, ua * s + offset * c,
                          ub * c - offset * s, ub * s + offset * c, layer)

    def text(self, x: float, y: float, content: str, height: float = 3.5,
             layer: str = "text", anchor: str = "start") -> None:
        self.entities.append({
            "type": "text", "p": self.xy(x, y), "h": height, "t": content,
            "layer": layer, "anchor": anchor,
        })

    # -- annotation --------------------------------------------------------
    def dim_h(self, x1: float, x2: float, y: float, label: str | None = None,
              offset: float = 0.0, height: float = 2.5) -> None:
        """Horizontal dimension between two model-x positions."""
        yd = y + offset
        for x in (x1, x2):
            self.line(x, y, x, yd + (6.0 if offset >= 0 else -6.0), "dim")
        self.line(x1, yd, x2, yd, "dim")
        for x, sign in ((x1, 1), (x2, -1)):
            self._arrow(x, yd, sign, 0.0, height)
        text = label if label is not None else f"{abs(x2 - x1):.0f}"
        self.text((x1 + x2) / 2.0, yd + 1.6, text, height, "dim", "middle")

    def dim_v(self, y1: float, y2: float, x: float, label: str | None = None,
              offset: float = 0.0, height: float = 2.5) -> None:
        xd = x + offset
        for y in (y1, y2):
            self.line(x, y, xd + (6.0 if offset >= 0 else -6.0), y, "dim")
        self.line(xd, y1, xd, y2, "dim")
        for y, sign in ((y1, 1), (y2, -1)):
            self._arrow(xd, y, 0.0, sign, height)
        text = label if label is not None else f"{abs(y2 - y1):.0f}"
        self.text(xd + 1.6, (y1 + y2) / 2.0, text, height, "dim", "middle")

    def _arrow(self, x: float, y: float, sx: float, sy: float,
               size: float = 2.5) -> None:
        """Filled arrowhead, drawn directly in sheet space."""
        cx, cy = self.xy(x, y)
        if sx:
            pts = [(cx, cy), (cx + size * 1.6 * sx, cy + size * 0.45),
                   (cx + size * 1.6 * sx, cy - size * 0.45)]
        else:
            pts = [(cx, cy), (cx + size * 0.45, cy + size * 1.6 * sy),
                   (cx - size * 0.45, cy + size * 1.6 * sy)]
        self.entities.append({"type": "solid", "p": pts, "layer": "dim"})

    def leader(self, x: float, y: float, tx: float, ty: float,
               label: str, height: float = 2.6) -> None:
        self.line(x, y, tx, ty, "dim")
        self.line(tx, ty, tx + 12.0 / self._s * (1 if tx >= x else -1), ty, "dim")
        anchor = "start" if tx >= x else "end"
        self.text(tx + 14.0 / self._s * (1 if tx >= x else -1), ty + 1.2,
                  label, height, "text", anchor)

    def weld(self, x: float, y: float, size: float = 8.0,
             label: str = "6") -> None:
        """ISO 2553 fillet-weld symbol (simplified, single reference line)."""
        self.line(x, y, x + 18.0 / self._s, y, "dim")
        self.line(x, y, x + 3.0 / self._s, y + 3.0 / self._s, "dim")
        self.text(x + 20.0 / self._s, y + 0.8, label, 2.2, "dim", "start")
        self.entities.append({"type": "polygon", "layer": "dim",
                              "p": [self.xy(x + 3.0 / self._s, y),
                                    self.xy(x + 6.0 / self._s, y + size / self._s),
                                    self.xy(x + 9.0 / self._s, y)]})

    def bolt(self, cx: float, cy: float, d: float = 36.0) -> None:
        self.circle(cx, cy, d / 2.0, "visible", 20)
        self.line(cx - d, cy, cx + d, cy, "centre")
        self.line(cx, cy - d, cx, cy + d, "centre")

    # -- sheet furniture ---------------------------------------------------
    def frame(self, meta: dict[str, str]) -> None:
        m = 10.0
        self.rect(m, m, self.width - m, self.height - m, "frame")
        self.rect(m + 6, m + 6, self.width - m - 6, self.height - m - 6, "frame")
        # title block, ISO 7200 field layout
        bw, bh = 190.0, 46.0
        x0, y0 = self.width - m - 6 - bw, m + 6
        self.rect(x0, y0, x0 + bw, y0 + bh, "frame")
        self.line(x0, y0 + 14, x0 + bw, y0 + 14, "frame")
        self.line(x0, y0 + 28, x0 + bw, y0 + 28, "frame")
        self.line(x0 + 100, y0, x0 + 100, y0 + 28, "frame")
        self.line(x0 + 40, y0, x0 + 40, y0 + 14, "frame")
        self.text(x0 + 4, y0 + 34, meta.get("project", ""), 4.2, "text")
        self.text(x0 + 4, y0 + 22, meta.get("title", self.title), 3.4, "text")
        self.text(x0 + 4, y0 + 16, meta.get("subtitle", ""), 2.6, "text")
        self.text(x0 + 4, y0 + 7, "图号 " + meta.get("drawing_no", self.drawing_no),
                  2.8, "text")
        self.text(x0 + 44, y0 + 7, "比例 " + meta.get("scale", self.scale_label),
                  2.8, "text")
        self.text(x0 + 104, y0 + 20, meta.get("date", ""), 2.6, "text")
        self.text(x0 + 104, y0 + 7, meta.get("author", "MEGATRANSIT"), 2.6, "text")
        self.text(x0 + 104, y0 + 12, "公差 " + meta.get("tolerance", "ISO 2768-m"),
                  2.4, "text")
        self.text(x0 + 4, y0 + 3.2, meta.get("revision", "Rev. A"), 2.2, "text")

    def scale_bar(self, x: float, y: float, metres: float = 1.0) -> None:
        """Graphic scale bar; the segment length is derived from the real scale."""
        seg = metres * 1000.0 * self._s
        for i in range(4):
            self.rect(x + i * seg / 4.0, y, x + (i + 1) * seg / 4.0, y + 2.0,
                      "visible")
        self.text(x, y - 4.0, "0", 2.2, "text", "middle")
        self.text(x + seg, y - 4.0, f"{metres:g} m", 2.2, "text", "middle")

    # -- serialisation -----------------------------------------------------
    def to_svg(self, background: str = "#FFFFFF", ink: str = "#111417") -> str:
        palette = {
            "cut": ink, "visible": ink, "hidden": "#7A8490",
            "centre": "#B0483C", "dim": "#3C6E8F", "hatch": "#9AA3AB",
            "text": ink, "frame": ink, "accent": "#8C382E",
        }
        widths = {k: v[0] for k, v in LAYER_STYLES.items()}
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}mm" '
            f'height="{self.height}mm" viewBox="0 0 {self.width} {self.height}">',
            f'<rect width="{self.width}" height="{self.height}" fill="{background}"/>',
            '<g stroke-linecap="round" stroke-linejoin="round" fill="none">',
        ]
        for e in self.entities:
            layer = str(e["layer"])
            colour = palette.get(layer, ink)
            width = widths.get(layer, 0.25)
            if e["type"] == "line":
                a, b = e["a"], e["b"]
                out.append(
                    f'<line x1="{a[0]:.3f}" y1="{self.height - a[1]:.3f}" '
                    f'x2="{b[0]:.3f}" y2="{self.height - b[1]:.3f}" '
                    f'stroke="{colour}" stroke-width="{width}"/>')
            elif e["type"] == "circle":
                c = e["c"]
                out.append(
                    f'<circle cx="{c[0]:.3f}" cy="{self.height - c[1]:.3f}" '
                    f'r="{e["r"]:.3f}" stroke="{colour}" stroke-width="{width}"/>')
            elif e["type"] == "solid":
                pts = " ".join(f"{p[0]:.3f},{self.height - p[1]:.3f}" for p in e["p"])
                out.append(f'<polygon points="{pts}" fill="{colour}" stroke="none"/>')
            elif e["type"] == "polygon":
                pts = " ".join(f"{p[0]:.3f},{self.height - p[1]:.3f}" for p in e["p"])
                out.append(f'<polygon points="{pts}" fill="{colour}" '
                           f'stroke="{colour}" stroke-width="{width * 0.5}"/>')
        out.append("</g>")
        for e in self.entities:
            if e["type"] != "text":
                continue
            layer = str(e["layer"])
            p = e["p"]
            anchor = {"start": "start", "middle": "middle", "end": "end"}[
                str(e.get("anchor", "start"))]
            out.append(
                f'<text x="{p[0]:.3f}" y="{self.height - p[1]:.3f}" '
                f'font-family="Inter, Segoe UI, PingFang SC, sans-serif" '
                f'font-size="{e["h"]:.2f}" fill="{palette.get(layer, ink)}" '
                f'text-anchor="{anchor}" dominant-baseline="middle">'
                f'{_escape(str(e["t"]))}</text>')
        out.append("</svg>")
        return "\n".join(out)


def _escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


@dataclass
class DrawingSet:
    sheets: list[Sheet] = field(default_factory=list)

    def add(self, sheet: Sheet) -> Sheet:
        self.sheets.append(sheet)
        return sheet


__all__ = ["Sheet", "DrawingSet", "LAYER_STYLES", "SHEET_A3"]
