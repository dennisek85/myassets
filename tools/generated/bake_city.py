"""Version 1 city: a Tripo model (about 1 M triangles) becomes a game building or prop. Same method as bake_generated.py
(reduce, few texture pieces, painting, roughness and bumps baked from the original), plus building sizing, unfight and renders.
  blender -b --factory-startup -P art_src/generated/bake_city.py -- NAME            bake, export, render
  blender -b --factory-startup -P art_src/generated/bake_city.py -- NAME --sides    only render the raw model from 4 sides
Reads source_art/city_v1/<src>.glb (ids in docs/concept_art/version1_tripo/README.md), writes assets/models/city/<out>.glb
(weapons: assets/models/props/), the baked maps and renders under source_art/city_v1/, and one 'RESULT {json}' line.

Conventions (for the chunk converter):
- The street front looks along Blender +Y = Godot -Z, as in art_src/city/layout_v1.json ("local -Z points at the street").
  So a plot's yaw is used as it is, no extra turn.
- Origin: centre of the footprint (x and depth), lowest point at 0. Frontage runs along X, depth along Godot Z.
- 'turn' is the rotation about Blender Z (degrees) that brings the model's street front to +Y; found with --sides.
- Size: 'height' in metres sets the uniform scale; 'depth' (lo, hi) then squeezes or stretches only the depth into that range
  (sides of perimeter blocks are hidden by their neighbours); 'length' instead sets the largest horizontal size (props)."""
import json, math, os, sys
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "art_src", "estate"))
import unfight  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
NAME = ARGS[0]
SIDES = "--sides" in ARGS
SRC = os.path.join(ROOT, "source_art", "city_v1")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "city_models.json"), encoding="utf-8") as fh:
    TABLE = json.load(fh)
C = TABLE[NAME]
OUT_DIR = os.path.join(ROOT, "assets", "models", C.get("dir", "city"))
SIZE = C.get("size", 1024)
BAKE = SIZE * 2
os.makedirs(os.path.join(SRC, "maps"), exist_ok=True)
os.makedirs(os.path.join(SRC, "renders"), exist_ok=True)


def only(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def mode(m):
    bpy.ops.object.mode_set(mode=m)


def bounds(me):
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    return co.min(0), co.max(0)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, C.get("src", NAME) + ".glb"))
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
for o in meshes:
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
for o in list(bpy.data.objects):
    if o.type != 'MESH':
        bpy.data.objects.remove(o)
if len(meshes) > 1:
    only(*meshes); bpy.ops.object.join()
hi = bpy.context.view_layer.objects.active if len(meshes) > 1 else meshes[0]
only(hi); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
hi.data.transform(Matrix.Rotation(math.radians(C.get("tilt", 0)), 4, 'X'))
hi.data.transform(Matrix.Rotation(math.radians(C.get("turn", 0)), 4, 'Z'))
a, b = bounds(hi.data)
hi.data.transform(Matrix.Translation(Vector((-(a[0] + b[0]) / 2, -(a[1] + b[1]) / 2, -a[2]))))
s0 = b - a
if "trim" in C:                 # a ground apron around the building goes: cut outside the footprint of the tall part + trim metres
    unit = s0[2] / C["height"] if "height" in C else max(s0[0], s0[1]) / C.get("length", max(C.get("fit", [1, 1])))
    co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    tall = co[(co[:, 2] > s0[2] * C.get("tall", .15)) & (co[:, 2] < s0[2] * C.get("tall_top", 1.01))]
    lo2, hi2 = tall.min(0) - C["trim"] * unit, tall.max(0) + C["trim"] * unit
    bm = bmesh.new(); bm.from_mesh(hi.data)
    for p_, n_ in (((hi2[0], 0, 0), (1, 0, 0)), ((lo2[0], 0, 0), (-1, 0, 0)), ((0, hi2[1], 0), (0, 1, 0)), ((0, lo2[1], 0), (0, -1, 0))):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p_, plane_no=n_, clear_outer=True)
    bm.to_mesh(hi.data); bm.free()
    a, b = bounds(hi.data)
    hi.data.transform(Matrix.Translation(Vector((-(a[0] + b[0]) / 2, -(a[1] + b[1]) / 2, -a[2]))))
    print("TRIM size before", s0.round(3), "after", (b - a).round(3))
    s0 = b - a
if "height" in C:
    k = C["height"] / s0[2]
elif "fit" in C:                # a decided footprint (special places): width along X, depth along Y; height from both
    k = math.sqrt(C["fit"][0] / s0[0] * C["fit"][1] / s0[1])
else:
    k = C["length"] / max(s0[0], s0[1])
sx = sy = k
if "fit" in C:
    sx, sy = C["fit"][0] / s0[0], C["fit"][1] / s0[1]
if "depth" in C:                # only the depth is fitted to the plot
    lo, hi_ = C["depth"]
    d = s0[1] * k
    sy = k * min(max(d, lo), hi_) / d
if "frontage" in C:
    lo, hi_ = C["frontage"]
    f = s0[0] * k
    sx = k * min(max(f, lo), hi_) / f
hi.data.transform(Matrix.Diagonal((sx, sy, k, 1)))
hi.data.update()
if "cut" in C:                  # a base slab or loose ground under the model goes
    bm = bmesh.new(); bm.from_mesh(hi.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, C["cut"]), plane_no=(0, 0, 1), clear_inner=True)
    bm.to_mesh(hi.data); bm.free()
    hi.data.transform(Matrix.Translation(Vector((0, 0, -C["cut"])))); hi.data.update()
if "slab" in C:                 # shopfronts: only a slice of the street front, one storey and a strip high, goes on a block's front
    dep, top = C["slab"]
    a, b = bounds(hi.data)
    co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    up = co[(co[:, 2] > a[2] + .55 * (b[2] - a[2])) & (co[:, 2] < a[2] + .95 * (b[2] - a[2]))]
    fy = float(np.percentile(up[:, 1], 90))     # the wall above the shop, not the pole or the pavement in front of it
    print("SLAB facade at y %.2f (front of all %.2f)" % (fy, b[1]))
    bm = bmesh.new(); bm.from_mesh(hi.data)
    for p_, n_ in (((0, fy - dep, 0), (0, -1, 0)), ((0, fy + C.get("ahead", 1.5), 0), (0, 1, 0)), ((0, 0, top), (0, 0, 1))):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p_, plane_no=n_, clear_outer=True)
    bm.to_mesh(hi.data); bm.free()
    a, b = bounds(hi.data)
    hi.data.transform(Matrix.Translation(Vector((-(a[0] + b[0]) / 2, -(fy - dep), -a[2])))); hi.data.update()   # origin on the back plane: put it on a block's front face
    if "squash" in C:           # the slice is pressed flat to this depth (seen from the street, depth hardly shows)
        a, b = bounds(hi.data)
        hi.data.transform(Matrix.Diagonal((1, C["squash"] / (b[1] - a[1]), 1, 1))); hi.data.update()
if C.get("pca"):                # held props: the longest direction to Y, the shortest to X
    co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    w_, v_ = np.linalg.eigh(np.cov((co - co.mean(0)).T))
    R = np.array([v_[:, 0], v_[:, 2], v_[:, 1]])        # rows: new x (smallest), new y (largest), new z (middle)
    if np.linalg.det(R) < 0:
        R[0] = -R[0]
    hi.data.transform(Matrix(((*R[0], 0), (*R[1], 0), (*R[2], 0), (0, 0, 0, 1))))
    hi.data.transform(Matrix.Rotation(math.radians(C.get("turn2", 0)), 4, 'Y'))
    a, b = bounds(hi.data)
    s1 = b - a
    hi.data.transform(Matrix.Scale(C["length"] / s1[1], 4))   # length now along Y
    a, b = bounds(hi.data)
    hi.data.transform(Matrix.Translation(Vector((-(a[0] + b[0]) / 2, -(a[1] + b[1]) / 2, -a[2])))); hi.data.update()
    if C.get("flip"):           # the other end forward
        hi.data.transform(Matrix.Rotation(math.pi, 4, 'Z')); hi.data.update()
a, b = bounds(hi.data)
DIMS = [round(float(v), 2) for v in (b - a)]
if "grip" in C:                 # held props (front along +Y = Godot -Z): the middle of the hand grip goes to the origin
    co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    if C["grip"] == "stick":    # 10 cm in from the rear end of the shaft
        sel = co[np.abs(co[:, 1] - (a[1] + .10)) < .02]
    else:                       # pistol: the rear half, between a fifth and half of the height
        sel = co[(co[:, 1] < (a[1] + b[1]) / 2) & (co[:, 2] > a[2] + .2 * (b[2] - a[2])) & (co[:, 2] < a[2] + .5 * (b[2] - a[2]))]
        sel = sel[sel[:, 1] < np.percentile(sel[:, 1], 60)]
    o_ = sel.mean(0)
    print("GRIP at", o_.round(3))
    C["origin"] = [float(v) for v in o_]
if "origin" in C:               # the grip (or a given point) goes to the origin
    hi.data.transform(Matrix.Translation(-Vector(C["origin"]))); hi.data.update()
print("HIGH", len(hi.data.polygons), "size", DIMS, "stretch y %.2f x %.2f" % (sy / k, sx / k))
LEN = float(max(DIMS[0], DIMS[1]))


# ---------------------------------------------------------------- renders
def setup_render(res_x, res_y):
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_shadows = True; sh.show_cavity = False
    sc.display.shading.shadow_intensity = .35
    sc.render.resolution_x, sc.render.resolution_y = res_x, res_y
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.render.image_settings.file_format = 'PNG'


def ground_and_man(size):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, -.01)); g = bpy.context.active_object
    m = bpy.data.materials.new("ground"); m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.12, .12, .13, 1)
    m.diffuse_color = (.12, .12, .13, 1); g.data.materials.append(m)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(DIMS[0] / 2 + 1.5, DIMS[1] / 2 + 2.5, .9)); man = bpy.context.active_object
    man.scale = (.5, .3, 1.8)
    mm = bpy.data.materials.new("man"); mm.diffuse_color = (.8, .25, .1, 1); mm.use_nodes = True
    next(n for n in mm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.8, .25, .1, 1)
    man.data.materials.append(mm)
    return [g, man]


def cam_at(loc, look, lens_fov=30.0, ortho=None):
    cd = bpy.data.cameras.new("c")
    if ortho:
        cd.type = 'ORTHO'; cd.ortho_scale = ortho
    else:
        cd.sensor_fit = 'VERTICAL'; cd.angle_y = math.radians(lens_fov)
    cd.clip_end = 500
    c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c)
    d = Vector(look) - Vector(loc)
    c.location = loc; c.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = c
    return c


def shot(path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


if SIDES:
    setup_render(480, 400)
    extra = ground_and_man(LEN * 4)
    c = None
    for tag, ang in (("px", 0), ("nx", 180), ("py", 90), ("ny", 270)):
        r = math.radians(ang)
        dist = LEN * 1.9
        tgt = (0, 0, DIMS[2] * .4)
        loc = (math.cos(r) * dist, math.sin(r) * dist, DIMS[2] * .4 + dist * .45)
        if c:
            bpy.data.objects.remove(c)
        c = cam_at(loc, tgt, 40)
        shot(os.path.join(SRC, "renders", "%s_side_%s.png" % (NAME, tag)))
    print("SIDES done")
    sys.exit(0)

# ---------------------------------------------------------------- reduce
low = hi.copy(); low.data = hi.data.copy(); low.name = C["out"]; sc.collection.objects.link(low)
low.data.materials.clear()
bm = bmesh.new(); bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.verts.ensure_lookup_table()
seen, drop = set(), []
for v in bm.verts:              # crumbs
    if v in seen:
        continue
    part, todo = [], [v]; seen.add(v)
    while todo:
        x = todo.pop(); part.append(x)
        for e in x.link_edges:
            y = e.other_vert(x)
            if y not in seen:
                seen.add(y); todo.append(y)
    if len(part) < C.get("crumb", 60):
        drop += part
bmesh.ops.delete(bm, geom=drop, context='VERTS')
bm.to_mesh(low.data); bm.free()
only(low)
if low.data.has_custom_normals:
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
def collapse(to):
    m = low.modifiers.new("d", 'DECIMATE'); m.ratio = min(1.0, to / len(low.data.polygons)); m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")


collapse(C["tris"] * 12)
if C.get("planar", 4):          # flat walls cost few triangles, so balconies and frames keep more
    m = low.modifiers.new("p", 'DECIMATE'); m.decimate_type = 'DISSOLVE'; m.angle_limit = math.radians(C.get("planar", 4))
    m.delimit = {'NORMAL'}
    bpy.ops.object.modifier_apply(modifier="p")
    m = low.modifiers.new("t", 'TRIANGULATE'); bpy.ops.object.modifier_apply(modifier="t")
    print("PLANAR", len(low.data.polygons))
collapse(C["tris"])
for p in low.data.polygons:
    p.use_smooth = True
unfight.clean([low])            # before the layout, so lifted faces are baked where they are
P = low.data.polygons
print("LOW", len(P))

# ---- pieces: by direction, crumbs joined to their neighbour (as bake_generated.py)
edge = {}
for p in P:
    for e in p.edge_keys:
        edge.setdefault(e, []).append(p.index)
vco = [v.co for v in low.data.vertices]
elen = {e: (vco[e[0]] - vco[e[1]]).length for e in edge}
nb = [[(j, elen[e]) for e in p.edge_keys for j in edge[e] if j != p.index] for p in P]
area = np.array([p.area for p in P])
N = np.array([p.normal[:] for p in P])
for _ in range(6):
    S = N * area[:, None]
    M = S.copy()
    for i, n in enumerate(nb):
        for j, _l in n:
            M[i] += S[j]
    N = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
axes = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
lab = list((N @ axes.T).argmax(1))


def components():
    cid = [-1] * len(lab); comps = []
    for i in range(len(lab)):
        if cid[i] >= 0:
            continue
        todo, mem = [i], []; cid[i] = len(comps)
        while todo:
            x = todo.pop(); mem.append(x)
            for j, _ in nb[x]:
                if cid[j] < 0 and lab[j] == lab[x]:
                    cid[j] = cid[i]; todo.append(j)
        comps.append(mem)
    return cid, comps


for _ in range(8):
    for i in range(len(lab)):
        t = {}
        for j, l in nb[i]:
            t[lab[j]] = t.get(lab[j], 0) + l
        if t:
            best = max(t, key=t.get)
            if best != lab[i] and t[best] > 1.5 * t.get(lab[i], 0):
                lab[i] = best
frozen = set()
limit = area.sum() * 0.004
for _ in range(4000):
    cid, comps = components()
    free = [c for c in range(len(comps)) if comps[c][0] not in frozen]
    if not free:
        break
    c = min(free, key=lambda q: area[comps[q]].sum())
    if area[comps[c]].sum() > limit:
        break
    bd = {}
    for i in comps[c]:
        for j, l in nb[i]:
            if cid[j] != c:
                bd[cid[j]] = bd.get(cid[j], 0) + l
    if not bd:
        frozen.add(comps[c][0]); continue
    to = lab[comps[max(bd, key=bd.get)][0]]
    for i in comps[c]:
        lab[i] = to
cid, comps = components()
# ---- materials: the street front gets its own texture (twice the detail where the player looks), the rest shares one
front = np.array([lab[i] == 2 for i in range(len(P))])
if C.get("split", True) and area[front].sum() > .12 * area.sum():
    GROUPS = [("front", front), ("body", ~front)]
else:
    GROUPS = [("all", np.ones(len(P), bool))]
mats = []
for gname, g in GROUPS:
    m_ = bpy.data.materials.new("%s_%s" % (C["out"], gname)); m_.use_nodes = True
    low.data.materials.append(m_); mats.append(m_)
for gi, (gname, g) in enumerate(GROUPS):
    for pi in np.nonzero(g)[0]:
        P[int(pi)].material_index = gi
low.data.uv_layers.new(name="UVMap")
while len(low.data.uv_layers) > 1:
    low.data.uv_layers.remove(low.data.uv_layers[0])
for e in low.data.edges:
    f = edge.get(tuple(sorted(e.vertices)), [])
    e.use_seam = len(f) != 2 or cid[f[0]] != cid[f[1]] or P[f[0]].material_index != P[f[1]].material_index
if C.get("unwrap") == "conformal":     # organic shapes (props)
    only(low); mode('EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='CONFORMAL', margin=0); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.minimize_stretch(iterations=80); bpy.ops.uv.average_islands_scale()
    mode('OBJECT')
else:                           # buildings are boxes: each piece is projected flat along its direction (walls stay straight, same detail everywhere)
    PROJ = {0: lambda c: (c.y, c.z), 1: lambda c: (-c.y, c.z), 2: lambda c: (-c.x, c.z), 3: lambda c: (c.x, c.z),
            4: lambda c: (c.x, c.y), 5: lambda c: (c.x, -c.y)}
    uvd = low.data.uv_layers[0].data
    VV = low.data.vertices
    for p in P:
        f = PROJ[lab[p.index]]
        for li, vi in zip(p.loop_indices, p.vertices):
            uvd[li].uv = f(VV[vi].co)
    for gi in range(len(GROUPS)):     # about the right size before packing (the packer does not grow islands much)
        s_ = 1 / math.sqrt(max(area[GROUPS[gi][1]].sum(), 1e-6) * 1.3)
        for p in P:
            if p.material_index == gi:
                for li in p.loop_indices:
                    uvd[li].uv = uvd[li].uv * s_
only(low); mode('EDIT')
for gi in range(len(GROUPS)):
    bpy.ops.mesh.select_all(action='DESELECT')
    low.active_material_index = gi; bpy.ops.object.material_slot_select()
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=.004, rotate=True, scale=True, shape_method='AABB')
mode('OBJECT')
uvd = low.data.uv_layers[0].data
for gi in range(len(GROUPS)):           # the packer can leave the square or a strip empty: fit each group to 0..1
    loops = [li for p in low.data.polygons if p.material_index == gi for li in p.loop_indices]
    uv_ = np.array([uvd[li].uv[:] for li in loops])
    lo_, hi2 = uv_.min(0), uv_.max(0)
    s_ = .998 / max(hi2 - lo_)
    uv_ = (uv_ - lo_) * s_ + .001
    print("FIT group %d bounds %s..%s scale %.3f" % (gi, lo_.round(3), hi2.round(3), s_))
    for li, w_ in zip(loops, uv_):
        uvd[li].uv = w_
P = low.data.polygons
MI = np.array([p.material_index for p in P])
u = low.data.uv_layers[0].data
A = np.array([[u[l].uv[:] for l in p.loop_indices] for p in P])
d1, d2 = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]
ar = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
USED = [round(float(ar[MI == gi].sum() * 100)) for gi in range(len(GROUPS))]
print("LAYOUT pieces %d, groups %s, used %s%%" % (len(comps), [g[0] for g in GROUPS], USED))
COV = [np.zeros((BAKE, BAKE), bool) for _ in GROUPS]
for fi, t in enumerate(A * BAKE):
    x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, BAKE)
    X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    p, q, r = t
    det = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1])
    if abs(det) < 1e-9:
        continue
    w0 = ((q[1] - r[1]) * (X - r[0]) + (r[0] - q[0]) * (Y - r[1])) / det
    w1 = ((r[1] - p[1]) * (X - r[0]) + (p[0] - r[0]) * (Y - r[1])) / det
    COV[MI[fi]][y0:y1, x0:x1] |= (w0 >= -.01) & (w1 >= -.01) & (w0 + w1 <= 1.01)

# ---------------------------------------------------------------- bake
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 3
HM = []
for hm in hi.data.materials:
    hn = hm.node_tree.nodes
    HM.append((hn, hm.node_tree.links, next(n for n in hn if n.type == 'BSDF_PRINCIPLED'), next(n for n in hn if n.type == 'OUTPUT_MATERIAL')))
TEX = [m_.node_tree.nodes.new('ShaderNodeTexImage') for m_ in mats]
ext = LEN * C.get("cage", .012)


def bake(kind, cs, typ):
    ims = []
    for m_, t_ in zip(mats, TEX):
        im = bpy.data.images.new("b_%s_%s" % (kind, m_.name), BAKE, BAKE); im.colorspace_settings.name = cs
        t_.image = im; m_.node_tree.nodes.active = t_; ims.append(im)
    only(hi, low)
    bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=ext, max_ray_distance=ext * 2.5, margin=0)
    res = []
    for im in ims:
        px = np.empty(BAKE * BAKE * 4, np.float32); im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        res.append(px.reshape(BAKE, BAKE, 4)[..., :3].astype(np.float64))
    return res


def emit(sock):
    for hn, L, bs, out in HM:
        e = hn.new('ShaderNodeEmission')
        if bs.inputs[sock].is_linked:
            L.new(bs.inputs[sock].links[0].from_socket, e.inputs[0])
        else:
            v = bs.inputs[sock].default_value
            e.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
        L.new(e.outputs[0], out.inputs[0])


def surface():
    for hn, L, bs, out in HM:
        L.new(bs.outputs[0], out.inputs[0])


def spread(a_, m, steps):
    a_, m = a_.copy(), m.copy()
    for _ in range(steps):
        tot, cnt = np.zeros_like(a_), np.zeros(m.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            r_ = np.roll(m, (dy, dx), (0, 1))
            tot += np.roll(a_, (dy, dx), (0, 1)) * r_[..., None]; cnt += r_
        new = ~m & (cnt > 0)
        a_[new] = tot[new] / cnt[new][:, None]; m |= new
    a_[~m] = a_[m].mean(0)
    return a_


def half(x, w):
    s = x.shape[0] // 2
    q = lambda v: v.reshape(s, 2, s, 2, -1).sum((1, 3))
    wc = q(w[..., None])
    return q(x * w[..., None]) / np.maximum(wc, 1e-6), wc[..., 0] / 4


emit('Base Color'); ALB = bake("albedo", "sRGB", 'EMIT')
emit('Roughness'); ROUGH = bake("rough", "Non-Color", 'EMIT')
surface(); NOR = bake("normal", "Non-Color", 'NORMAL')
lin = lambda v: np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
srgb = lambda v: np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)
IMGS, MISSED = [], []
for gi, (gname, _g) in enumerate(GROUPS):
    cov, alb, rough, nor = COV[gi], ALB[gi], ROUGH[gi], NOR[gi]
    hit = cov & (alb.max(2) > .004)
    MISSED.append(round(float((cov & ~hit).sum() / max(cov.sum(), 1) * 100), 2))
    imgs = {}
    for kind, v, cs in (("albedo", lin(spread(alb, hit, 40)), "sRGB"), ("rough", spread(rough, hit, 40), "Non-Color"),
                        ("normal", spread(nor, hit, 40), "Non-Color")):
        x, w = half(v, cov.astype(float))
        x = spread(srgb(x) if kind == "albedo" else x, w > .02, 48)
        s = x.shape[0]
        im = bpy.data.images.new("%s_%s_%s" % (C["out"], gname, kind), s, s); im.colorspace_settings.name = cs
        px = np.ones((s, s, 4), np.float32); px[..., :3] = np.clip(x, 0, 1)
        im.pixels.foreach_set(px.ravel()); im.update()
        f = os.path.join(SRC, "maps", "%s_%s_%s.png" % (C["out"], gname, kind))
        im.filepath_raw = f; im.file_format = 'PNG'; im.save(); im.pack()
        imgs[kind] = im
    IMGS.append(imgs)
print("missed %s%%" % MISSED)
del ALB, ROUGH, NOR, COV

# ---- material and export
for m_, t_, imgs in zip(mats, TEX, IMGS):
    nt = m_.node_tree
    b_ = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t_.image = imgs["albedo"]; nt.links.new(t_.outputs[0], b_.inputs['Base Color'])
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = imgs["rough"]
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(t.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[1], b_.inputs['Roughness'])
    b_.inputs['Metallic'].default_value = 0
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = imgs["normal"]
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b_.inputs['Normal'])
bpy.data.objects.remove(hi)
bpy.data.orphans_purge(do_recursive=True)
a, b = bounds(low.data)
only(low)
os.makedirs(OUT_DIR, exist_ok=True)
path = os.path.join(OUT_DIR, C["out"] + ".glb")
bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                          export_tangents=True, export_image_format='AUTO')
FINAL = [round(float(v), 2) for v in (b - a)]
print("DONE", path, os.path.getsize(path))

# renders: art_src/generated/render_city.py (reads the exported file)
print("RESULT " + json.dumps(dict(name=NAME, out=os.path.relpath(path, ROOT).replace("\\", "/"), tris=len(low.data.polygons),
      surfaces=len(low.data.materials), tex=SIZE, bytes=os.path.getsize(path), size=FINAL,
      stretch_depth=round(sy / k, 2), stretch_frontage=round(sx / k, 2), missed=MISSED, uv_used=USED,
      pieces=len(comps))))
