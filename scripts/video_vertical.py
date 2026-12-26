"""60 s vertical 4K film of the marble column.
Blender -b output/trajan_v6.blend --python scripts/video_vertical.py -- [stills | all]"""
import math, os, sys
import bpy
from mathutils import Vector

FPS, SECONDS = 24, 60
Z_SHAFT, PITCH = 7.0, 26.6 / 23
FRONT = -math.pi / 2
START = FRONT - 0.4                      # where the story begins on the shaft
TURN = 2 * math.pi


def follow(u):
    """Angle and height of the frieze after u windings."""
    return START + TURN * u, Z_SHAFT + PITCH * (u + 0.5)


# time, camera angle, distance from axis, camera height, aim height, lens
def key(t, angle, dist, z, aim, lens):
    return (t, angle, dist, z, aim, lens)


def shot(t, u, dist=7.6, lens=65):
    """Close on the frieze, u windings along the story."""
    angle, z = follow(u)
    return key(t, angle, dist, z + 0.35, z, lens)


def between(t, u0, u1):
    """Half way on a climb from one scene to another: step back for context."""
    a0, z0 = follow(u0)
    a1, z1 = follow(u1)
    angle = a0 + ((u1 - u0) % 1) * TURN / 2
    z = (z0 + z1) / 2
    return key(t, angle, 15, z + 0.8, z, 62)


def wound(k, windings):
    return (k[0], k[1] - windings * TURN, *k[2:])


# Each climb turns the camera by half a winding, so u differs from the last scene by a whole number plus 0.5.
KEYS = [
    key(0, FRONT - 0.9, 68, 15, 20.8, 46),         # whole column
    key(4.5, FRONT - 0.45, 64, 15, 20.8, 46),
    wound(shot(10.5, 1.7), 1),                               # arrive at the camp scenes
    wound(shot(22, 2.75), 1),
    wound(between(24.75, 2.75, 9.25), 1),
    wound(shot(27.5, 9.25), 7),                              # middle of the shaft
    wound(shot(37, 10.1), 7),
    wound(between(39.75, 10.1, 17.6), 7),
    wound(shot(42.5, 17.6), 14),                              # upper shaft
    wound(shot(50, 18.3), 14),
    key(54.5, follow(18.3)[0] - 14 * TURN + 2.6, 24, 37.5, 36.6, 58),     # capital and statue
    key(60, follow(18.3)[0] - 14 * TURN + 4.4, 68, 17, 20.8, 46),         # pull away
]


def curve(column, t):
    """Smooth interpolation without overshoot."""
    xs, ys = [k[0] for k in KEYS], [k[column] for k in KEYS]
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(len(xs) - 1)]
    m = [0.0] + [0.0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
                 for i in range(1, len(d))] + [0.0]
    i = max(j for j in range(len(xs) - 1) if xs[j] <= t)
    h = xs[i + 1] - xs[i]
    s = (t - xs[i]) / h
    return (ys[i] * (1 + 2 * s) * (1 - s) ** 2 + h * m[i] * s * (1 - s) ** 2
            + ys[i + 1] * s * s * (3 - 2 * s) + h * m[i + 1] * s * s * (s - 1))


scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 32
scene.eevee.shadow_ray_count = 2
scene.eevee.shadow_step_count = 8
scene.render.resolution_x, scene.render.resolution_y = 2160, 3840

bpy.data.objects["Ground"].scale = (30, 30, 1)      # push the horizon out of sight
cam_far = 10000

# warm stone, low warm sun with fine shadows, soft blue sky
marble = bpy.data.materials["Marble"].node_tree.nodes["Principled BSDF"]
marble.inputs["Base Color"].default_value = (0.68, 0.58, 0.43, 1)
marble.inputs["Roughness"].default_value = 0.65
sun = bpy.data.objects["Sun"]
sun.data.color = (1.0, 0.89, 0.72)
sun.data.energy = 4.2
sun.data.angle = math.radians(1.5)
sun.data.shadow_maximum_resolution = 0.002
sun.data.use_shadow_jitter = True
sky = scene.world.node_tree.nodes["Background"]
sky.inputs["Color"].default_value = (0.28, 0.46, 0.80, 1)
sky.inputs["Strength"].default_value = 0.55

stone = (0.60, 0.48, 0.32)                  # plain warm stone until the marble is done
bpy.data.materials["Paving"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.22, 0.17, 0.12, 1)
marble.inputs["Base Color"].default_value = (*stone, 1)
for m in bpy.data.materials:
    if m.name.startswith("Frieze"):
        m.node_tree.nodes["Tint"].inputs[1].default_value = stone
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.0
sun.data.energy, sun.data.color = 3.3, (1.0, 0.89, 0.72)
sky.inputs["Color"].default_value = (0.50, 0.53, 0.60, 1)
sky.inputs["Strength"].default_value = 0.62

cam = bpy.data.objects.new("Video", bpy.data.cameras.new("Video"))
scene.collection.objects.link(cam)
cam.data.clip_end = cam_far
scene.camera = cam


def pose(frame):
    t = frame / FPS
    angle, dist, z, aim, lens = (curve(c, t) for c in range(1, 6))
    cam.location = (dist * math.cos(angle), dist * math.sin(angle), z)
    cam.rotation_euler = (Vector((0, 0, aim)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    # the sun travels with the camera so the relief stays side-lit
    sun.rotation_euler = (math.radians(66), 0, math.radians(-58) + angle - FRONT)


out = os.path.join(os.path.dirname(bpy.data.filepath), "video_" + bpy.path.display_name_from_filepath(bpy.data.filepath).split("_")[-1])
os.makedirs(os.path.join(out, "frames"), exist_ok=True)
mode = sys.argv[-1]
if mode == "stills":
    frames = [int(s * FPS) for s in (0, 7, 12, 21, 25, 32, 40, 46, 54, 59)]
    folder = "still"
else:
    frames = range(FPS * SECONDS)
    folder = "frames/f"
for frame in frames:
    path = os.path.join(out, f"{folder}_{frame:04d}.png")
    if mode != "stills" and os.path.exists(path):
        continue                          # lets an interrupted render resume
    pose(frame)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("FRAME", frame, flush=True)
