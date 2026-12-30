"""MEGATRANSIT — parametric megastructure transit interchange kernel.

A dependency-free (standard library only) parametric modelling kernel that
combines three bodies of knowledge:

1. transportation engineering (planning, station sizing, system optimisation),
2. megastructure theory (super-frame, suspended decks, super-scale tectonics),
3. Lin Huiyin's architectural scholarship (modular proportions, 侧脚/生起,
   举折 roof curvature, polychrome aesthetics re-read in steel).
"""

from __future__ import annotations

from .params import MODEL_VERSION, ProjectParams, load_params
from .units import Extent, m, mm, to_m, volume_m3

__all__ = [
    "MODEL_VERSION",
    "ProjectParams",
    "load_params",
    "Extent",
    "mm",
    "m",
    "to_m",
    "volume_m3",
]

__version__ = MODEL_VERSION
