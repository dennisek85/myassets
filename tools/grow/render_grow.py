"""Looks at the grow kit as the game camera does: orthographic, 45 degrees down, 45 degrees round, in a dim basement light
with the grow lamp's lilac and the hall bulb's warm light.
    blender -b --factory-startup -P art_src/grow/render_grow.py
Writes docs/concept_art/grow_kit_game.png (about game scale: a 1.8 m person would be about 62 px tall) and
docs/concept_art/grow_kit_close.png (four times closer).
    blender -b --factory-startup -P art_src/grow/render_grow.py -- w6
Instead: each W6 model alone (plants and the bundle tinted green as the game does), from the game's angle and from the side,
into .tools/w6_preview/<name>_game.png and <name>_side.png."""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GROW = os.path.join(ROOT, "assets", "models", "grow")
OUT = os.path.join(ROOT, "docs", "concept_art")
ROW = [("pot_basic", 0.0), ("pot_fabric", 0.75), ("pot_tub", 1.65), ("water_tank", 2.65), ("fan", 3.55), ("drying_rack", 5.2), ("grow_lamp", 7.0)]

W6 = "--" in sys.argv and "w6" in sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = e; break
    except TypeError:
        pass


def material(name, tint=None):
    """PRP_painted: vertex colour, matte; PRP_concrete: grey; PRP_bulb: lilac glow. tint: multiplies the vertex colour."""
    m = bpy.data.materials.new(name + "_r"); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = .8
    if "bulb" in name:
        b.inputs['Emission Color'].default_value = (.87, .81, 1, 1); b.inputs['Emission Strength'].default_value = 6
    elif "concrete" in name:
        b.inputs['Base Color'].default_value = (.25, .25, .24, 1)
    else:
        a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = ""
        if tint:
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
            mx.inputs['Factor'].default_value = 1.0; mx.inputs['B'].default_value = (*tint, 1)
            nt.links.new(a.outputs[0], mx.inputs['A']); nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
        else:
            nt.links.new(a.outputs[0], b.inputs['Base Color'])
    return m


if W6:
    PREV = os.path.join(ROOT, ".tools", "w6_preview")
    os.makedirs(PREV, exist_ok=True)
    GREEN = (.072, .216, .051)     # GrowView's #4C8040, linear
    for name in ["plant_stage_%d" % i for i in range(4)] + ["drying_bundle", "grow_tent"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
            try:
                sc.render.engine = e; break
            except TypeError:
                pass
        bpy.ops.import_scene.gltf(filepath=os.path.join(GROW, name + ".glb"))
        obs = [o for o in bpy.data.objects if o.type == 'MESH']
        for o in obs:
            for i, s_ in enumerate(o.material_slots):
                s_.material = material(s_.material.name, None if name == "grow_tent" else GREEN)
        lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
        bpy.context.view_layer.update()
        for o in obs:
            for c in o.bound_box:
                w_ = o.matrix_world @ Vector(c); lo = Vector(map(min, lo, w_)); hi = Vector(map(max, hi, w_))
        mid = (lo + hi) / 2; size = (hi - lo).length
        bpy.ops.mesh.primitive_plane_add(size=size * 6, location=(0, 0, 0))
        fm = bpy.data.materials.new("floor"); fm.use_nodes = True
        next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.1, .1, .095, 1)
        bpy.context.active_object.data.materials.append(fm)
        w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.15, .15, .17, 1)
        for loc, col, en in (((1.5, -2.5, 4.6), (1.0, .9, .75), 1500), ((-2, 1, 2.5), (.8, .85, 1.0), 400)):
            ld = bpy.data.lights.new('l', 'POINT'); ld.energy = en * size; ld.color = col; ld.shadow_soft_size = .4
            o = bpy.data.objects.new('l', ld); sc.collection.objects.link(o); o.location = Vector(loc) * size
        cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = size * 1.05
        co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
        sc.render.resolution_x = sc.render.resolution_y = 640
        for tag, d in (("game", Vector((.5, -.5, .7071))), ("side", Vector((0, -1, .08)).normalized())):
            co.location = mid + d * size * 4; co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
            sc.render.filepath = os.path.join(PREV, "%s_%s.png" % (name, tag))
            bpy.ops.render.render(write_still=True)
    print("RENDERED W6")
    raise SystemExit


for name, x in ROW:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GROW, name + ".glb"))
    for o in set(bpy.data.objects) - before:
        if o.type == 'MESH':
            for i, s in enumerate(o.material_slots):
                o.material_slots[i].material = material(s.material.name)
        if o.parent is None:
            o.location.x += x * .7071; o.location.y += x * .7071
    if name.startswith("pot"):      # the soil and a plant stand-in, as GrowView shows them
        bpy.ops.mesh.primitive_cylinder_add(radius=.21 * {"pot_basic": 1, "pot_fabric": 1.05, "pot_tub": 1.43}[name], depth=.04, location=(x * .7071, x * .7071, .385))
        s = bpy.context.active_object; s.data.materials.append(bpy.data.materials.new("soil")); s.data.materials[0].diffuse_color = (.03, .02, .015, 1)
        sm = s.data.materials[0]; sm.use_nodes = True
        next(n for n in sm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.03, .022, .016, 1)
bpy.ops.mesh.primitive_plane_add(size=30, location=(3.5, 0, 0))
fl = bpy.context.active_object; fm = bpy.data.materials.new("floor"); fm.use_nodes = True
next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.08, .08, .075, 1)
fl.data.materials.append(fm)

w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.06, .065, .075, 1); bg.inputs[1].default_value = 1.0
for loc, col, en in (((1.5, -2.5, 4.6), (1.0, .85, .63), 2500), ((5.0, 5.0, 1.5), (.87, .81, 1.0), 300), ((-1.0, 2.0, 3.0), (.8, .85, 1.0), 600)):
    ld = bpy.data.lights.new('l', 'POINT'); ld.energy = en; ld.color = col; ld.shadow_soft_size = .4
    o = bpy.data.objects.new('l', ld); sc.collection.objects.link(o); o.location = loc
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'
co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
d = Vector((math.sin(math.radians(45)) * math.cos(math.radians(45)), -math.cos(math.radians(45)) * math.cos(math.radians(45)), math.sin(math.radians(45))))
for tag, scale, res, centre in (("game", 9.0, 306, (2.55, 2.55, .6)), ("close", 9.0, 1224, (2.55, 2.55, .6))):
    cam.ortho_scale = scale
    co.location = Vector(centre) + d * 20; co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x = res; sc.render.resolution_y = res * 2 // 3
    sc.render.filepath = os.path.join(OUT, "grow_kit_%s.png" % tag)
    bpy.ops.render.render(write_still=True)
print("RENDERED")
