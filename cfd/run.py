"""Solve one car and rear-wing option with FluidX3D, then save app lines with the measured forces.

.venv/bin/python -m cfd.run porsche-992-gt3rs gt3rs
.venv/bin/python -m cfd.run all    # every car and wing without a result yet, one at a time
.venv/bin/python -m cfd.run lines  # redraw the lines of every finished run from its saved flow
"""

import os
import sys
import time
from pathlib import Path

import numpy as np

from carviz.wings import VARIANTS
from cars import catalog
from cfd import solver
from cfd.case import Case, make_case, read_field, read_forces, read_solid, write_case
from cfd.solid import lattice_solid
from cfd.streams import app_lines, crop, crop_grid

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "build" / "cfd"
ASSETS = ROOT / "build" / "app"


def solve_case(folder: Path, case: Case, parts, dims: tuple[float, float, float], run=solver.run_solver) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    solid = lattice_solid(case, parts, dims)
    write_case(folder, case, solid)
    seconds = run(folder)
    return {**trace_case(folder, case, solid, dims[0]), "seconds": seconds}


def trace_case(folder: Path, case: Case, solid: np.ndarray, length: float) -> dict:
    from flow_build import packed

    lines = app_lines(read_field(folder, case), crop_grid(case), crop(solid, case), length)
    points, speed, counts = packed(lines)
    return {"points": points, "speed": speed, "counts": counts, **read_forces(folder, case),
            "cells": int(np.prod(case.shape)), "h": case.h}


def retrace_case(folder: Path, case: Case, length: float) -> dict:
    return trace_case(folder, case, read_solid(folder, case), length)


def save_result(path: Path, result: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.tmp.npz")
    np.savez_compressed(tmp, **result)
    os.replace(tmp, path)


def pending(assets: Path, cars, wings) -> list[tuple[str, str]]:
    return [(car, wing) for car in cars for wing in wings if not (assets / car / f"cfd_{wing}.npz").exists()]


def run_all(pairs, solve) -> list[tuple[str, str, str]]:
    failed = []
    for car, wing in pairs:
        try:
            solve(car, wing)
        except (RuntimeError, ValueError, OSError) as err:
            print(f"{car} {wing}: failed, {err}", flush=True)
            failed.append((car, wing, str(err)))
    return failed


def solve_one(car: str, wing: str) -> None:
    if car not in catalog.CARS or wing not in VARIANTS:
        raise SystemExit(f"unknown car or wing: choose a car from {list(catalog.CARS)} and a wing from {list(VARIANTS)}")
    dims = catalog.dims(car)
    case = make_case(car, wing, dims)
    t0 = time.time()
    result = solve_case(CASES / car / wing, case, catalog.parts(car, wing), dims)
    save_result(ASSETS / car / f"cfd_{wing}.npz", result)
    print(f"{car} {wing}: {result['cells'] / 1e6:.1f}M cells at {case.h * 100:.1f} cm, solver {result['seconds']:.0f}s, "
          f"total {time.time() - t0:.0f}s, drag {result['drag_n']:.0f} N, downforce {result['downforce_n']:.0f} N, "
          f"{len(result['counts'])} lines", flush=True)


def finished(cases: Path, assets: Path, cars, wings) -> list[tuple[str, str]]:
    return [(car, wing) for car in cars for wing in wings
            if (cases / car / wing / "u_mean.bin").exists() and (assets / car / f"cfd_{wing}.npz").exists()]


def retrace_one(car: str, wing: str) -> None:
    path, dims = ASSETS / car / f"cfd_{wing}.npz", catalog.dims(car)
    with np.load(path) as old:
        seconds = float(old["seconds"])
    save_result(path, {**retrace_case(CASES / car / wing, make_case(car, wing, dims), dims[0]), "seconds": seconds})
    print(f"{car} {wing}: lines redrawn", flush=True)


def main(args: list[str]) -> None:
    if args in (["all"], ["lines"]):
        failed = (run_all(pending(ASSETS, catalog.CARS, VARIANTS), solve_one) if args == ["all"]
                  else run_all(finished(CASES, ASSETS, catalog.CARS, VARIANTS), retrace_one))
        if failed:
            raise SystemExit(f"{len(failed)} case(s) failed: " + "; ".join(f"{c} {w}" for c, w, _ in failed))
    elif len(args) == 2:
        solve_one(*args)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
