"""Dynamic simulation: determinism, operational checks and scene deliverables."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from megatransit import sim, verify
from megatransit.analysis import overall_pass, run_all
from megatransit.export import simsvg
from megatransit.model.entity import Model


def test_simulation_is_deterministic(params):
    first = sim.run(params).payload
    second = sim.run(params).payload
    assert first["kpis"] == second["kpis"]
    assert first["checks"] == second["checks"]
    assert len(first["timeseries"]) > 40


def test_simulation_passes_its_checks(params):
    payload = sim.run(params).payload
    assert payload["pass"], [c for c in payload["checks"] if not c["pass"]]
    kpis = payload["kpis"]
    assert kpis["throughput_vph"] > 600
    assert kpis["mean_delay_s"] < params.sim.delay_target_s
    assert kpis["conflicts"] <= params.sim.conflict_target
    assert kpis["animal_collisions"] == 0
    assert kpis["pedestrians_completed"] > 50
    assert kpis["min_gap_m"] > 1.4  # IDM 不产生穿模


def test_four_agent_families_are_present(params):
    payload = sim.run(params).payload
    agents = payload["agents"]
    for key in ("pedestrians", "passengers_waiting", "buses", "cars",
                "cyclists", "dogs", "birds"):
        assert agents[key] > 0, key


def test_animation_is_a_self_contained_smil_film(params):
    result = sim.run(params)
    svg = simsvg.render_animation(params, result.tracks, width=900, height=360)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert svg.count("<animateMotion") > 20
    assert "repeatCount=\"indefinite\"" in svg
    assert "落客车道" in svg


def test_frame_sheet_has_four_time_slices(params):
    result = sim.run(params)
    svg = simsvg.render_frames(params, result.tracks, width=900, height=620)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert svg.count("t = ") == 4


def test_scene_audit_counts_the_four_elements(model: Model):
    audit = verify.run(model)["scene"]
    assert audit["pass"], audit["missing"]
    counts = audit["counts"]
    assert counts["pedestrians"] >= 20
    assert counts["passengers"] >= 10
    assert counts["vehicles"] >= 6
    assert counts["animals"] >= 4
    assert counts["trees"] >= 20


def test_scene_mass_is_human_scale(model: Model):
    """A ~70 kg person and a ~12 t bus, not decorative zero-mass props."""
    figure_mass_kg = sum(e.mass_kg for e in model.elements
                         if e.material_key == "FIGURE")
    vehicle_mass_kg = sum(e.mass_kg for e in model.elements
                          if e.material_key == "VEHICLE")
    p = model.params.scene
    expected_kg = (p.pedestrians + p.passengers + p.cyclists) * 70.0
    assert 0.5 * expected_kg <= figure_mass_kg <= 1.6 * expected_kg
    assert 15_000.0 <= vehicle_mass_kg <= 95_000.0


def test_overall_pass_includes_the_simulation(model: Model):
    results = run_all(model.params, model)
    assert results["simulation"]["pass"]
    assert overall_pass(results)
