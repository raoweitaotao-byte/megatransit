"""Orthographic axonometric renderer (SVG, no dependencies).

A technical axonometric, not a picture: parallel projection, back-face culling,
painter's-algorithm depth sort, flat shading from a single light, and every
material rendered in its declared colour.  The output is vector, so it stays
sharp at any print size and can be embedded directly in the HTML report.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..kernel.solid import _face_normal
from ..kernel.vec import Vec3
from ..model import materials
from ..model.entity import Model

LIGHT = Vec3(-0.42, 0.58, 0.70).normalized()
#: materials drawn translucent so the interior stays readable
TRANSLUCENT = {"GLASS": 0.16, "ETFE": 0.20}


@dataclass(frozen=True)
class Camera:
    azimuth_deg: float = 38.0
    elevation_deg: float = 26.0

    @property
    def direction(self) -> Vec3:
        az = math.radians(self.azimuth_deg)
        el = math.radians(self.elevation_deg)
        return Vec3(math.cos(el) * math.cos(az),
                    math.cos(el) * math.sin(az),
                    math.sin(el)).normalized()

    @property
    def right(self) -> Vec3:
        az = math.radians(self.azimuth_deg)
        return Vec3(-math.sin(az), math.cos(az), 0.0)

    @property
    def up(self) -> Vec3:
        return self.direction.cross(self.right).normalized()


@dataclass
class Polygon:
    points: list[tuple[float, float]]
    depth: float
    fill: str
    opacity: float
    stroke: str
    stroke_width: float
    area: float


def _hex(rgb: tuple[float, float, float], shade: float) -> str:
    r = max(0, min(255, int(round(rgb[0] * 255 * shade))))
    g = max(0, min(255, int(round(rgb[1] * 255 * shade))))
    b = max(0, min(255, int(round(rgb[2] * 255 * shade))))
    return f"#{r:02X}{g:02X}{b:02X}"


def _shade(normal: Vec3, base: float = 0.55, gain: float = 0.65) -> float:
    return base + gain * max(0.0, normal.dot(LIGHT))


def collect(model: Model, camera: Camera, min_area: float = 0.6,
            include: set[str] | None = None) -> list[Polygon]:
    d, u, v = camera.direction, camera.right, camera.up
    polygons: list[Polygon] = []
    for element in model.elements:
        if include is not None and element.material_key not in include:
            continue
        material = materials.get(element.material_key)
        translucent = element.material_key in TRANSLUCENT
        opacity = TRANSLUCENT.get(element.material_key, 1.0)
        for solid in element.solids:
            for face in solid.faces:
                normal = _face_normal(face).normalized()
                if normal.dot(d) <= 1e-6:
                    continue  # back face
                pts = [(p.dot(u), p.dot(v)) for p in face]
                area = 0.0
                n = len(pts)
                for i in range(n):
                    x1, y1 = pts[i]
                    x2, y2 = pts[(i + 1) % n]
                    area += x1 * y2 - x2 * y1
                area = abs(area) / 2.0
                depth = sum(p.dot(d) for p in face) / len(face)
                shade = _shade(normal)
                colour = _hex(material.rgb, shade if not translucent else max(shade, 0.92))
                polygons.append(Polygon(
                    points=pts, depth=depth, fill=colour, opacity=opacity,
                    stroke=colour if translucent else _hex(material.rgb, shade * 0.55),
                    stroke_width=0.12 if translucent else 0.10,
                    area=area,
                ))
    polygons.sort(key=lambda p: p.depth)
    return polygons


def render(model: Model, width: float = 760.0, height: float = 430.0,
           camera: Camera | None = None, margin: float = 26.0,
           min_area: float = 1.2, caption: str = "",
           include: set[str] | None = None,
           background: str = "#F7F5F1") -> str:
    cam = camera or Camera()
    polygons = [p for p in collect(model, cam, include=include)
                if p.area >= min_area]
    if not polygons:
        raise ValueError("nothing to render — empty model or over-aggressive filter")

    xs = [x for poly in polygons for x, _ in poly.points]
    ys = [y for poly in polygons for _, y in poly.points]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    scale = min((width - 2 * margin) / span_x, (height - 2 * margin) / span_y)
    ox = margin + (width - 2 * margin - span_x * scale) / 2.0 - min(xs) * scale
    oy = margin + (height - 2 * margin - span_y * scale) / 2.0 - min(ys) * scale

    def to_screen(p: tuple[float, float]) -> tuple[float, float]:
        return (ox + p[0] * scale, height - (oy + p[1] * scale))

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" '
        f'height="{height}mm" viewBox="0 0 {width} {height}">',
        "<defs>",
        f'<radialGradient id="bg" cx="38%" cy="30%" r="85%">'
        f'<stop offset="0%" stop-color="#FFFFFF"/>'
        f'<stop offset="100%" stop-color="{background}"/></radialGradient>',
        "</defs>",
        f'<rect width="{width}" height="{height}" fill="url(#bg)"/>',
        '<g shape-rendering="geometricPrecision">',
    ]
    for poly in polygons:
        pts = " ".join(
            f"{x:.2f},{y:.2f}" for x, y in (to_screen(p) for p in poly.points))
        stroke = f' stroke="{poly.stroke}" stroke-width="{poly.stroke_width}"' \
            if poly.opacity >= 0.9 else ' stroke="none"'
        out.append(f'<polygon points="{pts}" fill="{poly.fill}" '
                   f'fill-opacity="{poly.opacity:.2f}"{stroke}/>')

    if caption:
        out.append(
            f'<text x="{margin}" y="{height - 8}" font-family="Inter, Segoe UI, '
            f'PingFang SC, sans-serif" font-size="3.2" fill="#4A4F55">'
            f'{caption}</text>')
    out.append("</g></svg>")
    return "\n".join(out)


def render_plan(model: Model, width: float = 760.0, height: float = 430.0,
                caption: str = "") -> str:
    """Top view (elevation 89 deg) — used as the track/platform layout sheet."""
    return render(model, width=width, height=height,
                  camera=Camera(azimuth_deg=90.0, elevation_deg=89.0),
                  min_area=0.35, caption=caption)


__all__ = ["Camera", "render", "render_plan", "collect", "Polygon"]
