import numpy as np
import pytest

from carviz.mesh import Mesh, edge_use_counts, revolve, signed_volume


def unit_cube():
    v = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], dtype=float)
    f = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    return Mesh(v, f)


def test_should_count_every_cube_edge_twice():
    assert set(edge_use_counts(unit_cube().faces).values()) == {2}


def test_should_give_unit_volume_for_unit_cube():
    cube = unit_cube()
    assert signed_volume(cube.verts, cube.faces) == pytest.approx(1.0)


def test_should_revolve_profile_into_closed_solid_of_right_volume():
    r, h = 0.5, 0.2
    profile = np.array([[0.0, 0.0], [r, 0.0], [r, h], [0.0, h]])
    m = revolve(profile, segments=256)
    assert set(edge_use_counts(m.faces).values()) == {2}
    assert signed_volume(m.verts, m.faces) == pytest.approx(np.pi * r * r * h, rel=1e-3)


def test_should_translate_without_mutating_original():
    cube = unit_cube()
    moved = cube.translated((1.0, 2.0, 3.0))
    assert moved.verts[0] == pytest.approx([1.0, 2.0, 3.0])
    assert cube.verts[0] == pytest.approx([0.0, 0.0, 0.0])
