"""Shared fixtures. The build is expensive, so the model is session-scoped."""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from megatransit.model.scene import build_model  # noqa: E402
from megatransit.params import ProjectParams  # noqa: E402


@pytest.fixture(scope="session")
def params() -> ProjectParams:
    return ProjectParams()


@pytest.fixture(scope="session")
def model(params: ProjectParams):
    return build_model(params)
