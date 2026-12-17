"""One wind-tunnel case for the FluidX3D solver: the box around a car, its run length and the files the solver reads and writes."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

AHEAD, BEHIND = 0.8, 1.8
SIDE = 1.75
TOP = 3.0
LBM_U = 0.075
SI_U = 200 / 3.6
SI_NU, SI_RHO = 1.48e-5, 1.225
CELLS_BUDGET = 24_000_000  # ~130 bytes a cell (GPU + host copies): about 3 GB, which fits beside other work on a 16 GB Mac
SETTLE_S, AVERAGE_S = 0.30, 0.15
SAMPLES = 30
LINES_BEFORE, LINES_AFTER = 1.5, 8.0
LINES_HALF_Y, LINES_TOP = 1.7, 2.2


@dataclass(frozen=True)
class Case:
    car: str
    wing: str
    h: float
    origin: tuple[float, float, float]
    shape: tuple[int, int, int]
    steps: int
    average_from: int
    average_every: int
    crop: tuple[tuple[int, int], tuple[int, int], tuple[int, int]]


def _grid(lo: np.ndarray, hi: np.ndarray, cells: int) -> tuple[float, tuple[int, int, int]]:
    h = float(np.prod(hi - lo) / cells) ** (1 / 3)
    while True:
        half_y = int(np.ceil(hi[1] / h))
        shape = (int(np.ceil((hi[0] - lo[0]) / h)) + 1, 2 * half_y + 1, int(np.ceil(hi[2] / h)) + 1)
        if np.prod(shape) <= cells:
            return h, shape
        h *= 1.01


def span(lo: float, hi: float, origin: float, h: float, n: int) -> tuple[int, int]:
    return max(0, int(np.floor((lo - origin) / h))), min(n, int(np.ceil((hi - origin) / h)) + 1)


def make_case(car: str, wing: str, dims: tuple[float, float, float], cells: int = CELLS_BUDGET,
              settle_s: float = SETTLE_S, average_s: float = AVERAGE_S) -> Case:
    length, width, height = dims
    lo = np.array([-AHEAD * length, -SIDE * width, 0.0])
    hi = np.array([length + BEHIND * length, SIDE * width, TOP * height])
    h, shape = _grid(lo, hi, cells)
    origin = (float(lo[0]), -h * (shape[1] // 2), 0.0)
    dt = LBM_U * h / SI_U
    average_from = round(settle_s / dt)
    steps = round((settle_s + average_s) / dt)
    crop = (
        span(-LINES_BEFORE, length + LINES_AFTER, origin[0], h, shape[0]),
        span(-LINES_HALF_Y, LINES_HALF_Y, origin[1], h, shape[1]),
        span(0.0, LINES_TOP, origin[2], h, shape[2]),
    )
    return Case(car, wing, h, origin, shape, steps, average_from, max(1, (steps - average_from) // SAMPLES), crop)


def write_case(folder: Path, case: Case, solid: np.ndarray) -> None:
    if solid.shape != case.shape:
        raise ValueError(f"solid is {solid.shape}, the grid is {case.shape}")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    np.ascontiguousarray(solid.transpose(2, 1, 0), dtype=np.uint8).tofile(folder / "solid.bin")
    (x0, x1), (y0, y1), (z0, z1) = case.crop
    values = {
        "nx": case.shape[0], "ny": case.shape[1], "nz": case.shape[2], "h": case.h,
        "lbm_u": LBM_U, "si_u": SI_U, "si_nu": SI_NU, "si_rho": SI_RHO,
        "steps": case.steps, "average_from": case.average_from, "average_every": case.average_every,
        "crop_x0": x0, "crop_x1": x1, "crop_y0": y0, "crop_y1": y1, "crop_z0": z0, "crop_z1": z1,
    }
    (folder / "case.txt").write_text("".join(f"{k} {v!r}\n" for k, v in values.items()))


def read_solid(folder: Path, case: Case) -> np.ndarray:
    nx, ny, nz = case.shape
    return np.fromfile(Path(folder) / "solid.bin", np.uint8).reshape(nz, ny, nx).transpose(2, 1, 0) > 0


def read_field(folder: Path, case: Case) -> np.ndarray:
    """The time-averaged velocity in the crop, as (x, y, z, 3) in units of the inlet speed."""
    cx, cy, cz = (b - a for a, b in case.crop)
    raw = np.fromfile(Path(folder) / "u_mean.bin", dtype="<f4")
    if raw.size != cx * cy * cz * 3:
        raise ValueError(f"u_mean.bin holds {raw.size} values, expected {cx * cy * cz * 3}")
    return raw.reshape(cz, cy, cx, 3).transpose(2, 1, 0, 3) / LBM_U


def read_forces(folder: Path, case: Case) -> dict:
    rows = np.loadtxt(Path(folder) / "forces.txt", ndmin=2)
    window = rows[rows[:, 0] >= case.average_from]
    if not len(window):
        raise ValueError("no force samples in the averaging window")
    return {"drag_n": float(window[:, 1].mean()), "downforce_n": float(-window[:, 3].mean()), "samples": len(window)}
