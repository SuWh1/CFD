"""Clay preview: blueprint-matched orthographic views plus one 3/4 view.

blender -b --factory-startup -P blender/preview.py -- build/porsche/parts.npz out_dir
"""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import build_car, camera, render_to, reset_scene, script_args, use_cycles

import cars.porsche_991_gt3rs as car


def clay(name, color, rough):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes["Principled BSDF"] if m.use_nodes else None
    if bsdf is None:
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return m


def main():
    parts_path, out_dir = script_args()[:2]
    os.makedirs(out_dir, exist_ok=True)
    scene = reset_scene()
    grey = clay("paint", (0.55, 0.55, 0.57), 0.35)
    mats = {"paint": grey, "tire": clay("tire", (0.03, 0.03, 0.03), 0.8), "rim": clay("rim", (0.2, 0.2, 0.21), 0.3),
            "nut": clay("nut", (0.6, 0.6, 0.6), 0.2), "disc": clay("disc", (0.3, 0.3, 0.3), 0.5),
            "caliper": clay("caliper", (0.7, 0.05, 0.05), 0.4), "lens": clay("lens", (0.85, 0.85, 0.9), 0.05),
            "chrome": clay("chrome", (0.8, 0.8, 0.8), 0.1), "wing": clay("wing", (0.7, 0.08, 0.06), 0.4),
            "carbon": clay("carbon", (0.05, 0.05, 0.05), 0.4)}
    build_car(parts_path, mats)
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.5, 0.52, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    scene.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (0.6, 0.2, 0.8)
    scene.collection.objects.link(sun)
    use_cycles(scene, 48)

    x0, x1 = float(car.mx(478)), float(car.mx(1486))
    z0, z1 = float(car.mz(305)), float(car.mz(0))
    w = x1 - x0
    side = camera("side", ((x0 + x1) / 2, -20, (z0 + z1) / 2), ((x0 + x1) / 2, 0, (z0 + z1) / 2), ortho_scale=w)
    render_to(scene, side, f"{out_dir}/side.png", (2016, round(2016 * (z1 - z0) / w)))

    y_half = float(car.my(531 - 300))
    top = camera("top", ((x0 + x1) / 2, 0, 20), ((x0 + x1) / 2, 0, 0), ortho_scale=w)
    top.rotation_euler = (0, 0, 0)
    render_to(scene, top, f"{out_dir}/top.png", (2016, round(2016 * 2 * y_half / w)))

    fw = float(car.my(233))
    front = camera("front", (-20, 0, (z0 + z1) / 2), (0, 0, (z0 + z1) / 2), ortho_scale=2 * fw)
    render_to(scene, front, f"{out_dir}/front.png", (930, round(930 * (z1 - z0) / (2 * fw))))

    close = camera("close", (-1.6, -2.6, 1.15), (0.9, -0.3, 0.45), lens=40)
    render_to(scene, close, f"{out_dir}/close.png", (1600, 900))
    persp = camera("persp", (-3.2, -4.6, 1.9), (2.0, 0, 0.45), lens=40)
    render_to(scene, persp, f"{out_dir}/persp.png", (1600, 900))
    persp2 = camera("persp2", (7.0, -4.4, 2.2), (2.3, 0, 0.5), lens=40)
    render_to(scene, persp2, f"{out_dir}/persp_rear.png", (1600, 900))


main()
