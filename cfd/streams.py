"""Streamlines for the app, traced through the averaged CFD flow."""

import numpy as np

from carviz.flow import Grid, Line, sample, signed_distance, streamlines
from cfd.case import Case

STOP_SPEED = 0.25  # of the inlet speed: the averaged flow in dead air has no real direction, lines there drift down tyres and wakes


def crop_grid(case: Case) -> Grid:
    lo = [a for a, _ in case.crop]
    return Grid(
        origin=tuple(o + case.h * i for o, i in zip(case.origin, lo)),
        h=case.h,
        shape=tuple(b - a for a, b in case.crop),
    )


def crop(array: np.ndarray, case: Case) -> np.ndarray:
    (x0, x1), (y0, y1), (z0, z1) = case.crop
    return array[x0:x1, y0:y1, z0:z1]


def app_lines(field: np.ndarray, grid: Grid, solid: np.ndarray, length: float,
              n_y: int = 36, n_z: int = 22, max_len: float = 12.0) -> list[Line]:
    from flow_build import body_lines, seeds

    walls = solid.copy()
    walls[:, :, 0] |= grid.origin[2] <= 0.0
    traced = streamlines(seeds(n_y, n_z), lambda p: sample(field, grid, p, mirror_y=False), grid,
                         signed_distance(walls, grid), step=0.02, max_len=max_len, min_speed=STOP_SPEED)
    return body_lines(traced, signed_distance(solid, grid), length, grid)
