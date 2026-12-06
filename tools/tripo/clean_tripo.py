"""Clean raw Tripo models into game-ready .glb files (SLASK).

Run (one Blender at a time):
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python art_src/tripo/clean_tripo.py -- <name or all>

Per model: import, apply transforms, rotate for facing (ROT, checked by eye on the pictures),
optional ground-patch removal, scale to the key size, centre XY, rest on Z=0, remove tiny loose pieces,
merge by distance, decimate, resize the colour image, export only that object, render check pictures.
Props/landmarks face Blender -Y (Godot +Z). Vehicles point forward to Blender +Y (Godot -Z).
"""
import bpy, bmesh, sys, os, math, json, struct
from mathutils import Vector, Matrix

ROOT = "C:/Users/earfl/Documents/knarkspel"
SRC = ROOT + "/source_art/props/%s_tripo.glb"
PIC = ROOT + "/.tools/tripo_clean/"

# name: group, key axis ('x','y','z'), key size m, triangle budget, texture px, rotation about Z (deg), extras
def strip_ground(o, cut=0.04, dil=2, res=96):
    """Remove the flat ground slab Tripo put under a building: low faces whose xy cell is not near a wall."""
    mn, mx = bbox(o)
    H = mx.z - mn.z
    zc = mn.z + cut * H
    sx, sy = mx.x - mn.x, mx.y - mn.y
    def cell(x, y):
        return (min(res - 1, int((x - mn.x) / sx * res)), min(res - 1, int((y - mn.y) / sy * res)))
    occ = set()
    for v in o.data.vertices:
        if zc < v.co.z < zc + 0.12 * H:
            occ.add(cell(v.co.x, v.co.y))
    grow = set()
    for (i, j) in occ:
        for a in range(-dil, dil + 1):
            for b in range(-dil, dil + 1):
                grow.add((i + a, j + b))
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = [f for f in bm.faces if pred_bm(f, zc, cell, grow)]
    log("ground faces removed", len(kill), "of", len(bm.faces))
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()


def pred_bm(f, zc, cell, grow):
    vs = [v.co for v in f.verts]
    if max(v.z for v in vs) > zc:
        return False
    cx = sum(v.x for v in vs) / len(vs)
    cy = sum(v.y for v in vs) / len(vs)
    return cell(cx, cy) not in grow


def trim_skirt(top=0.35):
    """After scaling (metres): Tripo's ground sheet leaves pale shards round the base (and on some a thin slab) that
    stick out in the game and fight the street for the same spot. Sink every vertex lower than top onto the ground,
    then drop what lies flat there: the shards and slab go, walls reach down to the ground."""
    def f(o):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for v in bm.verts:
            if v.co.z < top:
                v.co.z = 0.0
        kill = [g for g in bm.faces if max(v.co.z for v in g.verts) < 0.01 or g.calc_area() < 1e-7]
        log("skirt faces removed", len(kill), "of", len(bm.faces), "below", top)
        bmesh.ops.delete(bm, geom=kill, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    return f


def wide_top(frac):
    """Key height = top of the part that is still at least frac of the widest span (skips cross, turret)."""
    def f(o):
        mn, mx = bbox(o)
        W = max(mx.x - mn.x, mx.y - mn.y)
        H = mx.z - mn.z
        n = 200
        slabs = [[] for _ in range(n)]
        for v in o.data.vertices:
            k = min(n - 1, int((v.co.z - mn.z) / H * n))
            slabs[k].append(v.co)
        top = 0
        for k in range(n):
            if len(slabs[k]) < 3:
                continue
            xs = [c.x for c in slabs[k]]
            ys = [c.y for c in slabs[k]]
            sp = max(max(xs) - min(xs), max(ys) - min(ys))
            if sp >= frac * W:
                top = k
            if k > n * 0.75:
                log("slab", k, "span/W %.3f" % (sp / W))
        z = mn.z + (top + 1) / n * H
        log("wide_top", frac, "z", z - mn.z, "of", H)
        return z - mn.z
    return f


# ---------------------------------------------------------------- city bike wheel swap
SPOKES = 20          # per wheel
SPOKE_W = 0.004      # 4 mm thick, 4-sided
CITY = {}


def _disc_faces(bm, yc, zc, rmax):
    out = []
    for f in bm.faces:
        if abs(f.normal.x) < 0.9:
            continue
        c = f.calc_center_median()
        if 0.017 < abs(c.x) < 0.035 and math.hypot(c.y - yc, c.z - zc) < rmax:
            out.append(f)
    return out


def city_remove_discs(o):
    """Delete the flat black disc covers (both faces of each wheel); remember wheel centres and radius."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    CITY["wheels"] = []
    allkill = []
    for yg in (-0.55, 0.55):
        yc, zc = yg, 0.38
        for _ in range(4):  # refine the centre from the disc faces themselves
            fs = [f for f in _disc_faces(bm, yc, zc, 0.30)]
            a = sum(f.calc_area() for f in fs)
            yc = sum(f.calc_center_median().y * f.calc_area() for f in fs) / a
            zc = sum(f.calc_center_median().z * f.calc_area() for f in fs) / a
        fs = _disc_faces(bm, yc, zc, 0.38)
        rs = sorted(math.hypot(f.calc_center_median().y - yc, f.calc_center_median().z - zc) for f in fs)
        rd = rs[int(len(rs) * 0.985)] - 0.004   # disc edge, a hair inside the tyre
        log("wheel centre y=%.3f z=%.3f disc radius=%.3f faces=%d" % (yc, zc, rd, len(fs)))
        kill = [f for f in fs if math.hypot(f.calc_center_median().y - yc, f.calc_center_median().z - zc) < rd]
        allkill += kill
        CITY["wheels"].append((yc, zc, rd))
    bmesh.ops.delete(bm, geom=list(set(allkill)), context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def city_add_spokes(o):
    """Hub + SPOKES thin 4-sided spokes per wheel, in a second material slot PRP_metal."""
    mat = bpy.data.materials.new("PRP_metal")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (0.09, 0.09, 0.10, 1)
    bsdf.inputs['Metallic'].default_value = 0.6
    bsdf.inputs['Roughness'].default_value = 0.45
    o.data.materials.append(mat)
    mi = len(o.data.materials) - 1
    bm = bmesh.new()
    bm.from_mesh(o.data)
    uv = bm.loops.layers.uv.active
    start = len(bm.faces)

    def box(p0, p1, w, up):
        d = (p1 - p0).normalized()
        a = d.cross(up).normalized() * w / 2
        b = d.cross(a).normalized() * w / 2
        vs = [bm.verts.new(p0 + a + b), bm.verts.new(p0 - a + b), bm.verts.new(p0 - a - b), bm.verts.new(p0 + a - b),
              bm.verts.new(p1 + a + b), bm.verts.new(p1 - a + b), bm.verts.new(p1 - a - b), bm.verts.new(p1 + a - b)]
        for q in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            bm.faces.new([vs[i] for i in q])

    for (yc, zc, rd) in CITY["wheels"]:
        c = Vector((0, yc, zc))
        # hub: 8-sided cylinder along X
        hub_r, hub_l = 0.022, 0.05
        ring = []
        for sx in (-hub_l, hub_l):
            ring.append([bm.verts.new(c + Vector((sx, hub_r * math.cos(t), hub_r * math.sin(t))))
                         for t in [i * math.tau / 8 for i in range(8)]])
        for i in range(8):
            j = (i + 1) % 8
            bm.faces.new([ring[0][i], ring[0][j], ring[1][j], ring[1][i]])
        bm.faces.new(ring[0][::-1])
        bm.faces.new(ring[1])
        for k in range(SPOKES):
            t = k * math.tau / SPOKES
            dirv = Vector((0, math.cos(t), math.sin(t)))
            side = 0.016 if k % 2 == 0 else -0.016   # alternate hub flange sides, like laced spokes
            p0 = c + dirv * hub_r + Vector((side, 0, 0))
            p1 = c + dirv * rd
            box(p0, p1, SPOKE_W, Vector((1, 0, 0)))
    for f in list(bm.faces)[start:]:
        f.material_index = mi
        if uv:
            for l in f.loops:
                l[uv].uv = (0.0, 0.0)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    log("spokes added; tris now", tri_count(o))


T = {
    "footlocker":      dict(fit=dict(y=0.5), sang=20, smooth=(0.5, 6), rot=-90, g="flat", ax="x", size=0.9, tri=1500, tex=512),
    "cupboard":        dict(fit=dict(x=1.0, y=0.6), sang=20, smooth=(0.5, 6), rot=-90, g="flat", ax="z", size=1.8, tri=2000, tex=512),
    "kitchenette":     dict(sang=25, rot=-90, g="flat", ax="x", size=1.2, tri=3500, tex=512),
    "clinic_couch":    dict(g="services", ax="x", size=1.9, tri=3000, tex=512),
    "clinic_cabinet":  dict(sang=25, rot=-90, g="services", ax="z", size=1.7, tri=3000, tex=512),
    "punch_bag":       dict(g="services", ax="z", size=2.2, tri=3000, tex=512),
    "weight_rack":     dict(rot=-90, g="services", ax="z", size=1.3, tri=3500, tex=512),
    "pingpong_table":  dict(g="services", ax="x", size=2.74, tri=3500, tex=512),
    "foosball_table":  dict(g="services", ax="x", size=1.2, tri=3500, tex=512),
    "bike_city":       dict(post=city_remove_discs, final=city_add_spokes, reserve=520, g="vehicles", ax="y", size=1.85, tri=4000, tex=512, veh=True),
    "bike_bmx":        dict(g="vehicles", ax="y", size=1.65, tri=4000, tex=512, veh=True),
    "bike_e":          dict(rot=180, g="vehicles", ax="y", size=1.9, tri=4000, tex=512, veh=True),
    "e_scooter":       dict(rot=180, g="vehicles", ax="y", size=1.15, tri=3000, tex=512, veh=True),
    "water_tower":     dict(g="landmarks", ax="z", size=32.0, tri=6000, tex=1024, land=True, pre=strip_ground, post=trim_skirt()),
    "church":          dict(rot=-90, refdim=wide_top(0.06), g="landmarks", ax="z", size=28.0, tri=10000, tex=1024, land=True, pre=strip_ground, post=trim_skirt()),
    "school":          dict(rot=90, refdim=wide_top(0.3), g="landmarks", ax="z", size=17.0, tri=12000, tex=1024, land=True, pre=strip_ground, post=trim_skirt()),
    "shopping_centre": dict(rot=180, g="landmarks", ax="x", size=60.0, tri=12000, tex=1024, land=True, pre=strip_ground, post=trim_skirt(0.7)),
}
def log(*a):
    print("[tripo]", *a, flush=True)


def meshes():
    return [o for o in bpy.data.objects if o.type == 'MESH']


def tri_count(o):
    me = o.data
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def bbox(o):
    mw = o.matrix_world
    vs = [mw @ v.co for v in o.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return mn, mx


def apply_all(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def import_one(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC % name)
    ms = meshes()
    bpy.context.view_layer.update()
    for m in ms:  # unparent keeping world transform
        w = m.matrix_world.copy()
        m.parent = None
        m.matrix_world = w
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='DESELECT')
    for m in ms:
        m.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    apply_all(o)
    o.name = name
    o.data.name = name
    return o


def rotate_z(o, deg):
    if deg:
        o.data.transform(Matrix.Rotation(math.radians(deg), 4, 'Z'))
        o.data.update()


def rotate_x(o, deg):
    if deg:
        o.data.transform(Matrix.Rotation(math.radians(deg), 4, 'X'))
        o.data.update()


def ground_to_origin(o):
    mn, mx = bbox(o)
    o.location = Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))
    apply_all(o)


def delete_faces(o, pred):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    kill = [f for f in bm.faces if pred(f)]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    # drop orphan verts/edges
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def remove_small_islands(o, frac=0.005):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    seen = set()
    islands = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack = [f]
        seen.add(f.index)
        isl = []
        while stack:
            c = stack.pop()
            isl.append(c)
            for e in c.edges:
                for n in e.link_faces:
                    if n.index not in seen:
                        seen.add(n.index)
                        stack.append(n)
        islands.append(isl)
    total = len(bm.faces)
    # islands are connected by shared edges; uv seams do not split the mesh, so this is geometric
    kill = []
    for isl in islands:
        if len(isl) < frac * total:
            kill += isl
    if kill:
        bmesh.ops.delete(bm, geom=kill, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return len(islands), len(kill)


def merge_dist(o, d=0.0005):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def presmooth(o, factor, reps):
    """Tripo surfaces are wavy; smooth the geometry a little (UVs untouched) so the decimated flat panels stay flat."""
    md = o.modifiers.new("sm", 'SMOOTH')
    md.factor = factor
    md.iterations = reps
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=md.name)


SANG = 40


def decimate(o, budget):
    # triangulate first so counting is simple
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    t = tri_count(o)
    if t > budget:
        md = o.modifiers.new("dec", 'DECIMATE')
        md.decimate_type = 'COLLAPSE'
        md.ratio = max(0.01, budget / t * 0.97)
        md.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=md.name)
        # a second nudge if still over
        t2 = tri_count(o)
        if t2 > budget:
            md = o.modifiers.new("dec", 'DECIMATE')
            md.ratio = budget / t2 * 0.97
            md.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=md.name)
    md = o.modifiers.new("tri", 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=md.name)
    # decimated flat panels get blotchy smooth normals: keep faces flat, smooth only gentle angles
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(SANG))
    return tri_count(o)


def base_image(o):
    for m in o.data.materials:
        if not m:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                l = n.inputs['Base Color'].links
                if l and l[0].from_node.type == 'TEX_IMAGE':
                    return m, l[0].from_node.image
    return None, None


def fix_textures(o, name, px):
    m, img = base_image(o)
    if img is None:
        log("NO base colour image!")
        return None
    if tuple(img.size) != (px, px):
        img.scale(px, px)
    img.name = name + "_color"
    img.pack()
    m.name = name
    return tuple(img.size)


def render_pics(o, name, side=False):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'TEXTURE'
    sh.show_shadows = False
    sc.render.resolution_x = sc.render.resolution_y = 800
    sc.render.image_settings.file_format = 'PNG'
    w = bpy.data.worlds.new("w")
    w.color = (0.45, 0.45, 0.45)
    sc.world = w
    # floor reference line is not added (grey world only)
    mn, mx = bbox(o)
    c = (mn + mx) / 2
    d = (mx - mn).length
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_end = 1000
    cam.data.lens = 50

    def shot(dirv, path):
        dirv = Vector(dirv).normalized()
        cam.location = c + dirv * d * 1.5
        look = (c - cam.location).normalized()
        cam.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    # 3/4 view from front-left, slightly above (front = -Y, left = -X)
    shot((-0.75, -1.0, 0.55), PIC + name + ".png")
    if side:
        shot((-1.0, 0.0, 0.15), PIC + name + "_side.png")
    if os.environ.get("TRIPO_VIEWS"):
        for i, dv in enumerate([(0, -1, 0.15), (1, 0, 0.15), (0, 1, 0.15), (-1, 0, 0.15)]):
            shot(dv, PIC + name + "_v%d.png" % i)


def glb_names(path):
    d = open(path, 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    return [x.get('name') for x in j['nodes']], [x.get('name') for x in j['meshes']], \
        [(i.get('name'), i.get('mimeType')) for i in j.get('images', [])]


def export(o, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sc = bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0], selected_objects=[o], active_object=o):
        bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True, use_active_scene=True,
                                  export_yup=True, export_apply=True, export_image_format='AUTO')


def process(name):
    c = T[name]
    log("=====", name)
    o = import_one(name)
    mn, mx = bbox(o)
    log("raw dims", tuple(round(x, 3) for x in (mx - mn)), "tris", tri_count(o))
    rotate_x(o, c.get("rotx", 0))
    rotate_z(o, c.get("rot", 0))
    if os.environ.get("TRIPO_RAW"):
        ground_to_origin(o)
        render_pics(o, name + "_raw", side=True)
        return
    merge_dist(o, 1e-6)  # glTF import splits vertices at UV seams; weld them or islands/decimation break
    hook = c.get("pre")
    if hook:
        hook(o)
    # scale
    mn, mx = bbox(o)
    dims = mx - mn
    ref = c.get("refdim")
    if ref:
        key = ref(o)
    else:
        key = dims['xyz'.index(c["ax"])]
    s = c["size"] / key
    o.scale = (s, s, s)
    apply_all(o)
    ground_to_origin(o)
    if c.get("fit"):  # non-uniform squash to fit a slot (reported)
        mn, mx = bbox(o)
        d = mx - mn
        o.scale = tuple(c["fit"][a] / d['xyz'.index(a)] if a in c["fit"] else 1.0 for a in 'xyz')
        apply_all(o)
        ground_to_origin(o)
    isl, killed = remove_small_islands(o)
    merge_dist(o)
    post = c.get("post")
    if post:
        post(o)
        merge_dist(o)
    ground_to_origin(o)
    global SANG
    SANG = c.get("sang", 40)
    if c.get("smooth"):
        presmooth(o, *c["smooth"])
    tris = decimate(o, c["tri"] - c.get("reserve", 0))
    if c.get("final"):
        c["final"](o)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
        tris = tri_count(o)
    ground_to_origin(o)
    texsize = fix_textures(o, name, c["tex"])
    mn, mx = bbox(o)
    d = mx - mn
    out = "%s/assets/models/%s/%s.glb" % (ROOT, c["g"], name)
    render_pics(o, name, side=c.get("veh", False))
    export(o, out)
    nodes, meshes_, imgs = glb_names(out)
    log("RESULT", name, "dims(X,Y,Z)=%.3f x %.3f x %.3f" % (d.x, d.y, d.z), "tris", tris, "tex", texsize,
        "islands", isl, "killed", killed, "nodes", nodes, "meshes", meshes_, "images", imgs,
        "size_kb", os.path.getsize(out) // 1024)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["all"]
    names = list(T) if argv[0] == "all" else argv
    for n in names:
        process(n)
