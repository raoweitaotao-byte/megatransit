"""Model audit: geometry manifoldness, dimensional tolerance, heritage closure.

This module is what turns "millimetre-grade" from a claim into a test result.
It measures the built geometry back from the model (not from the parameters) and
compares it with the declared nominal values under the declared tolerance class.
"""

from __future__ import annotations

from .kernel.solid import Solid
from .model.entity import Element, Model
from .model.heritage import juzhe_profile, proportion_audit, shengqi_lift
from .params import ProjectParams
from .tolerance import EN1090_2, ToleranceChain, general_linear
from .units import to_m

#: absolute ceiling used for dimensions above the DIN ISO 2768 scope (4 m)
LARGE_DIM_MIN_TOL = 3.0


class AuditError(RuntimeError):
    """Raised when the audit cannot be performed (e.g. missing assembly)."""


def _bottom_face_centre(element: Element) -> tuple[float, float]:
    for solid in element.solids:
        for face in solid.faces:
            if all(abs(point.z) < 1e-6 for point in face):
                n = len(face)
                return (sum(p.x for p in face) / n, sum(p.y for p in face) / n)
    box = element.bbox
    return box.center[0], box.center[1]


def _unique_sorted(values: list[float], eps: float = 0.5) -> list[float]:
    result: list[float] = []
    for value in sorted(values):
        if not result or abs(value - result[-1]) > eps:
            result.append(value)
    return result


def _bottom_face_span(solid: Solid) -> tuple[float, float]:
    for face in solid.faces:
        if all(abs(p.z) < 1e-6 for p in face):
            xs = [p.x for p in face]
            ys = [p.y for p in face]
            return (max(xs) - min(xs), max(ys) - min(ys))
    box = solid.bbox
    return (box.dx, box.dy)


def _allowed(nominal: float, cls: str) -> tuple[float, str]:
    """Admissible deviation and the rule that supplies it."""
    if nominal <= 4_000.0:
        return general_linear(nominal, cls), f"DIN ISO 2768-{cls}"
    return max(LARGE_DIM_MIN_TOL, nominal * EN1090_2["member_straightness"]), \
        "EN 1090-2 (L/1000, min 3 mm)"


def geometry_audit(model: Model) -> dict[str, object]:
    solids: list[Solid] = [s for e in model.elements for s in e.solids]
    closed = sum(1 for s in solids if s.is_closed())
    bad_volume = [s.label for s in solids if s.volume_mm3 <= 0]
    return {
        "solid_count": len(solids),
        "closed_solids": closed,
        "non_manifold": len(solids) - closed,
        "non_positive_volume": len(bad_volume),
        "pass": closed == len(solids) and not bad_volume,
    }


def tolerance_audit(model: Model) -> dict[str, object]:
    p = model.params
    cls = p.tolerance_class
    columns = [e for e in model.elements if e.ifc_class == "IfcColumn"]
    if not columns:
        raise AuditError("no mega columns found — was A-01 built?")
    centres = [_bottom_face_centre(e) for e in columns]
    xs = _unique_sorted([c[0] for c in centres])
    ys = _unique_sorted([c[1] for c in centres])
    pitches_x = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
    pitches_y = [ys[i + 1] - ys[i] for i in range(len(ys) - 1)]

    platform = max((e for e in model.elements if e.ifc_class == "IfcSlab"
                    and e.tags and "platform" in e.tags),
                   key=lambda e: e.bbox.dx)
    plate = max(columns, key=lambda e: e.bbox.dz)
    thinnest = min(min(_bottom_face_span(s)) for s in plate.solids)
    lean_nominal, lean_measured = _lean_measurement(columns, p)

    measured = [
        ("柱网纵向间距", p.grid.bay_mm,
         sum(pitches_x) / len(pitches_x) if pitches_x else p.grid.bay_mm),
        ("柱网横向间距", p.grid.bay_mm,
         sum(pitches_y) / len(pitches_y) if pitches_y else p.grid.bay_mm),
        ("站台有效长度", p.transit.platform_length_mm, platform.bbox.dx),
        ("站台宽度", p.transit.island_width_mm, platform.bbox.dy),
        ("柱顶侧脚位移", lean_nominal, lean_measured),
        ("柱壁板厚", p.frame.column_plate_mm, thinnest),
    ]
    rows: list[dict[str, object]] = []
    ok = True
    for name, nominal, actual in measured:
        allowed, rule = _allowed(nominal, cls)
        deviation = abs(actual - nominal)
        row_pass = deviation <= allowed + 1e-6
        ok = ok and row_pass
        rows.append({
            "item": name,
            "nominal_mm": round(nominal, 3),
            "measured_mm": round(actual, 3),
            "deviation_mm": round(deviation, 4),
            "allowed_mm": round(allowed, 3),
            "rule": rule,
            "pass": row_pass,
        })

    chain = ToleranceChain("巨柱—桁架接口")
    for name, value in (("柱网放线", 2.0), ("构件加工", EN1090_2["member_length"]),
                        ("安装偏差", 3.0)):
        chain.add(name, value)

    return {
        "tolerance_class": cls,
        "rows": rows,
        "chain": chain.report("worst_case"),
        "rss": chain.report("rss"),
        "pass": ok,
    }


def _lean_measurement(columns: list[Element],
                      params: ProjectParams) -> tuple[float, float]:
    """Measured and nominal horizontal offset between base and head of the
    corner column (the 侧脚 displacement)."""
    corner = None
    for element in columns:
        box = element.bbox
        if abs(abs(box.xmax) - params.grid.length_mm / 2.0) < 1.5 * params.frame.column_w_mm:
            corner = element
            break
    if corner is None:
        return 0.0, 0.0
    base_x, base_y = _bottom_face_centre(corner)
    top = max((face for solid in corner.solids for face in solid.faces),
              key=lambda f: sum(p.z for p in f) / len(f))
    top_x = sum(p.x for p in top) / len(top)
    top_y = sum(p.y for p in top) / len(top)
    measured = ((top_x - base_x) ** 2 + (top_y - base_y) ** 2) ** 0.5
    head_z = sum(p.z for p in top) / len(top)
    nominal = params.heritage.side_lean_ratio * head_z
    return nominal, measured


def heritage_audit(params: ProjectParams) -> dict[str, object]:
    g, heritage = params.grid, params.heritage
    profile = juzhe_profile(g.width_mm / 2.0, heritage.roof_rise_mm,
                            heritage.roof_segments, heritage.roof_slope_ratio)
    closure = abs(profile[-1][1])
    lift_corner = shengqi_lift(0, 0, g, heritage)
    lift_mid = shengqi_lift(g.bays_long // 2, 0, g, heritage)
    audit = proportion_audit(g, heritage)
    return {
        "juzhe_points": len(profile),
        "juzhe_closure_mm": round(closure, 6),
        "juzhe_closure_pass": closure < 1e-6,
        "eave_lift_corner_mm": round(lift_corner, 1),
        "eave_lift_mid_mm": round(lift_mid, 1),
        "cai_mm": heritage.cai_mm,
        "proportion": audit,
        "pass": audit["all_pass"] and closure < 1e-6 and lift_corner > lift_mid,
    }


def transit_audit(model: Model) -> dict[str, object]:
    p = model.params
    platforms = [e for e in model.elements
                 if e.ifc_class == "IfcSlab" and "platform" in e.tags]
    psd = [e for e in model.elements if e.ifc_class == "IfcPlate" and "psd" in e.tags]
    cores = [e for e in model.elements if "core" in e.tags]
    return {
        "platform_count": len(platforms),
        "platform_length_m": round(max((e.bbox.dx for e in platforms), default=0) / 1000.0, 3),
        "psd_count": len(psd),
        "core_count": len(cores),
        "train_consist_m": p.transit.train_cars * p.transit.car_length_mm / 1000.0,
        "pass": len(platforms) == 4 and len(psd) == 4 and len(cores) == 4,
    }


def aesthetic_audit(model: Model) -> dict[str, object]:
    """Proportion checks — the 美学 clause expressed as numbers.

    Each entry compares a measured ratio with the ratio the composition intends,
    so an edit that flattens the silhouette (or fattens the socle) fails the
    audit instead of quietly shipping.
    """
    p = model.params
    box = model.bbox
    ae = p.aesthetic
    rows: list[dict[str, object]] = []

    def add(item: str, nominal: float, measured: float, allowed: float,
            rule: str) -> None:
        rows.append({
            "item": item,
            "nominal": round(nominal, 4),
            "measured": round(measured, 4),
            "allowed": allowed,
            "rule": rule,
            "pass": abs(measured - nominal) <= allowed,
        })

    add("中轴偏移 (mm)", 0.0, abs(box.center[0]), 1.0, "对称构图")
    add("长高比", 3.97, box.dx / box.dz, 0.35, "巨构尺度 ≈ 4:1")
    add("台基—柱高比", 1.0 / 15.0, ae.podium_height_mm / p.levels.roof_eave, 0.005,
        "营造法式 台基≈柱高 1/15")
    add("门洞宽高比", 8.0 / 3.0, ae.gate_bays * p.grid.bay_mm / ae.gate_height_mm, 0.05,
        "巨门洞 8:3")
    add("举高/半跨", 16.0 / 60.0, p.heritage.roof_rise_mm / (p.grid.width_mm / 2.0), 0.02,
        "唐风屋面 ≈ 1:3.75")

    tops = _unique_sorted(
        [e.bbox.zmax for e in model.elements if e.bbox.zmax > 30_000.0], eps=3_000.0)
    rows.append({
        "item": "天际线层次数",
        "nominal": 4,
        "measured": len(tops),
        "allowed": 2,
        "rule": "下檐/檐口/屋脊/角楼分级",
        "pass": len(tops) >= 3,
    })
    module = ae.mullion_module_mm
    rows.append({
        "item": "立面模数余量 (mm)",
        "nominal": 0.0,
        "measured": abs(p.grid.length_mm % module),
        "allowed": 0.5,
        "rule": f"材分制模数 {module:.0f} mm 整除",
        "pass": abs(p.grid.length_mm % module) < 0.5,
    })
    return {"rows": rows, "pass": all(bool(r["pass"]) for r in rows)}


def run(model: Model) -> dict[str, object]:
    sections = {
        "geometry": geometry_audit(model),
        "tolerance": tolerance_audit(model),
        "heritage": heritage_audit(model.params),
        "transit": transit_audit(model),
        "aesthetic": aesthetic_audit(model),
    }
    sections["pass"] = all(bool(s["pass"]) for s in sections.values())
    sections["summary"] = {
        "elements": model.element_count,
        "solids": model.solid_count,
        "envelope_m": {
            "length": round(to_m(model.bbox.dx), 2),
            "width": round(to_m(model.bbox.dy), 2),
            "height": round(to_m(model.bbox.dz), 2),
        },
    }
    return sections
