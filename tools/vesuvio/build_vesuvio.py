"""Builds Pizzeria Vesuvio and exports assets/models/vesuvio.glb. Re-runnable.

Run in Blender (live or `blender -b -P`). All coordinates below are Godot local space:
x right, y up, z towards the street. One mesh, one surface per material; the game swaps
each material by name in BuildingAssembler (VES_*). No textures are stored in the file.
Wear and repairs are in worn_details.py. VES_OUT (environment) = another output file.
"""
import bpy, bmesh, math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "estate"))
import unfight
from mathutils import Matrix, Vector

OUT = os.environ.get("VES_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "models", "vesuvio.glb")
random.seed(7)
L, D, CAN = 16.0, 7.2, 0.8          # footprint, canopy overhang
FZ = D / 2                          # front wall plane
ROOF, TOP, SOFFIT = 3.52, 3.74, 2.92

MATS = ["VES_concrete", "VES_brick", "VES_painted", "VES_interior", "VES_glass", "VES_sign", "VES_text"]
if bpy.app.background:      # the start-up cube would be exported too
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.data.scenes.get("Vesuvio") or bpy.data.scenes.new("Vesuvio")
if bpy.context.window:
    bpy.context.window.scene = scene
for o in list(scene.collection.all_objects):
    bpy.data.objects.remove(o, do_unlink=True)
bms = {m: bmesh.new() for m in MATS}
for b in bms.values():
    b.loops.layers.float_color.new("Col")


def to_b(x, y, z):
    return Vector((x, -z, y))


def paint(bm, faces, col):
    lay = bm.loops.layers.float_color["Col"]
    for f in faces:
        for lp in f.loops:
            lp[lay] = col if len(col) == 4 else (col[0], col[1], col[2], 1.0)


def box(mat, c, s, bevel=0.0, col=(1, 1, 1), seg=1, yaw=0.0, pitch=0.0):
    bm = bms[mat]
    rot = Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Rotation(math.radians(pitch), 4, 'X')
    m = Matrix.Translation(to_b(*c)) @ rot @ Matrix.Diagonal((s[0], s[2], s[1], 1.0))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = r["verts"]
    faces = {f for v in verts for f in v.link_faces}
    if bevel > 0.0125:
        edges = {e for v in verts for e in v.link_edges}
        rb = bmesh.ops.bevel(bm, geom=list(edges) + list(verts), offset=min(bevel, min(s) * 0.3), segments=seg, profile=0.6, affect='EDGES')
        faces = {f for v in rb["verts"] for f in v.link_faces} | {f for f in faces if f.is_valid}
    paint(bm, faces, col)


def cyl(mat, c, r, h, col=(1, 1, 1), n=12, axis='y', r2=None):
    bm = bms[mat]
    rot = {'y': Matrix.Identity(4), 'x': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'z': Matrix.Rotation(math.pi / 2, 4, 'X')}[axis]
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=Matrix.Translation(to_b(*c)) @ rot)
    paint(bm, {f for v in res["verts"] for f in v.link_faces}, col)


def quad(mat, pts, col=(1, 1, 1)):
    bm = bms[mat]
    f = bm.faces.new([bm.verts.new(to_b(*p)) for p in pts])
    paint(bm, [f], col)


ALU, ALU_D, RED, RUST = (0.20, 0.195, 0.185), (0.075, 0.075, 0.075), (0.30, 0.035, 0.025), (0.16, 0.075, 0.035)
STEEL, GREEN, WOOD, CREAM = (0.26, 0.265, 0.265), (0.07, 0.10, 0.085), (0.20, 0.11, 0.055), (0.46, 0.42, 0.34)

# --- Plinth, floor slab, structural piers ------------------------------------------------------
box("VES_concrete", (0, 0.09, 0), (L + 0.10, 0.18, D + 0.10), 0.03)
box("VES_concrete", (4.0, 0.05, FZ + 0.42), (7.4, 0.10, 0.74), 0.03)            # doorstep slab


def wall_run(axis, fixed, a, b, y0, y1, mat, th=0.26, bevel=0.0):
    """Solid wall between a and b along x (front/back) or z (ends)."""
    if b - a < 0.02 or y1 - y0 < 0.02:
        return
    mid, ln, h, cy = (a + b) / 2, b - a, y1 - y0, (y0 + y1) / 2
    if axis == 'x':
        box(mat, (mid, cy, fixed), (ln, h, th), bevel)
    else:
        box(mat, (fixed, cy, mid), (th, h, ln), bevel)


def opening_wall(axis, fixed, a, b, holes, mat):
    """Wall from a to b with rectangular holes (start, end, y0, y1), leaving real openings."""
    x = a
    for h0, h1, y0, y1 in sorted(holes):
        wall_run(axis, fixed, x, h0, 0.18, SOFFIT, mat)
        wall_run(axis, fixed, h0, h1, 0.18, y0, mat)
        wall_run(axis, fixed, h0, h1, y1, SOFFIT, mat)
        x = h1
    wall_run(axis, fixed, x, b, 0.18, SOFFIT, mat)


W = FZ - 0.13
front_holes = [(-7.35, -6.35, 0.18, 2.35), (-5.6, -4.7, 1.35, 2.35), (-4.35, -3.45, 1.35, 2.35),
               (-2.75, -1.75, 0.42, 2.62), (-1.45, -0.45, 0.42, 2.62), (0.45, 7.45, 0.30, 2.72)]
opening_wall('x', W, -L / 2 + 0.25, L / 2 - 0.25, front_holes, "VES_brick")
back_holes = [(-6.6, -5.5, 0.18, 2.35), (-3.4, -2.2, 1.5, 2.3), (1.2, 2.4, 1.5, 2.3), (4.6, 5.6, 0.18, 2.35)]
opening_wall('x', -W, -L / 2 + 0.25, L / 2 - 0.25, back_holes, "VES_brick")
opening_wall('z', L / 2 - 0.13, -FZ + 0.25, FZ - 0.25, [(1.0, 2.6, 0.42, 2.62)], "VES_brick")
opening_wall('z', -L / 2 + 0.13, -FZ + 0.25, FZ - 0.25, [], "VES_brick")
for px in (-L / 2 + 0.14, L / 2 - 0.14):
    for pz in (-FZ + 0.14, FZ - 0.14):
        box("VES_concrete", (px, 1.55, pz), (0.34, 2.76, 0.34), 0.035)
for px in (-3.05, 0.2):
    box("VES_concrete", (px, 1.55, FZ - 0.10), (0.30, 2.76, 0.34), 0.03)

# --- Roof: slab, fascia panels with open joints, metal cap ------------------------------------
zc, zd = CAN / 2, D + CAN
box("VES_painted", (0, SOFFIT + 0.02, zc), (L + 0.2, 0.06, zd), 0.0, (0.13, 0.115, 0.10))   # soffit boards
box("VES_concrete", (0, (SOFFIT + ROOF) / 2 + 0.03, zc), (L + 0.2, ROOF - SOFFIT - 0.06, zd - 0.1), 0.0)
fh = TOP - SOFFIT
n_f = 6
for i in range(n_f):
    pw = (L + 0.36) / n_f
    cx = -(L + 0.36) / 2 + (i + 0.5) * pw
    for zf in (FZ + CAN + 0.03, -FZ - 0.03):
        box("VES_concrete", (cx, SOFFIT + fh / 2, zf), (pw - 0.025, fh, 0.14), 0.03)
for sx in (-1, 1):
    for i in range(3):
        pw = zd / 3
        box("VES_concrete", (sx * (L / 2 + 0.11), SOFFIT + fh / 2, -FZ + (i + 0.5) * pw), (0.14, fh, pw - 0.025), 0.03)
# cap flashing: slightly bent lengths, never one ruler-straight line
for i in range(8):
    pw = (L + 0.44) / 8
    cx = -(L + 0.44) / 2 + (i + 0.5) * pw
    dy = random.uniform(-0.008, 0.008)
    for zf in (FZ + CAN + 0.03, -FZ - 0.03):
        box("VES_painted", (cx, TOP + 0.02 + dy, zf), (pw + 0.01, 0.05, 0.24), 0.012, ALU_D, 1)
for sx in (-1, 1):
    for i in range(4):
        pw = zd / 4
        box("VES_painted", (sx * (L / 2 + 0.11), TOP + 0.02 + random.uniform(-0.008, 0.008), -FZ + (i + 0.5) * pw), (0.24, 0.05, pw + 0.01), 0.012, ALU_D, 1)

# --- Shopfront glazing -------------------------------------------------------------------------


def glazed(x0, x1, y0, y1, z, bays, transom=0.46, door=None, frame=ALU):
    fw, fd = 0.07, 0.11
    box("VES_painted", ((x0 + x1) / 2, y0 + fw / 2, z), (x1 - x0, fw, fd), 0.008, frame, 1)
    box("VES_painted", ((x0 + x1) / 2, y1 - fw / 2, z), (x1 - x0, fw, fd), 0.008, frame, 1)
    bw = (x1 - x0) / bays
    for i in range(bays + 1):
        box("VES_painted", (x0 + i * bw, (y0 + y1) / 2, z), (fw if 0 < i < bays else fw * 1.2, y1 - y0, fd), 0.008, frame, 1)
    if transom:
        box("VES_painted", ((x0 + x1) / 2, y1 - transom, z), (x1 - x0, 0.055, fd * 0.9), 0.008, frame, 1)
    for i in range(bays):
        if door is not None and i == door:
            dx0, dx1 = x0 + i * bw + 0.05, x0 + (i + 1) * bw - 0.05
            for ex in (dx0 + 0.05, dx1 - 0.05):
                box("VES_painted", (ex, (y0 + y1 - transom) / 2, z + 0.01), (0.09, y1 - y0 - transom, 0.06), 0.008, RED, 1)
            box("VES_painted", ((dx0 + dx1) / 2, y0 + 0.16, z + 0.01), (dx1 - dx0, 0.28, 0.06), 0.008, RED, 1)
            box("VES_painted", ((dx0 + dx1) / 2, y0 + 1.02, z + 0.06), (dx1 - dx0 - 0.2, 0.04, 0.04), 0.0, STEEL)
    quad("VES_glass", [(x0, y0, z - 0.01), (x1, y0, z - 0.01), (x1, y1, z - 0.01), (x0, y1, z - 0.01)])


glazed(0.45, 7.45, 0.30, 2.72, FZ - 0.16, 5, door=1)
glazed(-2.75, -1.75, 0.42, 2.62, FZ - 0.16, 1, transom=0.46, frame=STEEL)
glazed(-1.45, -0.45, 0.42, 2.62, FZ - 0.16, 1, transom=0.46, frame=STEEL)
for x0 in (-5.6, -4.35):
    glazed(x0, x0 + 0.9, 1.35, 2.35, FZ - 0.16, 1, transom=None, frame=STEEL)
    for k in range(5):
        cyl("VES_painted", (x0 + 0.15 + k * 0.15, 1.85, FZ - 0.02), 0.011, 1.0, ALU_D, 6)   # bars
# sills
for x0, x1, y in ((-2.75, -1.75, 0.42), (-1.45, -0.45, 0.42), (-5.6, -4.7, 1.35), (-4.35, -3.45, 1.35)):
    box("VES_painted", ((x0 + x1) / 2, y - 0.02, FZ + 0.03), (x1 - x0 + 0.1, 0.035, 0.14), 0.008, STEEL, 1)
# end-wall window
x = L / 2 - 0.16
for zz in (1.0, 1.8, 2.6):
    box("VES_painted", (x, 1.52, zz), (0.11, 2.2, 0.07), 0.008, ALU, 1)
for yy in (0.45, 2.59):
    box("VES_painted", (x, yy, 1.8), (0.11, 0.07, 1.6), 0.008, ALU, 1)
quad("VES_glass", [(x, 0.42, 2.6), (x, 0.42, 1.0), (x, 2.62, 1.0), (x, 2.62, 2.6)])
# service doors + back windows
for dx0, dx1, zz, col in ((-7.35, -6.35, FZ - 0.14, GREEN), (-6.6, -5.5, -FZ + 0.14, RUST), (4.6, 5.6, -FZ + 0.14, GREEN)):
    box("VES_painted", ((dx0 + dx1) / 2, 1.26, zz), (dx1 - dx0, 2.17, 0.07), 0.01, col, 1)
    sgn = 1 if zz > 0 else -1
    box("VES_painted", ((dx0 + dx1) / 2, 0.42, zz + 0.05 * sgn), (dx1 - dx0 - 0.1, 0.3, 0.02), 0.0, STEEL)
    box("VES_painted", (dx1 - 0.14, 1.15, zz + 0.07 * sgn), (0.05, 0.16, 0.06), 0.01, ALU_D, 1)
    box("VES_painted", ((dx0 + dx1) / 2, 2.62, zz + 0.22 * sgn), (0.34, 0.13, 0.12), 0.02, ALU_D, 1)
    box("VES_interior", ((dx0 + dx1) / 2, 2.57, zz + 0.22 * sgn), (0.26, 0.05, 0.13), 0.0, (1.0, 0.8, 0.5))
for x0, x1 in ((-3.4, -2.2), (1.2, 2.4)):
    box("VES_painted", ((x0 + x1) / 2, 1.9, -FZ + 0.16), (x1 - x0, 0.8, 0.06), 0.01, STEEL, 1)
    for k in range(6):
        box("VES_painted", ((x0 + x1) / 2, 1.58 + k * 0.13, -FZ + 0.12), (x1 - x0 - 0.1, 0.05, 0.05), 0.0, ALU_D, 1, 0, 25)

# --- Lightbox sign with real letters ---------------------------------------------------------
SX, SY, SZ, SW, SH = 3.95, SOFFIT + fh / 2 + 0.02, FZ + CAN + 0.19, 6.6, 0.66
box("VES_painted", (SX, SY, SZ - 0.02), (SW + 0.10, SH + 0.10, 0.20), 0.025, ALU)
for i in range(4):     # four acrylic sheets, joints visible, slightly different brightness
    pw = SW / 4
    v = (1.0, 0.86, 0.16, 0.62)[i]
    box("VES_sign", (SX - SW / 2 + (i + 0.5) * pw, SY, SZ + 0.075), (pw - 0.012, SH, 0.05), 0.012, (v, v, v), 1)
for bx in (SX - 2.6, SX, SX + 2.6):
    box("VES_painted", (bx, SY, SZ - 0.12), (0.08, 0.10, 0.16), 0.0, ALU_D)
fc = bpy.data.curves.new("ves_text", 'FONT')
fc.body, fc.size, fc.align_x, fc.align_y = "PIZZERIA VESUVIO", 0.60, 'CENTER', 'CENTER'
fc.extrude, fc.space_character, fc.resolution_u, fc.offset = 0.012, 1.06, 2, 0.006
bold = r"C:\Windows\Fonts\arialbd.ttf"
fo = bpy.data.objects.new("ves_text", fc)
scene.collection.objects.link(fo)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
tm = bpy.data.meshes.new_from_object(fo.evaluated_get(dg))
xs = [v.co.x for v in tm.vertices]
ys = [v.co.y for v in tm.vertices]
k = min((SW - 0.7) / (max(xs) - min(xs)), 0.40 / (max(ys) - min(ys)) * 1.0)
cxm, cym = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
mt = Matrix.Translation(to_b(SX, SY, SZ + 0.115)) @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Scale(k, 4) @ Matrix.Translation((-cxm, -cym, 0))
isl = {}
par = list(range(len(tm.vertices)))


def root_(i):
    while par[i] != i:
        par[i] = par[par[i]]
        i = par[i]
    return i


for e in tm.edges:
    par[root_(e.vertices[0])] = root_(e.vertices[1])
for v in tm.vertices:
    isl.setdefault(root_(v.index), []).append(v.index)
letters, end_ = [], -1e9            # front, back and sides of a letter are separate pieces: join what overlaps
for q in sorted(isl.values(), key=lambda q: min(tm.vertices[i].co.x for i in q)):
    x0_, x1_ = min(tm.vertices[i].co.x for i in q), max(tm.vertices[i].co.x for i in q)
    if x0_ < end_ - 1e-4:
        letters[-1] += q
    else:
        letters.append(list(q))
    end_ = max(end_, x1_)
assert len(letters) == 15, len(letters)
dead = {i for k_ in (3,) for i in letters[k_]}           # the second Z is out
loose = letters[14]                                          # the last O hangs from one screw
lx_, ly_ = min(tm.vertices[i].co.x for i in loose), max(tm.vertices[i].co.y for i in loose)
for i in loose:
    c_ = tm.vertices[i].co
    a_, dx_, dy_ = math.radians(-24), c_.x - lx_, c_.y - ly_
    c_.x, c_.y = lx_ + dx_ * math.cos(a_) - dy_ * math.sin(a_), ly_ - 0.04 + dx_ * math.sin(a_) + dy_ * math.cos(a_)
dead_pts = {tuple(round(q, 4) for q in (mt @ tm.vertices[i].co)) for i in dead}
tm.transform(mt)
bt = bms["VES_text"]
old = set(bt.faces)
bt.from_mesh(tm)
paint(bt, [f for f in bt.faces if f not in old], (1, 1, 1))
paint(bt, [f for f in bt.faces if tuple(round(q, 4) for q in f.verts[0].co) in dead_pts], (0.05, 0.045, 0.04))
bpy.data.objects.remove(fo, do_unlink=True)

# --- Facade details ------------------------------------------------------------------------------
for px, pz in ((L / 2 - 0.02, FZ + 0.10), (-L / 2 + 0.02, FZ + 0.10), (-L / 2 + 0.5, -FZ - 0.10), (L / 2 - 0.6, -FZ - 0.10)):
    cyl("VES_painted", (px, 1.55, pz), 0.05, 2.75, STEEL, 10)
    for yy in (0.6, 1.6, 2.6):
        cyl("VES_painted", (px, yy, pz), 0.062, 0.04, ALU_D, 10)
    box("VES_painted", (px, 0.14, pz + (0.08 if pz > 0 else -0.08)), (0.10, 0.10, 0.22), 0.02, STEEL, 1)
box("VES_painted", (-3.05, 1.45, FZ + 0.16), (0.50, 0.72, 0.16), 0.02, STEEL)          # meter cabinet
box("VES_painted", (-3.05, 1.45, FZ + 0.245), (0.44, 0.66, 0.012), 0.0, (0.32, 0.32, 0.31))
for i, (px, w, h, col) in enumerate(((-7.75, 0.30, 0.42, CREAM), (-6.0, 0.42, 0.60, (0.40, 0.30, 0.12)), (-6.02, 0.30, 0.42, (0.30, 0.34, 0.38)))):
    box("VES_painted", (px, 1.55 - 0.12 * i, FZ + 0.012 + 0.004 * i), (w, h, 0.006), 0.0, col, 1, 0, 0)
box("VES_painted", (0.2, 1.62, FZ + 0.10), (0.36, 0.52, 0.05), 0.01, WOOD)               # menu case
box("VES_interior", (0.2, 1.62, FZ + 0.13), (0.29, 0.45, 0.012), 0.0, (0.85, 0.74, 0.5))
for cx in (1.15, 2.55, 3.95, 5.35, 6.75):                                                  # soffit downlights
    cyl("VES_interior", (cx, SOFFIT - 0.012, FZ + 0.42), 0.075, 0.02, (1.0, 0.78, 0.46), 12)
for cx in (-6.8, -3.9, -1.6):
    cyl("VES_interior", (cx, SOFFIT - 0.012, FZ + 0.42), 0.075, 0.02, (0.75, 0.6, 0.38), 12)

# --- Roof clutter ------------------------------------------------------------------------------
def vent(x, z, r=0.11, h=0.5):
    cyl("VES_painted", (x, ROOF + h / 2, z), r, h, STEEL, 12)
    cyl("VES_painted", (x, ROOF + h + 0.06, z), r * 1.7, 0.10, ALU, 12, 'y', r * 0.5)
    cyl("VES_painted", (x, ROOF + 0.03, z), r * 1.5, 0.06, ALU_D, 12)


for x, z, r, h in ((-6.2, -1.7, 0.10, 0.42), (-2.6, 1.2, 0.09, 0.38), (6.6, -2.4, 0.11, 0.46), (0.4, -2.6, 0.08, 0.34)):
    vent(x, z, r, h)
# pizza-oven chimney
box("VES_brick", (4.3, ROOF + 0.45, -1.9), (0.72, 0.95, 0.72), 0.02)
box("VES_concrete", (4.3, ROOF + 0.96, -1.9), (0.86, 0.10, 0.86), 0.025)
cyl("VES_painted", (4.3, ROOF + 1.22, -1.9), 0.17, 0.5, ALU_D, 14)
cyl("VES_painted", (4.3, ROOF + 1.52, -1.9), 0.27, 0.12, ALU_D, 14, 'y', 0.06)
# kitchen fan box with duct
box("VES_painted", (1.6, ROOF + 0.36, -1.5), (1.15, 0.62, 0.85), 0.03, ALU)
box("VES_painted", (1.6, ROOF + 0.03, -1.5), (1.4, 0.08, 1.05), 0.0, ALU_D)
cyl("VES_painted", (2.65, ROOF + 0.36, -1.5), 0.19, 1.0, ALU, 14, 'x')
for k_ in range(5):
    box("VES_painted", (1.6, ROOF + 0.16 + k_ * 0.10, -1.06), (0.95, 0.03, 0.03), 0.0, ALU_D)
# condenser unit
box("VES_painted", (-4.6, ROOF + 0.42, 0.4), (0.95, 0.62, 0.40), 0.03, CREAM)
cyl("VES_painted", (-4.72, ROOF + 0.42, 0.61), 0.22, 0.03, ALU_D, 16, 'z')
for lx in (-4.95, -4.25):
    box("VES_painted", (lx, ROOF + 0.06, 0.4), (0.06, 0.12, 0.5), 0.0, ALU_D)
# skylights over the dining room
for sx in (2.4, 5.6):
    box("VES_concrete", (sx, ROOF + 0.12, 1.5), (1.25, 0.24, 1.25), 0.03)
    box("VES_painted", (sx, ROOF + 0.27, 1.5), (1.15, 0.07, 1.15), 0.02, ALU)
    box("VES_interior", (sx, ROOF + 0.30, 1.5), (1.0, 0.05, 1.0), 0.02, (0.16, 0.11, 0.06))
# cable tray, planks, forgotten football, dish
for i in range(6):
    box("VES_painted", (-3.3 + i * 0.75, ROOF + 0.07, -3.0 + 0.03 * random.uniform(-1, 1)), (0.72, 0.035, 0.12), 0.0, STEEL, 1, random.uniform(-2, 2))
for i in range(3):
    box("VES_painted", (-6.9 + 0.1 * i, ROOF + 0.04 + 0.045 * i, 1.9 - 0.05 * i), (1.7, 0.04, 0.16), 0.0, WOOD, 1, 12 + 9 * i)
cyl("VES_painted", (7.1, ROOF + 0.5, 2.4), 0.025, 1.0, STEEL, 8)
cyl("VES_painted", (7.1, ROOF + 0.92, 2.5), 0.36, 0.07, CREAM, 18, 'z', 0.26)

# --- Interior seen through the glass (unlit, colours carry the light) ---------------------------
IZ0, IZ1 = -1.6, FZ - 0.28
lamps = [(1.3, 2.1, 2.2), (3.1, 2.1, 1.2), (4.9, 2.1, 2.2), (6.6, 2.1, 1.2), (3.0, 2.3, -0.6), (5.6, 2.3, -0.6)]


def shade(p):
    s = 0.10
    for lx, ly, lz in lamps:
        d2 = (p[0] - lx) ** 2 + (p[1] - ly) ** 2 + (p[2] - lz) ** 2
        s += 0.62 / (1.0 + 0.85 * d2)
    return min(s, 1.15)


def ibox(c, s, col, yaw=0.0):
    k1 = shade(c)
    box("VES_interior", c, s, 0.0, tuple(min(v * k1, 1.0) for v in col), 1, yaw)


cell = 0.48
nx, nz = int(7.2 / cell), int((IZ1 - IZ0) / cell)
for i in range(nx):
    for j in range(nz):
        x0, z0 = 0.35 + i * cell, IZ0 + j * cell
        base = (0.52, 0.06, 0.04) if (i + j) % 2 else (0.72, 0.62, 0.46)
        s = shade((x0, 0.2, z0))
        quad("VES_interior", [(x0, 0.2, z0 + cell), (x0 + cell, 0.2, z0 + cell), (x0 + cell, 0.2, z0), (x0, 0.2, z0)], tuple(v * s for v in base))
for i in range(12):                                      # back wall, shaded in strips
    for j in range(5):
        x0, x1, y0, y1 = 0.35 + i * 0.6, 0.95 + i * 0.6, 0.2 + j * 0.54, 0.74 + j * 0.54
        s = shade(((x0 + x1) / 2, (y0 + y1) / 2, IZ0))
        base = (0.62, 0.50, 0.34) if j > 1 else (0.70, 0.64, 0.52)
        quad("VES_interior", [(x0, y0, IZ0), (x1, y0, IZ0), (x1, y1, IZ0), (x0, y1, IZ0)], tuple(v * s for v in base))
for xw in (0.36, 7.54):
    for j in range(6):
        z0, z1 = IZ0 + j * (IZ1 - IZ0) / 6, IZ0 + (j + 1) * (IZ1 - IZ0) / 6
        s = shade((xw, 1.3, (z0 + z1) / 2))
        pts = [(xw, 0.2, z1), (xw, 0.2, z0), (xw, SOFFIT, z0), (xw, SOFFIT, z1)]
        quad("VES_interior", pts if xw < 1 else pts[::-1], tuple(v * s for v in (0.60, 0.48, 0.33)))
ibox((4.2, 0.72, -0.35), (4.4, 1.04, 0.6), (0.74, 0.68, 0.56))          # counter
ibox((4.2, 0.78, -0.03), (4.4, 0.14, 0.02), (0.50, 0.04, 0.03))
ibox((4.2, 1.26, -0.35), (4.5, 0.05, 0.75), (0.32, 0.30, 0.28))
for i in range(9):
    ibox((2.5 + i * 0.28, 1.36, -0.42), (0.22, 0.12, 0.3), random.choice([(0.85, 0.72, 0.3), (0.75, 0.12, 0.06), (0.25, 0.42, 0.12), (0.8, 0.75, 0.6)]))
box("VES_interior", (4.4, 2.35, IZ0 + 0.08), (2.6, 0.62, 0.10), 0.0, (1.0, 0.80, 0.46))   # menu board
for i in range(3):
    box("VES_interior", (4.0, 2.52 - i * 0.17, IZ0 + 0.14), (1.3, 0.05, 0.01), 0.0, (0.12, 0.06, 0.03))
cyl("VES_interior", (1.5, 1.0, -0.8), 0.85, 1.6, (0.30, 0.20, 0.13), 14, 'y', 0.45)        # oven
box("VES_interior", (1.5, 0.95, -0.02), (0.6, 0.34, 0.08), 0.0, (1.0, 0.42, 0.10))
ibox((7.1, 1.15, -1.0), (0.65, 1.9, 0.6), (0.10, 0.10, 0.11))
box("VES_interior", (7.1, 1.25, -0.68), (0.5, 1.5, 0.02), 0.0, (0.62, 0.78, 0.85))
for tx, tz in ((1.25, 2.35), (3.15, 1.55), (4.75, 2.45), (6.5, 1.5), (5.9, 2.75)):
    ibox((tx, 0.92, tz), (0.85, 0.05, 0.85), (0.80, 0.16, 0.12))
    ibox((tx, 0.80, tz), (0.80, 0.22, 0.80), (0.74, 0.40, 0.34))
    ibox((tx, 0.5, tz), (0.08, 0.6, 0.08), (0.1, 0.08, 0.07))
    box("VES_interior", (tx + 0.1, 1.0, tz), (0.06, 0.12, 0.06), 0.0, (1.0, 0.75, 0.35))
    for ang in (0, 180):
        a = math.radians(ang + random.uniform(-14, 14))
        cx_, cz_ = tx + math.cos(a) * 0.68, tz + math.sin(a) * 0.5
        ibox((cx_, 0.62, cz_), (0.40, 0.05, 0.40), (0.80, 0.76, 0.68))
        ibox((cx_ + math.cos(a) * 0.19, 0.86, cz_), (0.04, 0.46, 0.38), (0.80, 0.76, 0.68))
        for lx in (-0.16, 0.16):
            ibox((cx_ + lx, 0.4, cz_ + lx), (0.04, 0.42, 0.04), (0.7, 0.66, 0.6))
for lx, ly, lz in lamps[:4]:
    cyl("VES_interior", (lx, ly + 0.2, lz), 0.22, 0.16, (1.0, 0.62, 0.28), 12, 'y', 0.08)
    cyl("VES_interior", (lx, ly + 0.55, lz), 0.01, 0.6, (0.06, 0.05, 0.04), 4)
# the passage windows: dim stair hall; the barred store: near-dark
for x0, x1, v in ((-2.9, -0.35, 0.40), (-5.7, -3.4, 0.10)):
    zb = FZ - 1.5
    quad("VES_interior", [(x0, 0.2, zb), (x1, 0.2, zb), (x1, SOFFIT, zb), (x0, SOFFIT, zb)], (0.75 * v, 0.62 * v, 0.40 * v))
    quad("VES_interior", [(x0, 0.2, FZ - 0.3), (x1, 0.2, FZ - 0.3), (x1, 0.2, zb), (x0, 0.2, zb)], (0.42 * v, 0.36 * v, 0.28 * v))
for i in range(4):
    box("VES_interior", (-2.6 + i * 0.6, 0.5 + 0.16 * i, FZ - 1.2), (0.6, 0.12, 0.5), 0.0, (0.22, 0.18, 0.13))

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "worn_details.py"), encoding="utf8").read())

# --- Assemble -------------------------------------------------------------------------------------
me = bpy.data.meshes.new("vesuvio")
final = bmesh.new()
final.loops.layers.float_color.new("Col")   # must exist before from_mesh, or colours are dropped
lay = None
parts = []
for i, m in enumerate(MATS):
    bm = bms[m]
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if m not in ("VES_glass",)]) if m not in ("VES_interior", "VES_glass") else None
    if m == "VES_concrete":      # stains on the fascia face outwards as given, so after the normals
        for q in LATE:
            poly(m, *q)
    for f in bm.faces:
        f.material_index = i
        f.smooth = m not in ("VES_interior", "VES_glass", "VES_text")
    t = bpy.data.meshes.new("tmp")
    bm.to_mesh(t)
    parts.append(t)
    bm.free()
for m in MATS:
    me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
for t in parts:
    final.from_mesh(t)
final.to_mesh(me)
final.free()
unfight.clean([type("O", (), {"data": me})()])
me.set_sharp_from_angle(angle=math.radians(38))
ob = bpy.data.objects.new("Vesuvio", me)
scene.collection.objects.link(ob)
me.color_attributes.active_color = me.color_attributes["Col"]
me.color_attributes.render_color_index = me.color_attributes.find("Col")
print("VES colours", [(a.name, a.domain, a.data_type) for a in me.color_attributes], max(d.color[0] for d in me.color_attributes["Col"].data), min(d.color[0] for d in me.color_attributes["Col"].data))
mod = ob.modifiers.new("wn", 'WEIGHTED_NORMAL')
mod.keep_sharp = True
me.calc_loop_triangles()
print("VES tris", len(me.loop_triangles), {m: sum(1 for t in me.loop_triangles if t.material_index == i) for i, m in enumerate(MATS)})
bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
print("VES size", [round(max(v[i] for v in bb) - min(v[i] for v in bb), 2) for i in range(3)], "min z", round(min(v.z for v in bb), 3))

for o in scene.objects:
    o.select_set(o == ob)
bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                          export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_materials='EXPORT', export_tangents=False, export_texcoords=False)
print("VES exported", os.path.getsize(OUT))
