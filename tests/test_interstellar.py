"""Concept checks for the 2225 interstellar TOD megastructure."""

from __future__ import annotations

import json
import re

from megatransit import interstellar


def test_concept_checks_all_pass():
    result = interstellar.evaluate()
    assert result.passed, [c for c in result.checks if not c["pass"]]


def test_boarding_time_is_within_budget():
    k = interstellar.evaluate().kpis
    assert k["boarding_p90_min"] <= 15.0
    assert k["boarding_p50_min"] < k["boarding_p90_min"]


def test_capacity_covers_demand():
    k = interstellar.evaluate().kpis
    assert k["capacity_pax_day"] >= 5_600
    assert 0.15 <= k["berth_utilisation"] <= 0.60
    assert k["checkpoint_lanes_needed"] <= 12


def test_energy_and_structure_are_physical():
    k = interstellar.evaluate().kpis
    assert 1_400 <= k["load_mw"] <= 1_800
    assert k["self_sufficiency"] >= 0.95
    assert 50_000 <= k["steel_t"] <= 70_000
    assert 300 <= k["catapult_exit_ms"] <= 600


def test_concept_is_deterministic():
    a = json.dumps(interstellar.evaluate().kpis, sort_keys=True)
    b = json.dumps(interstellar.evaluate().kpis, sort_keys=True)
    assert a == b


def test_page_is_self_contained():
    html = interstellar.render_page()
    assert html.startswith("<!doctype html>")
    assert html.count("<svg") == 4
    assert "http://" not in html and "https://" not in html
    assert not re.search(r'<script[^>]*src=', html)
    assert "登船时间" in html and "反空想校验" in html
