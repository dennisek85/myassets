"""Kim and Zoran: the same 8,000 triangles, skeleton and weights with a texture layout in a few large pieces (was 680 and 968).
blender -b --factory-startup -P art_src/people/hero_layout.py -- kim        (or zoran)
Reads source_art/heroes/<name>.glb (original) and assets/models/people/hero_<name>.glb.
Writes layout.glb and {albedo,rough,normal,labels}.png in source_art/heroes/layout/<name>, for hero_apply.py."""
import math, os, sys
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAME = sys.argv[sys.argv.index("--") + 1]
WORK = os.path.join(ROOT, "source_art", "heroes", "layout", NAME)
# Where the body parts are, in metres: height, head, neck, collar, hands, armpit, hem (legs below), and the width of the open front
C = {"kim": {"height": 1.80, "head": 1.60, "chin": 1.54, "head_r": .125, "collar": 1.46, "hand_x": .455, "hand_z": 1.17, "arm_z": .75,
             "hem": .50, "waist": .96, "inner": .085},
     "zoran": {"height": 1.70, "head": 1.47, "chin": 1.40, "head_r": .150, "collar": 1.32, "hand_x": .505, "hand_z": 1.05, "arm_z": .70,
               "hem": .68, "waist": .86, "inner": .110},
     "gunvor": {"height": 1.58, "head": 1.24, "chin": 1.18, "head_r": .19, "collar": 1.10, "hand_x": .48, "hand_z": .86, "arm_z": .55,
                "hem": .33, "waist": .62, "inner": .0},
     "officer": {"height": 1.82, "head": 1.60, "chin": 1.53, "head_r": .13, "collar": 1.48, "hand_x": .60, "hand_z": 1.40, "arm_z": .80,
                 "hem": .85, "waist": .98, "inner": .0},
     "ek": {"height": 1.70, "head": 1.50, "chin": 1.46, "head_r": .14, "collar": 1.40, "hand_x": .43, "hand_z": .95, "arm_z": .70,
            "hem": .62, "waist": .92, "inner": .06},
     "gittan": {"height": 1.66, "head": 1.45, "chin": 1.4, "head_r": 0.19, "collar": 1.37, "hand_x": 9.0, "hand_z": 0.89, "arm_z": 0.697, "hem": 0.411, "waist": 0.885, "inner": 0.06, "hand_bone": True, "merge": 0.015, "head_y": -0.04},
     "dino": {"height": 1.8, "head": 1.614, "chin": 1.574, "head_y": -0.04, "merge": 0.015, "head_r": 0.12, "collar": 1.554, "hand_x": 9.0, "hand_z": 0.98, "arm_z": 0.756, "hem": 0.83, "waist": 0.961, "inner": 0.0, "hand_bone": True},
     "barber": {"height": 1.76, "head": 1.558, "chin": 1.518, "head_y": -0.04, "merge": 0.015, "head_r": 0.16, "collar": 1.498, "hand_x": 9.0, "hand_z": 1.03, "arm_z": 0.739, "hem": 0.499, "waist": 0.939, "inner": 0.06, "hand_bone": True},
     "nadia": {"height": 1.65, "head": 1.562, "chin": 1.522, "head_y": -0.04, "merge": 0.015, "head_r": 0.1, "collar": 1.502, "hand_x": 9.0, "hand_z": 0.98, "arm_z": 0.693, "hem": 0.409, "waist": 0.879, "inner": 0.06, "hand_bone": True},
     "kenta": {"height": 1.75, "head": 1.51, "chin": 1.46, "head_y": -0.04, "merge": 0.015, "head_r": 0.2, "collar": 1.53, "hand_x": 9.0, "hand_z": 0.94, "arm_z": 0.735, "hem": 0.95, "waist": 0.934, "inner": 0.0, "hand_bone": True},
     "phone_clerk": {"height": 1.78, "head": 1.608, "chin": 1.568, "head_y": -0.04, "merge": 0.015, "head_r": 0.13, "collar": 1.548, "hand_x": 9.0, "hand_z": 1.0, "arm_z": 0.748, "hem": 0.705, "waist": 0.95, "inner": 0.06, "hand_bone": True},
     "kvist_tommy": {"height": 1.8, "head": 1.614, "chin": 1.574, "head_y": -0.04, "merge": 0.015, "head_r": 0.12, "collar": 1.554, "hand_x": 9.0, "hand_z": 0.98, "arm_z": 0.756, "hem": 0.73, "waist": 0.961, "inner": 0.06, "hand_bone": True},
     "coach": {"height": 1.72, "head": 1.527, "chin": 1.487, "head_y": -0.04, "merge": 0.015, "head_r": 0.1, "collar": 1.467, "hand_x": 9.0, "hand_z": 0.96, "arm_z": 0.722, "hem": 0.708, "waist": 0.917, "inner": 0.06, "hand_bone": True},
     "grow_owner": {"height": 1.78, "head": 1.548, "chin": 1.508, "head_y": -0.04, "merge": 0.015, "head_r": 0.21, "collar": 1.488, "hand_x": 9.0, "hand_z": 1.021, "arm_z": 0.748, "hem": 0.565, "waist": 0.95, "inner": 0.06, "hand_bone": True},
     "estate_agent": {"height": 1.84, "head": 1.66, "chin": 1.62, "head_y": -0.04, "merge": 0.015, "head_r": 0.2, "collar": 1.6, "hand_x": 9.0, "hand_z": 1.114, "arm_z": 0.773, "hem": 0.652, "waist": 0.983, "inner": 0.06, "hand_bone": True},
     "jessan": {"height": 1.68, "head": 1.485, "chin": 1.445, "head_y": -0.04, "merge": 0.015, "head_r": 0.1, "collar": 1.425, "hand_x": 9.0, "hand_z": 1.079, "arm_z": 0.706, "hem": 0.687, "waist": 0.896, "inner": 0.06, "hand_bone": True},
     "hardware_clerk": {"height": 1.8, "head": 1.604, "chin": 1.564, "head_y": -0.04, "merge": 0.015, "head_r": 0.15, "collar": 1.544, "hand_x": 9.0, "hand_z": 1.15, "arm_z": 0.756, "hem": 0.49, "waist": 0.961, "inner": 0.06, "hand_bone": True},
     "kvist": {"height": 1.9, "head": 1.67, "chin": 1.63, "head_y": -0.04, "merge": 0.015, "head_r": 0.14, "collar": 1.61, "hand_x": 9.0, "hand_z": 1.02, "arm_z": 0.798, "hem": 0.528, "waist": 1.016, "inner": 0.06, "hand_bone": True},
     "chop_owner": {"height": 1.82, "head": 1.6, "chin": 1.56, "head_y": -0.04, "merge": 0.015, "head_r": 0.11, "collar": 1.54, "hand_x": 9.0, "hand_z": 1.055, "arm_z": 0.764, "hem": 0.726, "waist": 0.972, "inner": 0.06, "hand_bone": True},
     "supermarket": {"height": 1.8, "head": 1.564, "chin": 1.524, "head_y": -0.04, "merge": 0.015, "head_r": 0.15, "collar": 1.504, "hand_x": 9.0, "hand_z": 1.232, "arm_z": 0.756, "hem": 0.54, "waist": 0.961, "inner": 0.06, "hand_bone": True},
     "foreman": {"height": 1.82, "head": 1.655, "chin": 1.615, "head_y": -0.04, "merge": 0.015, "head_r": 0.12, "collar": 1.595, "hand_x": 9.0, "hand_z": 1.135, "arm_z": 0.764, "hem": 0.746, "waist": 0.972, "inner": 0.06, "hand_bone": True},
     "pawnbroker": {"height": 1.76, "head": 1.568, "chin": 1.528, "head_y": -0.04, "merge": 0.015, "head_r": 0.14, "collar": 1.508, "hand_x": 9.0, "hand_z": 1.173, "arm_z": 0.739, "hem": 0.559, "waist": 0.939, "inner": 0.06, "hand_bone": True},
     "petrol_clerk": {"height": 1.67, "head": 1.508, "chin": 1.468, "head_y": -0.04, "merge": 0.015, "head_r": 0.1, "collar": 1.448, "hand_x": 9.0, "hand_z": 1.237, "arm_z": 0.701, "hem": 0.584, "waist": 0.89, "inner": 0.06, "hand_bone": True},
}[NAME]
SIZE = 2048
os.makedirs(WORK, exist_ok=True)


def only(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def mode(m):
    bpy.ops.object.mode_set(mode=m)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "people", "hero_%s.glb" % NAME))
low = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.polygons) if o.find_armature() else 0)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
arm.animation_data_clear()
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for pb in arm.pose.bones:
    pb.matrix_basis.identity()
for o in list(bpy.data.objects):
    if o not in (low, arm):
        bpy.data.objects.remove(o)
bpy.context.view_layer.update()
# The old seams split the vertices; join them again
only(low)
if low.data.has_custom_normals:
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
bm = bmesh.new(); bm.from_mesh(low.data)
n0 = len(bm.verts)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
print("JOINED", n0, "->", len(bm.verts), "tris", len(bm.faces))
bm.to_mesh(low.data); bm.free()
for p in low.data.polygons:
    p.use_smooth = True
bpy.context.view_layer.update()

# ---- the original, placed as build_hero.py does it
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "source_art", "heroes", NAME + ".glb"))
new = [o for o in bpy.data.objects if o not in before]
hi = [o for o in new if o.type == 'MESH'][0]
m4 = hi.matrix_world.copy(); hi.parent = None; hi.matrix_world = m4
for o in new:
    if o != hi:
        bpy.data.objects.remove(o)
only(hi); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
co = np.array([v.co for v in hi.data.vertices])
if np.ptp(co[:, 0]) < np.ptp(co[:, 1]):
    hi.data.transform(Matrix.Rotation(-math.pi / 2, 4, 'Z'))
co = np.array([v.co for v in hi.data.vertices])
a, b = co.min(0), co.max(0)
hi.data.transform(Matrix.Scale(C["height"] / (b[2] - a[2]), 4) @ Matrix.Translation(Vector((-(a[0] + b[0]) / 2, -(a[1] + b[1]) / 2, -a[2]))))
hi.data.update()

# ---- pieces: body part x side
gn = [g.name for g in low.vertex_groups]
lab = []
for p in low.data.polygons:
    w = {}
    for v in p.vertices:
        for g in low.data.vertices[v].groups:
            w[gn[g.group]] = w.get(gn[g.group], 0) + g.weight
    bone = max(w, key=w.get) if w else "Hips"
    c, n = p.center, p.normal
    sd = "L" if c.x > 0 else "R"
    fb = "F" if n.y < 0 else "B"
    if c.z > C["head"] or (c.z > C["chin"] and bone == "Head" and math.hypot(c.x, c.y + .02) < C["head_r"]):
        lab.append("head" + ("F" if c.y < C.get("head_y", .01) else "B"))   # head_y: where front and back of the head part
    elif c.z > C["collar"] and math.hypot(c.x, c.y) < .16:
        lab.append("collar" + fb)
    elif (abs(c.x) > C["hand_x"] and c.z < C["hand_z"]) or (C.get("hand_bone") and "Hand" in bone):   # hand_bone: arms hang down
        lab.append("hand" + sd + fb)
    elif "Arm" in bone and c.z > C["arm_z"]:
        lab.append("arm" + sd + fb)
    elif c.z < .10:
        lab.append("shoe" + sd + ("S" if n.z < -.5 else "T"))
    elif c.z < C["hem"]:
        lab.append("leg" + sd + fb)
    elif n.y < 0:
        inner = abs(c.x) < C["inner"] + .03 * max(0, C["waist"] + .02 - c.z)
        lab.append("body" + (("M" + ("U" if c.z > C["waist"] else "D" + sd)) if inner else "F" + sd))
    else:
        lab.append("bodyB" + ("" if c.y > 0 else sd))
P = low.data.polygons
edge = {}
for p in P:
    for e in p.edge_keys:
        edge.setdefault(e, []).append(p.index)
vco = [v.co for v in low.data.vertices]
elen = {e: (vco[e[0]] - vco[e[1]]).length for e in edge}
nb = [[(j, elen[e]) for e in p.edge_keys for j in edge[e] if j != p.index] for p in P]
area = [p.area for p in P]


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


def merge(limit):
    for _ in range(3000):
        cid, comps = components()
        ar = [sum(area[i] for i in c) for c in comps]
        k = min(range(len(comps)), key=ar.__getitem__)
        if ar[k] > limit:
            return
        bd = {}
        for i in comps[k]:
            for j, l in nb[i]:
                if cid[j] != k:
                    bd[cid[j]] = bd.get(cid[j], 0) + l
        if not bd:
            area[comps[k][0]] += 1; continue      # an island of its own: leave it
        to = lab[comps[max(bd, key=bd.get)][0]]
        for i in comps[k]:
            lab[i] = to


# straighten the ragged borders first: a face joins its neighbours when most of its border touches another piece
for _ in range(6):
    for i in range(len(lab)):
        t = {}
        for j, l in nb[i]:
            t[lab[j]] = t.get(lab[j], 0) + l
        if t:
            best = max(t, key=t.get)
            if best != lab[i] and t[best] > 1.6 * t.get(lab[i], 0):
                lab[i] = best
merge(C.get("merge", .008))   # "merge": a larger limit folds more small pieces into their neighbours


def layout():
    cid, comps = components()
    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])
    low.data.uv_layers.new(name="UVMap")
    for e in low.data.edges:
        f = edge[tuple(sorted(e.vertices))]
        e.use_seam = len(f) != 2 or cid[f[0]] != cid[f[1]]
    only(low); mode('EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='CONFORMAL', margin=0); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.minimize_stretch(iterations=150); bpy.ops.uv.average_islands_scale(); mode('OBJECT')
    u = low.data.uv_layers[0].data
    for p in P:
        if lab[p.index].startswith("head"):
            for l in p.loop_indices:
                u[l].uv = u[l].uv * 1.5
    mode('EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(margin=.008, rotate=True); mode('OBJECT')
    u = low.data.uv_layers[0].data
    return cid, comps, np.array([[u[l].uv[:] for l in p.loop_indices] for p in P])


def raster(A, cid, size):
    """Piece of every texel, and the faces that lie on top of another one."""
    own = np.full((size, size), -1, np.int32); cov = np.zeros((size, size), np.int32); bad = np.zeros(len(cid))
    for k, t in enumerate(A * size):
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, size)
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        p, q, r = t
        det = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1])
        if abs(det) < 1e-9:
            continue
        w0 = ((q[1] - r[1]) * (X - r[0]) + (r[0] - q[0]) * (Y - r[1])) / det
        w1 = ((r[1] - p[1]) * (X - r[0]) + (p[0] - r[0]) * (Y - r[1])) / det
        ins = (w0 > 1e-4) & (w1 > 1e-4) & (w0 + w1 < 1 - 1e-4)
        o = own[y0:y1, x0:x1]
        hit = ins & (o >= 0)
        if hit.any():
            bad[k] += hit.sum()
            for f, c in zip(*np.unique(o[hit], return_counts=True)):
                bad[f] += c
        o[ins] = k
        cov[y0:y1, x0:x1][ins] += 1
    return own, cov, bad


for r in range(5):
    cid, comps, A = layout()
    own, cov, bad = raster(A, cid, 1024)
    pct = (cov > 1).sum() / max((cov > 0).sum(), 1) * 100
    print("ROUND", r, "pieces", len(comps), "overlap %.2f%%" % pct)
    if pct < .15 or r == 4:
        break
    # Faces that lie over others of their piece become pieces of their own, side by side with their like
    for i in np.nonzero(bad > 3)[0]:
        lab[i] = lab[i].split("#")[0] + "#%d%s" % (r, "u" if P[int(i)].normal.z > 0 else "d")
    for _ in range(2):
        for i in range(len(lab)):
            t = {}
            for j, l in nb[i]:
                t[lab[j]] = t.get(lab[j], 0) + l
            best = max(t, key=t.get) if t else lab[i]
            if best != lab[i] and t[best] > 2.2 * t.get(lab[i], 0):
                lab[i] = best
    merge(.0025)
d1, d2 = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]
ua = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
cs = np.array([sum(ua[i] for i in c) for c in comps]) * 1024 ** 2
wa = np.array([sum(area[i] for i in c) for c in comps])
print("LAYOUT pieces %d, used %.0f%%, texels/m %.0f, pieces under 256 texels: %d (%.1f%% of the surface)" % (
    len(comps), ua.sum() * 100, (ua.sum() * 1024 ** 2 / sum(p.area for p in P)) ** .5, (cs < 256).sum(), wa[cs < 256].sum() / wa.sum() * 100))
own, cov, bad = raster(A, cid, SIZE)
px = np.zeros((SIZE, SIZE, 4), np.float32); px[..., 3] = 1
m = own >= 0
px[m, 0] = (np.array(cid)[own[m]] + 1) / 255
im = bpy.data.images.new("labels", SIZE, SIZE); im.colorspace_settings.name = "Non-Color"
im.pixels = px.ravel(); im.filepath_raw = os.path.join(WORK, "labels.png"); im.file_format = 'PNG'; im.save()

# ---- bake
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 4
arm.hide_render = True
for md in low.modifiers:
    md.show_render = md.show_viewport = False
hm = hi.data.materials[0]; hn = hm.node_tree.nodes; L = hm.node_tree.links
bs = next(n for n in hn if n.type == 'BSDF_PRINCIPLED'); out = next(n for n in hn if n.type == 'OUTPUT_MATERIAL')
mat = bpy.data.materials.new("HeroLayout"); mat.use_nodes = True
low.data.materials.clear(); low.data.materials.append(mat)
tex = mat.node_tree.nodes.new('ShaderNodeTexImage')


def run(name, cs_, typ):
    img = bpy.data.images.new(name, SIZE, SIZE); img.colorspace_settings.name = cs_
    tex.image = img; mat.node_tree.nodes.active = tex
    only(hi, low)
    bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=.012, max_ray_distance=.03, margin=4)
    img.filepath_raw = os.path.join(WORK, name + ".png"); img.file_format = 'PNG'; img.save()


for name, sock, cs_ in (("albedo", 'Base Color', "sRGB"), ("rough", 'Roughness', "Non-Color")):
    e = hn.new('ShaderNodeEmission')
    if bs.inputs[sock].is_linked:
        L.new(bs.inputs[sock].links[0].from_socket, e.inputs[0])
    L.new(e.outputs[0], out.inputs[0]); run(name, cs_, 'EMIT')
L.new(bs.outputs[0], out.inputs[0]); run("normal", "Non-Color", 'NORMAL')

bpy.data.objects.remove(hi)
mat.node_tree.nodes.remove(tex)
arm.hide_render = False
for md in low.modifiers:
    md.show_render = md.show_viewport = True
only(low, arm)
bpy.ops.export_scene.gltf(filepath=os.path.abspath(os.path.join(WORK, "layout.glb")), use_selection=True, export_animations=False,
                          export_yup=True, export_tangents=True)
print("DONE")
