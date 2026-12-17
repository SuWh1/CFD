"""Solve the flow around the built car and trace streamlines into build/<car>/flow.npz."""

import sys
import time
from pathlib import Path

import numpy as np

from carviz.aero import WakeSpec, horseshoe_velocity, wake_porosity, wake_strength
from carviz.export import Part, save_parts
from carviz.lines import hugging, simplify
from carviz.flow import (
    Grid, curl_noise, enclosed, potential_flow, sample, signed_distance, solid_from_surface, streamlines, surface_voxels,
)
from carviz.mesh import Mesh, merge
from carviz.wings import wing_variant
from cars import catalog

H = 0.035
GRID = Grid(origin=(-2.0, 0.0, 0.0), h=H, shape=(int(11.6 / H) + 1, int(2.6 / H) + 1, int(2.8 / H) + 1))
WING_CORE = 0.05
TURBULENCE = 0.15
LINE_TOL = 0.0005
NEAR_SIDE_Y = -0.25
NEAR_SIDE_MIN_Y = -0.7
SPEED_WEIGHT = LINE_TOL / 0.004


def solid_mask(grid: Grid, parts) -> np.ndarray:
    """The model is many open panels, so fill what its surface encloses instead of testing inside/outside."""
    surface = surface_voxels(merge(*(p.mesh for p in parts if p.role == "visible")), grid)
    return solid_from_surface(surface) | enclosed(surface)


DEFAULT_CAR = "porsche-992-gt3rs"
RAKE_Y = (-1.1, 1.1)
RAKE_Z = (0.05, 1.45)


def wake_for(car: str) -> WakeSpec:
    length, width, height = catalog.dims(car)
    return WakeSpec(
        x0=length - 0.17, half_width=width / 2 - 0.08, z_centre=0.4 * height, half_height=0.48 * height,
        k_min=0.18, decay=3.5, growth=0.12,
    )


def velocity_function(field: np.ndarray, grid: Grid, w, gamma: float, wake: WakeSpec):
    turb = curl_noise(np.random.default_rng(7), modes=48, scale=0.2)
    x_qc = w.le_x + 0.25 * w.chord * np.cos(np.radians(w.pitch_deg))
    z_w = w.le_z + 0.25 * w.chord * np.sin(np.radians(w.pitch_deg))

    def velocity(p: np.ndarray) -> np.ndarray:
        v = sample(field, grid, p)
        v += horseshoe_velocity(p, x_qc, z_w, w.span, gamma, WING_CORE)
        v += turb(p) * (TURBULENCE * wake_strength(p, wake))[:, None]
        return v

    return velocity


def seeds(n_y: int, n_z: int) -> np.ndarray:
    """A rake of seeds in tidy rows, nudged a little so the lines do not stack into moire."""
    y, z = np.meshgrid(np.linspace(*RAKE_Y, n_y), np.linspace(*RAKE_Z, n_z))
    jitter = np.random.default_rng(5).uniform(-0.15, 0.15, (2, y.size))
    y = y.ravel() + jitter[0] * np.ptp(RAKE_Y) / n_y
    z = z.ravel() + jitter[1] * np.ptp(RAKE_Z) / n_z
    return np.column_stack([np.full(y.size, -1.2), y, z])


def body_lines(lines, sdf: np.ndarray, length: float, grid: Grid = GRID):
    """Lines that brush the car, plus a few free-stream lines for context."""
    near = hugging(lines, lambda p: sample(sdf[..., None], grid, p)[:, 0], max_dist=0.06, x_range=(0.0, length + 0.2))
    context = np.random.default_rng(9).random(len(lines)) < 0.08
    return [line for line, keep in zip(lines, near | context) if keep]


def arrow_mesh(lines, every: float = 1.1, length: float = 0.06, radius: float = 0.0085, line_step: int = 16) -> Mesh | None:
    from carviz.mesh import revolve

    cone = revolve(np.array([[0.0, 0.0], [radius, 0.0], [0.0, length]]), 10)
    cones = []
    rng = np.random.default_rng(3)
    for k, line in enumerate(lines):
        if k % line_step or len(line.points) < 4:
            continue
        seg = np.linalg.norm(np.diff(line.points, axis=0), axis=1)
        s = np.r_[0, np.cumsum(seg)]
        for target in np.arange(0.3 + rng.uniform(0, every), s[-1] - 0.1, every):
            i = int(np.searchsorted(s, target))
            if not (-0.8 < line.points[i, 0] < 6.8 and abs(line.points[i, 1]) < 1.2 and line.points[i, 2] < 1.5):
                continue
            d = line.points[min(i + 1, len(s) - 1)] - line.points[max(i - 1, 0)]
            d /= max(np.linalg.norm(d), 1e-9)
            u = np.cross(d, [0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0.0, 0.0])
            u /= np.linalg.norm(u)
            basis = np.column_stack([u, np.cross(d, u), d])
            cones.append(Mesh(cone.verts @ basis.T + line.points[i], cone.faces))
    return merge(*cones) if cones else None


def solve(car: str = DEFAULT_CAR, wing: str = "gt3rs", n_y: int = 36, n_z: int = 22):
    """Lines around the car with the named rear-wing option, plus the field for later use."""
    wing_spec = wing_variant(catalog.wing_spec(car), wing)
    wake = wake_for(car)
    t0 = time.time()
    solid = solid_mask(GRID, catalog.parts(car, wing))
    field = potential_flow(GRID, solid, wake_porosity(GRID, wake), tol=1e-6)
    sdf = signed_distance(solid, GRID)
    velocity = velocity_function(field, GRID, wing_spec, catalog.wing_circulation(car, wing), wake)
    traced = streamlines(seeds(n_y, n_z), velocity, GRID, sdf, step=0.02, max_len=12.0)
    lines = body_lines(traced, sdf, catalog.dims(car)[0])
    print(f"{len(traced)} lines traced, {len(lines)} kept, in {time.time() - t0:.1f}s", flush=True)
    return lines, field, solid


def packed(lines):
    """Lines without sub-pixel detail: points, speed and per-line point counts."""
    kept = [simplify(np.column_stack([l.points, l.speed * SPEED_WEIGHT]), tol=LINE_TOL) for l in lines]
    pts = np.concatenate([l.points[k] for l, k in zip(lines, kept)]).astype(np.float32)
    spd = np.concatenate([l.speed[k] for l, k in zip(lines, kept)]).astype(np.float32)
    return pts, spd, np.array([len(k) for k in kept])


def main(folder: Path, car: str = DEFAULT_CAR) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    save_parts(folder / "parts.npz", catalog.parts(car))
    lines, field, solid = solve(car, n_y=40, n_z=26)
    # every render camera (blender/scene.py VIEWS) sits on the -y side, where near lines would hide the car
    lines = [l for l in lines if np.median(l.points[:, 1]) > NEAR_SIDE_Y and l.points[:, 1].min() > NEAR_SIDE_MIN_Y]
    pts, spd, counts = packed(lines)
    print(f"points {sum(len(l.points) for l in lines)} -> {len(pts)} after dropping sub-pixel detail", flush=True)
    np.savez_compressed(folder / "flow.npz", points=pts, speed=spd, counts=counts)
    arrows = arrow_mesh(lines)
    save_parts(folder / "flow_parts.npz", [Part("arrows", arrows, "arrow")] if arrows else [])
    np.savez_compressed(folder / "field.npz", field=field.astype(np.float32), solid=solid, origin=GRID.origin, h=GRID.h)
    print("saved", folder, f"{time.time() - t0:.1f}s")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "build/porsche992"), sys.argv[2] if len(sys.argv) > 2 else DEFAULT_CAR)
