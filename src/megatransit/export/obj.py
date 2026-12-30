"""Mesh export: OBJ + MTL (grouped by material) and binary STL."""

from __future__ import annotations

from ..kernel.mesh import Mesh, mesh_from_solids, mtl_library, to_obj_grouped, to_stl_binary
from ..model import materials
from ..model.entity import Model


def grouped_meshes(model: Model) -> list[tuple[str, str, Mesh]]:
    """One mesh per material — keeps the OBJ readable in any viewer."""
    buckets: dict[str, list] = {}
    for element in model.elements:
        buckets.setdefault(element.material_key, []).extend(element.solids)
    groups: list[tuple[str, str, Mesh]] = []
    for material_key in sorted(buckets):
        groups.append((f"MT_{material_key}", material_key,
                       mesh_from_solids(buckets[material_key])))
    return groups


def write_obj(model: Model, name: str = "megatransit") -> tuple[str, str]:
    groups = grouped_meshes(model)
    body = to_obj_grouped(groups)
    obj = f"# units: millimetres\nmtllib {name}.mtl\n{body}"
    used = {g[1] for g in groups}
    mtl = mtl_library([materials.get(k) for k in sorted(used)], name)
    return obj, mtl


def write_stl(model: Model) -> bytes:
    solids = [s for element in model.elements for s in element.solids]
    mesh = mesh_from_solids(solids)
    return to_stl_binary(mesh, header=f"MEGATRANSIT {model.params.project_code}")


def mesh_stats(model: Model) -> dict[str, int]:
    solids = [s for element in model.elements for s in element.solids]
    mesh = mesh_from_solids(solids)
    return {"vertices": len(mesh.vertices), "triangles": mesh.triangle_count}


__all__ = ["write_obj", "write_stl", "grouped_meshes", "mesh_stats"]
