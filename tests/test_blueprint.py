import numpy as np
import pytest

from carviz.blueprint import column_extent, silhouette, to_metres


def outline_canvas(gap=False):
    img = np.ones((40, 60))
    img[10, 10:50] = 0
    img[30, 10:50] = 0
    img[10:31, 10] = 0
    img[10:31, 49] = 0
    if gap:
        img[10, 30] = 1
    return img


def test_should_fill_interior_of_closed_outline():
    mask = silhouette(outline_canvas())
    assert mask[20, 30]
    assert not mask[5, 5]
    assert not mask[35, 30]


def test_should_close_small_gaps_in_outline():
    mask = silhouette(outline_canvas(gap=True), close_px=1)
    assert mask[20, 30]


def test_should_report_top_and_bottom_of_each_column():
    mask = silhouette(outline_canvas())
    top, bottom = column_extent(mask)
    assert top[30] == 10
    assert bottom[30] == 30
    assert np.isnan(top[0])


def test_should_map_pixels_to_metres_with_ground_as_zero():
    x, z = to_metres(np.array([100.0, 200.0]), np.array([295.0, 195.0]), origin_px=(100.0, 295.0), m_per_px=0.005)
    assert x == pytest.approx([0.0, 0.5])
    assert z == pytest.approx([0.0, 0.5])


def test_should_reject_non_2d_images():
    with pytest.raises(ValueError):
        silhouette(np.ones((4, 4, 3)))
