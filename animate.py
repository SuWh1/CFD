"""Animated shot: a still render with white arrows drifting along the streamlines, plus the HUD.

.venv/bin/python animate.py build/porsche build/final hero [seconds]
Reads build/final/clean/<view>.png (rendered with noarrows) and build/porsche/screen_<view>.npz.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from carviz.particles import arrow_polygon, travel_times, wake_fade, where_at
from hud import draw_hud, wing_downforce

FPS = 30
RATE = 1.4
LINE_STEP = 6
SPACING = 2.4
SUPER = 2
INLET_KMH = 200.0


def particle_lines(folder: Path, view: str):
    flow = np.load(folder / "flow.npz")
    scr = np.load(folder / f"screen_{view}.npz")
    offsets = np.r_[0, np.cumsum(flow["counts"])]
    rng = np.random.default_rng(21)
    out = []
    for k in range(0, len(flow["counts"]), LINE_STEP):
        a, b = offsets[k], offsets[k + 1]
        if b - a < 4:
            continue
        times = travel_times(flow["points"][a:b].astype(float), flow["speed"][a:b].astype(float))
        n = max(1, int(times[-1] / SPACING))
        phases = rng.uniform(0, times[-1] + SPACING, n)
        xs = flow["points"][a:b, 0].astype(float)
        out.append((times, scr["screen"][a:b].astype(float), scr["visible"][a:b].astype(float), xs, phases))
    return out


def frame(background: Image.Image, lines, t: float) -> Image.Image:
    w, h = background.size
    layer = Image.new("L", (w * SUPER, h * SUPER), 0)
    draw = ImageDraw.Draw(layer)
    for times, screen, visible, xs, phases in lines:
        period = times[-1] + SPACING
        for phase in phases:
            tau = (phase + t * RATE) % period
            if tau > times[-1]:
                continue
            edge = min(tau / 0.6, (times[-1] - tau) / 0.6, 1.0)
            alpha = edge * float(np.interp(tau, times, visible)) * wake_fade(float(np.interp(tau, times, xs)))
            if alpha < 0.05:
                continue
            tip = where_at(times, screen, tau)
            back = where_at(times, screen, max(tau - 0.05, 0.0))
            if np.linalg.norm(tip - back) < 0.3:
                continue
            poly = arrow_polygon(tip * SUPER, (tip - back), length=13 * SUPER, width=6 * SUPER)
            draw.polygon(poly, fill=int(235 * alpha))
    mask = layer.resize((w, h), Image.LANCZOS)
    white = Image.new("RGB", (w, h), (255, 255, 255))
    return Image.composite(white, background, mask)


def main(folder: Path, final_dir: Path, view: str, seconds: float = 10.0) -> Path:
    background = Image.open(final_dir / "clean" / f"{view}.png").convert("RGB")
    lines = particle_lines(folder, view)
    w, h = background.size
    out = final_dir / f"{view}.mp4"
    enc = subprocess.Popen(
        ["nice", "-n", "19", "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "slow",
         "-pix_fmt", "yuv420p", "-threads", "2", str(out)],
        stdin=subprocess.PIPE,
    )
    downforce = wing_downforce(INLET_KMH)
    try:
        for f in range(int(seconds * FPS)):
            img = draw_hud(frame(background, lines, f / FPS), INLET_KMH, downforce)
            enc.stdin.write(img.tobytes())
    finally:
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {view} (exit {enc.returncode})")
    draw_hud(frame(background, lines, 2.0), INLET_KMH, downforce).save(final_dir / f"{view}_hud.png")
    return out


if __name__ == "__main__":
    folder, final_dir = Path(sys.argv[1]), Path(sys.argv[2])
    for view in sys.argv[3:]:
        print("wrote", main(folder, final_dir, view), flush=True)
