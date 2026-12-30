"""Tolerance framework (DIN ISO 2768-1 / DIN ISO 2768-2 / EN 1090-2).

The project claims "millimetre-grade" control.  That claim is only meaningful
if every nominal dimension is paired with an admissible deviation and a class.
This module is the single source of truth for those deviations.

References
----------
* DIN ISO 2768-1:1989  General tolerances - linear and angular dimensions
* DIN ISO 2768-2:1989  General tolerances - geometrical tolerances
* EN 1090-2:2018       Execution of steel structures - technical requirements
* DIN 18202:2019       Tolerances in building construction
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

#: Tolerance class used when a component does not declare one.
DEFAULT_CLASS = "m"

#: DIN ISO 2768-1 linear deviations: (nominal upper bound in mm, deviation mm).
LINEAR_TABLE: dict[str, tuple[tuple[float, float | None], ...]] = {
    "f": ((3, 0.05), (6, 0.05), (30, 0.10), (120, 0.15), (400, 0.20),
          (1000, 0.30), (2000, 0.50), (4000, None)),
    "m": ((3, 0.10), (6, 0.10), (30, 0.20), (120, 0.30), (400, 0.50),
          (1000, 0.80), (2000, 1.20), (4000, 2.00)),
    "c": ((3, 0.20), (6, 0.30), (30, 0.50), (120, 0.80), (400, 1.20),
          (1000, 2.00), (2000, 3.00), (4000, 4.00)),
    "v": ((3, 0.50), (6, 0.50), (30, 1.00), (120, 1.50), (400, 2.50),
          (1000, 4.00), (2000, 6.00), (4000, 8.00)),
}

#: DIN ISO 2768-1 angular deviations, returned in degrees.
ANGULAR_TABLE: dict[str, float] = {"f": 0.5, "m": 0.5, "c": 1.0, "v": 2.0}

#: EN 1090-2 permitted fabrication deviations used by the shop-drawing layer.
EN1090_2: dict[str, float] = {
    "member_length": 3.0,       # mm, ± on cut length of primary members
    "member_straightness": 0.001,  # L/1000 of member length
    "column_plumbness": 0.0015,    # H/1500 of storey height
    "bolt_hole_pitch": 1.0,     # mm, ± on hole group pitch
    "butt_weld_offset": 1.0,    # mm, ± high-low misalignment
}

#: DIN 18202 table 3, row 3 (non-accessible floor flatness, 4 m straightedge).
DIN_18202_FLOOR: float = 8.0


class ToleranceError(ValueError):
    """Raised when a dimension falls outside its declared tolerance band."""


def general_linear(nominal_mm: float, cls: str = DEFAULT_CLASS) -> float:
    """Return the symmetric DIN ISO 2768-1 deviation for a nominal length."""
    if cls not in LINEAR_TABLE:
        raise ToleranceError(f"unknown tolerance class {cls!r}")
    table = LINEAR_TABLE[cls]
    nominal = abs(float(nominal_mm))
    if nominal < 0.5:
        return table[0][1] or 0.0
    for upper, dev in table:
        if nominal <= upper:
            if dev is None:
                raise ToleranceError(
                    f"class {cls} does not cover nominal {nominal} mm; "
                    "declare an individual tolerance"
                )
            return dev
    raise ToleranceError(f"nominal {nominal} mm exceeds DIN ISO 2768-1 scope")


def general_angular(cls: str = DEFAULT_CLASS) -> float:
    """Angular deviation in degrees for a general tolerance class."""
    if cls not in ANGULAR_TABLE:
        raise ToleranceError(f"unknown tolerance class {cls!r}")
    return ANGULAR_TABLE[cls]


def within(value_mm: float, target_mm: float, cls: str = DEFAULT_CLASS) -> bool:
    """True when ``value_mm`` lies inside the general tolerance band."""
    return abs(float(value_mm) - float(target_mm)) <= general_linear(target_mm, cls)


def assert_within(value_mm: float, target_mm: float, cls: str = DEFAULT_CLASS,
                  label: str = "dimension") -> None:
    dev = general_linear(target_mm, cls)
    if abs(value_mm - target_mm) > dev:
        raise ToleranceError(
            f"{label}: {value_mm:.3f} mm deviates from {target_mm:.3f} mm by "
            f"{abs(value_mm - target_mm):.3f} mm > ±{dev:.3f} mm (DIN ISO 2768-{cls})"
        )


@dataclass
class ToleranceChain:
    """1-D stack-up of independent deviations.

    Two evaluation methods are provided because the steel trade and the
    finishing trade traditionally argue about them: worst case (arithmetic) is
    used for fit-critical interfaces, root-sum-square for statistical chains.
    """

    label: str
    components: list[tuple[str, float]] = field(default_factory=list)

    def add(self, name: str, deviation_mm: float) -> ToleranceChain:
        self.components.append((name, abs(float(deviation_mm))))
        return self

    def worst_case(self) -> float:
        return math.fsum(d for _, d in self.components)

    def rss(self) -> float:
        return math.sqrt(math.fsum(d * d for _, d in self.components))

    def governing(self) -> str:
        if not self.components:
            return ""
        return max(self.components, key=lambda item: item[1])[0]

    def report(self, method: str = "worst_case") -> dict[str, object]:
        total = self.worst_case() if method == "worst_case" else self.rss()
        return {
            "chain": self.label,
            "method": method,
            "components": [{"name": n, "deviation_mm": round(d, 3)} for n, d in self.components],
            "total_mm": round(total, 3),
            "governing": self.governing(),
        }


#: Stack-up of the mega column / transfer truss interface (node N-01).
COLUMN_TRUSS_CHAIN = (
    ToleranceChain("N-01 column head / truss seat")
    .add("column plumbness H/1500", 36_000.0 * EN1090_2["column_plumbness"])
    .add("truss seat machining", 1.0)
    .add("anchor bolt group", EN1090_2["bolt_hole_pitch"])
    .add("cast node shrinkage allowance", 0.6)
)

#: Stack-up of the suspended slab hanger (node N-02).
HANGER_CHAIN = (
    ToleranceChain("N-02 hanger / slab edge")
    .add("rod length cut", EN1090_2["member_length"])
    .add("slab edge setting-out", 2.0)
    .add("bracket fabrication", 1.0)
)
