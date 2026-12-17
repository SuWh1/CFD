import numpy as np


class Rail:
    """Smooth, overshoot-free curve value(x) through knots, held constant beyond its ends."""

    def __init__(self, xs, values) -> None:
        xs = np.asarray(xs, dtype=float)
        values = np.asarray(values, dtype=float)
        if xs.ndim != 1 or xs.shape != values.shape or xs.size < 2:
            raise ValueError("rail needs matching 1D knot and value arrays with at least 2 knots")
        if np.any(np.diff(xs) <= 0):
            raise ValueError("rail knots must be strictly increasing")
        from scipy.interpolate import PchipInterpolator  # Blender's Python has no scipy; only the build needs it

        self._f = PchipInterpolator(xs, values)
        self._lo, self._hi = float(xs[0]), float(xs[-1])

    def __call__(self, x: np.ndarray) -> np.ndarray:
        return self._f(np.clip(np.asarray(x, dtype=float), self._lo, self._hi))


def symmetric_profile(half: np.ndarray, counts: list[int]) -> np.ndarray:
    """Closed loop through a half profile (first and last points on y=0), mirrored about y=0.

    Shape-preserving (PCHIP per coordinate over chord length), so no bulge beyond the points.
    """
    from scipy.interpolate import PchipInterpolator

    half = np.asarray(half, dtype=float)
    if len(counts) != len(half) - 1:
        raise ValueError(f"need {len(half) - 1} segment counts, got {len(counts)}")
    flip = np.array([-1.0, 1.0])
    padded = np.concatenate([half[1:2] * flip, half, half[-2:-1] * flip])
    s = np.concatenate([[0.0], np.cumsum(np.maximum(np.linalg.norm(np.diff(padded, axis=0), axis=1), 1e-7))])
    fy, fz = PchipInterpolator(s, padded[:, 0]), PchipInterpolator(s, padded[:, 1])
    knots = s[1:-1]
    samples = np.concatenate(
        [knots[i] + (knots[i + 1] - knots[i]) * np.arange(n) / n for i, n in enumerate(counts)] + [knots[-1:]]
    )
    right = np.column_stack([fy(samples), fz(samples)])
    right[[0, -1], 0] = 0.0
    return np.concatenate([right, right[-2:0:-1] * flip])
