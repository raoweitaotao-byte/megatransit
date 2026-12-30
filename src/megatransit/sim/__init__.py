"""Dynamic simulation package — see :mod:`megatransit.sim.engine`."""

from .engine import CROSSINGS, SimResult, Simulation, run

__all__ = ["run", "Simulation", "SimResult", "CROSSINGS"]
