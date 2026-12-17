import numpy as np
import pytest

from carviz.flow import (
    Grid, curl_noise, lamb_oseen_segment, potential_flow, sample, signed_distance, streamlines, voxelize,
)
from carviz.primitives import ellipsoid


@pytest.fixture(scope="module")
def sphere_case():
    grid = Grid(origin=(-3.0, 0.0, 0.0), h=0.06, shape=(101, 34, 51))
    solid = voxelize(ellipsoid((0.0, 0.0, 1.5), (0.5, 0.5, 0.5), segments=64, rings=32), grid)
    field = potential_flow(grid, solid, porosity=np.ones(grid.shape))
    return grid, solid, field


def test_should_voxelize_sphere_with_correct_volume():
    grid = Grid(origin=(-1.0, -1.0, -1.0), h=0.04, shape=(51, 51, 51))
    solid = voxelize(ellipsoid((0.0, 0.0, 0.0), (0.6, 0.6, 0.6), segments=64, rings=32), grid)
    assert solid.sum() * grid.h**3 == pytest.approx(4 / 3 * np.pi * 0.6**3, rel=0.03)


def test_should_give_free_stream_without_any_body():
    grid = Grid(origin=(0.0, 0.0, 0.0), h=0.1, shape=(20, 8, 8))
    field = potential_flow(grid, np.zeros(grid.shape, bool), porosity=np.ones(grid.shape))
    v = sample(field, grid, np.array([[1.0, 0.3, 0.4]]))
    assert v[0] == pytest.approx([1.0, 0.0, 0.0], abs=1e-6)


def test_should_speed_up_over_sphere_like_potential_theory(sphere_case):
    grid, _, field = sphere_case
    v_top = sample(field, grid, np.array([[0.0, 0.0, 2.08]]))[0]
    v_front = sample(field, grid, np.array([[-0.62, 0.0, 1.5]]))[0]
    assert np.linalg.norm(v_top) == pytest.approx(1 + 0.5 * (0.5 / 0.58) ** 3, rel=0.08)
    assert np.linalg.norm(v_front) < 0.75


def test_should_measure_signed_distance_positive_outside(sphere_case):
    grid, solid, _ = sphere_case
    sdf = signed_distance(solid, grid)
    i_out = grid.index(np.array([[-2.0, 0.5, 1.5]]))[0]
    i_in = grid.index(np.array([[0.0, 0.0, 1.5]]))[0]
    assert sdf[tuple(i_out)] > 1.0
    assert sdf[tuple(i_in)] < -0.3


def test_should_keep_streamlines_outside_the_body(sphere_case):
    grid, solid, field = sphere_case
    sdf = signed_distance(solid, grid)
    seeds = np.array([[-2.5, y, z] for y in (0.0, 0.1, 0.3) for z in (1.3, 1.5, 1.7)])
    lines = streamlines(seeds, lambda p: sample(field, grid, p), grid, sdf, step=0.03, max_len=6.0)
    for line in lines:
        pts = line.points
        assert pts[-1, 0] > 2.5
        d = sample(sdf[..., None], grid, pts)[:, 0]
        assert d.min() > -0.02


def test_should_match_point_vortex_far_from_core():
    a, b = np.array([0.0, -50.0, 0.0]), np.array([0.0, 50.0, 0.0])
    v = lamb_oseen_segment(np.array([[0.0, 0.0, 1.0]]), a, b, gamma=2 * np.pi, core=0.01)[0]
    assert np.linalg.norm(v) == pytest.approx(1.0, rel=1e-3)
    assert abs(v[1]) < 1e-9


def test_should_make_divergence_free_turbulence():
    rng = np.random.default_rng(1)
    noise = curl_noise(rng, modes=24, scale=0.3)
    p = rng.uniform(-1, 1, (50, 3))
    eps = 1e-5
    div = sum((noise(p + eps * e)[:, i] - noise(p - eps * e)[:, i]) / (2 * eps) for i, e in enumerate(np.eye(3)))
    assert np.abs(div).max() < 1e-4


def test_should_fill_space_walled_in_on_all_sides_counting_the_mirror_half():
    from carviz.flow import enclosed

    half_box = np.zeros((20, 12, 20), bool)
    half_box[5:15, 0:6, [5, 14]] = True
    half_box[[5, 14], 0:6, 5:15] = True
    half_box[5:15, 5, 5:15] = True
    inside = enclosed(half_box)
    assert inside[6:14, 0:5, 6:14].all()
    assert not inside[:, 7:, :].any()


def test_should_leave_the_gap_under_a_floorless_body_open():
    from carviz.flow import enclosed

    hood = np.zeros((20, 12, 20), bool)
    hood[5:15, 0:6, 14] = True
    hood[[5, 14], 0:6, 8:15] = True
    hood[5:15, 5, 8:15] = True
    assert not enclosed(hood)[7:13, 1:4, 9:13].any()


def test_should_fill_a_leaky_shell_without_growing_it():
    from carviz.flow import solid_from_surface

    shell = np.zeros((20, 20, 20), bool)
    shell[5:15, 5:15, [5, 14]] = True
    shell[5:15, [5, 14], 5:15] = True
    shell[[5, 14], 5:15, 5:15] = True
    shell[14, 9, 9] = False
    solid = solid_from_surface(shell)
    box = np.zeros_like(shell)
    box[5:15, 5:15, 5:15] = True
    assert solid[6:14, 6:14, 6:14].all()
    assert not solid[~box].any()
