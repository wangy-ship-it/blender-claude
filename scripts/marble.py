"""Give the v5 column weathered Carrara marble: veins, patina, rain streaks and drum joints.

    Blender -b output/trajan_v5.blend --python scripts/marble.py
saves output/trajan_v6.blend and renders output/column/v6_*.png.
All of it is computed from position in metres, so it runs unbroken across the windings.
"""
import math
import os

import bpy
from mathutils import Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output")
Z_SHAFT, SHAFT_H, DRUMS = 7.0, 26.6, 17

group = bpy.data.node_groups.new("Carrara", "ShaderNodeTree")
group.interface.new_socket("Colour", in_out="OUTPUT", socket_type="NodeSocketColor")
N, L = group.nodes, group.links
position = N.new("ShaderNodeNewGeometry").outputs["Position"]


def math_(op, a, b=None):
    n = N.new("ShaderNodeMath")
    n.operation = op
    for socket, value in zip(n.inputs, (a, b)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            L.new(value, socket)
    return n.outputs[0]


def ramp(value, lo, hi):
    """0 below lo, 1 above hi, smooth between (lo > hi reverses it)."""
    n = N.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    L.new(value, n.inputs["Value"])
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
    return n.outputs["Result"]


def noise(scale, detail=6.0, rough=0.6, distort=0.0, stretch=(1, 1, 1), shift=0.0):
    m = N.new("ShaderNodeMapping")
    m.inputs["Scale"].default_value = stretch
    m.inputs["Location"].default_value = (shift, shift * 1.7, shift * 0.6)
    L.new(position, m.inputs["Vector"])
    n = N.new("ShaderNodeTexNoise")
    L.new(m.outputs[0], n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distort
    return n.outputs["Fac"]


def blend(base, colour, amount):
    n = N.new("ShaderNodeMix")
    n.data_type = "RGBA"
    L.new(amount, n.inputs["Factor"])
    a, b = n.inputs["A"], n.inputs["B"]
    if isinstance(base, tuple):
        a.default_value = (*base, 1)
    else:
        L.new(base, a)
    b.default_value = (*colour, 1)
    return n.outputs["Result"]


def vein(scale, width, distort, stretch, shift):
    """Thin wandering lines: where a warped noise crosses its middle value."""
    f = noise(scale, detail=5, rough=0.55, distort=distort, stretch=stretch, shift=shift)
    return ramp(math_("ABSOLUTE", math_("SUBTRACT", f, 0.5)), width, 0.0)


# pale stone, clouded with cooler and warmer patches
colour = blend((0.74, 0.68, 0.56), (0.56, 0.54, 0.50), ramp(noise(0.55, shift=3), 0.45, 0.68))
colour = blend(colour, (0.62, 0.46, 0.27), math_("MULTIPLY", ramp(noise(0.8, shift=11), 0.48, 0.72), 0.75))
# grey veins, running at a slant as in a quarried block; they fade in and out
for scale, width, stretch, shift, strength in ((0.9, 0.011, (1, 1, 2.2), 5, 0.55), (2.6, 0.008, (1, 1, 1.8), 23, 0.3)):
    fade = ramp(noise(0.7, shift=shift + 40), 0.42, 0.62)
    colour = blend(colour, (0.30, 0.30, 0.31),
                   math_("MULTIPLY", vein(scale, width, 1.6, stretch, shift), math_("MULTIPLY", fade, strength)))
# rain streaks: long in height, narrow around the shaft, gathered in places
streak = ramp(noise(3.2, detail=4, rough=0.65, stretch=(1, 1, 0.07), shift=8), 0.50, 0.72)
where = ramp(noise(0.33, shift=17), 0.40, 0.66)
colour = blend(colour, (0.16, 0.13, 0.10), math_("MULTIPLY", math_("MULTIPLY", streak, where), 0.8))
# grime caught in the hollows
ao = N.new("ShaderNodeAmbientOcclusion")
ao.inputs["Distance"].default_value = 0.09
ao.samples = 8
colour = blend(colour, (0.19, 0.14, 0.09), math_("MULTIPLY", ramp(ao.outputs["AO"], 0.95, 0.35), 0.65))
# joints between the drums, slightly uneven, with a chipped edge
z = N.new("ShaderNodeSeparateXYZ")
L.new(position, z.inputs[0])
drum = SHAFT_H / DRUMS
h = math_("SUBTRACT", z.outputs["Z"], Z_SHAFT)
h = math_("ADD", h, math_("MULTIPLY", math_("SUBTRACT", noise(2.0, shift=31), 0.5), 0.025))
off = math_("ABSOLUTE", math_("SUBTRACT", math_("FRACT", math_("DIVIDE", h, drum)), 0.5))
gap = math_("MULTIPLY", math_("SUBTRACT", 0.5, off), drum)            # metres to the nearest joint
on_shaft = math_("MULTIPLY", ramp(z.outputs["Z"], Z_SHAFT + 0.4, Z_SHAFT + 0.5),
                 ramp(z.outputs["Z"], Z_SHAFT + SHAFT_H - 0.4, Z_SHAFT + SHAFT_H - 0.5))
joint = math_("MULTIPLY", ramp(gap, 0.010, 0.002), on_shaft)
colour = blend(colour, (0.09, 0.075, 0.06), math_("MULTIPLY", joint, 0.65))
# fine crystalline speckle
colour = blend(colour, (0.36, 0.34, 0.31), math_("MULTIPLY", ramp(noise(55, detail=2, shift=2), 0.56, 0.75), 0.5))
L.new(colour, N.new("NodeGroupOutput").inputs["Colour"])


def use(material, socket):
    n = material.node_tree.nodes.new("ShaderNodeGroup")
    n.node_tree = group
    material.node_tree.links.new(n.outputs["Colour"], socket)


for m in bpy.data.materials:
    if m.name.startswith("Frieze"):
        use(m, m.node_tree.nodes["Tint"].inputs[1])      # photo shading stays, marble replaces the flat colour
    elif m.name == "Marble":
        use(m, m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    else:
        continue
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.48

scene = bpy.context.scene
sun = bpy.data.objects["Sun"]
sun.data.energy, sun.data.color, sun.data.angle = 3.3, (1.0, 0.89, 0.72), math.radians(1.5)
sun.data.use_shadow_jitter = True
sky = scene.world.node_tree.nodes["Background"]
sky.inputs["Color"].default_value = (0.50, 0.53, 0.60, 1)
sky.inputs["Strength"].default_value = 0.62
bpy.data.materials["Paving"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.22, 0.17, 0.12, 1)
scene.eevee.taa_render_samples = 32
scene.view_settings.view_transform = "Standard"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "trajan_v6.blend"), compress=True)

close = bpy.data.objects.new("Close", bpy.data.cameras.new("Close"))
scene.collection.objects.link(close)
close.location, close.data.lens = (2.2, -7.4, 15.2), 65
close.rotation_euler = (Vector((0, 0, 14.8)) - close.location).to_track_quat("-Z", "Y").to_euler()
for name, size in (("Close", (2000, 2400)), ("High", (2400, 1600)), ("Full", (1600, 2400))):
    scene.camera = bpy.data.objects[name]
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(OUT, "column", f"v6_{name.lower()}.png")
    bpy.ops.render.render(write_still=True)
