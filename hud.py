"""Engineering-screen overlay on a render: colour bar, test conditions, wing load.

.venv/bin/python hud.py build/look/hero.png build/final/hero_hud.png
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from carviz.palette import colour, tick_labels

FONT = "/System/Library/Fonts/Menlo.ttc"
TEXT = (210, 216, 224)
DIM = (120, 128, 138)
TITLE = "PORSCHE 911 GT3 RS (992)  /  VIRTUAL WIND TUNNEL"


def _font(size: int):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def overlay(src, dst, inlet_kmh: float, wing_downforce_n: float, title: str = TITLE) -> Path:
    img = draw_hud(Image.open(src).convert("RGB"), inlet_kmh, wing_downforce_n, title)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    img.save(dst)
    return Path(dst)


def wing_downforce(inlet_kmh: float, car: str = "porsche-992-gt3rs", wing: str = "gt3rs") -> float:
    """Kutta-Joukowski lift of the rear wing's bound vortex: rho * U * Gamma * span."""
    from cars import catalog

    u = inlet_kmh / 3.6
    return 1.225 * u * u * catalog.lift_area(car, wing)


def draw_hud(img: Image.Image, inlet_kmh: float, wing_downforce_n: float, title: str = TITLE) -> Image.Image:
    w, h = img.size
    s = w / 1920
    d = ImageDraw.Draw(img)
    small, mid = _font(round(13 * s)), _font(round(16 * s))
    pad = round(28 * s)
    d.text((pad, pad), title, font=mid, fill=TEXT)
    inlet_ms = inlet_kmh / 3.6
    d.text((pad, pad + round(26 * s)), f"INLET {inlet_kmh:.0f} km/h ({inlet_ms:.1f} m/s)   MOVING GROUND   YAW 0.0 deg",
           font=small, fill=DIM)
    d.text((w - pad - round(330 * s), pad), "REAR WING (HIGHLIGHTED)", font=small, fill=DIM)
    d.text((w - pad - round(330 * s), pad + round(20 * s)), f"DOWNFORCE  {wing_downforce_n / 1000:.2f} kN", font=mid, fill=TEXT)
    bar_x, bar_top, bar_h, bar_w = w - pad - round(16 * s), round(h * 0.28), round(h * 0.42), max(2, round(8 * s))
    t = np.linspace(1, 0, bar_h)
    rgb = (colour(t) * 255).astype(np.uint8)
    img.paste(Image.fromarray(np.repeat(rgb[:, None, :], bar_w, axis=1)), (bar_x, bar_top))
    labels = tick_labels(inlet_ms, 6)
    for i, label in enumerate(labels):
        y = bar_top + bar_h - round(i * (bar_h - 1) / (len(labels) - 1))
        d.line([(bar_x - round(6 * s), y), (bar_x - 1, y)], fill=DIM)
        d.text((bar_x - round(42 * s), y - round(7 * s)), label, font=small, fill=TEXT)
    d.text((bar_x - round(112 * s), bar_top + bar_h + round(14 * s)), "VEL: MAG [m/s]", font=small, fill=DIM)
    tabs = ["STREAMLINES", "PRESSURE", "WAKE", "PARTS"]
    x = pad
    for i, tab in enumerate(tabs):
        box_w = round((len(tab) * 8.2 + 28) * s)
        y0 = h - pad - round(26 * s)
        d.rectangle([x, y0, x + box_w, y0 + round(24 * s)], outline=TEXT if i == 0 else DIM,
                    fill=(40, 44, 50) if i == 0 else None)
        d.text((x + round(14 * s), y0 + round(5 * s)), tab, font=small, fill=TEXT if i == 0 else DIM)
        x += box_w + round(10 * s)
    d.text((w - pad - round(520 * s), h - pad - round(20 * s)),
           "SOLVER: potential flow + porous wake + lifting-line vortices", font=small, fill=DIM)
    return img


if __name__ == "__main__":
    overlay(sys.argv[1], sys.argv[2], inlet_kmh=200.0, wing_downforce_n=wing_downforce(200.0))
