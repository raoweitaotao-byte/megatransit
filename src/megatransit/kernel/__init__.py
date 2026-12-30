"""Geometry kernel package."""

from .mesh import (
    Mesh,
    mesh_from_solids,
    mtl_library,
    to_obj,
    to_obj_grouped,
    to_stl_binary,
    triangulate,
)
from .profile import (
    ProfileError,
    built_up_box,
    chamfered_rect,
    circle,
    i_section,
    rect,
    regular_polygon,
    square,
)
from .solid import (
    Solid,
    SolidError,
    beam,
    box,
    box_centre,
    cylinder,
    hexahedron,
    rectangle_quad,
    solid_along,
    solid_from_loops,
)
from .vec import ORIGIN, UNIT_X, UNIT_Y, UNIT_Z, Frame, Vec3, is_convex_ccw, polygon_area_2d

__all__ = [
    "Vec3", "Frame", "ORIGIN", "UNIT_X", "UNIT_Y", "UNIT_Z",
    "polygon_area_2d", "is_convex_ccw",
    "rect", "square", "circle", "chamfered_rect", "regular_polygon",
    "built_up_box", "i_section", "ProfileError",
    "Solid", "SolidError", "solid_from_loops", "solid_along", "box", "box_centre",
    "beam", "cylinder", "hexahedron", "rectangle_quad",
    "Mesh", "mesh_from_solids", "triangulate", "to_obj", "to_obj_grouped",
    "to_stl_binary", "mtl_library",
]
