"""Final look: dark studio, decal paint, highlighted wing, airflow.

blender -b --factory-startup -P blender/scene.py -- build/porsche out_dir [samples] [views] [WxH] [noflow] [noarrows] [file.blend]
"""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import build_car, camera, render_to, reset_scene, script_args, use_cycles  # noqa: E402
from flowviz import arrows, streamlines  # noqa: E402
from materials import car_materials  # noqa: E402
from studio import dark_studio  # noqa: E402

VIEWS = {
    "hero": dict(location=(-3.6, -4.4, 2.2), target=(2.4, 0.0, 0.45), lens=32),
    "front34": dict(location=(-1.7, -2.5, 1.05), target=(0.9, -0.25, 0.5), lens=35),
    "rear34": dict(location=(7.4, -3.6, 1.9), target=(2.6, 0.0, 0.55), lens=35),
    "side": dict(location=(2.27, -9.5, 0.62), target=(2.27, 0.0, 0.62), lens=50),
    "top": dict(location=(2.27, 0.0, 11.0), target=(2.27, 0.0, 0.0), lens=50),
    "front": dict(location=(-8.0, 0.0, 0.75), target=(0.0, 0.0, 0.6), lens=50),
}


def view_camera(name: str):
    cam = camera(name, **VIEWS[name])
    if name == "top":
        cam.rotation_euler = (0, 0, 0)
    return cam


def parse(args: list[str]) -> dict:
    opts = args[3:]
    sizes = [tuple(map(int, o.split("x"))) for o in opts if "x" in o and o.replace("x", "").isdigit()]
    return {
        "folder": args[0],
        "out_dir": args[1],
        "samples": int(args[2]) if len(args) > 2 else 96,
        "views": [o for o in opts if o in VIEWS],
        "size": sizes[0] if sizes else (1600, 900),
        "flow": "noflow" not in opts,
        "arrows": "noarrows" not in opts,
        "blend": next((o for o in opts if o.endswith(".blend")), None),
    }


def build_scene(o: dict) -> bpy.types.Scene:
    scene = reset_scene()
    build_car(os.path.join(o["folder"], "parts.npz"), car_materials(o["folder"]))
    dark_studio(scene)
    if o["flow"] and os.path.exists(os.path.join(o["folder"], "flow.npz")):
        streamlines(o["folder"])
        if o["arrows"]:
            arrows(o["folder"])
        scene.cycles_curves.shape = "RIBBONS"
    use_cycles(scene, o["samples"])
    return scene


def main():
    o = parse(script_args())
    os.makedirs(o["out_dir"], exist_ok=True)
    scene = build_scene(o)
    for name in o["views"]:
        render_to(scene, view_camera(name), os.path.join(o["out_dir"], f"{name}.png"), o["size"])
    if o["blend"]:
        if "hero" in VIEWS and scene.camera is None:
            scene.camera = view_camera("hero")
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(o["blend"]))


if __name__ == "__main__":
    main()
