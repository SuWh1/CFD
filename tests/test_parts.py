import numpy as np
import pytest

from carviz.mesh import edge_use_counts, signed_volume
from carviz.parts import arch_cutter, tire
from cars import porsche_991_gt3rs as car


@pytest.mark.parametrize("axle", ["front", "rear"])
def test_should_make_closed_tire_with_official_diameter_and_width(axle):
    wheel = car.WHEELS[axle]
    m = tire(wheel, side=1)
    assert set(edge_use_counts(m.faces).values()) == {2}
    assert signed_volume(m.verts, m.faces) > 0
    radial = np.hypot(m.verts[:, 0] - wheel.x, m.verts[:, 2] - wheel.z)
    assert radial.max() == pytest.approx(wheel.radius, rel=1e-3)
    assert m.verts[:, 1].max() == pytest.approx(wheel.outer_y, abs=1e-6)
    assert np.ptp(m.verts[:, 1]) == pytest.approx(wheel.width, rel=0.02)


def test_should_mirror_tire_to_left_side():
    wheel = car.WHEELS["front"]
    assert tire(wheel, side=-1).verts[:, 1].min() == pytest.approx(-wheel.outer_y, abs=1e-6)


def test_should_make_arch_cutter_reaching_outside_the_body():
    wheel = car.WHEELS["rear"]
    m = arch_cutter(wheel, side=1)
    assert m.verts[:, 1].max() > car.WIDTH / 2
    assert m.verts[:, 1].min() < wheel.outer_y - wheel.width
    assert signed_volume(m.verts, m.faces) > 0
