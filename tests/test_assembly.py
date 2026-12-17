import numpy as np
import pytest

from carviz.assembly import bar, frame_on_surface, headlight, tube_x, wing
from carviz.body import loft_body
from carviz.mesh import edge_use_counts, signed_volume, vertex_normals
from cars import porsche_991_gt3rs as car


def closed(m):
    return set(edge_use_counts(m.faces).values()) == {2}


@pytest.fixture(scope="module")
def body():
    return loft_body(car.body_rails(), stations=200)


def test_should_point_vertex_normals_outward_on_cube_like_body(body):
    n = vertex_normals(body.verts, body.faces)
    top = np.argmax(body.verts[:, 2])
    assert n[top, 2] > 0.9


def test_should_build_orthonormal_frame_with_normal_from_surface(body):
    origin, basis = frame_on_surface(body, np.array([0.48, 0.68, 0.66]))
    assert np.allclose(basis.T @ basis, np.eye(3), atol=1e-9)
    assert basis[:, 2] @ (origin - np.array([0.48, 0.0, 0.3])) > 0


def test_should_sit_headlight_lens_on_body_surface(body):
    spec = car.HEADLIGHT
    lens, bowl = headlight(body, spec, side=1)
    assert closed(lens) and closed(bowl)
    centre = lens.verts.mean(axis=0)
    gap = np.min(np.linalg.norm(body.verts - centre, axis=1))
    assert gap < 0.05


def test_should_make_closed_bar_between_points():
    m = bar(np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), width=0.1, thick=0.02)
    assert closed(m)
    assert signed_volume(m.verts, m.faces) == pytest.approx(0.1 * 0.02 * 1.0, rel=1e-6)


def test_should_make_hollow_exhaust_tube_along_x():
    m = tube_x(x0=0.0, x1=0.1, centre=(0.0, 0.2), r_out=0.05, r_in=0.04)
    assert closed(m)
    assert signed_volume(m.verts, m.faces) == pytest.approx(np.pi * (0.05**2 - 0.04**2) * 0.1, rel=0.01)


def test_should_mount_wing_on_uprights_that_reach_the_deck():
    parts = wing(car.WING)
    plane, uprights = parts["wing"], parts["uprights"]
    assert closed(plane) and closed(uprights)
    assert np.ptp(plane.verts[:, 1]) == pytest.approx(car.WING.span, rel=0.01)
    assert uprights.verts[:, 2].max() >= plane.verts[:, 2].min() - 0.01
    assert uprights.verts[:, 2].min() <= car.WING.deck_z + 1e-6
