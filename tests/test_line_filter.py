import numpy as np

from carviz.flow import Line
from carviz.lines import hugging


def straight(z):
    x = np.linspace(-1, 5, 61)
    return Line(np.column_stack([x, np.zeros_like(x), np.full_like(x, z)]), np.ones_like(x))


def fake_distance(p):
    return p[:, 2] - 1.0


def test_should_keep_lines_that_pass_close_to_the_body():
    keep = hugging([straight(1.05), straight(1.5)], fake_distance, max_dist=0.1, x_range=(0.0, 4.0))
    assert keep.tolist() == [True, False]


def test_should_ignore_closeness_outside_the_car_length():
    line = straight(1.5)
    pts = line.points.copy()
    pts[pts[:, 0] > 4.5, 2] = 1.02
    keep = hugging([Line(pts, line.speed)], fake_distance, max_dist=0.1, x_range=(0.0, 4.0))
    assert keep.tolist() == [False]
