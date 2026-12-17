"""Build FluidX3D with the wind-tunnel setup and run one case without straining the laptop.

.venv/bin/python -m cfd.solver   # builds external/FluidX3D/bin/windtunnel
"""

import os
import platform
import re
import shutil
import subprocess
import time
from pathlib import Path

from carviz.guard import Limits, check

ROOT = Path(__file__).resolve().parent.parent
FLUIDX3D = ROOT / "external" / "FluidX3D"
SETUP = Path(__file__).resolve().parent / "setup.cpp"
BINARY = FLUIDX3D / "bin" / "windtunnel"
SOURCE = "https://github.com/ProjectPhysX/FluidX3D.git"
NEEDED = ("FP16S", "FORCE_FIELD", "EQUILIBRIUM_BOUNDARIES", "MOVING_BOUNDARIES", "SUBGRID")
OFF = ("BENCHMARK",)
LIMITS = Limits(min_free_pct=15, max_rss_gb=8.0)
OUTPUTS = ("u_mean.bin", "forces.txt", "solver.log")


def configure_defines(text: str) -> str:
    for name in NEEDED + OFF:
        pattern = re.compile(rf"^(//)?#define {name}\b", re.M)
        if not pattern.search(text):
            raise ValueError(f"defines.hpp has no {name} switch; FluidX3D may have renamed it")
        text = pattern.sub(("//" if name in OFF else "") + f"#define {name}", text, count=1)
    return text


def build_solver() -> Path:
    if not (FLUIDX3D / "src").exists():
        subprocess.run(["git", "clone", "--depth", "1", SOURCE, str(FLUIDX3D)], check=True)
    shutil.copyfile(SETUP, FLUIDX3D / "src" / "setup.cpp")
    defines = FLUIDX3D / "src" / "defines.hpp"
    defines.write_text(configure_defines(defines.read_text()))
    target = "macOS" if platform.system() == "Darwin" else "Linux"
    subprocess.run(["nice", "-n", "10", "make", target, "-j4", "LDFLAGS_X11=", "LDLIBS_X11="], cwd=FLUIDX3D, check=True)
    shutil.copy2(FLUIDX3D / "bin" / "FluidX3D", BINARY)
    return BINARY


def _free_percent() -> int | None:
    from safe_render import free_percent

    return free_percent()


def _wait_for_room() -> None:
    from safe_render import wait_for_room

    wait_for_room()


def _rss_gb(pid: int) -> float:
    from safe_render import rss_gb

    return rss_gb(pid)


def run_solver(folder: Path, binary: Path = BINARY, timeout_s: float = 3600, limits: Limits = LIMITS) -> float:
    """Run one case at low priority; stop it if memory runs short. Returns the run time in seconds."""
    folder = Path(folder)
    for name in OUTPUTS:
        (folder / name).unlink(missing_ok=True)
    _wait_for_room()
    start, unknown = time.time(), 0
    with (folder / "solver.log").open("w") as out:
        proc = subprocess.Popen(["nice", "-n", "10", str(binary)], cwd=binary.parent, stdout=out, stderr=subprocess.STDOUT,
                                env={**os.environ, "CFD_CASE": str(folder.resolve())})
        try:
            while proc.poll() is None:
                time.sleep(2)
                free = _free_percent()
                unknown = unknown + 1 if free is None else 0
                reason = check(free, _rss_gb(proc.pid), limits, unknown_streak=unknown)
                if reason or time.time() - start > timeout_s:
                    raise RuntimeError(f"solver stopped: {reason or 'took too long'}; log in {folder / 'solver.log'}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    if proc.returncode != 0 or not (folder / "u_mean.bin").exists():
        raise RuntimeError(f"solver failed with exit {proc.returncode}; log in {folder / 'solver.log'}")
    return time.time() - start


if __name__ == "__main__":
    print(build_solver())
