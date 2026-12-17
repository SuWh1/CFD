import numpy as np
from PIL import Image

from carviz.palette import SPEED_RANGE, colour, tick_labels
from hud import overlay


def test_should_map_slow_air_to_blue_and_fast_air_to_red():
    slow, fast = colour(np.array([0.0])), colour(np.array([1.0]))
    assert slow[0, 2] > slow[0, 0]
    assert fast[0, 0] > fast[0, 2]


def test_should_label_colour_bar_in_metres_per_second():
    labels = tick_labels(inlet_ms=55.6, count=3)
    assert labels[0] == f"{SPEED_RANGE[0] * 55.6:.0f}"
    assert labels[-1] == f"{SPEED_RANGE[1] * 55.6:.0f}"


def test_should_keep_render_size_and_draw_the_colour_bar(tmp_path):
    src = tmp_path / "r.png"
    Image.new("RGB", (800, 450), (0, 0, 0)).save(src)
    out = overlay(src, tmp_path / "o.png", inlet_kmh=200.0, wing_downforce_n=1457.0, title="TEST")
    img = np.asarray(Image.open(out))
    assert img.shape[:2] == (450, 800)
    assert img.reshape(-1, 3).max(axis=0).min() > 100
