import numpy as np

from carviz.export import Part
from carviz.mesh import Mesh
from carviz.primitives import extrude_polygon, sector_solid
from cfd.case import make_case
from cfd.solid import lattice_solid

DIMS = (1.0, 0.6, 0.4)


def box_part():
    square = np.array([[0.0, -0.3], [1.0, -0.3], [1.0, 0.3], [0.0, 0.3]])
    return Part("body", extrude_polygon(square, 0.1, 0.4), "paint")


def at(case, solid, x, y, z):
    i, j, k = (round((p - o) / case.h) for p, o in zip((x, y, z), case.origin))
    return bool(solid[i, j, k])


def test_should_fill_the_car_body_with_solid_cells_on_the_case_grid():
    case = make_case("box", "gt3rs", DIMS, cells=300_000)
    solid = lattice_solid(case, [box_part()], DIMS)
    assert solid.shape == case.shape
    assert at(case, solid, 0.5, 0.0, 0.25) and at(case, solid, 0.5, 0.2, 0.3)
    assert not at(case, solid, 0.5, 0.0, 0.05) and not at(case, solid, 1.5, 0.0, 0.25) and not at(case, solid, 0.5, 0.5, 0.25)


def test_should_build_the_same_car_on_both_sides_of_the_centre_line():
    case = make_case("box", "gt3rs", DIMS, cells=300_000)
    solid = lattice_solid(case, [box_part()], DIMS)
    assert np.array_equal(solid, solid[:, ::-1, :])


def test_should_give_the_car_about_its_real_volume():
    case = make_case("box", "gt3rs", DIMS, cells=300_000)
    volume = lattice_solid(case, [box_part()], DIMS).sum() * case.h ** 3
    assert 0.8 * 0.18 < volume < 1.3 * 0.18

def test_should_rest_the_car_on_the_road_and_leave_the_road_row_to_the_road():
    case = make_case("box", "gt3rs", DIMS, cells=300_000)
    on_ground = Part("body", extrude_polygon(np.array([[0.0, -0.3], [1.0, -0.3], [1.0, 0.3], [0.0, 0.3]]), 0.0, 0.4), "paint")
    solid = lattice_solid(case, [on_ground], DIMS)
    assert not solid[:, :, 0].any()
    assert solid[:, :, 1].any()



def tyre_at(x):
    ring = sector_solid(0.09, 0.15, 0.15, 0.28, 0.0, 2 * np.pi, n=48)
    return Part("tyre", Mesh(ring.verts + np.array([x, 0.0, 0.15]), ring.faces), "tire")


def test_should_fill_the_wedge_under_each_tyre_down_to_the_road_and_nowhere_else():
    case = make_case("box", "gt3rs", DIMS, cells=300_000)
    floor = Part("floor", extrude_polygon(np.array([[0.4, -0.25], [0.6, -0.25], [0.6, 0.25], [0.4, 0.25]]), 1.5 * case.h, 0.3), "paint")
    solid = lattice_solid(case, [tyre_at(0.2), tyre_at(0.8), floor], DIMS)
    x = case.origin[0] + case.h * np.arange(case.shape[0])
    y = np.abs(case.origin[1] + case.h * np.arange(case.shape[1]))
    zone = ((np.abs(x - 0.2) < 0.15) | (np.abs(x - 0.8) < 0.15))[:, None] & ((y >= 0.15) & (y <= 0.28))[None, :]
    under_floor = ((x > 0.41) & (x < 0.59))[:, None] & (y < 0.24)[None, :]
    assert (solid[:, :, 2] & zone).sum() > 8
    assert np.array_equal(solid[:, :, 1] & zone, solid[:, :, 2] & zone)
    assert solid[:, :, 2][under_floor].all() and not solid[:, :, 1][under_floor].any()
