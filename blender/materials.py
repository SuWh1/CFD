import json
import os

import bpy

PAINT = (0.045, 0.047, 0.052)


def _principled(nodes, color, rough, metallic=0.0, coat=0.0, coat_rough=0.05):
    b = nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    return b


def simple(name, color, rough, metallic=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(_principled(nodes, color, rough, metallic, coat).outputs[0], out.inputs["Surface"])
    return m


def glass(name):
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    b = _principled(nodes, (0.9, 0.92, 0.95), 0.0)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = 1.5
    links.new(b.outputs[0], out.inputs["Surface"])
    return m


def highlight(name, color=(0.9, 0.04, 0.03), glow=1.2):
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    b = _principled(nodes, color, 0.35, coat=0.6)
    b.inputs["Emission Color"].default_value = (*color, 1.0)
    b.inputs["Emission Strength"].default_value = glow
    links.new(b.outputs[0], out.inputs["Surface"])
    return m


def _math(nodes, links, op, a, b=None, value=None):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    for i, src in enumerate((a, b)):
        if src is None:
            continue
        if isinstance(src, (int, float)):
            n.inputs[i].default_value = src
        else:
            links.new(src, n.inputs[i])
    if value is not None:
        n.inputs[1].default_value = value
    return n.outputs[0]


def decal_paint(name, folder, color=PAINT):
    """Car paint with projected masks: glass, black trim and recessed panel gaps."""
    manifest = json.load(open(os.path.join(folder, "decals.json")))
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    coord = nodes.new("ShaderNodeTexCoord")
    pos = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], pos.inputs[0])
    geo = nodes.new("ShaderNodeNewGeometry")
    nrm = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Normal"], nrm.inputs[0])
    axis = {"x": pos.outputs[0], "y": pos.outputs[1], "z": pos.outputs[2]}
    sharp = 4.0
    weight_src = {
        "side": _math(nodes, links, "ABSOLUTE", nrm.outputs[1]),
        "top": _math(nodes, links, "MAXIMUM", nrm.outputs[2], 0.0),
        "front": _math(nodes, links, "MAXIMUM", _math(nodes, links, "MULTIPLY", nrm.outputs[0], -1.0), 0.0),
        "rear": _math(nodes, links, "MAXIMUM", nrm.outputs[0], 0.0),
    }
    sums = {c: None for c in "rgb"}
    total = None
    for view, spec in manifest.items():
        u = _math(nodes, links, "MULTIPLY_ADD", axis[spec["u"][0]], spec["u"][1])
        u.node.inputs[2].default_value = spec["u"][2]
        v = _math(nodes, links, "MULTIPLY_ADD", axis[spec["v"][0]], spec["v"][1])
        v.node.inputs[2].default_value = spec["v"][2]
        uv = nodes.new("ShaderNodeCombineXYZ")
        links.new(u, uv.inputs[0])
        links.new(v, uv.inputs[1])
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(folder, spec["image"]))
        tex.image.colorspace_settings.name = "Non-Color"
        tex.extension = "CLIP"
        links.new(uv.outputs[0], tex.inputs[0])
        rgb = nodes.new("ShaderNodeSeparateColor")
        links.new(tex.outputs["Color"], rgb.inputs[0])
        w = _math(nodes, links, "POWER", weight_src[view], sharp)
        total = w if total is None else _math(nodes, links, "ADD", total, w)
        for i, c in enumerate("rgb"):
            term = _math(nodes, links, "MULTIPLY", rgb.outputs[i], w)
            sums[c] = term if sums[c] is None else _math(nodes, links, "ADD", sums[c], term)
    total = _math(nodes, links, "MAXIMUM", total, 1e-4)
    glass_f, trim_f, gap_f = (_math(nodes, links, "DIVIDE", sums[c], total) for c in "rgb")
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.002
    links.new(_math(nodes, links, "MULTIPLY", gap_f, -1.0), bump.inputs["Height"])
    paint = _principled(nodes, color, 0.33, coat=0.7, coat_rough=0.12)
    glass_b = _principled(nodes, (0.006, 0.007, 0.008), 0.02, coat=1.0, coat_rough=0.0)
    trim_b = _principled(nodes, (0.008, 0.008, 0.009), 0.55)
    gap_b = _principled(nodes, (0.0, 0.0, 0.0), 0.9)
    for b in (paint, glass_b, trim_b, gap_b):
        links.new(bump.outputs[0], b.inputs["Normal"])
    shader = paint.outputs[0]
    for factor, b in ((glass_f, glass_b), (trim_f, trim_b), (gap_f, gap_b)):
        mix = nodes.new("ShaderNodeMixShader")
        links.new(factor, mix.inputs[0])
        links.new(shader, mix.inputs[1])
        links.new(b.outputs[0], mix.inputs[2])
        shader = mix.outputs[0]
    links.new(shader, out.inputs["Surface"])
    return m


def car_materials(decal_folder):
    has_decals = os.path.exists(os.path.join(decal_folder, "decals.json"))
    return {
        "paint": decal_paint("paint", decal_folder) if has_decals else simple("paint", PAINT, 0.3, coat=1.0),
        "window": simple("window", (0.004, 0.004, 0.005), 0.03, coat=1.0),
        "light": simple("light", (0.14, 0.14, 0.15), 0.12, metallic=1.0),
        "interior": simple("interior", (0.02, 0.02, 0.021), 0.7),
        "mount": simple("mount", (0.015, 0.015, 0.016), 0.4, coat=0.4),
        "tire": simple("tire", (0.018, 0.018, 0.019), 0.82),
        "rim": simple("rim", (0.08, 0.08, 0.085), 0.28, metallic=1.0),
        "nut": simple("nut", (0.5, 0.5, 0.52), 0.2, metallic=1.0),
        "disc": simple("disc", (0.25, 0.25, 0.26), 0.45, metallic=1.0),
        "caliper": simple("caliper", (0.05, 0.05, 0.055), 0.4, coat=0.5),
        "lens": glass("lens"),
        "chrome": simple("chrome", (0.06, 0.06, 0.065), 0.25, metallic=1.0),
        "carbon": simple("carbon", (0.015, 0.015, 0.016), 0.4, coat=0.4),
        "wing": highlight("wing"),
    }
