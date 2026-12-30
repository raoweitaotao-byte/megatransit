"""Boundary-representation solids: convex planar faces, outward CCW winding.

A :class:`Solid` is a closed shell of planar, convex polygons.  Every
constructor in this module guarantees:

* outward orientation (positive volume by the divergence theorem),
* planarity of each face within :data:`PLANARITY_TOL_MM`,
* exact edge-manifold closure (each undirected edge shared by exactly 2 faces).

Those three invariants are asserted by the test-suite for the whole model, which
is what allows the project to claim a checked, watertight exchange model.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from ..units import Extent
from .profile import Loop, ProfileError
from .vec import ORIGIN, UNIT_Z, Frame, Vec3, polygon_area_2d

#: Faces deviating from a plane by more than this are rejected (mm).
PLANARITY_TOL_MM = 1.0e-3
#: Relative tolerance for duplicate vertex keys (mm).
WELD_TOL_MM = 1.0e-3

Face = list[Vec3]


class SolidError(ValueError):
    """Raised when a solid violates the manifold invariants."""


def _face_normal(points: Sequence[Vec3]) -> Vec3:
    """Newell normal (robust for near-degenerate polygons)."""
    nx = ny = nz = 0.0
    n = len(points)
    for i in range(n):
        a = points[i]
        b = points[(i + 1) % n]
        nx += (a.y - b.y) * (a.z + b.z)
        ny += (a.z - b.z) * (a.x + b.x)
        nz += (a.x - b.x) * (a.y + b.y)
    return Vec3(nx, ny, nz)


def _signed_volume(faces: Sequence[Face]) -> float:
    total = 0.0
    for face in faces:
        a = face[0]
        for i in range(1, len(face) - 1):
            b, c = face[i], face[i + 1]
            total += a.dot(b.cross(c))
    return total / 6.0


@dataclass
class Solid:
    faces: list[Face]
    label: str = ""
    meta: dict[str, object] = field(default_factory=dict)

    # -- validation --------------------------------------------------------
    def __post_init__(self) -> None:
        if len(self.faces) < 4:
            raise SolidError(f"{self.label or 'solid'}: needs >= 4 faces")
        for index, face in enumerate(self.faces):
            if len(face) < 3:
                raise SolidError(f"{self.label}: face {index} has < 3 vertices")
            self._check_planar(face, index)
        if self.volume_mm3 <= 0:
            raise SolidError(
                f"{self.label or 'solid'}: non-positive volume "
                f"({self.volume_mm3:.3f} mm3) — winding is inverted"
            )

    def _check_planar(self, face: Face, index: int) -> None:
        normal = _face_normal(face)
        if normal.length < 1e-9:
            raise SolidError(f"{self.label}: face {index} is degenerate")
        unit = normal.normalized()
        base = face[0]
        for point in face[1:]:
            dist = abs((point - base).dot(unit))
            if dist > PLANARITY_TOL_MM:
                raise SolidError(
                    f"{self.label}: face {index} is not planar "
                    f"({dist:.4f} mm deviation > {PLANARITY_TOL_MM} mm)"
                )

    # -- measurement -------------------------------------------------------
    @property
    def volume_mm3(self) -> float:
        """Signed volume; positive when all faces are wound outwards."""
        return _signed_volume(self.faces)

    @property
    def surface_area_mm2(self) -> float:
        total = 0.0
        for face in self.faces:
            a = face[0]
            for i in range(1, len(face) - 1):
                b, c = face[i], face[i + 1]
                total += (b - a).cross(c - a).length / 2.0
        return total

    @property
    def bbox(self) -> Extent:
        xs = [p.x for f in self.faces for p in f]
        ys = [p.y for f in self.faces for p in f]
        zs = [p.z for f in self.faces for p in f]
        return Extent(min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))

    @property
    def centroid(self) -> Vec3:
        box = self.bbox
        return Vec3(*box.center)

    def is_closed(self) -> bool:
        edges: dict[tuple[tuple[int, int, int], tuple[int, int, int]], int] = {}
        for face in self.faces:
            keys = [p.rounded(3) for p in face]
            for i in range(len(keys)):
                a, b = keys[i], keys[(i + 1) % len(keys)]
                edge = (a, b) if a <= b else (b, a)
                edges[edge] = edges.get(edge, 0) + 1
        return all(count == 2 for count in edges.values())

    # -- transforms --------------------------------------------------------
    def map(self, fn) -> Solid:
        return Solid([[fn(p) for p in face] for face in self.faces],
                     self.label, dict(self.meta))

    def translated(self, dx: float, dy: float, dz: float) -> Solid:
        offset = Vec3(dx, dy, dz)
        return self.map(lambda p: p + offset)

    def rotated_z(self, angle_deg: float, centre: Vec3 | None = None) -> Solid:
        return self.map(lambda p: p.rotated_z(angle_deg, centre))

    def reversed(self) -> Solid:
        """Invert the shell orientation (inspection / test helper).

        The result deliberately bypasses the positive-volume invariant, so it is
        built with a plain :class:`Solid` shell replacement.
        """
        clone = Solid.__new__(Solid)
        clone.faces = [list(reversed(face)) for face in self.faces]
        clone.label = self.label + ":rev"
        clone.meta = dict(self.meta)
        return clone

    def __repr__(self) -> str:  # pragma: no cover
        box = self.bbox
        return (f"Solid({self.label!r}, faces={len(self.faces)}, "
                f"V={self.volume_mm3 / 1e9:.3f} m3, "
                f"size={box.dx:.0f}x{box.dy:.0f}x{box.dz:.0f})")


# ---------------------------------------------------------------------------
# constructors
# ---------------------------------------------------------------------------
def solid_from_loops(loop: Loop, z0: float, z1: float,
                     label: str = "prism") -> Solid:
    """Extrude a convex CCW loop between two horizontal planes."""
    from .profile import validate_loop

    if z1 <= z0:
        raise SolidError(f"{label}: z1 must exceed z0")
    validate_loop(loop, label)
    top = [(x, y, z1) for x, y in loop]
    bottom = [(x, y, z0) for x, y in loop]
    faces: list[Face] = [
        [Vec3(*p) for p in top],
        [Vec3(*p) for p in reversed(bottom)],
    ]
    n = len(loop)
    for i in range(n):
        j = (i + 1) % n
        faces.append([
            Vec3(loop[i][0], loop[i][1], z0),
            Vec3(loop[j][0], loop[j][1], z0),
            Vec3(loop[j][0], loop[j][1], z1),
            Vec3(loop[i][0], loop[i][1], z1),
        ])
    return Solid(faces, label)


def box(x0: float, y0: float, z0: float,
        dx: float, dy: float, dz: float, label: str = "box") -> Solid:
    if dx <= 0 or dy <= 0 or dz <= 0:
        raise SolidError(f"{label}: box extents must be positive")
    loop: Loop = [(x0, y0), (x0 + dx, y0), (x0 + dx, y0 + dy), (x0, y0 + dy)]
    return solid_from_loops(loop, z0, z0 + dz, label)


def box_centre(cx: float, cy: float, cz: float,
               dx: float, dy: float, dz: float, label: str = "box") -> Solid:
    return box(cx - dx / 2.0, cy - dy / 2.0, cz - dz / 2.0, dx, dy, dz, label)


def solid_along(loop: Loop, origin: Vec3, direction: Vec3,
                length: float, up: Vec3 | None = None,
                label: str = "sweep") -> Solid:
    """Extrude a loop along an arbitrary axis (beams, braces, hangers)."""
    if length <= 0:
        raise SolidError(f"{label}: length must be positive")
    from .profile import validate_loop

    validate_loop(loop, label)
    frame = Frame.from_axis(origin, direction, up)
    if polygon_area_2d(loop) < 0:
        loop = list(reversed(loop))
    top = [frame.point(x, y, length) for x, y in loop]
    bottom = [frame.point(x, y, 0.0) for x, y in loop]
    faces: list[Face] = [
        [Vec3.of(p) for p in top],
        [Vec3.of(p) for p in reversed(bottom)],
    ]
    n = len(loop)
    for i in range(n):
        j = (i + 1) % n
        faces.append([
            Vec3.of(bottom[i]), Vec3.of(bottom[j]),
            Vec3.of(top[j]), Vec3.of(top[i]),
        ])
    return Solid(faces, label)


def beam(p0: Vec3, p1: Vec3, width: float, depth: float,
         up: Vec3 | None = None, label: str = "beam") -> Solid:
    from .profile import rect as rect_profile

    axis = p1 - p0
    length = axis.length
    if length < 1e-6:
        raise SolidError(f"{label}: zero-length beam")
    prof = rect_profile(width, depth)
    return solid_along(prof, p0, axis, length, up or UNIT_Z, label)


def built_up_member(p0: Vec3, p1: Vec3, width: float, depth: float,
                    plate: float, up: Vec3 | None = None,
                    label: str = "member") -> list[Solid]:
    """Welded box member: four plates swept along the member axis.

    Used for every primary chord and ring beam, so that the reported steel mass
    is the real plate mass rather than the mass of a solid billet of the same
    outer dimensions.
    """
    from .profile import built_up_box as box_profiles

    axis = p1 - p0
    length = axis.length
    if length < 1e-6:
        raise SolidError(f"{label}: zero-length member")
    loops = box_profiles(width, depth, plate)
    return [
        solid_along(loop, p0, axis, length, up or UNIT_Z, f"{label}-p{i}")
        for i, loop in enumerate(loops)
    ]


def cylinder(base: Vec3, height: float, radius: float,
             segments: int = 16, label: str = "cylinder") -> Solid:
    from .profile import circle

    loops = circle(radius, segments)
    return solid_from_loops(loops, base.z, base.z + height, label)


def hexahedron(bottom: Sequence[Vec3], top: Sequence[Vec3],
               label: str = "hexa", auto_orient: bool = True) -> Solid:
    """Generalised prism defined by two matching quads (leaning columns, ramps).

    ``bottom`` and ``top`` must both be convex and counter-clockwise seen from
    +Z; corresponding vertices must be ordered the same way.  With
    ``auto_orient`` the shell is flipped if the resulting volume is negative,
    which makes the constructor safe for arbitrarily oriented surfaces (roof
    cassettes, inclined escalators).
    """
    if len(bottom) != 4 or len(top) != 4:
        raise SolidError(f"{label}: hexahedron needs 4 + 4 vertices")
    b = [Vec3.of(p) for p in bottom]
    t = [Vec3.of(p) for p in top]
    faces: list[Face] = [
        list(reversed(b)),   # bottom, normal -Z
        list(t),             # top, normal +Z
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append([b[i], b[j], t[j], t[i]])
    if auto_orient and _signed_volume(faces) < 0:
        faces = [list(reversed(face)) for face in faces]
    return Solid(faces, label)


def rectangle_quad(cx: float, cy: float, dx: float, dy: float,
                   z: float) -> list[Vec3]:
    hw, hh = dx / 2.0, dy / 2.0
    return [
        Vec3(cx - hw, cy - hh, z),
        Vec3(cx + hw, cy - hh, z),
        Vec3(cx + hw, cy + hh, z),
        Vec3(cx - hw, cy + hh, z),
    ]


def merge_bbox(solids: Iterable[Solid]) -> Extent | None:
    result: Extent | None = None
    for solid in solids:
        result = solid.bbox if result is None else result.union(solid.bbox)
    return result


def shell_thickness_from(faces: int, volume: float, area: float) -> float:
    """Mean wall thickness estimate, used for the plate-weight sanity check."""
    if area <= 0:
        raise SolidError("cannot estimate thickness of a zero-area shell")
    return 2.0 * volume / area


__all__ = [
    "Solid",
    "SolidError",
    "PLANARITY_TOL_MM",
    "solid_from_loops",
    "box",
    "box_centre",
    "solid_along",
    "beam",
    "cylinder",
    "hexahedron",
    "rectangle_quad",
    "merge_bbox",
    "ProfileError",
    "ORIGIN",
]
