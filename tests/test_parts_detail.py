import numpy as np
import pytest

from carviz.mesh import edge_use_counts, signed_volume
from carviz.parts import rim
from carviz.primitives import airfoil, ellipsoid, extrude_polygon, sector_solid, spoke
from cars import porsche_991_gt3rs as car


def closed(m):
    return set(edge_use_counts(m.faces).values()) == {2}


def test_should_extrude_star_shaped_polygon_to_closed_prism_of_right_volume():
    square = np.array([[0.0, 0.0], [2.0, 0.0], [2.0, 1.0], [0.0, 1.0]])
    m = extrude_polygon(square, 0.0, 0.5)
    assert closed(m)
    assert signed_volume(m.verts, m.faces) == pytest.approx(1.0)


def test_should_make_ellipsoid_with_given_radii():
    m = ellipsoid((1.0, 2.0, 3.0), (0.3, 0.2, 0.1), segments=96, rings=48)
    assert closed(m)
    assert signed_volume(m.verts, m.faces) == pytest.approx(4 / 3 * np.pi * 0.3 * 0.2 * 0.1, rel=0.01)
    assert m.verts.max(axis=0) == pytest.approx([1.3, 2.2, 3.1], abs=1e-6)


def test_should_make_closed_sector_solid_between_radii():
    m = sector_solid(0.1, 0.2, -0.05, 0.05, 0.0, np.pi / 2, n=64)
    assert closed(m)
    expected = 0.25 * np.pi * (0.2**2 - 0.1**2) * 0.1
    assert signed_volume(m.verts, m.faces) == pytest.approx(expected, rel=0.01)


def test_should_make_closed_spoke_between_hub_and_rim():
    m = spoke(0.07, 0.24, angle=0.3, depth_hub=-0.06, depth_rim=-0.01)
    assert closed(m)
    r = np.hypot(m.verts[:, 0], m.verts[:, 2])
    assert r.min() == pytest.approx(0.07, abs=0.01)
    assert r.max() == pytest.approx(0.24, abs=0.01)


@pytest.mark.parametrize("axle", ["front", "rear"])
def test_should_fit_rim_inside_tire(axle):
    wheel = car.WHEELS[axle]
    parts = rim(wheel, side=1)
    for m in parts.values():
        assert closed(m)
        assert signed_volume(m.verts, m.faces) > 0
        radial = np.hypot(m.verts[:, 0] - wheel.x, m.verts[:, 2] - wheel.z)
        assert radial.max() <= wheel.rim_radius + 0.02
        assert m.verts[:, 1].max() <= wheel.outer_y


def test_should_make_airfoil_wing_with_span_and_chord():
    m = airfoil(chord=0.35, span=1.6, thickness=0.12, camber=0.06, pitch_deg=10.0)
    assert closed(m)
    assert signed_volume(m.verts, m.faces) > 0
    assert np.ptp(m.verts[:, 1]) == pytest.approx(1.6, rel=1e-6)
    assert np.ptp(m.verts[:, 0]) == pytest.approx(0.35 * np.cos(np.radians(10)), rel=0.05)
