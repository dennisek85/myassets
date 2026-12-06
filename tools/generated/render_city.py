"""Renders baked city models at game distance, from the exported files (so what is checked is what the game gets).
  blender -b --factory-startup -P art_src/generated/render_city.py -- OUTDIR file1.glb [file2.glb ...]
Per model: <name>_28.png and <name>_48.png (camera as IsometricCameraRig: pitch 42 degrees, fov 30, 28 and 48 m from a
player standing on the pavement 3 m in front of the street front, looking at the front from 45 degrees), and <name>_whole.png.
The street front is Godot -Z = Blender +Y after import. An orange 1.8 m post stands next to the player spot for scale."""
import math, os, sys
import bpy
import numpy as np
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT, FILES = ARGS[0], ARGS[1:]
os.makedirs(OUT, exist_ok=True)


def mat(name, rgb):
    m = bpy.data.materials.new(name); m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (*rgb, 1)
    return m


for f in FILES:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    try:
        sc.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 960, 640
    sc.render.image_settings.file_format = 'PNG'
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.32, .36, .42, 1); bg.inputs[1].default_value = 1.0
    bpy.ops.import_scene.gltf(filepath=f)
    obs = [o for o in bpy.data.objects if o.type == 'MESH']
    co = np.vstack([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in obs])
    a, b = co.min(0), co.max(0)
    size = b - a
    tris = sum(len(p.vertices) - 2 for o in obs for p in o.data.polygons)
    name = os.path.splitext(os.path.basename(f))[0]
    print("MODEL", name, "size %.2f x %.2f x %.2f" % tuple(size), "tris", tris)
    L = max(size[0], size[1])
    bpy.ops.mesh.primitive_plane_add(size=max(L * 8, 60), location=(0, 0, -.005))
    bpy.context.active_object.data.materials.append(mat("ground", (.09, .09, .1)))
    small = L < 6
    tgt = Vector((0, b[1] + (1.0 if small else 3.0), 0))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(tgt.x + (.8 if small else 1.5), tgt.y, .9))
    post = bpy.context.active_object; post.scale = (.35, .25, 1.8); post.data.materials.append(mat("post", (.9, .3, .05)))
    sd = bpy.data.lights.new("sun", 'SUN'); sd.energy = 3.0; sd.angle = math.radians(8)
    sun = bpy.data.objects.new("sun", sd); sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), 0, math.radians(150))
    cd = bpy.data.cameras.new("c"); cd.sensor_fit = 'VERTICAL'; cd.clip_end = 600
    cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam

    def shoot(loc, look, fov, path):
        cd.angle_y = math.radians(fov)
        cam.location = loc
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    p = math.radians(42); r = math.radians(90 + 45)
    dirv = Vector((math.cos(r) * math.cos(p), math.sin(r) * math.cos(p), math.sin(p)))
    for dist in ((4, 7) if small else (28, 48)):
        shoot(tgt + dirv * dist, tgt, 30, os.path.join(OUT, "%s_%d.png" % (name, dist)))
    r = math.radians(90 + 35)
    H = size[2]
    dist = max(L, H) * 2.4
    look = Vector((0, 0, H * .45))
    shoot(look + Vector((math.cos(r) * .8, math.sin(r) * .8, .45)) * dist, look, 30, os.path.join(OUT, "%s_whole.png" % name))
print("RENDERS done")
