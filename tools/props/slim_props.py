"""Slims heavy kept models in place: blender -b --factory-startup -P art_src/props/slim_props.py
Decimates to the plan's triangle budgets and keeps their own textures. Already slim models are
left alone. The cardboard box is also put on its origin: XY centred, lowest point at 0 (audit E2-04)."""
import bpy, os
D = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "models")


def load(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(D, name + ".glb"))
    obs = [o for o in bpy.data.objects if o.type == 'MESH']
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obs[0]


def save(name):
    bpy.ops.export_scene.gltf(filepath=os.path.join(D, name + ".glb"), export_format='GLB', export_yup=True, export_apply=True, export_image_format='AUTO')


def ground(o):
    """Moves the mesh so its XY middle is at 0 and its lowest point at z 0. True when it moved."""
    xs, ys, zs = zip(*(v.co[:] for v in o.data.vertices))
    d = (-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))
    if max(abs(c) for c in d) < 1e-4:
        return False
    for v in o.data.vertices:
        v.co.x += d[0]; v.co.y += d[1]; v.co.z += d[2]
    o.data.update()
    print("GROUND moved by", [round(c, 3) for c in d])
    return True


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


o = load("trashbag")
before = tris(o)
if before > 600:
    m = o.modifiers.new("d", 'DECIMATE')
    m.ratio = 560 / before
    bpy.ops.object.modifier_apply(modifier="d")
    print("SLIM trashbag", before, "->", tris(o))
    save("trashbag")

o = load("cardboard_box")
before = tris(o)
changed = ground(o)
if before > 200:
    m = o.modifiers.new("d", 'DECIMATE')
    m.ratio = 196 / before
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    print("SLIM cardboard_box", before, "->", tris(o))
    changed = True
if changed:
    save("cardboard_box")
