"""Analysis modules: structure, transit capacity, pedestrians, environment, LCA."""

from __future__ import annotations

from ..model.entity import Model
from ..params import ProjectParams
from . import carbon, environment, pedestrian, simulation, structure, tod, transit_capacity


def run_all(params: ProjectParams, model: Model,
            sim_payload: dict[str, object] | None = None) -> dict[str, object]:
    """Run the full performance suite and return a single report payload.

    ``sim_payload`` lets the caller reuse a simulation it has already run for
    the animation, instead of paying for the same 900 s twice.
    """
    return {
        "structure": structure.run(params, model),
        "transit": transit_capacity.run(params),
        "pedestrian": pedestrian.run(params),
        "environment": environment.run(params),
        "carbon": carbon.run(params, model),
        "tod": tod.run(params, model),
        "simulation": sim_payload if sim_payload is not None else simulation.run(params),
    }


def overall_pass(results: dict[str, object]) -> bool:
    flags: list[bool] = []
    for key in ("structure", "transit", "environment", "tod", "simulation"):
        section = results.get(key, {})
        if isinstance(section, dict) and "all_pass" in section:
            flags.append(bool(section["all_pass"]))
    pedestrian_section = results.get("pedestrian", {})
    if isinstance(pedestrian_section, dict) and "pass" in pedestrian_section:
        flags.append(bool(pedestrian_section["pass"]))
    return all(flags)


__all__ = [
    "structure", "transit_capacity", "pedestrian", "environment", "carbon", "tod",
    "simulation", "run_all", "overall_pass",
]
