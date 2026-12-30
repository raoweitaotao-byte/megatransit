"""Model graph: elements, assemblies and the project root.

Hierarchy
---------
``Model`` (the project)
  └── ``Assembly`` (A-01 巨构主体 … A-07 遗产转译)
        └── ``Element`` (one physical component, 1..n solids, exactly one material)

The hierarchy is intentionally IFC-like (``IfcProject → IfcBuildingStorey →
IfcElement``) so that :mod:`megatransit.export.ifclite` can publish a faithful
spatial tree without pulling in a full IFC toolchain.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from ..kernel.solid import Solid
from ..params import ProjectParams
from ..units import Extent, mass_kg, volume_m3
from . import materials as mat_lib


@dataclass
class Element:
    id: str
    name_zh: str
    name_en: str
    ifc_class: str
    level: str
    material_key: str
    solids: list[Solid]
    assembly: str = ""
    tags: tuple[str, ...] = ()
    reference: str = ""
    note: str = ""
    #: TOD 功能分区代码（``zones.ZONE_ORDER``）；空串表示枢纽本体，按材料着色
    zone: str = ""

    def __post_init__(self) -> None:
        if not self.solids:
            raise ValueError(f"{self.id}: element without geometry")
        mat_lib.get(self.material_key)
        if self.zone:
            from .zones import get as zone_get

            zone_get(self.zone)

    @property
    def volume_mm3(self) -> float:
        return sum(s.volume_mm3 for s in self.solids)

    @property
    def volume_m3(self) -> float:
        return volume_m3(self.volume_mm3)

    @property
    def mass_kg(self) -> float:
        return mass_kg(self.volume_mm3, mat_lib.density(self.material_key))

    @property
    def bbox(self) -> Extent:
        box = self.solids[0].bbox
        for solid in self.solids[1:]:
            box = box.union(solid.bbox)
        return box

    def as_dict(self) -> dict[str, object]:
        box = self.bbox
        return {
            "id": self.id,
            "name_zh": self.name_zh,
            "name_en": self.name_en,
            "ifc_class": self.ifc_class,
            "level": self.level,
            "material": self.material_key,
            "assembly": self.assembly,
            "zone": self.zone,
            "solids": len(self.solids),
            "volume_m3": round(self.volume_m3, 4),
            "mass_kg": round(self.mass_kg, 1),
            "bbox": box.as_dict(),
            "tags": list(self.tags),
            "reference": self.reference,
            "note": self.note,
        }


@dataclass
class Assembly:
    code: str
    name_zh: str
    name_en: str
    elements: list[Element] = field(default_factory=list)
    children: list[Assembly] = field(default_factory=list)

    # -- composition -------------------------------------------------------
    def add(self, element: Element) -> Element:
        element.assembly = self.code
        self.elements.append(element)
        return element

    def add_child(self, assembly: Assembly) -> Assembly:
        self.children.append(assembly)
        return assembly

    def walk(self) -> Iterator[Element]:
        yield from self.elements
        for child in self.children:
            yield from child.walk()

    # -- measurement -------------------------------------------------------
    @property
    def volume_m3(self) -> float:
        return sum(e.volume_m3 for e in self.walk())

    @property
    def mass_kg(self) -> float:
        return sum(e.mass_kg for e in self.walk())

    def material_mass(self) -> dict[str, float]:
        acc: dict[str, float] = {}
        for element in self.walk():
            acc[element.material_key] = acc.get(element.material_key, 0.0) + element.mass_kg
        return acc

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "name_zh": self.name_zh,
            "name_en": self.name_en,
            "element_count": len(list(self.walk())),
            "volume_m3": round(self.volume_m3, 3),
            "mass_kg": round(self.mass_kg, 1),
            "elements": [e.as_dict() for e in self.walk()],
        }


class IdFactory:
    """Deterministic, human-readable element numbering."""

    def __init__(self, project_code: str) -> None:
        self.project_code = project_code
        self._counters: dict[str, int] = {}

    def next(self, kind: str) -> str:
        n = self._counters.get(kind, 0) + 1
        self._counters[kind] = n
        return f"{self.project_code}-{kind}-{n:04d}"

    def peek(self, kind: str) -> int:
        return self._counters.get(kind, 0)


@dataclass
class Model:
    params: ProjectParams
    root: Assembly
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)

    # -- aggregate properties ---------------------------------------------
    @property
    def elements(self) -> list[Element]:
        return list(self.root.walk())

    @property
    def element_count(self) -> int:
        return len(self.elements)

    @property
    def solid_count(self) -> int:
        return sum(len(e.solids) for e in self.elements)

    @property
    def bbox(self) -> Extent:
        box = self.elements[0].bbox
        for element in self.elements[1:]:
            box = box.union(element.bbox)
        return box

    @property
    def total_mass_kg(self) -> float:
        return sum(e.mass_kg for e in self.elements)

    def mass_by_material(self) -> dict[str, float]:
        acc: dict[str, float] = {}
        for element in self.elements:
            acc[element.material_key] = acc.get(element.material_key, 0.0) + element.mass_kg
        return dict(sorted(acc.items(), key=lambda kv: -kv[1]))

    def mass_by_zone(self) -> dict[str, float]:
        """Mass per TOD zone; the hub itself is reported under ``""``."""
        acc: dict[str, float] = {}
        for element in self.elements:
            acc[element.zone] = acc.get(element.zone, 0.0) + element.mass_kg
        return dict(sorted(acc.items()))

    def element_count_by_zone(self) -> dict[str, int]:
        acc: dict[str, int] = {}
        for element in self.elements:
            acc[element.zone] = acc.get(element.zone, 0) + 1
        return dict(sorted(acc.items()))

    def volume_by_material(self) -> dict[str, float]:
        acc: dict[str, float] = {}
        for element in self.elements:
            acc[element.material_key] = acc.get(element.material_key, 0.0) + element.volume_m3
        return dict(sorted(acc.items(), key=lambda kv: -kv[1]))

    def elements_by_level(self) -> dict[str, int]:
        acc: dict[str, int] = {}
        for element in self.elements:
            acc[element.level] = acc.get(element.level, 0) + 1
        return dict(sorted(acc.items()))

    def stats(self) -> dict[str, object]:
        box = self.bbox
        return {
            "element_count": self.element_count,
            "solid_count": self.solid_count,
            "assemblies": len(self.root.children) + 1,
            "total_mass_t": round(self.total_mass_kg / 1000.0, 1),
            "volume_by_material_m3": {k: round(v, 2) for k, v in self.volume_by_material().items()},
            "mass_by_material_t": {k: round(v / 1000.0, 1) for k, v in self.mass_by_material().items()},
            "elements_by_level": self.elements_by_level(),
            "elements_by_zone": self.element_count_by_zone(),
            "bbox_mm": box.as_dict(),
            "envelope_m": {
                "length": round(box.dx / 1000.0, 3),
                "width": round(box.dy / 1000.0, 3),
                "height": round(box.dz / 1000.0, 3),
            },
        }

    def assembly(self, code: str) -> Assembly:
        for child in self.root.children:
            if child.code == code:
                return child
        raise KeyError(f"no assembly {code!r}")


def assembly_tree(model: Model) -> Iterable[tuple[int, Assembly]]:
    """Depth-first walk of assemblies with their nesting depth."""

    def visit(node: Assembly, depth: int):
        yield depth, node
        for child in node.children:
            yield from visit(child, depth + 1)

    yield from visit(model.root, 0)


__all__ = ["Element", "Assembly", "Model", "IdFactory", "assembly_tree"]
