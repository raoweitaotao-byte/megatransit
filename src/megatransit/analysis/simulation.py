"""Analysis wrapper for the dynamic simulation.

The engine returns trajectories for the animation; this module keeps only the
JSON-safe payload and stamps the wall-clock cost so the report can state how
long the run took.  ``run_all`` accepts an already-computed result so the CLI
does not simulate twice.
"""

from __future__ import annotations

import time

from .. import sim
from ..params import ProjectParams


def run(params: ProjectParams) -> dict[str, object]:
    started = time.perf_counter()
    result = sim.run(params)
    payload = dict(result.payload)
    payload["elapsed_s"] = round(time.perf_counter() - started, 2)
    return payload


__all__ = ["run"]
