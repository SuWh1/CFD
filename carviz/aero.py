from dataclasses import dataclass

import numpy as np

from carviz.flow import Grid, lamb_oseen_segment

FAR = 60.0


@dataclass(frozen=True)
class WakeSpec:
    """Separated wake behind the car modelled as a porous region that recovers downstream."""

    x0: float
    half_width: float
    z_centre: float
    half_height: float
    k_min: float
    decay: float
    growth: float


def wake_strength(p: np.ndarray, spec: WakeSpec) -> np.ndarray:
    """0 outside the wake, up to 1 at its core just behind the car."""
    dx = p[:, 0] - spec.x0
    grow = 1 + spec.growth * np.maximum(dx, 0)
    s = np.sqrt((p[:, 1] / (spec.half_width * grow)) ** 2 + ((p[:, 2] - spec.z_centre) / (spec.half_height * grow)) ** 2)
    radial = np.clip((1.15 - s) / 0.3, 0, 1)
    radial = radial * radial * (3 - 2 * radial)
    ramp = np.clip((dx + 0.15) / 0.15, 0, 1)
    return radial * ramp * np.exp(-np.maximum(dx, 0) / spec.decay)


def wake_porosity(grid: Grid, spec: WakeSpec) -> np.ndarray:
    pts = np.stack(np.meshgrid(*(grid.axis(k) for k in range(3)), indexing="ij"), axis=-1).reshape(-1, 3)
    return (1 - (1 - spec.k_min) * wake_strength(pts, spec)).reshape(grid.shape)


def horseshoe_velocity(p: np.ndarray, x_qc: float, z: float, span: float, gamma: float, core: float) -> np.ndarray:
    """Downforce wing: bound vortex pointing -y at the quarter chord, trailing legs to +x."""
    a, b = np.array([x_qc, span / 2, z]), np.array([x_qc, -span / 2, z])
    far_a, far_b = a + [FAR, 0, 0], b + [FAR, 0, 0]
    return (lamb_oseen_segment(p, far_a, a, gamma, core) + lamb_oseen_segment(p, a, b, gamma, core)
            + lamb_oseen_segment(p, b, far_b, gamma, core))
