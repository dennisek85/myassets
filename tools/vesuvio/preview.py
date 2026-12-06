"""Workbench stills of a built model: blender -b --factory-startup -P art_src/vesuvio/preview.py -- model.glb out_prefix"""
import bpy, math, os, sys
from mathutils import Vector
src, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
s = sc.display.shading
s.color_type, s.light, s.show_shadows, s.show_cavity = 'VERTEX', 'STUDIO', True, True
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w')
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
for o in bpy.data.objects:
    if o.type == 'MESH' and o.data.color_attributes:
        o.data.color_attributes.active_color = o.data.color_attributes[0]
        for i, m in enumerate(o.data.materials):    # see through the glass
            if m.name.startswith("VES_glass"):
                import bmesh
                bm = bmesh.new(); bm.from_mesh(o.data)
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == i], context='FACES')
                bm.to_mesh(o.data); bm.free()
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.angle = math.radians(30)
for i, (yaw, pitch, tgt, d) in enumerate([(30, 42, (0, 0, 2), 30), (0, 18, (0, 0, 2), 34), (80, 28, (2, 0, 2), 26)]):
    y, p, t = math.radians(yaw), math.radians(pitch), Vector(tgt)
    cam.location = t + Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))) * d
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.abspath("%s_%d.png" % (out, i))
    bpy.ops.render.render(write_still=True)
