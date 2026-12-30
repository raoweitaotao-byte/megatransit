"""Triangulation and mesh interchange (OBJ / STL)."""

from __future__ import annotations

import struct
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ..units import Extent
from .solid import Solid
from .vec import Vec3


@dataclass
class Mesh:
    """Indexed triangle mesh in millimetres."""

    vertices: list[Vec3]
    triangles: list[tuple[int, int, int]]

    @property
    def triangle_count(self) -> int:
        return len(self.triangles)

    @property
    def bbox(self) -> Extent:
        xs = [v.x for v in self.vertices]
        ys = [v.y for v in self.vertices]
        zs = [v.z for v in self.vertices]
        return Extent(min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))

    def normals(self) -> list[Vec3]:
        result: list[Vec3] = []
        for a, b, c in self.triangles:
            va, vb, vc = self.vertices[a], self.vertices[b], self.vertices[c]
            n = (vb - va).cross(vc - va)
            result.append(n.normalized() if n.length > 0 else Vec3(0, 0, 1))
        return result


def triangulate(solid: Solid) -> list[tuple[Vec3, Vec3, Vec3]]:
    """Fan triangulation; valid because every face is guaranteed convex."""
    tris: list[tuple[Vec3, Vec3, Vec3]] = []
    for face in solid.faces:
        root = face[0]
        for i in range(1, len(face) - 1):
            tris.append((root, face[i], face[i + 1]))
    return tris


def mesh_from_solids(solids: Iterable[Solid], weld_digits: int = 3) -> Mesh:
    lookup: dict[tuple[float, float, float], int] = {}
    vertices: list[Vec3] = []
    triangles: list[tuple[int, int, int]] = []
    for solid in solids:
        for tri in triangulate(solid):
            indices: list[int] = []
            for point in tri:
                key = point.rounded(weld_digits)
                idx = lookup.get(key)
                if idx is None:
                    idx = len(vertices)
                    lookup[key] = idx
                    vertices.append(point)
                indices.append(idx)
            if len(set(indices)) == 3:
                triangles.append((indices[0], indices[1], indices[2]))
    return Mesh(vertices, triangles)


def to_obj(mesh: Mesh, name: str = "megatransit",
           material_name: str = "default") -> str:
    lines = [
        "# MEGATRANSIT parametric model — units: millimetres",
        f"# triangles: {mesh.triangle_count}",
        f"mtllib {name}.mtl",
        f"o {name}",
    ]
    for v in mesh.vertices:
        lines.append(f"v {v.x:.3f} {v.y:.3f} {v.z:.3f}")
    lines.append(f"usemtl {material_name}")
    for a, b, c in mesh.triangles:
        lines.append(f"f {a + 1} {b + 1} {c + 1}")
    return "\n".join(lines) + "\n"


def to_obj_grouped(groups: Sequence[tuple[str, str, Mesh]]) -> str:
    """Write one OBJ containing several material groups.

    ``groups`` is a sequence of ``(object_name, material_name, mesh)``.
    """
    lines: list[str] = ["# MEGATRANSIT parametric model — units: millimetres"]
    offset = 1
    body: list[str] = []
    for obj_name, mat_name, mesh in groups:
        body.append(f"o {obj_name}")
        for v in mesh.vertices:
            lines.append(f"v {v.x:.3f} {v.y:.3f} {v.z:.3f}")
        body.append(f"usemtl {mat_name}")
        for a, b, c in mesh.triangles:
            body.append(f"f {a + offset} {b + offset} {c + offset}")
        offset += len(mesh.vertices)
    return "\n".join(lines + body) + "\n"


def mtl_library(materials: Iterable[object], name: str = "megatransit") -> str:
    lines = [f"# MEGATRANSIT material library: {name}"]
    for mat in materials:
        r, g, b = mat.rgb  # type: ignore[attr-defined]
        lines += [
            f"newmtl {mat.key}",  # type: ignore[attr-defined]
            f"Kd {r:.4f} {g:.4f} {b:.4f}",
            "Ka 0.0000 0.0000 0.0000",
            "Ks 0.0800 0.0800 0.0800",
            "Ns 24.0",
            "d 1.0",
            "illum 2",
            "",
        ]
    return "\n".join(lines)


def to_stl_binary(mesh: Mesh, header: str = "MEGATRANSIT") -> bytes:
    normals = mesh.normals()
    out = bytearray()
    out += header.encode("ascii", "replace")[:80].ljust(80, b" ")
    out += struct.pack("<I", mesh.triangle_count)
    for normal, (a, b, c) in zip(normals, mesh.triangles, strict=True):
        out += struct.pack("<3f", normal.x, normal.y, normal.z)
        for idx in (a, b, c):
            v = mesh.vertices[idx]
            out += struct.pack("<3f", v.x, v.y, v.z)
        out += struct.pack("<H", 0)
    return bytes(out)
