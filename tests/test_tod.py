"""TOD ecosystem: palette, raw-shell rule, mixing metrics and district views."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import replace

import pytest

from megatransit import verify
from megatransit.analysis import overall_pass, run_all
from megatransit.export import render3d
from megatransit.model import materials
from megatransit.model.zones import (
    ENCLOSING_MATERIALS,
    TOD_ZONES,
    ZONE_ORDER,
    ZONES,
    min_separation,
)
from megatransit.params import ParamError, TodParams, variant


# -- palette ---------------------------------------------------------------
def test_six_zones_and_legible_palette():
    assert len(ZONE_ORDER) == 6
    assert set(ZONE_ORDER) == set(ZONES)
    separation, a, b = min_separation()
    assert separation >= 0.18, (a, b, separation)
    for zone in ZONES.values():
        assert zone.hex.startswith("#") and len(zone.hex) == 7
        assert all(0.0 <= c <= 1.0 for c in zone.rgb)
        assert zone.name_zh and zone.name_en


def test_tod_zones_cover_the_district():
    assert set(TOD_ZONES) == set(ZONE_ORDER)


# -- parameters ------------------------------------------------------------
def test_site_and_floor_area_are_derived(params):
    t = params.tod
    assert params.site_area_m2 == pytest.approx(
        2.0 * t.site_half_x_mm * 2.0 * t.site_half_y_mm / 1e6)
    assert params.tod_floor_area_m2 > t.res_floor_area_m2 > t.shop_floor_area_m2
    assert params.skywalk_length_mm > 700_000.0
    assert params.population > 1_500


def test_land_use_covers_every_zone(params):
    land = params.land_use_m2
    assert set(land) == set(ZONE_ORDER)
    assert all(v > 0 for v in land.values())
    assert sum(land.values()) < params.site_area_m2


def test_tod_parameter_validation():
    with pytest.raises(ParamError):
        TodParams(sunken_depth_mm=0.0)
    with pytest.raises(ParamError):
        TodParams(res_storeys=1)
    with pytest.raises(ParamError):
        variant(tod=replace(TodParams(), street_offset_mm=80_000.0))


# -- model -----------------------------------------------------------------
def test_every_zone_has_geometry(model):
    counts = model.element_count_by_zone()
    for code in ZONE_ORDER:
        assert counts.get(code, 0) > 0, code
    assert counts.get("", 0) > 0  # the hub itself stays unzoned


def test_district_is_raw_shell(model):
    for element in model.elements:
        if not element.zone:
            continue
        assert element.material_key not in ENCLOSING_MATERIALS, element.id
        # 单件也不应重：最重的商铺楼板构件约 1 600 t
        assert element.mass_kg < 3_000_000.0, element.id


def test_skywalk_sits_at_the_concourse_level(model):
    decks = [e for e in model.elements
             if "skywalk" in e.tags and e.ifc_class == "IfcSlab"]
    assert len(decks) == 6
    z = model.params.tod.skywalk_z_mm
    for element in decks:
        assert element.bbox.zmax == pytest.approx(z, abs=1.0)
        assert element.bbox.zmin == pytest.approx(0.0, abs=1.0)


def test_district_materials_exist_in_the_library(model):
    keys = set(model.mass_by_material())
    for key in keys:
        assert materials.get(key).hex.startswith("#")


# -- analysis / audit ------------------------------------------------------
def test_tod_analysis_passes(model):
    result = run_all(model.params, model)["tod"]
    assert result["pass"], [c for c in result["checks"] if not c["pass"]]
    assert result["index"] >= model.params.tod.index_target
    assert 0.0 < result["mix"]["entropy"] <= 1.0
    assert result["coverage"]["within_share"] >= 0.85
    assert result["slow"]["connected_zones"] == 6
    assert result["green"]["ratio"] >= model.params.tod.green_target
    assert result["mode_share"] >= model.params.tod.mode_share_target


def test_tod_audit_passes(model):
    audit = verify.run(model)["tod"]
    assert audit["zone_count"] == 6
    assert audit["raw_shell_share"] == pytest.approx(1.0, abs=1e-4)
    assert audit["palette_separation"] >= 0.18
    assert audit["skywalk_m"] > 700.0
    assert audit["pass"]


def test_overall_pass_includes_tod(model):
    assert overall_pass(run_all(model.params, model))


# -- rendering -------------------------------------------------------------
def test_district_view_is_valid_svg(model):
    svg = render3d.render_tod(model, width=520, height=300, min_area_px=1.0)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert svg.count("<polygon") > 500


def test_zoning_plan_uses_the_palette(model):
    svg = render3d.render_zone_plan(model, width=520, height=380, min_area_px=1.5)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    fills = {part.split('"')[0] for part in svg.split('fill="')[1:]}
    assert len(fills) > 12  # six zones, shaded faces, plus paper/background


def test_hero_view_keeps_the_hub_only(model):
    svg = render3d.render_hero(model, width=420, height=240, min_area_px=2.0)
    assert svg.count("<polygon") > 100
    assert "svg" in svg
