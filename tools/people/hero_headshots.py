"""Phone contact card headshots: one 256 x 256 head-and-shoulders portrait per named person with a model.
blender -b --factory-startup -P art_src/people/hero_headshots.py -- kim zoran ...     (no names: every model in the catalog)

Reads the game model assets/models/people/hero_<id>.glb (so the portrait is what the game shows), poses it on the first
frame of its idle clip, and renders it three-quarter front under a soft key light on a transparent background. The muted
slush grey-blue backdrop (art bible palette) and the downscale are done in Pillow afterwards, the same for everyone:
writes assets/ui/headshots/<id>.png and the contact sheet docs/concept_art/headshots.png.

Blender space after import: the person faces -y, z up, feet on z = 0."""
import json
import math
import os
import subprocess
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS = os.path.join(ROOT, "assets", "models", "people")
OUT = os.path.join(ROOT, "assets", "ui", "headshots")
TMP = os.path.join(ROOT, "source_art", "heroes", "headshots_raw")
RENDER = 768            # rendered square, downscaled to 256 afterwards (soft edges, no shimmer)
FRAME = 0.60            # metres of person in the picture, top of hair to mid-chest
YAW = 28.0              # degrees round from straight front, towards the person's left
PITCH = 4.0             # camera a little above the eyes


def names():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args:
        return args
    cat = json.load(open(os.path.join(ROOT, "data", "characters", "catalog.json"), encoding="utf-8"))
    return list(cat["models"].keys())


def engine(sc):
    for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = e
            return
        except TypeError:
            pass


def light(sc, name, kind, energy, rot, colour, size=1.0, loc=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = colour
    if kind == 'AREA':
        ld.size = size
    elif kind == 'SUN':
        ld.angle = math.radians(size)
    o = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(o)
    o.rotation_euler = rot
    o.location = loc
    return o


def shoot(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    engine(sc)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, "hero_%s.glb" % name))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body = next(o for o in bpy.data.objects if o.type == 'MESH')
    # the first frame of the idle clip: a relaxed stance instead of the rest pose
    idle = next((a for a in bpy.data.actions if a.name.startswith("idle-loop")), None)
    if arm.animation_data is None:
        arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(t)
    if idle is not None:
        arm.animation_data.action = idle
        if getattr(idle, "slots", None):
            arm.animation_data.action_slot = idle.slots[0]
        sc.frame_set(int(idle.frame_range[0]))
        # keep the stance but face the camera's way: some idles start with the head turned or bowed (Kenta, Kim)
        pose = {pb.name: (pb.rotation_quaternion.copy(), pb.location.copy()) for pb in arm.pose.bones}
        arm.animation_data.action = None
        for pb in arm.pose.bones:
            q, l = pose[pb.name]
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = (1, 0, 0, 0) if pb.name in ("Head", "Neck") else q
            pb.location = l
    else:
        for pb in arm.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    bpy.context.view_layer.update()
    head = arm.matrix_world @ arm.pose.bones["Head"].head
    # top of the hair: the highest evaluated vertex near the head
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    top = max((body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    centre = Vector((head.x, head.y, top + 0.05 - FRAME / 2))

    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (0.20, 0.22, 0.25, 1)     # soft grey ambient, the overcast lid
    bg.inputs[1].default_value = 0.55
    sc.render.film_transparent = True
    # key: soft and slightly warm, high on the camera side; fill: cool and weak from the other side; rim: from behind
    a = math.radians(YAW)
    light(sc, "key", 'AREA', 260, (math.radians(55), 0, math.radians(35)), (1.0, 0.93, 0.84), 1.6,
          (head.x + 1.3, head.y - 1.4, head.z + 1.0))
    light(sc, "fill", 'AREA', 70, (math.radians(70), 0, math.radians(-50)), (0.80, 0.88, 1.0), 2.0,
          (head.x - 1.6, head.y - 1.2, head.z + 0.2))
    light(sc, "rim", 'AREA', 160, (math.radians(-60), 0, math.radians(200)), (0.85, 0.92, 1.0), 1.0,
          (head.x - 0.6, head.y + 1.4, head.z + 0.8))
    for o in [o for o in sc.objects if o.type == 'LIGHT']:
        d = Vector(head) - o.location
        o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

    cam = bpy.data.cameras.new('c')
    cam.type = 'ORTHO'
    cam.ortho_scale = FRAME
    co = bpy.data.objects.new('c', cam)
    sc.collection.objects.link(co)
    sc.camera = co
    p = math.radians(PITCH)
    d = Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p)))
    co.location = centre + d * 4
    co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x = sc.render.resolution_y = RENDER
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'None'
    except TypeError:
        pass
    os.makedirs(TMP, exist_ok=True)
    sc.render.filepath = os.path.join(TMP, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("SHOT", name, "head", tuple(round(c, 3) for c in head), "top", round(top, 3))


done = []
for n in names():
    try:
        shoot(n)
        done.append(n)
    except Exception as e:      # one broken model must not stop the rest
        print("FAILED", n, e)
print("DONE", done)
# backdrop, downscale and contact sheet in plain Python (Pillow is not in Blender's Python)
subprocess.run(["python", os.path.join(ROOT, "art_src", "people", "headshot_finish.py")] + done, check=False)
