"""Front and side pictures of an original person, scaled and placed as build_hero.py places it, with a 10 cm grid, so the
joints can be read off in metres. blender -b --factory-startup -P art_src/people/hero_measure.py -- <name> [low]
'low' renders source_art/heroes/<name>.blend's Body instead (rest pose). Writes source_art/heroes/shots/<name>_measure_{front,side}.png:
1000 px = 2.0 m, picture centre x = 0, bottom = z 0."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "source_art", "heroes")
sys.argv += []
args = sys.argv[sys.argv.index("--") + 1:]
NAME = args[0]
LOW = "low" in args
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if LOW:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SRC, NAME + ".blend"))
    for o in list(bpy.data.objects):
        if o.type not in ('MESH', 'ARMATURE'):
            bpy.data.objects.remove(o)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import importlib.util
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_hero.py"), encoding="utf-8").read()
    heroes = src[src.index("HEROES = {"):src.index("NAME = sys.argv")]
    ns = {}
    exec(heroes, ns)
    C = ns["HEROES"][NAME]
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, NAME + ".glb"))
    hi = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    mw = hi.matrix_world.copy(); hi.parent = None; hi.matrix_world = mw
    for o in list(bpy.data.objects):
        if o != hi:
            bpy.data.objects.remove(o)
    bpy.context.view_layer.objects.active = hi; hi.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = hi.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    turn = Matrix.Rotation(-math.pi / 2, 4, 'Z') if max(xs) - min(xs) < max(ys) - min(ys) else Matrix.Identity(4)
    me.transform(turn)
    zs = [v.co.z for v in me.vertices]
    s = C["height"] / (max(zs) - min(zs))
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    off = Vector((-(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2, -min(zs)))
    me.transform(Matrix.Scale(s, 4) @ Matrix.Translation(off))
    me.update()

sc = bpy.context.scene
for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = e; break
    except TypeError:
        pass
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.9, .9, .9, 1); bg.inputs[1].default_value = 1.0
# grid lines every 10 cm as thin boxes behind the person
mat = bpy.data.materials.new("g"); mat.use_nodes = True
em = mat.node_tree.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (1, 0, 0, 1)
mat.node_tree.links.new(em.outputs[0], next(n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
for axis in ('front', 'side'):
    pass


def grid(view):
    objs = []
    for i in range(-10, 11):
        for horiz in (False, True):
            if horiz and i < 0:
                continue
            bpy.ops.mesh.primitive_cube_add(size=1)
            o = bpy.context.active_object
            t = .0025 if i % 5 else .005
            if view == 'front':
                o.scale = (2.0, .001, t) if horiz else (t, .001, 2.0)
                o.location = (0, 1.0, i * .1) if horiz else (i * .1, 1.0, 1.0)
            else:
                o.scale = (.001, 2.0, t) if horiz else (.001, t, 2.0)
                o.location = (-1.0, 0, i * .1) if horiz else (-1.0, i * .1, 1.0)
            o.data.materials.append(mat)
            objs.append(o)
    return objs


cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.0
co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
l = bpy.data.lights.new('s', 'SUN'); l.energy = 3; lo_ = bpy.data.objects.new('s', l); sc.collection.objects.link(lo_); lo_.rotation_euler = (.6, .2, .4)
sc.render.resolution_x = sc.render.resolution_y = 1000
for view in ('front', 'side'):
    g = grid(view)
    if view == 'front':
        co.location = (0, -5, 1.0); co.rotation_euler = (math.pi / 2, 0, 0)
    else:
        co.location = (5, 0, 1.0); co.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    sc.render.filepath = os.path.join(SRC, "shots", "%s_measure_%s%s.png" % (NAME, "low_" if LOW else "", view))
    bpy.ops.render.render(write_still=True)
    for o in g:
        bpy.data.objects.remove(o)
print("MEASURED", NAME)
