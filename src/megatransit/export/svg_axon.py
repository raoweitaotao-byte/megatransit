"""Orthographic axonometric view (compatibility facade).

本模块保留原来的公开 API（``Camera`` / ``render`` / ``render_plan`` /
``collect``），实现已经搬到 :mod:`megatransit.export.render3d`：那里的管线带
透视、双光 + 半球环境照明、空气透视、地面投影与深度相关的线宽。这里的
``render`` 只是把旧的"方位角 / 仰角"相机翻译成正交相机，因此报告与 CLI
无需改动即可继续工作。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..kernel.solid import _face_normal
from ..kernel.vec import Vec3
from ..model import materials
from ..model.entity import Model
from .render3d import LIGHT_KEY, TRANSLUCENT, Look, OrthoCamera, RenderError
from .render3d import render_elevation as _render_elevation
from .render3d import render_plan as _render_plan
from .render3d import render_view as _render_view

LIGHT = LIGHT_KEY


@dataclass(frozen=True)
class Camera:
    """Legacy view direction: azimuth / elevation in degrees (parallel)."""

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

    def ortho(self) -> OrthoCamera:
        """Translate into the render3d parallel camera."""
        return OrthoCamera(azimuth_deg=self.azimuth_deg,
                           elevation_deg=self.elevation_deg)


@dataclass
class Polygon:
    """Flattened face in view plane coordinates (legacy inspection helper)."""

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


def collect(model: Model, camera: Camera, min_area: float = 0.6,
            include: set[str] | None = None) -> list[Polygon]:
    """Back-face culled, depth-sorted flat polygons in view plane coordinates.

    Retained for API compatibility and for callers that inspect the flattened
    geometry; :func:`render` no longer goes through it.
    """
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
                shade = 0.55 + 0.65 * max(0.0, normal.dot(LIGHT))
                colour = _hex(material.rgb, max(shade, 0.92) if translucent else shade)
                polygons.append(Polygon(
                    points=pts, depth=depth, fill=colour, opacity=opacity,
                    stroke=colour if translucent else _hex(material.rgb, shade * 0.55),
                    stroke_width=0.12 if translucent else 0.10,
                    area=area,
                ))
    polygons.sort(key=lambda p: p.depth)
    return polygons


def _paper_look(background: str, line_px: float, fog: float) -> Look:
    """Flat paper appearance: no sky, no ground, gentle aerial depth cue."""
    return Look(background=background, sky=False, ground=False,
                fog_strength=fog, line_px=line_px, vignette=0.0,
                shadow_opacity=0.0, fog_start_mm=0.0, fog_end_mm=900_000.0)


def render(model: Model, width: float = 760.0, height: float = 430.0,
           camera: Camera | None = None, margin: float = 26.0,
           min_area: float = 1.2, caption: str = "",
           include: set[str] | None = None,
           background: str = "#F7F5F1") -> str:
    """Parallel projection of the whole model, materials in their own colour.

    ``min_area`` is the legacy model-space cull threshold (mm²); it is mapped
    onto a pixel threshold because the new pipeline culls in screen space.
    """
    cam = camera or Camera()
    min_area_px = max(0.13, float(min_area) * 0.02)
    return _render_view(
        model, cam.ortho(), width=width, height=height, caption=caption,
        look=_paper_look(background, 0.26, 0.34), include=include,
        min_area_px=min_area_px, margin=margin, shadows=False)


def render_plan(model: Model, width: float = 760.0, height: float = 430.0,
                caption: str = "") -> str:
    """Top view (elevation 90 deg) — used as the track/platform layout sheet."""
    return _render_plan(model, width=width, height=height, caption=caption,
                        look=_paper_look("#FFFFFF", 0.20, 0.0))


def render_elevation(model: Model, width: float = 760.0, height: float = 430.0,
                     caption: str = "") -> str:
    """Orthographic elevation; kept next to the plan for drawing pairs."""
    return _render_elevation(model, width=width, height=height,
                             caption=caption,
                             look=_paper_look("#FFFFFF", 0.20, 0.0))


__all__ = ["Camera", "Polygon", "RenderError", "render", "render_plan",
           "render_elevation", "collect", "Look", "OrthoCamera", "TRANSLUCENT"]
