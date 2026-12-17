import numpy as np
import pytest
from scipy.spatial import cKDTree

from carviz.body import loft_body
from carviz.mesh import edge_use_counts, signed_volume
from cars import porsche_991_gt3rs as car


@pytest.fixture(scope="module")
def body():
    return loft_body(car.body_rails(), stations=160)


def test_should_build_a_closed_watertight_body(body):
    counts = edge_use_counts(body.faces)
    assert set(counts.values()) == {2}


def test_should_have_outward_faces(body):
    assert signed_volume(body.verts, body.faces) > 0


def test_should_match_official_length_width_height(body):
    size = body.verts.max(axis=0) - body.verts.min(axis=0)
    assert size[0] == pytest.approx(car.LENGTH, rel=0.01)
    assert size[1] == pytest.approx(car.WIDTH, rel=0.01)
    assert body.verts[:, 2].max() == pytest.approx(car.HEIGHT, rel=0.01)


def test_should_be_mirror_symmetric(body):
    mirrored = body.verts * np.array([1.0, -1.0, 1.0])
    gap, _ = cKDTree(body.verts).query(mirrored)
    assert gap.max() < 1e-9


def test_should_place_wheels_at_official_wheelbase():
    front, rear = car.WHEELS["front"], car.WHEELS["rear"]
    assert rear.x - front.x == pytest.approx(car.WHEELBASE, abs=0.01)
