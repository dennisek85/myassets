"""A generated model (about 1 M triangles) becomes a game model: reduced, few texture pieces, painting and bumps baked.
blender -b --factory-startup -P art_src/generated/bake_generated.py -- NAME
Reads source_art/<folder>/<NAME>.glb, writes assets/models/<out>.glb (one surface). Generated models face +x in Blender;
cars are turned to face -y, which is +z in Godot, like the older cars."""
import math, os, sys
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAME = sys.argv[sys.argv.index("--") + 1]
# length = largest horizontal size in metres; turn = degrees about z; logo = boxes (low corner, high corner, in metres, final
# space) painted over; cut = metres taken off the bottom; keep_z = above this height the second reduction changes nothing
# (logo:) with a colour, or with the colour around them (None); stretch = x, y, z factors after the length (and cut);
# lift = power on the painting's sRGB values (< 1 lightens the dark parts); glass = boxes (low corner, high corner, metres,
# final space, one thin side): the generated faces inside go and one see-through pane fills the box's middle (PRP_glass)
C = {
    "polis": {"folder": "cars", "out": "polis_estate", "tris": 8500, "keep_z": 1.42, "length": 4.75, "turn": -90, "size": 1024},
    "sedan": {"folder": "cars", "out": "startbil", "tris": 7500, "length": 4.45, "turn": -90, "size": 1024},
    "van": {"folder": "cars", "out": "skapbil", "tris": 8000, "length": 5.0, "turn": -90, "size": 1024,
            "logo": [((-.17, -2.7, .82), (.17, -2.1, 1.12), (.035, .037, .04)), ((-.22, 2.1, 1.14), (.22, 2.7, 1.42), None)]},   # real-looking badges
    "moped": {"folder": "junk", "out": "junk_moped", "tris": 2600, "length": 1.75, "turn": 0, "size": 512},
    "sofa": {"folder": "junk", "out": "junk_sofa", "tris": 2000, "length": 1.8, "turn": 0, "size": 512},
    "heap": {"folder": "junk", "out": "junk_heap", "tris": 2800, "length": 2.2, "turn": 0, "size": 512},
    # street props, 2026-12-01; front to +z in Godot
    "kiosk": {"folder": "concepts", "src": "p01-kiosk", "out": "kiosk", "tris": 3400, "length": 3.2, "turn": -90, "size": 512},
    "skip": {"folder": "concepts", "src": "p03-container", "out": "skip", "tris": 3400, "length": 3.1, "turn": -90, "size": 512},
    "stall": {"folder": "concepts", "src": "p05-marketstall", "out": "market_stall", "tris": 3400, "length": 3.0, "turn": -90, "size": 512},
    # bug list 2026-12-01 "small and dark": a 2.5 m wide frame, its top bar at 2.2 m, the dark paint lightened
    "rack": {"folder": "concepts", "src": "p07-carpet-rack", "out": "carpet_rack", "tris": 2400, "length": 1.9, "turn": -90, "size": 512, "cut": .13, "smart": True,
             "stretch": (1.32, 1.03, 1.03), "lift": .72},
    # bug list 2026-12-01 "glass is opaque": the white side panels become glass (frame posts and rails stay)
    "shelter": {"folder": "concepts", "src": "p09-bus-shelter", "out": "bus_shelter", "tris": 3000, "length": 4.0, "turn": -90, "size": 512,
                "glass": [((1.765, -.36, .25), (1.865, .62, 2.18)), ((-1.845, -.36, .25), (-1.755, .62, 2.18))]},
    "lockers": {"folder": "concepts", "src": "p12-parcel-lockers", "out": "parcel_lockers", "tris": 2600, "length": 2.8, "turn": -90, "size": 512},
}[NAME]
BAKE = 2048 if C["size"] == 1024 else 1024


def only(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def mode(m):
    bpy.ops.object.mode_set(mode=m)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "source_art", C["folder"], C.get("src", NAME) + ".glb"))
hi = next(o for o in bpy.data.objects if o.type == 'MESH')
mw = hi.matrix_world.copy(); hi.parent = None; hi.matrix_world = mw
for o in list(bpy.data.objects):
    if o != hi:
        bpy.data.objects.remove(o)
only(hi); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
hi.data.transform(Matrix.Rotation(math.radians(C["turn"]), 4, 'Z'))
co = np.empty(len(hi.data.vertices) * 3); hi.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
a, b = co.min(0), co.max(0)
k = C["length"] / max(b[0] - a[0], b[1] - a[1])
hi.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(Vector((-(a[0] + b[0]) / 2, -(a[1] + b[1]) / 2, -a[2]))))
hi.data.update()
if "cut" in C:                  # the lowest part goes (wheels)
    bm = bmesh.new(); bm.from_mesh(hi.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, C["cut"]), plane_no=(0, 0, 1), clear_inner=True)
    bm.to_mesh(hi.data); bm.free()
    hi.data.transform(Matrix.Translation(Vector((0, 0, -C["cut"])))); hi.data.update()
if "stretch" in C:
    hi.data.transform(Matrix.Diagonal((*C["stretch"], 1.0))); hi.data.update()
print("HIGH", len(hi.data.polygons), "size", [round(float(v), 2) for v in (b - a) * k])

# ---- reduce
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
    if len(part) < 60:
        drop += part
bmesh.ops.delete(bm, geom=drop, context='VERTS')
bm.to_mesh(low.data); bm.free()
only(low)
if low.data.has_custom_normals:
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
for stage, ratio_to in enumerate((C["tris"] * 4, C["tris"])):
    if stage and "keep_z" in C:
        vg = low.vertex_groups.new(name="keep")
        vg.add([v.index for v in low.data.vertices if v.co.z > C["keep_z"]], 1.0, 'REPLACE')
    m = low.modifiers.new("d", 'DECIMATE'); m.ratio = min(1.0, ratio_to / len(low.data.polygons)); m.use_collapse_triangulate = True
    if stage and "keep_z" in C:
        m.vertex_group = "keep"; m.invert_vertex_group = True; m.vertex_group_factor = 1.0
    bpy.ops.object.modifier_apply(modifier="d")
for p in low.data.polygons:
    p.use_smooth = True
low.vertex_groups.clear()
if "glass" in C:                # the baked panels go; panes are added after the bake
    bm = bmesh.new(); bm.from_mesh(low.data)
    inside = lambda c: any(all(lo_[i] <= c[i] <= hi_[i] for i in range(3)) for lo_, hi_ in C["glass"])
    gone = [f for f in bm.faces if inside(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(low.data); bm.free()
    print("GLASS removed", len(gone), "faces")
P = low.data.polygons
print("LOW", len(P))

# ---- pieces: by direction, crumbs joined to their neighbour
edge = {}
for p in P:
    for e in p.edge_keys:
        edge.setdefault(e, []).append(p.index)
vco = [v.co for v in low.data.vertices]
elen = {e: (vco[e[0]] - vco[e[1]]).length for e in edge}
nb = [[(j, elen[e]) for e in p.edge_keys for j in edge[e] if j != p.index] for p in P]
area = np.array([p.area for p in P])
N = np.array([p.normal[:] for p in P])
for _ in range(6):              # smooth the directions first, so folds do not split a side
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
low.data.uv_layers.new(name="UVMap")
while len(low.data.uv_layers) > 1:
    low.data.uv_layers.remove(low.data.uv_layers[0])
for e in low.data.edges:
    f = edge[tuple(sorted(e.vertices))]
    e.use_seam = len(f) != 2 or cid[f[0]] != cid[f[1]]
only(low); mode('EDIT'); bpy.ops.mesh.select_all(action='SELECT')
if "smart" in C:                # thin frames: big pieces would stretch
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.004)
else:
    bpy.ops.uv.unwrap(method='CONFORMAL', margin=0); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.minimize_stretch(iterations=80)
bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=.006, rotate=True); mode('OBJECT')
u = low.data.uv_layers[0].data
A = np.array([[u[l].uv[:] for l in p.loop_indices] for p in P])
d1, d2 = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]
print("LAYOUT pieces %d, used %.0f%%" % (len(comps), np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum() / 2 * 100))
cov = np.zeros((BAKE, BAKE), bool)
pos = np.zeros((BAKE, BAKE, 3), np.float32)
V3 = np.array([[low.data.vertices[v].co[:] for v in p.vertices] for p in P])
for fi, t in enumerate(A * BAKE):
    x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, BAKE)
    X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    p, q, r = t
    det = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1])
    if abs(det) < 1e-9:
        continue
    w0 = ((q[1] - r[1]) * (X - r[0]) + (r[0] - q[0]) * (Y - r[1])) / det
    w1 = ((r[1] - p[1]) * (X - r[0]) + (p[0] - r[0]) * (Y - r[1])) / det
    ins = (w0 >= -.01) & (w1 >= -.01) & (w0 + w1 <= 1.01)
    cov[y0:y1, x0:x1] |= ins
    if "logo" in C:
        pos[y0:y1, x0:x1][ins] = (w0[..., None] * V3[fi, 0] + w1[..., None] * V3[fi, 1] + (1 - w0 - w1)[..., None] * V3[fi, 2])[ins]

# ---- bake
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 3
hm = hi.data.materials[0]; hn = hm.node_tree.nodes; L = hm.node_tree.links
bs = next(n for n in hn if n.type == 'BSDF_PRINCIPLED'); out = next(n for n in hn if n.type == 'OUTPUT_MATERIAL')
mat = bpy.data.materials.new(C["out"]); mat.use_nodes = True
low.data.materials.append(mat)
nt = mat.node_tree
tex = nt.nodes.new('ShaderNodeTexImage')
ext = C["length"] * .008


def bake(kind, cs, typ):
    im = bpy.data.images.new("b_" + kind, BAKE, BAKE); im.colorspace_settings.name = cs
    tex.image = im; nt.nodes.active = tex
    only(hi, low)
    bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=ext, max_ray_distance=ext * 2.5, margin=0)
    px = np.empty(BAKE * BAKE * 4, np.float32); im.pixels.foreach_get(px)
    return px.reshape(BAKE, BAKE, 4)[..., :3].astype(np.float64)


def emit(sock):
    e = hn.new('ShaderNodeEmission')
    if bs.inputs[sock].is_linked:
        L.new(bs.inputs[sock].links[0].from_socket, e.inputs[0])
    else:
        v = bs.inputs[sock].default_value
        e.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
    L.new(e.outputs[0], out.inputs[0])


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


emit('Base Color'); alb = bake("albedo", "sRGB", 'EMIT')
emit('Roughness'); rough = bake("rough", "Non-Color", 'EMIT')
L.new(bs.outputs[0], out.inputs[0]); nor = bake("normal", "Non-Color", 'NORMAL')
for lo_, hi_, colour in C.get("logo", []):
    q = cov & (pos >= np.array(lo_)).all(2) & (pos <= np.array(hi_)).all(2)
    g = np.array(hi_) - np.array(lo_)
    ring = cov & (pos >= np.array(lo_) - g * .25).all(2) & (pos <= np.array(hi_) + g * .25).all(2) & ~q
    alb[q] = colour if colour else np.median(alb[ring], 0)
    nor[q] = (.5, .5, 1.0)
    print("LOGO painted over", int(q.sum()), "texels")
hit = cov & (alb.max(2) > .004)
print("missed %.2f%%" % ((cov & ~hit).sum() / cov.sum() * 100))
lin = lambda v: np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
srgb = lambda v: np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)
imgs = {}
for kind, v, cs in (("albedo", lin(spread(alb, hit, 40)), "sRGB"), ("rough", spread(rough, hit, 40), "Non-Color"), ("normal", spread(nor, hit, 40), "Non-Color")):
    x, w = half(v, cov.astype(float))
    x = spread(srgb(x) if kind == "albedo" else x, w > .02, 48)
    if kind == "albedo" and "lift" in C:
        x = np.clip(x, 0, 1) ** C["lift"]
    s = x.shape[0]
    im = bpy.data.images.new("%s_%s" % (C["out"], kind), s, s); im.colorspace_settings.name = cs
    px = np.ones((s, s, 4), np.float32); px[..., :3] = np.clip(x, 0, 1)
    im.pixels.foreach_set(px.ravel()); im.update()
    f = os.path.join(ROOT, "source_art", C["folder"], "%s_%s.png" % (NAME, kind))
    im.filepath_raw = f; im.file_format = 'PNG'; im.save(); im.pack()
    imgs[kind] = im

# ---- material and export
b_ = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
tex.image = imgs["albedo"]; nt.links.new(tex.outputs[0], b_.inputs['Base Color'])
t = nt.nodes.new('ShaderNodeTexImage'); t.image = imgs["rough"]
sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(t.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[1], b_.inputs['Roughness'])
b_.inputs['Metallic'].default_value = 0
t = nt.nodes.new('ShaderNodeTexImage'); t.image = imgs["normal"]
nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b_.inputs['Normal'])
bpy.data.objects.remove(hi)
if "glass" in C:                # one pane per box, both sides from the material (never two faces at one spot)
    g = bpy.data.materials.new("PRP_glass"); g.use_nodes = True; g.use_backface_culling = False
    try:
        g.surface_render_method = 'BLENDED'
    except AttributeError:
        g.blend_method = 'BLEND'
    gb = next(n for n in g.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    gb.inputs['Base Color'].default_value = (.62, .74, .80, 1); gb.inputs['Alpha'].default_value = .22
    gb.inputs['Roughness'].default_value = .06; gb.inputs['Metallic'].default_value = 0
    low.data.materials.append(g)
    bm = bmesh.new(); bm.from_mesh(low.data)
    uvl = bm.loops.layers.uv.active
    for lo_, hi_ in C["glass"]:
        lo_, hi_ = Vector(lo_), Vector(hi_)
        t = min(range(3), key=lambda i: hi_[i] - lo_[i]); a, b = [i for i in range(3) if i != t]
        mid = (lo_[t] + hi_[t]) / 2
        corners = []
        for ua, ub in ((0, 0), (1, 0), (1, 1), (0, 1)):
            co_ = [0.0, 0.0, 0.0]; co_[t] = mid
            co_[a] = hi_[a] if ua else lo_[a]; co_[b] = hi_[b] if ub else lo_[b]
            corners.append(bm.verts.new(co_))
        f = bm.faces.new(corners); f.material_index = 1; f.smooth = False
        for l_, uv_ in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l_[uvl].uv = uv_
    bm.normal_update(); bm.to_mesh(low.data); bm.free()
    print("GLASS panes", len(C["glass"]))
only(low)
path = os.path.join(ROOT, "assets", "models", C["out"] + ".glb")
bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_tangents=True)
print("DONE", path, os.path.getsize(path))
