"""Geometry kernel: volumes, manifoldness, profile and transform invariants."""

from __future__ import annotations

import math

import pytest

from megatransit.kernel import (
    SolidError,
    Vec3,
    beam,
    box,
    built_up_box,
    chamfered_rect,
    circle,
    cylinder,
    hexahedron,
    mesh_from_solids,
    rect,
    solid_along,
    solid_from_loops,
    to_obj,
    to_stl_binary,
)
from megatransit.kernel.profile import ProfileError, i_section, profile_area_mm2
from megatransit.kernel.vec import Frame, polygon_area_2d


def test_box_volume_is_exact():
    solid = box(0, 0, 0, 1000, 500, 300)
    assert solid.volume_mm3 == pytest.approx(150_000_000.0)
    assert solid.is_closed()
    assert len(solid.faces) == 6


def test_box_rejects_non_positive_extent():
    with pytest.raises(SolidError):
        box(0, 0, 0, 0, 100, 100)


def test_prism_volume_matches_profile_area():
    loop = rect(2400, 60)
    solid = solid_from_loops(loop, 0, 9000)
    assert solid.volume_mm3 == pytest.approx(profile_area_mm2(loop) * 9000.0)


def test_built_up_box_is_four_plates_and_volume_adds_up():
    loops = built_up_box(2400, 2400, 60)
    assert len(loops) == 4
    total = sum(profile_area_mm2(lp) for lp in loops)
    analytic = 2400**2 - 2280**2
    assert total == pytest.approx(analytic)


def test_chamfered_rect_is_convex_and_smaller_than_rect():
    plain = profile_area_mm2(rect(1000, 1000))
    chamfered = profile_area_mm2(chamfered_rect(1000, 1000, 50))
    assert chamfered == pytest.approx(plain - 2 * 50 * 50)


def test_clockwise_profile_is_rejected():
    cw = [(0.0, 0.0), (0.0, 10.0), (10.0, 10.0), (10.0, 0.0)]
    with pytest.raises(ProfileError):
        solid_from_loops(cw, 0, 100)


def test_concave_profile_is_rejected():
    concave = [(0, 0), (10, 0), (10, 10), (5, 5), (0, 10)]
    with pytest.raises(ProfileError):
        solid_from_loops(concave, 0, 100)


def test_leaning_column_volume_is_base_area_times_height():
    bottom = [Vec3(-1200, -1200, 0), Vec3(1200, -1200, 0),
              Vec3(1200, 1200, 0), Vec3(-1200, 1200, 0)]
    top = [Vec3(p.x + 360, p.y + 120, 36_000) for p in bottom]
    solid = hexahedron(bottom, top)
    assert solid.volume_mm3 == pytest.approx(2400 * 2400 * 36_000)
    assert solid.is_closed()


def test_hexahedron_auto_orientation_handles_inverted_input():
    bottom = [Vec3(0, 0, 0), Vec3(0, 100, 0), Vec3(100, 100, 0), Vec3(100, 0, 0)]
    top = [Vec3(p.x, p.y, 200) for p in bottom]
    solid = hexahedron(bottom, top)
    assert solid.volume_mm3 > 0


def test_beam_length_and_orientation():
    solid = beam(Vec3(0, 0, 0), Vec3(24_000, 0, 0), 900, 600)
    assert solid.volume_mm3 == pytest.approx(24_000 * 900 * 600)
    assert solid.bbox.dx == pytest.approx(24_000)
    assert solid.bbox.dz == pytest.approx(600)


def test_beam_rejects_zero_length():
    with pytest.raises(SolidError):
        beam(Vec3(0, 0, 0), Vec3(0, 0, 0), 100, 100)


def test_solid_along_arbitrary_axis_keeps_section():
    profile = rect(500, 500)
    start = Vec3(0, 0, 0)
    direction = Vec3(1, 1, 0)
    length = math.sqrt(2) * 1000
    solid = solid_along(profile, start, direction, length)
    assert solid.volume_mm3 == pytest.approx(500 * 500 * length)


def test_cylinder_volume_within_faceting_error():
    solid = cylinder(Vec3(0, 0, 0), 1000, 100, segments=48)
    analytic = math.pi * 100**2 * 1000
    assert solid.volume_mm3 == pytest.approx(analytic, rel=0.01)


def test_frame_is_orthonormal():
    frame = Frame.from_axis(Vec3(1, 2, 3), Vec3(1, -2, 0.5))
    for a, b in ((frame.u, frame.v), (frame.v, frame.w), (frame.u, frame.w)):
        assert a.dot(b) == pytest.approx(0.0, abs=1e-9)
        assert a.length == pytest.approx(1.0)


def test_circle_profile_area():
    loop = circle(100, segments=36)
    assert profile_area_mm2(loop) == pytest.approx(math.pi * 100**2, rel=0.01)


def test_i_section_area_is_sum_of_rectangles():
    loops = i_section(600, 300, 12, 20)
    assert sum(profile_area_mm2(lp) for lp in loops) == pytest.approx(
        12 * (600 - 40) + 2 * 300 * 20)


def test_translate_and_rotate_preserve_volume():
    solid = box(0, 0, 0, 1000, 400, 200)
    moved = solid.translated(5000, -2000, 900)
    rotated = solid.rotated_z(37.5, Vec3(0, 0, 0))
    assert moved.volume_mm3 == pytest.approx(solid.volume_mm3)
    assert rotated.volume_mm3 == pytest.approx(solid.volume_mm3)


def test_reversed_solid_has_negative_volume_sign():
    solid = box(0, 0, 0, 10, 10, 10)
    flipped = solid.reversed()
    assert flipped.volume_mm3 == pytest.approx(-solid.volume_mm3)


def test_mesh_counts_and_obj_writer():
    solids = [box(0, 0, 0, 100, 100, 100), box(200, 0, 0, 100, 100, 100)]
    mesh = mesh_from_solids(solids)
    assert mesh.triangle_count == 24
    obj = to_obj(mesh, "test")
    assert obj.startswith("# MEGATRANSIT")
    assert "v " in obj and "f " in obj


def test_stl_binary_size_formula():
    mesh = mesh_from_solids([box(0, 0, 0, 100, 100, 100)])
    data = to_stl_binary(mesh)
    assert len(data) == 84 + 50 * mesh.triangle_count


def test_polygon_area_sign():
    ccw = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert polygon_area_2d(ccw) == pytest.approx(100.0)
    assert polygon_area_2d(list(reversed(ccw))) == pytest.approx(-100.0)
