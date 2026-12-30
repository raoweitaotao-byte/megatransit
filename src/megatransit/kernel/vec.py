"""Minimal 3-D vector / affine transform algebra (pure Python, no numpy)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Vec3:
    x: float
    y: float
    z: float

    # -- construction ------------------------------------------------------
    @staticmethod
    def of(value: Sequence[float] | Vec3) -> Vec3:
        if isinstance(value, Vec3):
            return value
        x, y, z = value
        return Vec3(float(x), float(y), float(z))

    # -- arithmetic --------------------------------------------------------
    def __add__(self, other: Vec3) -> Vec3:
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: Vec3) -> Vec3:
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, k: float) -> Vec3:
        return Vec3(self.x * k, self.y * k, self.z * k)

    __rmul__ = __mul__

    def __truediv__(self, k: float) -> Vec3:
        if k == 0:
            raise ZeroDivisionError("Vec3 division by zero")
        return Vec3(self.x / k, self.y / k, self.z / k)

    def __neg__(self) -> Vec3:
        return Vec3(-self.x, -self.y, -self.z)

    # -- products ----------------------------------------------------------
    def dot(self, other: Vec3) -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other: Vec3) -> Vec3:
        return Vec3(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x,
        )

    @property
    def length(self) -> float:
        return math.sqrt(self.dot(self))

    def normalized(self, eps: float = 1e-12) -> Vec3:
        n = self.length
        if n < eps:
            raise ValueError("cannot normalise a zero-length vector")
        return Vec3(self.x / n, self.y / n, self.z / n)

    def is_parallel(self, other: Vec3, tol: float = 1e-9) -> bool:
        return self.cross(other).length <= tol * max(self.length * other.length, 1.0)

    # -- transforms --------------------------------------------------------
    def translated(self, offset: Vec3) -> Vec3:
        return self + offset

    def rotated_z(self, angle_deg: float, centre: Vec3 | None = None) -> Vec3:
        a = math.radians(angle_deg)
        c, s = math.cos(a), math.sin(a)
        ox, oy = (0.0, 0.0) if centre is None else (centre.x, centre.y)
        px, py = self.x - ox, self.y - oy
        return Vec3(ox + px * c - py * s, oy + px * s + py * c, self.z)

    def lerp(self, other: Vec3, t: float) -> Vec3:
        return Vec3(
            self.x + (other.x - self.x) * t,
            self.y + (other.y - self.y) * t,
            self.z + (other.z - self.z) * t,
        )

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    def rounded(self, digits: int = 3) -> tuple[float, float, float]:
        return (round(self.x, digits), round(self.y, digits), round(self.z, digits))

    def __iter__(self):
        yield self.x
        yield self.y
        yield self.z

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"Vec3({self.x:.3f}, {self.y:.3f}, {self.z:.3f})"


ORIGIN = Vec3(0.0, 0.0, 0.0)
UNIT_X = Vec3(1.0, 0.0, 0.0)
UNIT_Y = Vec3(0.0, 1.0, 0.0)
UNIT_Z = Vec3(0.0, 0.0, 1.0)


@dataclass(frozen=True, slots=True)
class Frame:
    """Right-handed orthonormal frame; local (u, v, w) -> world."""

    origin: Vec3
    u: Vec3
    v: Vec3
    w: Vec3

    @staticmethod
    def from_axis(origin: Vec3, direction: Vec3,
                  up_hint: Vec3 | None = None) -> Frame:
        w = direction.normalized()
        up = up_hint if up_hint is not None else (
            UNIT_Z if abs(w.z) < 0.9 else UNIT_X
        )
        if w.is_parallel(up):
            up = UNIT_X if abs(w.x) < 0.9 else UNIT_Y
        u = up.cross(w).normalized()
        v = w.cross(u).normalized()
        return Frame(origin, u, v, w)

    def point(self, x: float, y: float, z: float = 0.0) -> Vec3:
        return self.origin + self.u * x + self.v * y + self.w * z


def polygon_area_2d(points: Iterable[tuple[float, float]]) -> float:
    """Signed area of a 2-D polygon (CCW positive)."""
    pts = list(points)
    acc = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return acc / 2.0


def is_convex_ccw(points: Sequence[tuple[float, float]], tol: float = 1e-7) -> bool:
    n = len(points)
    if n < 3:
        return False
    sign = 0
    for i in range(n):
        ax, ay = points[i]
        bx, by = points[(i + 1) % n]
        cx, cy = points[(i + 2) % n]
        cross = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if abs(cross) <= tol:
            continue
        if sign == 0:
            sign = 1 if cross > 0 else -1
        elif (cross > 0) != (sign > 0):
            return False
    return sign > 0
