import numpy as np
import pytest

from carviz.lines import simplify


def test_should_reduce_straight_line_to_its_two_ends():
    pts = np.column_stack([np.linspace(0, 1, 50), np.zeros(50), np.zeros(50)])
    assert simplify(pts, tol=1e-4).tolist() == [0, 49]


def test_should_keep_every_corner_of_a_zigzag():
    pts = np.array([[0, 0, 0], [1, 1, 0], [2, 0, 0], [3, 1, 0], [4, 0, 0]], dtype=float)
    assert simplify(pts, tol=1e-3).tolist() == [0, 1, 2, 3, 4]


def test_should_stay_within_tolerance_of_a_curved_line():
    t = np.linspace(0, np.pi, 400)
    pts = np.column_stack([np.cos(t), np.sin(t), np.zeros_like(t)])
    keep = simplify(pts, tol=1e-3)
    assert len(keep) < 100
    for a, b in zip(keep[:-1], keep[1:]):
        seg = pts[b] - pts[a]
        rel = pts[a:b + 1] - pts[a]
        u = seg / np.linalg.norm(seg)
        dist = np.linalg.norm(rel - np.outer(rel @ u, u), axis=1)
        assert dist.max() <= 1e-3 + 1e-12


def test_should_keep_points_where_only_the_colour_value_changes():
    pts = np.column_stack([np.linspace(0, 1, 11), np.zeros(11), np.zeros(11), np.r_[np.zeros(5), 1.0, np.zeros(5)]])
    assert 5 in simplify(pts, tol=1e-3).tolist()


@pytest.mark.parametrize("n", [0, 1, 2])
def test_should_return_all_points_of_tiny_lines(n):
    assert simplify(np.zeros((n, 3)), tol=1e-3).tolist() == list(range(n))
