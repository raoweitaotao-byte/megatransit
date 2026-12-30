"""IfcLite: a JSON exchange model following the IFC 4 spatial hierarchy.

A full IFC/STEP writer needs a B-rep kernel; this project instead publishes a
faithful *spatial* model (project → site → building → storey → element) with
quantities, materials and property sets.  It is small, diff-able, and enough for
a downstream viewer, a quantity surveyor or a CI regression test to consume.
"""

from __future__ import annotations

import json

from ..model import materials
from ..model.entity import Model, assembly_tree

SCHEMA = "IfcLite/1.0"


def _storeys(model: Model) -> list[dict[str, object]]:
    levels = model.params.levels
    storeys = [
        {"id": "L0", "name": "站台层", "elevation_mm": levels.platform},
        {"id": "L1", "name": "换乘大厅", "elevation_mm": levels.concourse},
        {"id": "L2", "name": "站厅层", "elevation_mm": levels.mezzanine},
        {"id": "L3", "name": "连廊层", "elevation_mm": levels.sky},
        {"id": "L4", "name": "屋面层", "elevation_mm": levels.roof_eave},
    ]
    counts: dict[str, int] = {}
    for element in model.elements:
        counts[element.level] = counts.get(element.level, 0) + 1
    for storey in storeys:
        storey["element_count"] = counts.get(str(storey["id"]), 0)
    return storeys


def build(model: Model) -> dict[str, object]:
    p = model.params
    elements = []
    for element in model.elements:
        box = element.bbox
        elements.append({
            **element.as_dict(),
            "placement_mm": {
                "x": round(box.center[0], 3),
                "y": round(box.center[1], 3),
                "z": round(box.center[2], 3),
            },
            "material": {
                "key": element.material_key,
                "name_zh": materials.get(element.material_key).name_zh,
                "standard": materials.get(element.material_key).standard,
            },
        })

    assemblies = [{"code": a.code, "name_zh": a.name_zh, "name_en": a.name_en,
                   "depth": d}
                  for d, a in assembly_tree(model)]

    return {
        "schema": SCHEMA,
        "header": {
            "project_code": p.project_code,
            "project_name_zh": p.project_name_zh,
            "project_name_en": p.project_name_en,
            "unit": "mm",
            "model_version": p.fingerprint(),
            "generator": model.metadata.get("generator", "megatransit"),
        },
        "project": {
            "ifc_class": "IfcProject",
            "name": p.project_name_en,
            "site": {
                "ifc_class": "IfcSite",
                "name": "ZJU-TP-01 site",
                "building": {
                    "ifc_class": "IfcBuilding",
                    "name": p.project_name_en,
                    "storeys": _storeys(model),
                    "assemblies": assemblies,
                    "elements": elements,
                },
            },
        },
        "quantities": model.stats(),
        "materials": {
            key: {
                "name_zh": mat.name_zh,
                "name_en": mat.name_en,
                "density_kg_m3": mat.density_kg_m3,
                "gwp_kg_per_kg": mat.gwp_kg_per_kg,
                "standard": mat.standard,
            }
            for key, mat in materials.MATERIALS.items()
        },
    }


def dumps(model: Model, indent: int = 2) -> str:
    return json.dumps(build(model), indent=indent, ensure_ascii=False)


__all__ = ["build", "dumps", "SCHEMA"]
