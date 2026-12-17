import numpy as np
import pytest

from carviz.flow import Grid
from cfd.case import Case
from cfd.streams import app_lines, crop, crop_grid


def test_should_place_the_crop_grid_where_the_saved_field_starts():
    case = Case("car", "gt3rs", 0.1, (-1.0, -0.5, 0.0), (10, 11, 6), 10, 5, 1, ((2, 6), (1, 4), (0, 3)))
    grid = crop_grid(case)
    assert grid.origin == pytest.approx((-0.8, -0.4, 0.0)) and grid.h == 0.1 and grid.shape == (4, 3, 3)
    assert crop(np.arange(660).reshape(10, 11, 6), case).shape == (4, 3, 3)


def test_should_keep_straight_lines_that_brush_a_plate_in_even_air():
    grid = Grid(origin=(-1.5, -1.7, 0.0), h=0.05, shape=(91, 69, 45))
    field = np.zeros(grid.shape + (3,), np.float32)
    field[..., 0] = 1.0
    solid = np.zeros(grid.shape, bool)
    solid[30:51, 24:45, 10] = True
    lines = app_lines(field, grid, solid, length=1.0, n_y=12, n_z=10, max_len=4.0)
    assert lines
    for line in lines:
        assert line.points[0, 0] == pytest.approx(-1.2)
        assert np.ptp(line.points[:, 1]) < grid.h + 0.01 and np.ptp(line.points[:, 2]) < grid.h + 0.01
        assert line.speed == pytest.approx(1.0, abs=1e-4)
    assert any(abs(line.points[0, 2] - 0.5) < 0.1 and abs(line.points[0, 1]) < 0.5 for line in lines)


def test_should_never_trace_a_line_through_the_slit_under_a_tyre():
    grid = Grid(origin=(-1.5, -1.7, 0.0), h=0.05, shape=(91, 69, 45))
    field = np.zeros(grid.shape + (3,), np.float32)
    field[..., 0], field[..., 2] = 1.0, -0.25
    solid = np.zeros(grid.shape, bool)
    solid[30:40, 24:45, 1:12] = True
    lines = app_lines(field, grid, solid, length=1.0, n_y=24, n_z=16, max_len=4.0)
    for line in lines:
        p = line.points
        under = (p[:, 0] > 0.0) & (p[:, 0] < 0.45) & (p[:, 1] > -0.5) & (p[:, 1] < 0.5) & (p[:, 2] < 0.05)
        assert not under.any() and (p[:, 2] >= 0).all()


def test_should_end_a_line_where_the_air_nearly_stops_instead_of_letting_it_wander_down():
    grid = Grid(origin=(-1.5, -1.7, 0.0), h=0.05, shape=(91, 69, 45))
    x = grid.origin[0] + grid.h * np.arange(grid.shape[0])
    field = np.zeros(grid.shape + (3,), np.float32)
    field[..., 0] = np.where(x > 1.0, 0.05, 1.0)[:, None, None]
    field[..., 2] = np.where(x > 1.0, -0.05, 0.0)[:, None, None]
    solid = np.zeros(grid.shape, bool)
    solid[30:40, 24:45, 1:12] = True
    lines = app_lines(field, grid, solid, length=1.0, n_y=24, n_z=16, max_len=4.0)
    assert lines and max(line.points[:, 0].max() for line in lines) < 1.1
