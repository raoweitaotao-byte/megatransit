"""Dimensional system of the MEGATRANSIT kernel.

Design rule
-----------
Every length stored anywhere in this project is an IEEE-754 float expressed in
**millimetres**.  There is no implicit unit conversion inside the geometry
kernel: this removes the single most common failure mode of architectural
automation (mixed m / mm models) and matches the German drawing practice of
DIN 6771 / ISO 5457, where model space is authored in mm.

Derived quantities follow SI (m2, m3, kg, W) and are converted at the boundary
of the analysis modules only.
"""

from __future__ import annotations

from dataclasses import dataclass

BASE_LENGTH_UNIT = "mm"

#: millimetre -> metre
MM_PER_M = 1000.0
#: millimetre -> centimetre
MM_PER_CM = 10.0


class UnitError(ValueError):
    """Raised when a quantity is dimensionally inconsistent."""


def mm(value: float) -> float:
    """Declare a length in millimetres (identity, for readability)."""
    return float(value)


def m(value: float) -> float:
    """Convert metres to the internal millimetre base."""
    return float(value) * MM_PER_M


def cm(value: float) -> float:
    """Convert centimetres to the internal millimetre base."""
    return float(value) * MM_PER_CM


def to_m(value_mm: float) -> float:
    """Internal millimetre value -> metres (analysis boundary)."""
    return float(value_mm) / MM_PER_M


def area_m2(loop_mm: list[tuple[float, float]]) -> float:
    """Shoelace area of a planar loop given in mm, returned in m2."""
    acc = 0.0
    n = len(loop_mm)
    for i in range(n):
        x1, y1 = loop_mm[i]
        x2, y2 = loop_mm[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return abs(acc) / 2.0 / (MM_PER_M**2)


def volume_m3(volume_mm3: float) -> float:
    return float(volume_mm3) / (MM_PER_M**3)


def mass_kg(volume_mm3: float, density_kg_m3: float) -> float:
    """Mass of a solid of ``volume_mm3`` with a material density in kg/m3."""
    if density_kg_m3 <= 0:
        raise UnitError(f"density must be positive, got {density_kg_m3}")
    return volume_m3(volume_mm3) * density_kg_m3


def fmt(value_mm: float, digits: int = 1) -> str:
    """Human readable millimetre string used by the drawing/report layer."""
    return f"{value_mm:,.{digits}f} mm"


def fmt_m(value_mm: float, digits: int = 3) -> str:
    return f"{to_m(value_mm):,.{digits}f} m"


@dataclass(frozen=True)
class Extent:
    """Axis aligned bounding box in model space (mm)."""

    xmin: float
    ymin: float
    zmin: float
    xmax: float
    ymax: float
    zmax: float

    @property
    def dx(self) -> float:
        return self.xmax - self.xmin

    @property
    def dy(self) -> float:
        return self.ymax - self.ymin

    @property
    def dz(self) -> float:
        return self.zmax - self.zmin

    @property
    def center(self) -> tuple[float, float, float]:
        return (
            (self.xmin + self.xmax) / 2.0,
            (self.ymin + self.ymax) / 2.0,
            (self.zmin + self.zmax) / 2.0,
        )

    def union(self, other: Extent) -> Extent:
        return Extent(
            min(self.xmin, other.xmin),
            min(self.ymin, other.ymin),
            min(self.zmin, other.zmin),
            max(self.xmax, other.xmax),
            max(self.ymax, other.ymax),
            max(self.zmax, other.zmax),
        )

    def as_dict(self) -> dict[str, float]:
        return {
            "xmin": round(self.xmin, 3),
            "ymin": round(self.ymin, 3),
            "zmin": round(self.zmin, 3),
            "xmax": round(self.xmax, 3),
            "ymax": round(self.ymax, 3),
            "zmax": round(self.zmax, 3),
        }
