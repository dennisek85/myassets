"""Exports assets/models/people/people_m.glb and people_f.glb (all parts on the shared skeleton).
blender -b --factory-startup -P art_src/people/build_people.py [-- preview]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math
import people_kit as K

os.makedirs(K.MODELS, exist_ok=True)
for body in ("m", "f"):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a)
    arm = K.build_armature()
    tot = []
    for part in K.all_parts(body):
        ob = part.object(arm)
        ob.data.calc_loop_triangles()
        tot.append("%s %d" % (part.name, len(ob.data.loop_triangles)))
    bpy.ops.export_scene.gltf(filepath=os.path.join(K.MODELS, "people_%s.glb" % body), export_format='GLB', export_yup=True, export_apply=False,
                              export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=True, export_skins=True, export_morph=True,
                              export_morph_normal=False, export_animations=False, export_def_bones=False, export_rest_position_armature=True)
    print("PEOPLE", body, ", ".join(tot))
