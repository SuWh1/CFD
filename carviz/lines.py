from typing import Callable

import numpy as np


def simplify(points: np.ndarray, tol: float) -> np.ndarray:
    """Indices of the points to keep so no dropped point is farther than tol from its kept segment.

    Works in any dimension, so a colour value can ride along as an extra coordinate (Douglas-Peucker)."""
    pts = np.asarray(points, dtype=float)
    n = len(pts)
    if n <= 2:
        return np.arange(n)
    keep = np.zeros(n, bool)
    keep[[0, -1]] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        seg = pts[b] - pts[a]
        rel = pts[a + 1 : b] - pts[a]
        length = np.linalg.norm(seg)
        if length < 1e-12:
            dist = np.linalg.norm(rel, axis=1)
        else:
            u = seg / length
            dist = np.linalg.norm(rel - np.outer(rel @ u, u), axis=1)
        i = int(np.argmax(dist))
        if dist[i] > tol:
            k = a + 1 + i
            keep[k] = True
            stack += [(a, k), (k, b)]
    return np.flatnonzero(keep)


def hugging(lines, distance: Callable[[np.ndarray], np.ndarray], max_dist: float, x_range: tuple[float, float]) -> np.ndarray:
    """Which lines come within max_dist of the body somewhere along the car's length."""
    keep = []
    for line in lines:
        along = (line.points[:, 0] >= x_range[0]) & (line.points[:, 0] <= x_range[1])
        keep.append(bool(along.any() and distance(line.points[along]).min() < max_dist))
    return np.array(keep)
