"""The car as GLB for the browser app (materials carry only their names; the page styles them).

blender -b --factory-startup -P blender/export_glb.py -- build/porsche992 build/porsche992/app
"""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common import build_car, reset_scene, script_args  # noqa: E402

MATERIALS = (
    "paint", "window", "tire", "rim", "nut", "disc", "caliper", "lens", "light", "chrome", "carbon", "interior",
    "mount", "wing",
)


def main() -> None:
    src, dst = script_args()[:2]
    os.makedirs(dst, exist_ok=True)
    reset_scene()
    materials = {name: bpy.data.materials.new(name) for name in MATERIALS}
    objects = build_car(os.path.join(src, "parts.npz"), materials)
    keep = [ob for ob in objects.values() if ob.visible_get()]
    unnamed = sorted({ob.name for ob in keep if not ob.data.materials})
    if unnamed:
        raise SystemExit(f"parts without a known material: {unnamed[:5]}")
    for ob in keep:
        ob.select_set(True)
    out = os.path.join(dst, "car.glb")
    bpy.ops.export_scene.gltf(
        filepath=out, export_format="GLB", use_selection=True, export_apply=True, export_yup=False,
        export_texcoords=False, export_materials="EXPORT",
    )
    print(f"[export] {len(keep)} objects -> {out} ({os.path.getsize(out) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
