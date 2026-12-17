import numpy as np
import pytest

from carviz.particles import arrow_polygon, travel_times, wake_fade, where_at


def test_should_take_longer_through_slow_air():
    pts = np.column_stack([np.linspace(0, 2, 3), np.zeros(3), np.zeros(3)])
    t = travel_times(pts, np.array([1.0, 1.0, 0.5]))
    assert t == pytest.approx([0.0, 1.0, 1.0 + 1.0 / 0.75])


def test_should_interpolate_screen_position_at_a_time():
    t = np.array([0.0, 1.0, 2.0])
    screen = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 20.0]])
    assert where_at(t, screen, 1.5) == pytest.approx([10.0, 10.0])


def test_should_clamp_times_beyond_the_line():
    t = np.array([0.0, 1.0])
    screen = np.array([[0.0, 0.0], [10.0, 0.0]])
    assert where_at(t, screen, 5.0) == pytest.approx([10.0, 0.0])


def test_should_point_arrow_tip_along_direction():
    poly = arrow_polygon(np.array([100.0, 50.0]), np.array([1.0, 0.0]), length=10, width=4)
    assert poly[0] == pytest.approx((100.0, 50.0))
    assert all(x < 100.0 for x, _ in poly[1:])


def test_should_not_divide_by_zero_for_still_air():
    pts = np.column_stack([np.linspace(0, 1, 2), np.zeros(2), np.zeros(2)])
    t = travel_times(pts, np.array([0.0, 0.0]))
    assert np.isfinite(t).all()


def test_should_fade_arrows_out_behind_the_car():
    assert wake_fade(4.0) == 1.0
    assert wake_fade(5.7) == pytest.approx(0.5)
    assert wake_fade(7.0) == 0.0
