"""Trajan's Column, v5: the whole frieze from the Bucharest cast photos. Units are metres. Dimensions are approximate."""
import math, os
import numpy as np
import bpy


def map_coordinates(img, coords, order=1):
    """Bilinear sampling (Blender's Python has no SciPy)."""
    r, c = coords
    r0, c0 = np.floor(r).astype(int), np.floor(c).astype(int)
    r1, c1 = np.minimum(r0 + 1, img.shape[0] - 1), np.minimum(c0 + 1, img.shape[1] - 1)
    fr, fc = r - r0, c - c0
    return ((img[r0, c0] * (1 - fc) + img[r0, c1] * fc) * (1 - fr)
            + (img[r1, c0] * (1 - fc) + img[r1, c1] * fc) * fr)

from mathutils import Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output")
PEDESTAL_H, BASE_H, SHAFT_H, CAPITAL_H = 5.3, 1.7, 26.6, 1.5
R_BOTTOM, R_TOP, TURNS = 1.85, 1.6, 23
Z_SHAFT = PEDESTAL_H + BASE_H
Z_CAP = Z_SHAFT + SHAFT_H
Z_TOP = Z_CAP + CAPITAL_H

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, color, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

marble = mat("Marble", (0.62, 0.57, 0.48))
dark = mat("Opening", (0.02, 0.018, 0.015), 0.9)
bronze = mat("Bronze", (0.12, 0.09, 0.04), 0.35, 1.0)
paving = mat("Paving", (0.25, 0.22, 0.19), 0.85)

def finish(o, m, name, bevel=0.0):
    o.name = name
    o.data.materials.append(m)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
    return o

def box(name, size, loc, m=marble, rot=0.0, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=(0, 0, rot))
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, m, name, bevel)

def cyl(name, r, depth, z, m=marble, verts=96, r2=None, bevel=0.03):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2,
                                    depth=depth, location=(0, 0, z + depth / 2))
    return finish(bpy.context.object, m, name, bevel)

def torus(name, major, minor, z, m=marble):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=128, minor_segments=24, location=(0, 0, z))
    bpy.ops.object.shade_smooth()
    return finish(bpy.context.object, m, name)

# Pedestal: steps, die, cornice, door facing the camera
box("Step", (7.4, 7.4, 0.35), (0, 0, 0.175))
box("Plinth", (6.6, 6.6, 0.45), (0, 0, 0.575))
box("PlinthMould", (6.1, 6.1, 0.25), (0, 0, 0.925))
box("Die", (5.5, 5.5, 3.5), (0, 0, 2.8))
box("CorniceLow", (5.9, 5.9, 0.25), (0, 0, 4.675))
box("CorniceTop", (6.3, 6.3, 0.5), (0, 0, 5.05))
box("Door", (1.0, 0.12, 1.8), (0, -2.76, 1.95), dark)
box("Inscription", (2.9, 0.12, 1.15), (0, -2.77, 3.75))

# Base: square plinth and wreath torus
box("BasePlinth", (4.9, 4.9, 0.8), (0, 0, PEDESTAL_H + 0.4))
torus("Wreath", 1.92, 0.42, PEDESTAL_H + 1.2)
cyl("BaseRing", 2.02, 0.12, Z_SHAFT - 0.12)

# Shaft: one mesh, with the joined cast strip (scripts/stereo/join.py) as radial displacement.
NA, NZ = 3600, 7600
LIP = 0.018                          # share of the band taken by the raised border, each side
START = -math.pi / 2 - 0.4           # angle where the story begins, above the door
WINDINGS = 22.6                      # turns that lie fully on the shaft
theta = np.linspace(0, 2 * math.pi, NA, endpoint=False).astype(np.float32)
h = np.linspace(0, SHAFT_H, NZ).astype(np.float32)
T, H = np.meshgrid(theta, h)
pitch = SHAFT_H / TURNS
f = ((T - START) % (2 * math.pi)) / (2 * math.pi)
turn = H / pitch - f
band = np.floor(turn)
v = turn - band                      # 0..1 up the band
along = band + f                     # turns along the spiral
inner = np.clip((v - LIP) / (1 - 2 * LIP), 0, 1)

rel = np.load(os.path.join(OUT, "column", "rel.npy"), mmap_mode="r")
rows, cols = rel.shape
# average down to about the mesh spacing first, so fine detail does not alias
D = 3
small = np.empty((rows // D, cols // D), np.float32)
for i in range(0, cols // D, 4096):
    j = min(i + 4096, cols // D)
    a = np.asarray(rel[: rows // D * D, i * D:j * D])
    small[:, i:j] = a.reshape(rows // D, D, j - i, D).mean((1, 3))
share = along / WINDINGS             # 0..1 through the story
told = (share >= 0) & (share <= 1)
print(f"frieze natural length {cols / rows * pitch:.0f} m, fitted to {WINDINGS * 2 * math.pi * R_BOTTOM:.0f} m")
relief = map_coordinates(small, [(1 - inner) * (small.shape[0] - 1),
                                 np.clip(share, 0, 1) * (small.shape[1] - 1)]).astype(np.float32)
relief = np.where(told, relief, 0.0)

lip = np.clip((LIP - np.minimum(v, 1 - v)) / (LIP * 0.5), 0, 1)
disp = relief * (1 - lip) + 0.045 * lip
disp *= np.clip(np.minimum(H, SHAFT_H - H) / 0.05, 0, 1)
opening = np.zeros_like(disp, dtype=bool)
for k in range(40):
    frac_k = (k + 0.5) / 40
    ang = -math.pi / 2 + (k % 4) * math.pi / 2
    across = np.abs((T - ang + math.pi) % (2 * math.pi) - math.pi) * 1.75
    up = np.abs(H - frac_k * SHAFT_H)
    disp = np.where((across < 0.11) & (up < 0.25), 0.02, disp)   # flat stone surround
    hole = (across < 0.06) & (up < 0.19)
    disp = np.where(hole, -0.18, disp)
    opening |= hole

frac = H / SHAFT_H
radius = R_BOTTOM + (R_TOP - R_BOTTOM) * frac + 0.04 * np.sin(math.pi * frac) + disp
co = np.stack([radius * np.cos(T), radius * np.sin(T), Z_SHAFT + H], axis=-1).reshape(-1, 3).astype(np.float32)
del radius, disp, relief, lip, small, frac, turn, band, f, T, H
idx = np.arange(NA * NZ, dtype=np.int32).reshape(NZ, NA)
nxt = np.roll(idx, -1, axis=1)
faces = np.stack([idx[:-1], nxt[:-1], nxt[1:], idx[1:]], axis=-1).reshape(-1, 4)
del idx, nxt
F = len(faces)
me = bpy.data.meshes.new("Shaft")
me.vertices.add(NA * NZ)
me.vertices.foreach_set("co", co.ravel())
del co
me.loops.add(F * 4)
me.loops.foreach_set("vertex_index", faces.ravel())
me.polygons.add(F)
me.polygons.foreach_set("loop_start", np.arange(F, dtype=np.int32) * 4)

# Photo tone: one texture per winding, at full resolution
tone = np.load(os.path.join(OUT, "column", "tone.npy"), mmap_mode="r")
turn_cols = cols / WINDINGS
count, margin = math.ceil(WINDINGS), 64
wide = min(int(turn_cols) + 2 * margin, 16384)
os.makedirs(os.path.join(OUT, "column", "tone"), exist_ok=True)

share_c = (along.ravel()[faces] / WINDINGS).astype(np.float32)
v_c = inner.astype(np.float32).ravel()[faces]
raw_v = v.astype(np.float32).ravel()[faces]
del along, v, inner, share, told
plain = ((share_c < 0) | (share_c > 1) | (raw_v < LIP) | (raw_v > 1 - LIP)).any(axis=1)
plain |= np.ptp(raw_v, axis=1) > 0.5          # faces straddling two windings
del raw_v
which = np.clip((share_c.min(axis=1) * WINDINGS).astype(np.int32), 0, count - 1)
px = share_c * (cols - 1) - (which * turn_cols)[:, None] + margin
u = px / (turn_cols + 2 * margin)
uv = np.stack([u, v_c], axis=-1).astype(np.float32)
uv[plain] = (0.0, 0.0)
del share_c, v_c, px, u
me.uv_layers.new(name="tone").data.foreach_set("uv", uv.ravel())
del uv

tint_colour = marble.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3]

def frieze_material(k):
    lo = k * turn_cols - margin
    take = np.linspace(lo, lo + turn_cols + 2 * margin, wide).astype(int)
    outside = (take < 0) | (take >= cols)
    block = np.asarray(tone[::-1][:, np.clip(take, 0, cols - 1)]) / 1.5      # bottom row first
    block[:, outside] = 1 / 1.5
    block[:4, :4] = 1 / 1.5                    # the texel that unpainted faces point at
    pixels = np.ones((rows, wide, 4), np.float32)
    pixels[..., :3] = np.clip(block, 0, 1)[..., None]
    image = bpy.data.images.new(f"tone{k:02d}", wide, rows, alpha=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw = os.path.join(OUT, "column", "tone", f"{k:02d}.png")
    image.file_format = "PNG"
    image.save()
    m = bpy.data.materials.new(f"Frieze{k:02d}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.65
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension = image, "EXTEND"
    gain = nt.nodes.new("ShaderNodeVectorMath")
    gain.operation, gain.name = "SCALE", "Gain"
    gain.inputs["Scale"].default_value = 1.5
    nt.links.new(tex.outputs["Color"], gain.inputs[0])
    tint = nt.nodes.new("ShaderNodeVectorMath")
    tint.operation, tint.name = "MULTIPLY", "Tint"
    tint.inputs[1].default_value = tint_colour
    nt.links.new(gain.outputs[0], tint.inputs[0])
    nt.links.new(tint.outputs[0], bsdf.inputs["Base Color"])
    return m

for k in range(count):
    me.materials.append(frieze_material(k))
me.materials.append(dark)
which[opening.ravel()[faces].all(axis=1)] = count
me.polygons.foreach_set("material_index", which)
del faces, which, opening, plain
me.update(calc_edges=True)
me.shade_smooth()
scene.collection.objects.link(bpy.data.objects.new("Shaft", me))

# Capital: astragal, echinus, square abacus
torus("Astragal", 1.64, 0.1, Z_CAP + 0.05)
cyl("Echinus", 1.64, 0.8, Z_CAP + 0.1, r2=2.15)
for k in range(28):
    ang = 2 * math.pi * k / 28
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.17, location=(1.93 * math.cos(ang), 1.93 * math.sin(ang), Z_CAP + 0.5))
    o = bpy.context.object
    o.scale = (0.8, 0.8, 1.6)
    finish(o, marble, "Egg")
box("Abacus", (4.35, 4.35, 0.6), (0, 0, Z_CAP + 1.2))

# Balcony railing
for side in range(4):
    a0 = side * math.pi / 2
    ux, uy = math.cos(a0), math.sin(a0)
    for k in range(12):
        t = -2.05 + 4.1 * k / 12
        box("Post", (0.05, 0.05, 1.0), (2.05 * ux - t * uy, 2.05 * uy + t * ux, Z_TOP + 0.5), bronze, bevel=0)
    box("Rail", (0.08, 4.18, 0.07), (2.05 * ux, 2.05 * uy, Z_TOP + 1.0), bronze, rot=a0, bevel=0)

# Statue pedestal and placeholder statue
cyl("Drum", 1.35, 2.3, Z_TOP)
cyl("DrumCap", 1.5, 0.25, Z_TOP + 2.3)
cyl("Dome", 1.3, 0.55, Z_TOP + 2.55, r2=0.5)
z = Z_TOP + 3.1
cyl("StatueBody", 0.55, 2.4, z, bronze, r2=0.28)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.27, location=(0, 0, z + 2.65))
finish(bpy.context.object, bronze, "StatueHead")
cyl("Staff", 0.04, 3.4, z, bronze).location.x = 0.7

box("Ground", (200, 200, 0.2), (0, 0, -0.1), paving, bevel=0)

# Light, sky, cameras
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy, sun.data.angle = 4.0, math.radians(1)
sun.rotation_euler = (math.radians(55), 0, math.radians(-50))
scene.collection.objects.link(sun)
world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.35, 0.55, 0.9, 1)
bg.inputs["Strength"].default_value = 0.6

def camera(name, loc, target, lens):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    return cam

full = camera("Full", (27, -72, 14), (0, 0, 20.8), 60)
low = camera("Low", (3.0, -13.0, 9.6), (0, 0, 8.2), 75)
middle = camera("Middle", (6.0, -17.0, 20.0), (0, 0, 20.5), 75)
top_view = camera("Top", (5.0, -16.0, 29.0), (0, 0, 31.0), 70)
near = camera("Near", (1.0, -6.0, 9.0), (0, 0, 8.9), 60)
high = camera("High", (-1.5, -6.0, 24.0), (0, 0, 23.9), 60)

sun.rotation_euler = (math.radians(65), 0, math.radians(-55))   # raking light shows relief
scene.render.engine = "BLENDER_EEVEE"
scene.view_settings.view_transform = "Standard"
sun.data.energy = 3.4
scene.camera = full
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "trajan_v5.blend"), compress=True)

for name, cam, size in (("full", full, (1600, 2400)), ("low", low, (2400, 1600)), ("middle", middle, (2400, 1600)),
                        ("top", top_view, (2400, 1600)), ("near", near, (2400, 1600)), ("high", high, (2400, 1600))):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(OUT, "column", f"v5_{name}.png")
    bpy.ops.render.render(write_still=True)
