"""Build every mesh of the car into build/<car>/parts.npz."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from carviz.decals import render_mask
from carviz.assembly import bar, headlight, tube_x, wing
from carviz.body import loft_body
from carviz.export import Part, save_parts
from carviz.mesh import merge
from carviz.parts import arch_cutter, rim, tire
from carviz.primitives import ellipsoid, extrude_polygon, prism_x
from cars import porsche_991_gt3rs as car
from cars import porsche_991_gt3rs_decals as decals

SIDES = ((1, "l"), (-1, "r"))


def splitter(rails) -> np.ndarray:
    s = car.SPLITTER
    xs = np.linspace(rails.x_front, s["x_back"], 40)
    hw = rails.w(xs) - 0.012
    left = np.column_stack([xs, hw])[::-1]
    tip = np.array([[s["x_tip"], 0.0]])
    right = np.column_stack([xs, -hw])
    return extrude_polygon(np.concatenate([left, tip, right]), s["z0"], s["z1"])


def mirrors():
    m = car.MIRROR
    out = []
    for side, tag in SIDES:
        c = np.array(m["centre"]) * np.array([1, side, 1])
        stalk_from = np.array(m["stalk_from"]) * np.array([1, side, 1])
        head = ellipsoid(c, m["radii"])
        stalk = bar(stalk_from, c - np.array([0.0, side * 0.05, 0.0]), width=0.035, thick=0.018, width_dir=(1, 0, 0))
        out.append(Part(f"mirror_{tag}", merge(head, stalk), "paint"))
    return out


def car_parts(wing_spec=car.WING) -> list[Part]:
    rails = car.body_rails()
    body = loft_body(rails, stations=420)
    parts = [Part("body", body, "paint"), Part("splitter", splitter(rails), "carbon")]
    for axle, wheel in car.WHEELS.items():
        for side, tag in SIDES:
            parts.append(Part(f"tire_{axle}_{tag}", tire(wheel, side), "tire"))
            parts.append(Part(f"arch_{axle}_{tag}", arch_cutter(wheel, side), "none", role="cutter"))
            for name, mesh in rim(wheel, side).items():
                parts.append(Part(f"{name}_{axle}_{tag}", mesh, name))
    for i, outline in enumerate(car.front_intakes()):
        parts.append(Part(f"intake_{i}", prism_x(outline, -0.3, 0.2), "none", role="cutter"))
    for side, tag in SIDES:
        lens, bowl = headlight(body, car.HEADLIGHT, side)
        parts += [Part(f"headlight_{tag}", lens, "lens"), Part(f"headlight_bowl_{tag}", bowl, "chrome")]
    for name, mesh in wing(wing_spec).items():
        parts.append(Part(name, mesh, "wing" if name == "wing" else "paint"))
    parts += mirrors()
    e = car.EXHAUST
    pipes = [tube_x(e["x0"], e["x1"], (s * e["y"], e["z"]), e["r_out"], e["r_in"]) for s in (1, -1)]
    parts.append(Part("exhaust", merge(*pipes), "chrome"))
    return parts


def write_decals(folder: Path) -> None:
    """Mask images per blueprint view plus how object coordinates map onto each."""
    sx, sy, sz = 1 / car.SX, 1 / car.SY, 1 / car.SZ
    axes = {
        "side": (("x", sx, car.PX_FRONT, 1.0), ("z", sz, car.PX_GROUND, -1.0)),
        "top": (("x", sx, car.PX_FRONT, 1.0), ("y", sy, decals.TOP_CENTRE, -1.0)),
        "front": (("y", sy, decals.FRONT_CENTRE, 1.0), ("z", sz, car.PX_GROUND, -1.0)),
        "rear": (("y", sy, decals.REAR_CENTRE, 1.0), ("z", sz, car.PX_GROUND_REAR, -1.0)),
    }
    manifest = {}
    for name, view in decals.VIEWS.items():
        img = render_mask(view, decals.SHAPES[name]())
        Image.fromarray((img * 255).astype(np.uint8)).save(folder / f"mask_{name}.png")
        (ua, ub), (va, vb) = (view.uv_affine(k, o, s, axis) for (_, k, o, s), axis in zip(axes[name], "uv"))
        manifest[name] = {"image": f"mask_{name}.png", "u": [axes[name][0][0], ua, ub], "v": [axes[name][1][0], va, vb]}
    (folder / "decals.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "build/porsche/parts.npz")
    save_parts(out, car_parts())
    write_decals(out.parent)
    print("saved", out)
