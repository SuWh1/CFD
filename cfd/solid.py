"""The car as solid cells on a case grid."""

import numpy as np

from carviz.flow import Grid
from cars.catalog import find_wheels
from cfd.case import Case, span

MARGIN = 0.15
ROAD_ROWS = 1


def lattice_solid(case: Case, parts, dims: tuple[float, float, float]) -> np.ndarray:
    """Solid cells for the +y half of the car around its bounding box, mirrored onto the -y side."""
    from flow_build import solid_mask

    length, width, height = dims
    h, centre = case.h, case.shape[1] // 2
    i0, i1 = span(-MARGIN, length + MARGIN, case.origin[0], h, case.shape[0])
    half_y = min(int(np.ceil((width / 2 + MARGIN) / h)) + 1, centre + 1)
    top = min(int(np.ceil((height + MARGIN) / h)) + 1, case.shape[2])
    half = solid_mask(Grid(origin=(case.origin[0] + i0 * h, 0.0, case.origin[2]), h=h, shape=(i1 - i0, half_y, top)), parts)
    solid = np.zeros(case.shape, bool)
    solid[i0:i1, centre:centre + half_y, :top] = half
    solid[i0:i1, centre - half_y + 1:centre + 1, :top] |= half[:, ::-1]
    solid[:, :, :ROAD_ROWS] = False
    x = case.origin[0] + h * np.arange(case.shape[0])
    y = np.abs(case.origin[1] + h * np.arange(case.shape[1]))
    for w in find_wheels(parts):
        y0, y1 = sorted((abs(w.y0), abs(w.y1)))
        under = (np.abs(x - w.x) < w.radius)[:, None] & ((y >= y0) & (y <= y1))[None, :]
        # a contact plinth: air the road drags into the curved wedge under a tyre has nowhere to go and blew up the fine grid
        solid[:, :, ROAD_ROWS] |= under & solid[:, :, ROAD_ROWS + 1]
    return solid

