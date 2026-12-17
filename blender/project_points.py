"""Where every streamline point lands on screen for a view, and whether the car hides it.

blender -b --factory-startup -P blender/project_points.py -- build/porsche 1920x1080 hero side rear34
"""

import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import build_car, script_args  # noqa: E402
from materials import car_materials  # noqa: E402
from scene import VIEWS, view_camera  # noqa: E402
from common import reset_scene  # noqa: E402


def project(scene, cam, pts: np.ndarray, size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = size
    deps = bpy.context.evaluated_depsgraph_get()
    origin = cam.matrix_world.translation
    screen = np.zeros((len(pts), 2), np.float32)
    visible = np.zeros(len(pts), bool)
    for i, p in enumerate(pts):
        co = Vector(p)
        ndc = world_to_camera_view(scene, cam, co)
        screen[i] = (ndc.x * size[0], (1 - ndc.y) * size[1])
        if ndc.z <= 0 or not (-0.05 < ndc.x < 1.05 and -0.05 < ndc.y < 1.05):
            continue
        ray = co - origin
        dist = ray.length
        hit, loc, *_ = scene.ray_cast(deps, origin, ray.normalized(), distance=dist - 0.01)
        visible[i] = not hit
    return screen, visible


def main():
    args = script_args()
    folder, size = args[0], tuple(map(int, args[1].split("x")))
    views = [a for a in args[2:] if a in VIEWS]
    scene = reset_scene()
    build_car(os.path.join(folder, "parts.npz"), car_materials(folder))
    flow = np.load(os.path.join(folder, "flow.npz"))
    for name in views:
        screen, visible = project(scene, view_camera(name), flow["points"].astype(float), size)
        np.savez_compressed(os.path.join(folder, f"screen_{name}.npz"), screen=screen, visible=visible, size=size)
        print(f"[project] {name}: {visible.mean():.0%} of points visible", flush=True)


main()
