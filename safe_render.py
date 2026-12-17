"""Run Blender gently: lowest priority, paused while the laptop is busy, stopped if memory runs short.

.venv/bin/python safe_render.py -P blender/scene.py -- build/porsche build/look 64 hero
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from carviz.guard import Limits, check, parse_free_percent, paused_next

BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
LIMITS = Limits(min_free_pct=25, max_rss_gb=6.0, pause_load=18.0, resume_load=10.0)
THREADS = "3"


def free_percent() -> int | None:
    out = subprocess.run(["memory_pressure"], capture_output=True, text=True, timeout=30).stdout
    return parse_free_percent(out)


def rss_gb(pid: int) -> float:
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return int(out) / 1024**2 if out else 0.0


def wait_for_room() -> None:
    """Start only when the laptop is calm and has memory to spare (other jobs may be running)."""
    while True:
        load, free = os.getloadavg()[0], free_percent()
        if free is None:
            raise RuntimeError("cannot read free memory (memory_pressure), refusing to start a render blind")
        if load < LIMITS.resume_load and free >= LIMITS.min_free_pct + 15:
            return
        print(f"waiting for the laptop: load {load:.0f}, free memory {free}%", flush=True)
        time.sleep(60)


def stop(proc: subprocess.Popen) -> None:
    os.killpg(proc.pid, signal.SIGCONT)
    os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


def _exit_on_signal(signum, _frame) -> None:
    sys.exit(128 + signum)


def main(args: list[str]) -> int:
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _exit_on_signal)
    wait_for_room()
    log = Path("build/logs") / f"render-{time.strftime('%H%M%S')}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    peak_rss, min_free, max_load = 0.0, 100, 0.0
    paused, paused_for, unknown = False, 0.0, 0
    with open(log, "w") as out:
        proc = subprocess.Popen(["nice", "-n", "19", BLENDER, "-b", "--factory-startup", "-t", THREADS, *args],
                                stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while proc.poll() is None:
                time.sleep(3)
                free, rss, load = free_percent(), rss_gb(proc.pid), os.getloadavg()[0]
                peak_rss, max_load = max(peak_rss, rss), max(max_load, load)
                min_free = min(min_free, free) if free is not None else min_free
                was_paused = paused
                paused = paused_next(paused, load, LIMITS)
                if paused != was_paused:
                    os.killpg(proc.pid, signal.SIGSTOP if paused else signal.SIGCONT)
                    print(f"{'paused' if paused else 'resumed'} at load {load:.0f}", flush=True)
                paused_for += 3 if paused else 0
                unknown = unknown + 1 if free is None else 0
                reason = check(free, rss, LIMITS, unknown_streak=unknown)
                if reason:
                    stop(proc)
                    print(f"STOPPED to protect the laptop: {reason}. Log: {log}", flush=True)
                    return 2
        finally:
            if proc.poll() is None:
                stop(proc)
    saved = [l.strip() for l in log.read_text().splitlines() if "Saved:" in l or "Error" in l or "Traceback" in l]
    print("\n".join(saved[-10:]))
    print(f"exit {proc.returncode} in {(time.time() - start) / 60:.1f} min | peak Blender {peak_rss:.1f} GB | "
          f"lowest free memory {min_free}% | highest load {max_load:.1f} | paused {paused_for / 60:.1f} min | log {log}",
          flush=True)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
