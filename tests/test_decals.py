import numpy as np
import pytest

from carviz.decals import Shape, ViewMap, mirrored, render_mask


def test_should_fill_polygon_into_its_channel_and_leave_others_empty():
    view = ViewMap(box=(0, 0, 100, 50), scale=2)
    img = render_mask(view, [Shape("glass", [(10, 10), (40, 10), (40, 30), (10, 30)])], blur=0)
    assert img.shape == (100, 200, 3)
    assert img[40, 50, 0] == pytest.approx(1.0)
    assert img[40, 50, 1] == 0 and img[40, 50, 2] == 0
    assert img[5, 5, 0] == 0


def test_should_stroke_open_lines_as_gaps():
    view = ViewMap(box=(0, 0, 100, 50), scale=2)
    img = render_mask(view, [Shape("gap", [(10, 25), (90, 25)], width=1.0, closed=False)], blur=0)
    assert img[50, 100, 2] == pytest.approx(1.0)
    assert img[40, 100, 2] == 0


def test_should_mirror_shape_about_centre_line():
    s = mirrored(Shape("trim", [(10, 5), (20, 5), (20, 8)]), centre=50.0, axis=0)
    assert s.points == [(90, 5), (80, 5), (80, 8)]


def test_should_map_object_coordinates_to_texture_uv():
    view = ViewMap(box=(100, 0, 300, 100), scale=1)
    u_a, u_b = view.uv_affine(px_per_m=200.0, px_origin=100.0, sign=1.0, axis="u")
    assert u_a * 0.0 + u_b == pytest.approx(0.0)
    assert u_a * 1.0 + u_b == pytest.approx(1.0)
    v_a, v_b = view.uv_affine(px_per_m=100.0, px_origin=100.0, sign=-1.0, axis="v")
    assert v_a * 0.0 + v_b == pytest.approx(0.0)
    assert v_a * 1.0 + v_b == pytest.approx(1.0)
