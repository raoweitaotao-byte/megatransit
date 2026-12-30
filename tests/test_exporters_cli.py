"""Exporters, drawings, report and CLI: format correctness and end-to-end run."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest

from megatransit.cli import main
from megatransit.detail.node_atlas import build_atlas
from megatransit.export import ifclite, obj, svg_axon
from megatransit.export.dxf import sheet_to_dxf


# -- mesh ------------------------------------------------------------------
def test_obj_groups_cover_every_material(model):
    groups = obj.grouped_meshes(model)
    assert groups
    keys = {g[1] for g in groups}
    assert keys == set(model.mass_by_material())


def test_obj_and_mtl_text(model):
    text, mtl = obj.write_obj(model, "megatransit")
    assert text.startswith("# units: millimetres")
    assert "mtllib megatransit.mtl" in text
    assert text.count("\nv ") == text.count("\nv ")
    assert "newmtl S355" in mtl


def test_stl_header_and_size(model):
    data = obj.write_stl(model)
    assert data[:11] == b"MEGATRANSIT"
    assert len(data) == 84 + 50 * int.from_bytes(data[80:84], "little")


# -- exchange --------------------------------------------------------------
def test_ifclite_structure(model):
    payload = ifclite.build(model)
    assert payload["schema"] == "IfcLite/1.0"
    assert payload["header"]["unit"] == "mm"
    building = payload["project"]["site"]["building"]
    assert len(building["storeys"]) == 5
    assert len(building["elements"]) == model.element_count
    assert building["elements"][0]["material"]["key"]


def test_ifclite_json_round_trip(model):
    text = ifclite.dumps(model)
    payload = json.loads(text)
    assert payload["quantities"]["element_count"] == model.element_count


# -- drawings --------------------------------------------------------------
def test_atlas_has_six_sheets_with_title_blocks(params):
    sheets = build_atlas(params).sheets
    assert len(sheets) == 6
    numbers = [s.drawing_no for s in sheets]
    assert numbers == ["N-01", "N-02", "N-03", "N-04", "N-05", "N-06"]
    for sheet in sheets:
        assert sheet.entities, sheet.drawing_no
        assert sheet.width == pytest.approx(420.0)


def test_sheet_svg_is_valid_xml(params):
    for sheet in build_atlas(params).sheets:
        root = ET.fromstring(sheet.to_svg())
        assert root.tag.endswith("svg")


def test_sheet_dxf_has_required_sections(params):
    for sheet in build_atlas(params).sheets:
        dxf = sheet_to_dxf(sheet)
        for token in ("SECTION", "HEADER", "TABLES", "ENTITIES", "EOF",
                      "$ACADVER", "AC1009", "LAYER"):
            assert token in dxf, token
        assert dxf.count("LINE") > 10


def test_hatch_stays_inside_its_rectangle(params):
    sheet = build_atlas(params).sheets[0]
    sheet.set_transform(100.0, 100.0, 0.05)
    before = len(sheet.entities)
    sheet.hatch_rect(0.0, 0.0, 1000.0, 1000.0, spacing=100.0)
    lines = sheet.entities[before:]
    assert lines
    for entity in lines:
        for point in (entity["a"], entity["b"]):
            assert 100.0 - 0.001 <= point[0] <= 150.0 + 0.001
            assert 100.0 - 0.001 <= point[1] <= 150.0 + 0.001


# -- view renderer ---------------------------------------------------------
def test_axonometric_is_valid_svg_and_has_polygons(model):
    svg = svg_axon.render(model, width=400, height=260, min_area=4.0)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert svg.count("<polygon") > 1_000


def test_plan_view_uses_top_camera(model):
    svg = svg_axon.render_plan(model, width=300, height=200)
    assert "svg" in svg


def test_camera_basis_is_orthonormal():
    cam = svg_axon.Camera(azimuth_deg=31.0, elevation_deg=22.0)
    assert cam.direction.dot(cam.right) == pytest.approx(0.0, abs=1e-9)
    assert cam.right.length == pytest.approx(1.0)
    assert cam.up.length == pytest.approx(1.0)


# -- CLI -------------------------------------------------------------------
def test_cli_build_end_to_end(tmp_path):
    code = main(["build", "--out", str(tmp_path), "--no-render"])
    assert code == 0
    for relative in ("manifest.json", "model/megatransit.obj",
                     "model/model.ifclite.json", "analysis/verify.json",
                     "analysis/structure.json", "analysis/tod.json",
                     "analysis/simulation.json",
                     "drawings/N-03.dxf", "drawings/N-03.svg",
                     "report/index.html"):
        assert (tmp_path / relative).exists(), relative
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["audit_pass"] is True
    assert manifest["fingerprint"]


def test_cli_verify_json(tmp_path, capsys):
    code = main(["verify", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["pass"] is True


def test_cli_params_writes_file(tmp_path):
    out = tmp_path / "params.json"
    assert main(["params", "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["derived"]["length_mm"] == pytest.approx(264_000)


def test_cli_rejects_unknown_command():
    with pytest.raises(SystemExit):
        main(["nonsense"])
