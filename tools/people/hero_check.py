"""Tear check for a finished named person: plays every clip of assets/models/people/hero_<name>.glb and measures how far the
mesh's edges stretch against the rest pose. A torn sleeve or a blade from the hand shows as edges many times their length.
    blender -b --factory-startup -P art_src/people/hero_check.py -- <name> [render]
Prints per clip the worst stretch, how many edges stretch past 1.8x and which bone owns the worst one; with 'render' it also
writes source_art/heroes/shots/<name>_check_<clip>.png at the worst frame of the worst clips. Compare with a good person
(foreman, barber): their worst is about 1.5 to 2.2 in a few edges."""
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
args = sys.argv[sys.argv.index("--") + 1:]
NAME = args[0]
RENDER = "render" in args
LIMIT = 1.8
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "people", "hero_%s.glb" % NAME))
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
body = next(o for o in bpy.data.objects if o.type == 'MESH')
if arm.animation_data is None:
    arm.animation_data_create()
for t in list(arm.animation_data.nla_tracks):
    arm.animation_data.nla_tracks.remove(t)
me0 = body.data
edges = [(e.vertices[0], e.vertices[1]) for e in me0.edges]
rest = [(me0.vertices[a].co - me0.vertices[b].co).length for a, b in edges]
groups = {g.index: g.name for g in body.vertex_groups}


def owner(vi):
    gs = sorted(me0.vertices[vi].groups, key=lambda g: -g.weight)
    return ",".join("%s %.2f" % (groups[g.group], g.weight) for g in gs[:3])


def evaluate():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    m = ev.to_mesh()
    co = [v.co.copy() for v in m.vertices]
    ev.to_mesh_clear()
    return co


report = []
for act in sorted(bpy.data.actions, key=lambda a: a.name):
    arm.animation_data.action = act
    if getattr(act, "slots", None):
        arm.animation_data.action_slot = act.slots[0]
    f0, f1 = act.frame_range
    n = 8
    worst = (0, None, None)
    over = 0
    for k in range(n + 1):
        f = int(f0 + (f1 - f0) * k / n)
        sc.frame_set(f)
        co = evaluate()
        cnt = 0
        for i, (a, b) in enumerate(edges):
            if rest[i] < 1e-4:
                continue
            r = (co[a] - co[b]).length / rest[i]
            if r > LIMIT:
                cnt += 1
            if r > worst[0]:
                worst = (r, f, i)
        over = max(over, cnt)
    a, b = edges[worst[2]]
    p = me0.vertices[a].co
    report.append((worst[0], act.name, worst[1], over, owner(a), owner(b), tuple(round(c, 2) for c in p)))
for r in sorted(report, reverse=True):
    print("CLIP %-28s worst %5.2f at frame %4s, edges over %.1f: %4d | %s / %s at %s" % (r[1], r[0], r[2], LIMIT, r[3], r[4], r[5], r[6]))
print("CHECK", NAME, "worst %.2f" % max(r[0] for r in report), "clips over 3.0:", sum(1 for r in report if r[0] > 3.0))

if RENDER:
    for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = e; break
        except TypeError:
            pass
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.5, .5, .52, 1)
    l = bpy.data.lights.new('s', 'SUN'); l.energy = 3; lo = bpy.data.objects.new('s', l); sc.collection.objects.link(lo); lo.rotation_euler = (.7, .2, .5)
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.1
    co_ = bpy.data.objects.new('c', cam); sc.collection.objects.link(co_); sc.camera = co_
    sc.render.resolution_x = 700; sc.render.resolution_y = 700
    picks = sorted(report, reverse=True)[:3] + [r for r in report if r[1] in ("mc_idle-loop", "mc_talk-loop", "arms_crossed-loop", "argue-loop", "mc_walk-loop")]
    for r in picks:
        act = bpy.data.actions[r[1]]
        arm.animation_data.action = act
        if getattr(act, "slots", None):
            arm.animation_data.action_slot = act.slots[0]
        sc.frame_set(r[2])
        for vname, loc, rot in (("front", (1.2, -4, 1.0), (1.5708, 0, 0.29)), ("back", (-1.2, 4, 1.0), (1.5708, 0, 3.43))):
            co_.location = loc; co_.rotation_euler = rot
            sc.render.filepath = os.path.join(ROOT, "source_art", "heroes", "shots", "%s_check_%s_%s.png" % (NAME, r[1], vname))
            bpy.ops.render.render(write_still=True)
