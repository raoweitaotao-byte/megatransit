"""Whole-model behaviour: topology, quantities, analyses and audit."""

from __future__ import annotations

import pytest

from megatransit import verify
from megatransit.analysis import overall_pass, run_all
from megatransit.model import materials
from megatransit.model.scene import bracket_nodes, build_model


def test_element_and_solid_counts(model):
    assert model.element_count > 700
    assert model.solid_count > 4_000
    assert model.element_count == len(list(model.root.walk()))


def test_envelope_matches_the_parameter_grid(model):
    box = model.bbox
    p = model.params
    assert box.dx >= p.grid.length_mm
    assert box.dy >= p.grid.width_mm
    # the silhouette is topped by the corner-tower finial, which rises
    # 2 480 mm above the tower top
    assert box.zmax == pytest.approx(p.aesthetic.tower_top_mm + 2_480.0, abs=1_200.0)
    # the sunken courts are the only geometry below grade
    assert box.zmin == pytest.approx(-p.tod.sunken_depth_mm, abs=1.0)


def test_every_element_has_positive_mass_and_valid_material(model):
    for element in model.elements:
        assert element.volume_mm3 > 0, element.id
        assert element.mass_kg > 0, element.id
        assert materials.get(element.material_key).density_kg_m3 > 0


def test_all_solids_are_watertight(model):
    solids = [s for e in model.elements for s in e.solids]
    assert all(s.is_closed() for s in solids)


def test_assemblies_are_the_declared_fourteen(model):
    codes = [child.code for child in model.root.children]
    assert codes == ["A-01", "A-02", "A-03", "A-04", "A-05", "A-06", "A-07",
                     "A-08", "A-09", "A-10", "A-11", "A-12", "A-13", "A-14"]


def test_heritage_nodes_are_present(model):
    brackets = [e for e in model.elements if "cast-node" in e.tags]
    assert len(brackets) == len(bracket_nodes(model.params.grid))
    for element in brackets:
        assert len(element.solids) == 11


def test_model_is_deterministic():
    a = build_model()
    b = build_model()
    assert a.params.fingerprint() == b.params.fingerprint()
    ids_a = [e.id for e in a.elements]
    ids_b = [e.id for e in b.elements]
    assert ids_a == ids_b
    assert a.total_mass_kg == pytest.approx(b.total_mass_kg, rel=1e-9)
    assert a.solid_count == b.solid_count


def test_structure_checks_pass(model):
    result = run_all(model.params, model)["structure"]
    assert result["all_pass"], [c for c in result["checks"] if not c["verdict"].startswith("PASS")]
    assert 0 < result["dead_load_kpa"] < 30


def test_transit_capacity_passes(model):
    result = run_all(model.params, model)["transit"]
    assert result["all_pass"]
    assert result["platform_density_p_m2"] < 2.0
    assert result["pairs_per_hour"] > 0


def test_pedestrian_transfer_within_budget(model):
    result = run_all(model.params, model)["pedestrian"]
    assert result["pass"]
    assert result["worst_transfer_min"] <= 5.0
    assert result["concourse_los"] in {"A", "B", "C", "D"}


def test_environment_compliance(model):
    result = run_all(model.params, model)["environment"]
    env = result["envelope"]
    assert env["u_roof"] <= model.params.environment.u_limit_roof
    assert env["window_wall_ratio"] <= 0.70
    assert result["daylight"]["df_percent"] >= 2.0
    assert result["acoustics"]["treated"]["rt_s"] <= model.params.environment.rt_target_s
    assert result["acoustics"]["treated"]["rt_s"] < result["acoustics"]["bare"]["rt_s"]
    assert result["all_pass"]


def test_carbon_intensity_in_benchmark_band(model):
    result = run_all(model.params, model)["carbon"]
    assert result["total_t_co2e"] > 10_000
    assert result["within_benchmark"], result["intensity_kg_m2"]
    assert abs(sum(r["share"] for r in result["by_material"]) - 1.0) < 1e-6


def test_overall_pass(model):
    assert overall_pass(run_all(model.params, model))


def test_audit_passes(model):
    audit = verify.run(model)
    assert audit["geometry"]["non_manifold"] == 0
    assert audit["geometry"]["non_positive_volume"] == 0
    assert audit["tolerance"]["pass"], [
        r for r in audit["tolerance"]["rows"] if not r["pass"]]
    assert audit["heritage"]["juzhe_closure_mm"] < 1e-6
    assert audit["transit"]["platform_count"] == 4
    assert audit["pass"]


def test_audit_detects_a_broken_dimension(model):
    """A 50 mm setting-out error on one column must fail the pitch check."""
    import copy

    clone = copy.deepcopy(model)
    columns = [e for e in clone.elements if e.ifc_class == "IfcColumn" and not e.zone]
    target = columns[0]
    target.solids = [s.translated(50.0, 0, 0) for s in target.solids]
    audit = verify.run(clone)
    assert audit["tolerance"]["pass"] is False
    assert audit["pass"] is False
