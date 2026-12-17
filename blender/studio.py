import math

import bpy


def area_light(name, location, rotation, size, energy, size_y=None, color=(1, 1, 1)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = energy
    light.color = color
    if size_y is None:
        light.shape = "SQUARE"
        light.size = size
    else:
        light.shape = "RECTANGLE"
        light.size, light.size_y = size, size_y
    ob = bpy.data.objects.new(name, light)
    ob.location, ob.rotation_euler = location, rotation
    bpy.context.scene.collection.objects.link(ob)
    return ob


def floor_material():
    m = bpy.data.materials.new("floor")
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    b = nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.003, 0.003, 0.004, 1)
    b.inputs["Roughness"].default_value = 0.55
    b.inputs["Specular IOR Level"].default_value = 0.03
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], sep.inputs[0])
    lines = None
    for axis, spacing, width in ((1, 0.5, 0.006), (0, 2.0, 0.006)):
        wrap = nodes.new("ShaderNodeMath")
        wrap.operation = "PINGPONG"
        links.new(sep.outputs[axis], wrap.inputs[0])
        wrap.inputs[1].default_value = spacing / 2
        edge = nodes.new("ShaderNodeMath")
        edge.operation = "LESS_THAN"
        links.new(wrap.outputs[0], edge.inputs[0])
        edge.inputs[1].default_value = width
        if lines is None:
            lines = edge.outputs[0]
        else:
            both = nodes.new("ShaderNodeMath")
            both.operation = "MAXIMUM"
            links.new(lines, both.inputs[0])
            links.new(edge.outputs[0], both.inputs[1])
            lines = both.outputs[0]
    fade = nodes.new("ShaderNodeMath")
    fade.operation = "MULTIPLY"
    links.new(lines, fade.inputs[0])
    fade.inputs[1].default_value = 0.08
    links.new(fade.outputs[0], b.inputs["Emission Strength"])
    b.inputs["Emission Color"].default_value = (0.55, 0.62, 0.7, 1)
    links.new(b.outputs[0], out.inputs["Surface"])
    return m


def dark_studio(scene):
    world = bpy.data.worlds.new("void")
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0015, 0.0016, 0.002, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = world
    bpy.ops.mesh.primitive_plane_add(size=60, location=(2.3, 0, 0))
    floor = bpy.context.active_object
    floor.name = "floor"
    floor.data.materials.append(floor_material())
    area_light("key_top", (2.3, 0.0, 4.2), (0, 0, 0), 5.5, 260, size_y=2.2)
    area_light("strip_l", (2.3, 3.2, 1.9), (math.radians(-62), 0, 0), 6.5, 90, size_y=0.2)
    area_light("strip_r", (2.3, -3.2, 1.9), (math.radians(62), 0, 0), 6.5, 90, size_y=0.2)
    area_light("rim_back", (7.5, 0.0, 3.2), (0, math.radians(50), 0), 3.0, 260, size_y=1.0)
    area_light("front_fill", (-4.0, 0.0, 1.8), (0, math.radians(-70), 0), 3.0, 60, size_y=1.5)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
