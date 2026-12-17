import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from carviz.export import load_parts  # noqa: E402


def script_args() -> list[str]:
    return sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def mesh_object(name: str, verts: np.ndarray, faces: np.ndarray, collection=None) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    sizes = np.where(faces[:, 3] >= 0, 4, 3)
    loops = faces[faces >= 0]
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops.astype(np.int32))
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    me.polygons.foreach_set("loop_total", sizes.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    me.update()
    if me.validate():
        print(f"[mesh] {name}: geometry needed repairs")
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def boolean_solver() -> str:
    items = bpy.types.BooleanModifier.bl_rna.properties["solver"].enum_items.keys()
    return "MANIFOLD" if "MANIFOLD" in items else "EXACT"


def build_car(parts_path: str, materials: dict) -> dict[str, bpy.types.Object]:
    objects = {}
    cutters = []
    for part in load_parts(parts_path):
        ob = mesh_object(part.name, part.mesh.verts, part.mesh.faces)
        if part.role == "cutter":
            ob.hide_render = True
            ob.hide_viewport = True
            ob.display_type = "WIRE"
            cutters.append(ob)
        elif part.material in materials:
            ob.data.materials.append(materials[part.material])
        objects[part.name] = ob
    body = objects.get("body")
    if body is None:
        return objects
    for cutter in cutters:
        mod = body.modifiers.new(f"cut_{cutter.name}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = boolean_solver()
        mod.object = cutter
    split = body.modifiers.new("crease", "EDGE_SPLIT")
    split.split_angle = math.radians(40)
    return objects


def use_cycles(scene: bpy.types.Scene, samples: int, threads: int = 3) -> None:
    """CPU on a few cores: a GPU render compiles Metal kernels with every core and froze the laptop once."""
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True


def look_at(ob: bpy.types.Object, target) -> None:
    from mathutils import Vector

    direction = Vector(target) - ob.location
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(name: str, location, target, lens: float = 50.0, ortho_scale: float | None = None) -> bpy.types.Object:
    cam = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho_scale
    else:
        cam.lens = lens
    cam.clip_end = 200
    ob = bpy.data.objects.new(name, cam)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    look_at(ob, target)
    return ob


def render_to(scene, cam, path: str, res: tuple[int, int]) -> None:
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
