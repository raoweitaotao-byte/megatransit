"""Parameters, tolerance framework and the heritage translation rules."""

from __future__ import annotations

import json

import pytest

from megatransit.model.heritage import (
    CAI_FEN_TABLE,
    HeritageError,
    bay_widths,
    bracket_node,
    juzhe_profile,
    lean_offset,
    proportion_audit,
    shengqi_lift,
    slope_series,
)
from megatransit.params import (
    GridParams,
    HeritageParams,
    LevelParams,
    ParamError,
    ProjectParams,
    TransitParams,
    variant,
)
from megatransit.tolerance import (
    EN1090_2,
    ToleranceChain,
    ToleranceError,
    assert_within,
    general_angular,
    general_linear,
    within,
)
from megatransit.units import Extent, m, mass_kg, mm, to_m, volume_m3


# -- units -----------------------------------------------------------------
def test_unit_helpers():
    assert mm(12.5) == 12.5
    assert m(1.5) == 1500.0
    assert to_m(2400) == 2.4
    assert volume_m3(1_000_000_000) == 1.0
    assert mass_kg(1_000_000_000, 7850) == pytest.approx(7850.0)


def test_mass_rejects_bad_density():
    from megatransit.units import UnitError

    with pytest.raises(UnitError):
        mass_kg(1e9, 0)


def test_extent_union_and_centre():
    a = Extent(0, 0, 0, 10, 10, 10)
    b = Extent(-5, 2, 1, 4, 12, 8)
    union = a.union(b)
    assert (union.xmin, union.xmax) == (-5, 10)
    assert a.center == (5.0, 5.0, 5.0)


# -- tolerance -------------------------------------------------------------
@pytest.mark.parametrize("nominal,expected", [
    (2.0, 0.10), (10.0, 0.20), (100.0, 0.30), (300.0, 0.50),
    (500.0, 0.80), (1500.0, 1.20), (3000.0, 2.00),
])
def test_din_iso_2768_class_m_table(nominal, expected):
    assert general_linear(nominal, "m") == pytest.approx(expected)


def test_tolerance_class_f_is_tighter_than_c():
    assert general_linear(500, "f") < general_linear(500, "c")


def test_tolerance_out_of_scope_raises():
    with pytest.raises(ToleranceError):
        general_linear(5000, "m")


def test_unknown_class_raises():
    with pytest.raises(ToleranceError):
        general_linear(100, "z")


def test_angular_table():
    assert general_angular("c") == 1.0
    assert general_angular("f") == 0.5


def test_within_and_assert_within():
    assert within(3000.5, 3000, "v")
    assert_within(3000.0, 3000, "v", "bay")
    with pytest.raises(ToleranceError):
        assert_within(3010.0, 3000, "v", "bay")


def test_dimension_beyond_din_scope_needs_individual_tolerance():
    with pytest.raises(ToleranceError):
        assert_within(24000.0, 24000.0, "v", "bay")


def test_tolerance_chain_worst_case_and_rss():
    chain = ToleranceChain("test").add("a", 3.0).add("b", 4.0)
    assert chain.worst_case() == pytest.approx(7.0)
    assert chain.rss() == pytest.approx(5.0)
    assert chain.governing() == "b"
    report = chain.report("rss")
    assert report["total_mm"] == pytest.approx(5.0)


def test_en1090_table_is_declared():
    assert EN1090_2["member_length"] == 3.0
    assert 0 < EN1090_2["column_plumbness"] < 0.01


# -- parameters ------------------------------------------------------------
def test_grid_rejects_even_bay_count():
    with pytest.raises(ParamError):
        GridParams(bays_long=10)


def test_grid_length_and_nodes():
    grid = GridParams()
    assert grid.length_mm == pytest.approx(264_000.0)
    assert grid.node_xy(0, 0) == (-132_000.0, -60_000.0)
    assert grid.node_xy(grid.bays_long, grid.bays_wide) == (132_000.0, 60_000.0)


def test_levels_must_increase():
    with pytest.raises(ParamError):
        LevelParams(concourse=10_000, mezzanine=9_000)


def test_transit_rejects_short_platform():
    with pytest.raises(ParamError):
        TransitParams(platform_length_mm=100_000)


def test_transit_rejects_impossible_headway():
    with pytest.raises(ParamError):
        TransitParams(headway_s=30.0, dwell_s=45.0)


def test_fingerprint_is_stable_and_sensitive():
    a = ProjectParams()
    b = ProjectParams()
    c = variant(tolerance_class="f")
    assert a.fingerprint() == b.fingerprint()
    assert a.fingerprint() != c.fingerprint()
    assert len(a.fingerprint()) == 16


def test_parameter_round_trip():
    a = ProjectParams()
    restored = ProjectParams.from_dict(json.loads(a.to_json()))
    assert restored.fingerprint() == a.fingerprint()
    assert restored.heritage.palette == a.heritage.palette


# -- heritage --------------------------------------------------------------
def test_juzhe_profile_closes_and_steepens():
    profile = juzhe_profile(60_000, 12_000, 6, 1.25)
    assert profile[0] == (0.0, 12_000.0)
    assert profile[-1][0] == pytest.approx(60_000)
    assert profile[-1][1] == pytest.approx(0.0, abs=1e-6)
    slopes = slope_series(60_000, 12_000, 6, 1.25)
    assert all(slopes[i] < slopes[i + 1] for i in range(len(slopes) - 1))
    total = sum(s * 10_000 for s in slopes)
    assert total == pytest.approx(12_000, rel=1e-9)


def test_juzhe_rejects_bad_ratio():
    with pytest.raises(HeritageError):
        juzhe_profile(60_000, 12_000, 3, 0.9)


def test_bay_widths_preserve_total_and_widen_middle():
    widths = bay_widths(11, 24_000, 1.15)
    assert sum(widths) == pytest.approx(264_000)
    assert widths[5] == pytest.approx(24_000 * 1.15)
    assert widths[5] > widths[0]


def test_Side_lean_points_to_centroid():
    heritage = HeritageParams()
    dx, dy = lean_offset(120_000, 60_000, 36_000, heritage)
    assert dx < 0 and dy < 0
    assert (dx**2 + dy**2) ** 0.5 == pytest.approx(360.0, rel=1e-6)
    assert lean_offset(0, 0, 36_000, heritage) == (0.0, 0.0)


def test_Shengqi_increases_towards_corners():
    grid, heritage = GridParams(), HeritageParams()
    assert shengqi_lift(0, 0, grid, heritage) > shengqi_lift(5, 2, grid, heritage)
    assert shengqi_lift(0, 0, grid, heritage) == pytest.approx(300.0)
    assert shengqi_lift(5, 2, grid, heritage) == pytest.approx(0.0)


def test_proportion_audit_all_pass():
    audit = proportion_audit(GridParams(), HeritageParams())
    assert audit["all_pass"], [c for c in audit["checks"] if not c["pass"]]


def test_cai_fen_table_matches_treatise():
    assert CAI_FEN_TABLE["华拱"]["长"] == 72
    assert CAI_FEN_TABLE["慢拱"]["长"] == 92
    assert CAI_FEN_TABLE["栌斗"]["长"] == 32
    assert CAI_FEN_TABLE["华拱"]["广"] == 21


def test_bracket_node_parts_are_closed_solids():
    from megatransit.kernel.vec import Vec3

    parts = bracket_node(24.0, Vec3(0, 0, 0), Vec3(0, 1, 0))
    assert len(parts) >= 10
    assert all(part.solid.is_closed() for part in parts)
    assert all(part.solid.volume_mm3 > 0 for part in parts)
    names = {part.name for part in parts}
    assert {"栌斗", "华拱", "泥道拱", "慢拱", "令拱", "耍头", "下昂"} <= names


def test_heritage_param_validation():
    with pytest.raises(ParamError):
        HeritageParams(side_lean_ratio=0.2)
