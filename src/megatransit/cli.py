"""Command line interface.

    megatransit build  --out build   # model + drawings + analysis + report
    megatransit verify --json        # model audit (tolerance / manifoldness)
    megatransit params --out file    # dump the resolved parameter set

Exit codes: 0 = audit clean, 1 = audit failed, 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

from . import __version__, interstellar, sim, verify
from .analysis import overall_pass, run_all
from .detail.node_atlas import build_atlas
from .export import ifclite, obj, render3d, simsvg
from .export.dxf import sheet_to_dxf
from .kernel.vec import Vec3
from .model.scene import build_model
from .params import load_params
from .report import html as html_report


def _write(path: pathlib.Path, data: str | bytes) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
        return len(data)
    path.write_text(data, encoding="utf-8")
    return len(data.encode("utf-8"))


def _summary(model, results, audit) -> dict[str, object]:
    return {
        "project": model.params.project_name_zh,
        "project_code": model.params.project_code,
        "fingerprint": model.params.fingerprint(),
        "unit": "mm",
        "tolerance_class": model.params.tolerance_class,
        "stats": model.stats(),
        "audit_pass": audit["pass"],
        "analysis_pass": overall_pass(results),
        "structure_max_utilisation": results["structure"]["utilisation_max"],
        "transit_max_utilisation": results["transit"]["utilisation_max"],
        "carbon_kg_m2": results["carbon"]["intensity_kg_m2"],
        "tod_index": results["tod"]["index"],
        "sim_throughput_vph": results["simulation"]["kpis"]["throughput_vph"],
        "sim_mean_delay_s": results["simulation"]["kpis"]["mean_delay_s"],
        "files": {},
    }


def cmd_build(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    params = load_params(args.config)
    out = pathlib.Path(args.out)
    model = build_model(params)
    sim_result = sim.run(params)
    results = run_all(params, model, sim_result.payload)
    audit = verify.run(model)
    summary = _summary(model, results, audit)

    sizes: dict[str, int] = {}

    # -- geometry / exchange ------------------------------------------------
    obj_text, mtl_text = obj.write_obj(model, "megatransit")
    sizes["model/megatransit.obj"] = _write(out / "model" / "megatransit.obj", obj_text)
    sizes["model/megatransit.mtl"] = _write(out / "model" / "megatransit.mtl", mtl_text)
    sizes["model/megatransit.stl"] = _write(out / "model" / "megatransit.stl",
                                            obj.write_stl(model))
    sizes["model/model.ifclite.json"] = _write(
        out / "model" / "model.ifclite.json", ifclite.dumps(model))

    # -- analysis -----------------------------------------------------------
    for key, payload in results.items():
        sizes[f"analysis/{key}.json"] = _write(
            out / "analysis" / f"{key}.json",
            json.dumps(payload, indent=2, ensure_ascii=False))
    sizes["analysis/verify.json"] = _write(
        out / "analysis" / "verify.json",
        json.dumps(audit, indent=2, ensure_ascii=False))
    sizes["model/parameters.json"] = _write(
        out / "model" / "parameters.json", params.to_json())

    # -- drawings -----------------------------------------------------------
    for sheet in build_atlas(params).sheets:
        sizes[f"drawings/{sheet.drawing_no}.dxf"] = _write(
            out / "drawings" / f"{sheet.drawing_no}.dxf", sheet_to_dxf(sheet))
        sizes[f"drawings/{sheet.drawing_no}.svg"] = _write(
            out / "drawings" / f"{sheet.drawing_no}.svg", sheet.to_svg())

    if not args.no_render:
        views = {
            "hero": render3d.render_hero(
                model, caption="MEGATRANSIT — 人视透视 / approach perspective"),
            "aerial": render3d.render_aerial(
                model, caption="MEGATRANSIT — 鸟瞰 / aerial"),
            "explode": render3d.render_explode(
                model, caption="MEGATRANSIT — 分层爆炸 / exploded storeys"),
            "plan": render3d.render_plan(
                model, caption="MEGATRANSIT — 站台层平面 / platform plan"),
            "elevation": render3d.render_elevation(
                model, caption="MEGATRANSIT — 正立面 / elevation"),
            "tod": render3d.render_tod(
                model, caption="MEGATRANSIT — TOD 街区（毛坯/轻量）/ district"),
            "zoneplan": render3d.render_zone_plan(
                model, caption="MEGATRANSIT — 功能分区 / zoning plan"),
            "scene": render3d.render_tod(
                model, width=900.0, height=520.0,
                caption="MEGATRANSIT — 站前场景（行人/车辆/动物）"),
            "sim-plan": simsvg.render_animation(
                params, sim_result.tracks,
                caption=f"MEGATRANSIT · 动态仿真种子 {params.sim.seed}"),
            "sim-frames": simsvg.render_frames(
                params, sim_result.tracks,
                caption="t = 0 / 60 / 120 / 178 s"),
        }
        half = model.bbox.dz * 0.5
        views["detail"] = render3d.render_detail(
            model, Vec3(0.0, model.bbox.dy * 0.5, half), 14_000.0,
            caption="MEGATRANSIT — 檐下与角部细部 / eave detail")
        for name, svg in views.items():
            sizes[f"drawings/{name}.svg"] = _write(
                out / "drawings" / f"{name}.svg", svg)
        # 兼容旧链接：axon.svg 仍指向人视图
        sizes["drawings/axon.svg"] = _write(out / "drawings" / "axon.svg",
                                            views["hero"])

    # -- report -------------------------------------------------------------
    sizes["report/index.html"] = _write(
        out / "report" / "index.html", html_report.render(model, results))

    # -- 2225 concept -------------------------------------------------------
    concept = interstellar.evaluate()
    sizes["concept/interstellar.json"] = _write(
        out / "concept" / "interstellar.json",
        json.dumps({"kpis": concept.kpis, "checks": concept.checks,
                    "flights": concept.flights, "params": concept.params,
                    "pass": concept.passed}, indent=2, ensure_ascii=False))
    sizes["concept/index.html"] = _write(
        out / "concept" / "index.html", interstellar.render_page(result=concept))

    # -- manifest -----------------------------------------------------------
    summary["files"] = dict(sorted(sizes.items()))
    summary["elapsed_s"] = round(time.perf_counter() - started, 2)
    summary["versions"] = {"megatransit": __version__, "python": sys.version.split()[0]}
    _write(out / "manifest.json", json.dumps(summary, indent=2, ensure_ascii=False))

    print(f"MEGATRANSIT {__version__} · {params.project_code} · "
          f"fingerprint {params.fingerprint()}")
    print(f"  elements {model.element_count:,} / solids {model.solid_count:,} / "
          f"mass {model.total_mass_kg / 1000:,.0f} t")
    print(f"  audit: {'PASS' if audit['pass'] else 'FAIL'} · "
          f"analysis: {'PASS' if summary['analysis_pass'] else 'FAIL'} · "
          f"carbon {results['carbon']['intensity_kg_m2']:,.0f} kgCO2e/m2")
    print(f"  output: {out.resolve()}  ({sum(sizes.values()) / 1e6:.2f} MB, "
          f"{summary['elapsed_s']}s)")

    ok = bool(audit["pass"]) and (summary["analysis_pass"] or not args.strict)
    return 0 if ok else 1


def cmd_verify(args: argparse.Namespace) -> int:
    params = load_params(args.config)
    model = build_model(params)
    audit = verify.run(model)
    if args.json:
        print(json.dumps(audit, indent=2, ensure_ascii=False))
    else:
        print(f"geometry : {audit['geometry']['closed_solids']}/"
              f"{audit['geometry']['solid_count']} closed, "
              f"non-manifold {audit['geometry']['non_manifold']}")
        print(f"{'item':<22}{'nominal':>12}{'measured':>14}{'dev':>9}{'allowed':>10}")
        for row in audit["tolerance"]["rows"]:
            print(f"{row['item']:<22}{row['nominal_mm']:>12,.2f}"
                  f"{row['measured_mm']:>14,.3f}{row['deviation_mm']:>9.3f}"
                  f"{row['allowed_mm']:>10.2f}  {row['rule']}")
        print(f"heritage : {'PASS' if audit['heritage']['pass'] else 'FAIL'}")
        print(f"transit  : {'PASS' if audit['transit']['pass'] else 'FAIL'}")
        print(f"OVERALL  : {'PASS' if audit['pass'] else 'FAIL'}")
    return 0 if audit["pass"] else 1


def cmd_params(args: argparse.Namespace) -> int:
    params = load_params(args.config)
    text = params.to_json()
    if args.out:
        _write(pathlib.Path(args.out), text)
        print(f"written {args.out}")
    else:
        print(text)
    return 0


def cmd_interstellar(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    out = pathlib.Path(args.out)
    result = interstellar.evaluate()
    payload = {"kpis": result.kpis, "checks": result.checks,
               "flights": result.flights, "params": result.params,
               "pass": result.passed}
    sizes = {
        "interstellar.json": _write(
            out / "interstellar.json",
            json.dumps(payload, indent=2, ensure_ascii=False)),
        "index.html": _write(out / "index.html", interstellar.render_page()),
    }
    print(f"MEGATRANSIT concept 2225 · {sum(sizes.values()) / 1e3:.0f} kB "
          f"({time.perf_counter() - started:.1f}s)")
    print(f"  boarding p90 {result.kpis['boarding_p90_min']} min · "
          f"berth {result.kpis['berth_utilisation'] * 100:.0f}% · "
          f"self-sufficiency {result.kpis['self_sufficiency'] * 100:.0f}%")
    ok = result.passed or not args.strict
    print(f"  checks: {'PASS' if result.passed else 'FAIL'}")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="megatransit",
        description="Parametric megastructure transit interchange kernel")
    parser.add_argument("--version", action="version",
                        version=f"megatransit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="build model, drawings, analysis and report")
    p_build.add_argument("--out", default="build", help="output directory")
    p_build.add_argument("--config", default=None, help="parameter JSON file")
    p_build.add_argument("--no-render", action="store_true",
                         help="skip the axonometric SVG render")
    p_build.add_argument("--strict", action="store_true",
                         help="fail if any performance check fails")
    p_build.set_defaults(func=cmd_build)

    p_verify = sub.add_parser("verify", help="audit the model")
    p_verify.add_argument("--json", action="store_true")
    p_verify.add_argument("--config", default=None)
    p_verify.set_defaults(func=cmd_verify)

    p_params = sub.add_parser("params", help="print the resolved parameter set")
    p_params.add_argument("--out", default=None)
    p_params.add_argument("--config", default=None)
    p_params.set_defaults(func=cmd_params)

    p_concept = sub.add_parser(
        "interstellar", help="evaluate the 2225 interstellar TOD concept")
    p_concept.add_argument("--out", default="build/concept", help="output directory")
    p_concept.add_argument("--strict", action="store_true",
                           help="fail if any concept check fails")
    p_concept.set_defaults(func=cmd_interstellar)
    return parser


def _force_utf8_streams() -> None:
    """Make CLI output encoding-independent.

    On Windows the console defaults to a legacy code page (cp1252 / cp936), and
    printing the audit table — which contains Chinese item names — raises
    ``UnicodeEncodeError``.  Because that error is a ``ValueError`` subclass it
    used to be swallowed by the error handler and turn a *passing* audit into
    exit code 2.  Reconfiguring the streams keeps the audit human readable
    everywhere, including CI.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):  # pragma: no cover - exotic stdout
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, KeyError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
