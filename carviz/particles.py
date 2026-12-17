"""Particles drifting along streamlines, for the animated wind-tunnel shots."""

import numpy as np

MIN_SPEED = 0.05
WAKE_FADE = (5.2, 6.2)


def wake_fade(x: float) -> float:
    """1 up to just behind the car, then down to 0, so the slow wake doesn't fill with bunched-up arrows."""
    start, end = WAKE_FADE
    return float(np.clip((end - x) / (end - start), 0.0, 1.0))


def travel_times(points: np.ndarray, speed: np.ndarray) -> np.ndarray:
    """Time to reach each point from the line start, moving at the local (normalised) air speed."""
    ds = np.linalg.norm(np.diff(points, axis=0), axis=1)
    mid = np.maximum(0.5 * (speed[1:] + speed[:-1]), MIN_SPEED)
    return np.r_[0.0, np.cumsum(ds / mid)]


def where_at(times: np.ndarray, values: np.ndarray, t: float) -> np.ndarray:
    return np.array([np.interp(t, times, values[:, k]) for k in range(values.shape[1])])


def arrow_polygon(tip: np.ndarray, direction: np.ndarray, length: float, width: float) -> list[tuple[float, float]]:
    d = direction / max(np.linalg.norm(direction), 1e-9)
    side = np.array([-d[1], d[0]])
    base = tip - d * length
    return [tuple(tip), tuple(base + side * width / 2), tuple(base - side * width / 2)]
