import pytest

from carviz.wings import VARIANTS, wing_gamma, wing_variant
from cars import porsche_991_gt3rs as car


def test_should_keep_the_stock_wing_as_default():
    spec = wing_variant(car.WING, "gt3rs")
    assert spec == car.WING
    assert wing_gamma(spec, base=car.WING) == pytest.approx(0.23)


def test_should_make_more_downforce_at_steeper_angle():
    high = wing_variant(car.WING, "high")
    low = wing_variant(car.WING, "low")
    assert high.pitch_deg > car.WING.pitch_deg > low.pitch_deg
    assert wing_gamma(high, base=car.WING) > 0.23 > wing_gamma(low, base=car.WING)


def test_should_reject_unknown_wing_names():
    with pytest.raises(ValueError):
        wing_variant(car.WING, "rocket")


def test_should_list_every_variant_for_the_app():
    assert set(VARIANTS) == {"gt3rs", "high", "low"}
