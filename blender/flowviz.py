import os

import bpy
import numpy as np

from carviz.export import load_parts
from carviz.palette import SPEED_RANGE, SPEED_STOPS
from common import mesh_object



def speed_material(name: str, strength: float = 1.3, see_through: float = 0.5) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    attr = nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "speed"
    remap = nodes.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value, remap.inputs["From Max"].default_value = SPEED_RANGE
    links.new(attr.outputs["Fac"], remap.inputs["Value"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = SPEED_STOPS[0][0], (*SPEED_STOPS[0][1], 1)
    els[1].position, els[1].color = SPEED_STOPS[-1][0], (*SPEED_STOPS[-1][1], 1)
    for pos, col in SPEED_STOPS[1:-1]:
        e = els.new(pos)
        e.color = (*col, 1)
    links.new(remap.outputs[0], ramp.inputs[0])
    glow = nodes.new("ShaderNodeAttribute")
    glow.attribute_name = "glow"
    strength_node = nodes.new("ShaderNodeMath")
    strength_node.operation = "MULTIPLY"
    links.new(glow.outputs["Fac"], strength_node.inputs[0])
    strength_node.inputs[1].default_value = strength
    emit = nodes.new("ShaderNodeEmission")
    links.new(strength_node.outputs[0], emit.inputs["Strength"])
    links.new(ramp.outputs[0], emit.inputs["Color"])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = see_through
    links.new(emit.outputs[0], mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def emission_material(name: str, color, strength: float) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*color, 1)
    emit.inputs["Strength"].default_value = strength
    links.new(emit.outputs[0], out.inputs["Surface"])
    return m


def _curves_object(source, material, radius: float) -> bpy.types.Object:
    """A Curves object reading the polyline mesh: Cycles renders Curves natively, a mesh's curves not at all."""
    ob = bpy.data.objects.new("streamline_curves", bpy.data.hair_curves.new("streamline_curves"))
    bpy.context.scene.collection.objects.link(ob)
    ng = bpy.data.node_groups.new("streamline_curves", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    go = ng.nodes.new("NodeGroupOutput")
    info = ng.nodes.new("GeometryNodeObjectInfo")
    info.transform_space = "ORIGINAL"
    info.inputs["Object"].default_value = source
    to_curve = ng.nodes.new("GeometryNodeMeshToCurve")
    set_radius = ng.nodes.new("GeometryNodeSetCurveRadius")
    set_radius.inputs["Radius"].default_value = radius
    set_mat = ng.nodes.new("GeometryNodeSetMaterial")
    set_mat.inputs["Material"].default_value = material
    ng.links.new(info.outputs["Geometry"], to_curve.inputs["Mesh"])
    ng.links.new(to_curve.outputs["Curve"], set_radius.inputs["Curve"])
    ng.links.new(set_radius.outputs["Curve"], set_mat.inputs["Geometry"])
    ng.links.new(set_mat.outputs["Geometry"], go.inputs[0])
    ob.modifiers.new("curves", "NODES").node_group = ng
    return ob


def streamlines(folder: str, radius: float = 0.0012, every: int = 1) -> bpy.types.Object:
    data = np.load(os.path.join(folder, "flow.npz"))
    counts = data["counts"]
    offsets = np.r_[0, np.cumsum(counts)]
    keep = np.arange(len(counts))[::every]
    pts = np.concatenate([data["points"][offsets[k]:offsets[k + 1]] for k in keep])
    spd = np.concatenate([data["speed"][offsets[k]:offsets[k + 1]] for k in keep])
    kept_counts = counts[keep]
    starts = np.r_[0, np.cumsum(kept_counts)[:-1]]
    edges = np.concatenate([np.column_stack([s + np.arange(c - 1), s + np.arange(1, c)]) for s, c in zip(starts, kept_counts)])
    me = bpy.data.meshes.new("streamlines")
    me.vertices.add(len(pts))
    me.vertices.foreach_set("co", pts.astype(np.float32).ravel())
    me.edges.add(len(edges))
    me.edges.foreach_set("vertices", edges.astype(np.int32).ravel())
    attr = me.attributes.new("speed", "FLOAT", "POINT")
    attr.data.foreach_set("value", spd.astype(np.float32))
    per_line = np.repeat(np.random.default_rng(11).uniform(0.15, 1.0, len(kept_counts)), kept_counts)
    glow = me.attributes.new("glow", "FLOAT", "POINT")
    glow.data.foreach_set("value", (per_line * fade(pts, kept_counts)).astype(np.float32))
    me.update()
    ob = bpy.data.objects.new("streamlines", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = True
    return _curves_object(ob, speed_material("streamline"), radius)


def arrows(folder: str) -> list[bpy.types.Object]:
    mat = emission_material("arrow", (1.0, 1.0, 1.0), 2.5)
    objs = []
    for part in load_parts(os.path.join(folder, "flow_parts.npz")):
        ob = mesh_object(part.name, part.mesh.verts, part.mesh.faces)
        ob.data.materials.append(mat)
        objs.append(ob)
    return objs


def fade(points: np.ndarray, counts: np.ndarray, fade_in: float = 1.0, fade_out_x: tuple[float, float] = (7.0, 9.0)) -> np.ndarray:
    """Lines grow out of nothing over their first metre and dissolve far behind the car."""
    seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
    starts = np.r_[0, np.cumsum(counts)[:-1]]
    run = np.r_[0.0, np.cumsum(seg)]
    dist = run - np.repeat(run[starts], counts)
    grow = np.clip(dist / fade_in, 0, 1) ** 1.5
    lo, hi = fade_out_x
    die = np.clip((hi - points[:, 0]) / (hi - lo), 0, 1)
    return grow * die
