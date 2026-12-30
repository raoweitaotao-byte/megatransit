"""Planar profiles (convex, counter-clockwise) used as extrusion seeds.

The kernel deliberately restricts profiles to **convex CCW loops**.  Hollow
sections (steel box columns, rails, mullions) are therefore modelled as built-up
plate assemblies rather than as faces-with-holes: this keeps triangulation
exact, keeps volumes analytically checkable, and mirrors how a steel box column
is actually fabricated (four plates, four full-penetration welds).
"""

from __future__ import annotations

import math

from .vec import is_convex_ccw, polygon_area_2d

Loop = list[tuple[float, float]]


class ProfileError(ValueError):
    """Raised when a profile is degenerate, non-convex or clockwise."""


def _validate(loop: Loop, name: str = "profile") -> Loop:
    if len(loop) < 3:
        raise ProfileError(f"{name}: needs at least 3 vertices, got {len(loop)}")
    if abs(polygon_area_2d(loop)) <= 1e-6:
        raise ProfileError(f"{name}: zero area")
    if not is_convex_ccw(loop):
        raise ProfileError(
            f"{name}: the kernel accepts convex CCW loops only "
            f"(area sign {polygon_area_2d(loop):+.3f})"
        )
    return loop


def validate_loop(loop: Loop, name: str = "profile") -> Loop:
    """Public entry point used by the solid constructors."""
    return _validate(loop, name)


def rect(width: float, height: float,
         cx: float = 0.0, cy: float = 0.0) -> Loop:
    """Axis aligned rectangle centred on (cx, cy), CCW."""
    if width <= 0 or height <= 0:
        raise ProfileError("rect: width and height must be positive")
    hw, hh = width / 2.0, height / 2.0
    return _validate([
        (cx - hw, cy - hh),
        (cx + hw, cy - hh),
        (cx + hw, cy + hh),
        (cx - hw, cy + hh),
    ], "rect")


def square(size: float, cx: float = 0.0, cy: float = 0.0) -> Loop:
    return rect(size, size, cx, cy)


def chamfered_rect(width: float, height: float, chamfer: float,
                   cx: float = 0.0, cy: float = 0.0) -> Loop:
    """Rectangle with 45 degree corners — the shop-drawing default for castings."""
    if chamfer <= 0 or chamfer * 2 >= min(width, height):
        raise ProfileError("chamfered_rect: chamfer out of range")
    hw, hh = width / 2.0, height / 2.0
    c = chamfer
    return _validate([
        (cx - hw + c, cy - hh),
        (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c),
        (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh),
        (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c),
        (cx - hw, cy - hh + c),
    ], "chamfered_rect")


def regular_polygon(sides: int, circumradius: float,
                    cx: float = 0.0, cy: float = 0.0,
                    rotation_deg: float = 0.0) -> Loop:
    if sides < 3:
        raise ProfileError("regular_polygon: sides must be >= 3")
    if circumradius <= 0:
        raise ProfileError("regular_polygon: radius must be positive")
    pts: Loop = []
    for i in range(sides):
        a = math.radians(rotation_deg) + 2.0 * math.pi * i / sides
        pts.append((cx + circumradius * math.cos(a), cy + circumradius * math.sin(a)))
    return _validate(pts, "regular_polygon")


def circle(radius: float, segments: int = 24,
           cx: float = 0.0, cy: float = 0.0) -> Loop:
    """Faceted circle; deviation from the true arc stays below 1/100 mm for
    the radii used here (r <= 500 mm, 24 segments -> sagitta 0.43 mm)."""
    return regular_polygon(segments, radius, cx, cy)


def built_up_box(width: float, height: float, plate: float,
                 cx: float = 0.0, cy: float = 0.0) -> list[Loop]:
    """Four plates forming a welded box section (outer dims width x height)."""
    if plate * 2 >= min(width, height):
        raise ProfileError("built_up_box: plate too thick for the outer size")
    hw, hh = width / 2.0, height / 2.0
    inner_h = height - 2 * plate
    return [
        rect(width, plate, cx, cy - hh + plate / 2.0),          # bottom flange
        rect(width, plate, cx, cy + hh - plate / 2.0),          # top flange
        rect(plate, inner_h, cx - hw + plate / 2.0, cy),        # web -u
        rect(plate, inner_h, cx + hw - plate / 2.0, cy),        # web +u
    ]


def i_section(depth: float, flange_w: float, web_t: float, flange_t: float,
              cx: float = 0.0, cy: float = 0.0) -> list[Loop]:
    """Three rectangles approximating a rolled I/H section (web + 2 flanges)."""
    if web_t >= flange_w or flange_t * 2 >= depth:
        raise ProfileError("i_section: inconsistent proportions")
    return [
        rect(web_t, depth - 2 * flange_t, cx, cy),
        rect(flange_w, flange_t, cx, cy - depth / 2.0 + flange_t / 2.0),
        rect(flange_w, flange_t, cx, cy + depth / 2.0 - flange_t / 2.0),
    ]


def profile_area_mm2(loop: Loop) -> float:
    return abs(polygon_area_2d(loop))


def profile_bbox(loop: Loop) -> tuple[float, float, float, float]:
    xs = [p[0] for p in loop]
    ys = [p[1] for p in loop]
    return min(xs), min(ys), max(xs), max(ys)
