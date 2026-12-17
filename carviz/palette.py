"""Speed colours shared by the Blender lines and the on-screen colour bar."""

import numpy as np

SPEED_RANGE = (0.8, 1.35)
VELOCITY_RANGE = (20.0, 100.0)
SPEED_STOPS = [(0.0, (0.05, 0.12, 1.0)), (0.3, (0.0, 0.75, 1.0)), (0.5, (0.05, 0.95, 0.35)),
               (0.72, (1.0, 0.85, 0.05)), (1.0, (1.0, 0.08, 0.05))]


def colour(t: np.ndarray) -> np.ndarray:
    pos = np.array([p for p, _ in SPEED_STOPS])
    rgb = np.array([c for _, c in SPEED_STOPS])
    t = np.clip(t, 0, 1)
    return np.column_stack([np.interp(t, pos, rgb[:, k]) for k in range(3)])


def tick_labels(inlet_ms: float, count: int) -> list[str]:
    return [f"{v * inlet_ms:.0f}" for v in np.linspace(SPEED_RANGE[0], SPEED_RANGE[1], count)]
