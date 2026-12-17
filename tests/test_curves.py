import numpy as np
import pytest

from carviz.curves import Rail, symmetric_profile


HALF = np.array([[0.0, 1.0], [0.6, 0.95], [1.0, 0.0], [0.6, -0.95], [0.0, -1.0]])


def test_should_pass_profile_through_every_control_point():
    out = symmetric_profile(HALF, [5, 5, 5, 5])
    for p in HALF:
        assert np.min(np.linalg.norm(out - p, axis=1)) < 1e-9


def test_should_close_profile_with_mirrored_half():
    out = symmetric_profile(HALF, [5, 5, 5, 5])
    assert len(out) == 40
    right = out[out[:, 0] > 1e-9]
    left = out[out[:, 0] < -1e-9]
    assert np.allclose(np.sort(right[:, 1]), np.sort(left[:, 1]))


def test_should_not_overshoot_between_control_heights():
    out = symmetric_profile(HALF, [20, 20, 20, 20])
    assert out[:, 1].max() <= 1.0 + 1e-9
    assert out[:, 0].max() <= 1.0 + 1e-9


def test_should_reject_segment_counts_that_do_not_match_points():
    with pytest.raises(ValueError):
        symmetric_profile(HALF, [3, 3])


def test_should_interpolate_rail_through_its_knots():
    rail = Rail([0.0, 1.0, 2.0], [0.0, 1.0, 0.0])
    assert rail(np.array([0.0, 1.0, 2.0])) == pytest.approx([0.0, 1.0, 0.0])
    assert 0.5 < float(rail(np.array([0.5]))[0]) < 1.0


def test_should_hold_end_values_outside_rail_range():
    rail = Rail([0.0, 1.0], [2.0, 3.0])
    assert rail(np.array([-1.0, 5.0])) == pytest.approx([2.0, 3.0])


def test_should_reject_unsorted_rail_knots():
    with pytest.raises(ValueError):
        Rail([0.0, 2.0, 1.0], [0.0, 0.0, 0.0])
