"""Outside of the boiler house (Panncentralen). Walls, door opening and the room are in BuildingAssembler._build_boiler_house;
this adds what hangs on them. Mesh names say what they fade with: E_high, S_high, W_high, N_high (the wall on that side) and Upper (roof, chimney).
blender -b --factory-startup -P art_src/estate/build_boiler_house.py"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import unfight
from mathutils import Vector
from estate_kit import Part, Face, box, tube, rect, level, side, sh, PAINT, GLOW, MODELS, STEEL, DARK, FLASH
CON = PAINT

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
W, D, H, BAND = 10.0, 9.0, 6.4, 2.8
R = random.Random(4)
P = {n: Part(n) for n in ("E_high", "S_high", "W_high", "N_high", "Upper")}
for s0 in "ESWN":              # one part per side and one material: every surface is a draw call
    P[s0 + "_low"] = P[s0 + "_high"]
F = {"E": Face((1, 0, 0), W / 2), "W": Face((-1, 0, 0), W / 2), "S": Face((0, 0, 1), D / 2), "N": Face((0, 0, -1), D / 2)}
HALF = {"E": D / 2, "W": D / 2, "S": W / 2, "N": W / 2}
GREEN, RUST, RUST2, SOOT = (0.05, 0.10, 0.08), (0.20, 0.085, 0.04), (0.12, 0.06, 0.035), (0.014, 0.013, 0.012, 0.0)
PLY, PLY2, WHITE, FOIL = (0.34, 0.22, 0.11, 0.0), (0.25, 0.16, 0.085, 0.0), (0.50, 0.47, 0.40, 0.0), (0.36, 0.36, 0.35)
WARM = (0.62, 0.36, 0.13)


def letters(part, f, text, u, y, h, o, col, tilt=0.0):
    """Flat painted letters on a wall; returns the width."""
    cu = bpy.data.curves.new("t", 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u, cu.offset = text, 1.0, 'CENTER', 'CENTER', 1, 0.025
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    m = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ys = [v.co.y for v in m.vertices]
    xs = [v.co.x for v in m.vertices]
    k = h / (max(ys) - min(ys))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    for p in m.polygons:
        pts = []
        for i in p.vertices:
            x, z = (m.vertices[i].co.x - cx) * k, (m.vertices[i].co.y - cy) * k
            pts.append(f.p(u + x * c - z * s, y + x * s + z * c, o))
        part.poly(PAINT, pts, col)
    bpy.data.objects.remove(ob)
    return (max(xs) - min(xs)) * k


def steel_window(part, f, u, y, w=1.7, h=2.5):
    """Frame and bars over the lit pane; some small panes are broken, boarded or sooty."""
    for a in (0.0, 0.333, 0.667, 1.0):
        x = u - w / 2 + w * a
        box(part, PAINT, f, x - 0.035, x + 0.035, y - h / 2, y + h / 2, 0.02, 0.10, GREEN, 0, ('back', 'bottom'))
    for b in (0.0, 0.25, 0.5, 0.75, 1.0):
        z = y - h / 2 + h * b
        box(part, PAINT, f, u - w / 2, u + w / 2, z - 0.03, z + 0.03, 0.02, 0.09, GREEN, 0, ('back',))
    for i in range(3):
        for j in range(4):
            q = R.random()
            if q < 0.28:
                col = (PLY, PLY2, (0.02, 0.022, 0.025, 0.0), (0.10, 0.11, 0.105, 0.0))[R.randrange(4)]
                a0, b0 = u - w / 2 + w * i / 3 + 0.035, y - h / 2 + h * j / 4 + 0.03
                rect(part, PAINT, f, a0, a0 + w / 3 - 0.07, b0, b0 + h / 4 - 0.06, 0.05, col)
    box(part, CON, f, u - w / 2 - 0.15, u + w / 2 + 0.15, y - h / 2 - 0.16, y - h / 2, 0.0, 0.16, (0.9, 0.88, 0.84, 0.4), 0, ('back',))
    for k in range(3):          # dirt runs under the sill
        x = u - w / 2 + 0.2 + R.random() * (w - 0.4)
        l, ww = R.uniform(0.35, 0.7), R.uniform(0.06, 0.16)
        y1 = y - h / 2 - 0.16
        part.poly(PAINT, [f.p(x - ww, y1, 0.012), f.p(x - ww * 0.3, y1 - l, 0.012), f.p(x + ww * 0.3, y1 - l, 0.012), f.p(x + ww, y1, 0.012)], (0.035, 0.028, 0.022, 0.0))


for s, us in (("E", (2.6, 0.0, -2.6)), ("S", (-3.0, 0.0, 3.0)), ("N", (-2.6,))):
    for u in us:
        steel_window(P[s + "_high"], F[s], u, 4.3)

# pilasters and a string course: strong verticals that read from far away
for s in "ESWN":
    f, hw = F[s], HALF[s]
    for u in ((-hw + 0.2, hw - 0.2) if s != "E" else (-hw + 0.2, hw - 0.2, 1.3)):
        for part, a, b in ((P[s + "_low"], 0.45, BAND), (P[s + "_high"], BAND, 5.78)):
            box(part, CON, f, u - 0.2, u + 0.2, a, b, 0.0, 0.16, (0.50, 0.36, 0.30, R.random()), 0, ('back',))
    box(P[s + "_high"], CON, f, -hw - 0.1, hw + 0.1, 5.78, 5.95, 0.0, 0.2, (0.62, 0.58, 0.54, R.random()), 0, ('back',))

# ---- east: the door side
e, el, eh = F["E"], P["E_low"], P["E_high"]
box(eh, PAINT, e, -4.2, 2.6, 2.80, 2.92, 0.05, 0.16, STEEL, 0, ('back',))          # door rail
word = "PANNCENTRALEN"
u = -3.75
for i, ch in enumerate(word):
    if i == 4:                  # this one has fallen off; a paler patch is left
        rect(eh, PAINT, e, u - 0.2, u + 0.2, 5.97, 6.33, 0.012, (0.20, 0.11, 0.08, 0.0))
    else:
        hang = i == 10
        letters(eh, e, ch, u, 6.17 - (0.14 if hang else 0), 0.46, 0.10, (0.85, 0.8, 0.68, 0.0), 24 if hang else 0)
    u += 0.62
for x in (-4.1, 4.1):           # lamps in wire cages
    tube(eh, PAINT, [e.p(x, 3.6, 0.0), e.p(x, 3.75, 0.45)], 0.035, STEEL, 5)
    box(eh, PAINT, e, x - 0.12, x + 0.12, 3.5, 3.7, 0.36, 0.56, (0.95, 0.62, 0.28), 0)
# tags and notices by the door
for k, (a, b, w, h, c) in enumerate(((-0.0, 1.7, 0.5, 0.36, (0.48, 0.36, 0.04, 0.0)), (0.1, 1.2, 0.34, 0.45, WHITE), (0.55, 1.55, 0.3, 0.4, (0.42, 0.05, 0.04, 0.0)))):
    rect(el, PAINT, e, a - w / 2, a + w / 2, b, b + h, 0.015 + 0.004 * k, c)
# foil-wrapped district heating pipes along the wall, one has come loose
for k in (0, 1):
    y = 1.0 + 0.55 * k
    tube(el, PAINT, [e.p(1.6, y, 0.35), e.p(3.9, y, 0.35), e.p(4.6, y, 0.6)], 0.2, FOIL, 7)
    for uu in (2.1, 3.0):
        box(el, PAINT, e, uu - 0.06, uu + 0.06, y - 0.28, y + 0.28, 0.0, 0.5, RUST, 0, ('back',))
box(el, PAINT, e, 2.3, 2.75, 1.32, 1.8, 0.14, 0.6, (0.46, 0.40, 0.08, 0.0), 0)     # insulation showing

# ---- south: the big wall by the grass
s_, sl, shi = F["S"], P["S_low"], P["S_high"]
tube(sl, PAINT, [s_.p(-4.6, 0.0, 0.22), s_.p(-4.6, 2.8, 0.22)], 0.13, RUST, 7)
tube(shi, PAINT, [s_.p(-4.6, 2.8, 0.22), s_.p(-4.6, 6.0, 0.22), s_.p(-4.45, 6.7, 0.1)], 0.13, RUST, 7)
for k in range(3):              # rolled-over tags
    a = -2.9 + 2.2 * k
    rect(sl, PAINT, s_, a, a + 1.7, 0.75 + R.uniform(-.1, .1), 1.9 + R.uniform(-.2, .2), 0.013, ((0.34, 0.20, 0.15, 0.0), (0.40, 0.36, 0.30, 0.0), (0.28, 0.17, 0.13, 0.0))[k])
letters(sl, s_, "KVIST LJUGER", 0.2, 1.35, 0.62, 0.03, (0.05, 0.12, 0.30, 0.0), -4)
rect(shi, PAINT, s_, 1.2, 1.9, 3.6, 4.4, 0.03, (0.16, 0.16, 0.155))                # meter cupboards
box(sl, PAINT, s_, 3.0, 4.4, 0.45, 1.75, 0.0, 0.5, GREEN, 0.02)
for k in range(3):              # wide enough for the camera: thin slats crawl
    rect(sl, PAINT, s_, 3.15, 4.25, 0.64 + 0.36 * k, 0.82 + 0.36 * k, 0.52, DARK)

# ---- west, towards Block 4: ladder and cables
w_, wl, wh = F["W"], P["W_low"], P["W_high"]
for uu in (-0.25, 0.25):
    tube(wl, PAINT, [w_.p(uu + 2.6, 0.5, 0.2), w_.p(uu + 2.6, BAND, 0.2)], 0.03, RUST, 4)
    tube(wh, PAINT, [w_.p(uu + 2.6, BAND, 0.2), w_.p(uu + 2.6, H + 0.9, 0.2)], 0.03, RUST, 4)
for k in range(18):
    y = 0.7 + 0.36 * k
    if k in (3, 11):
        continue
    part = wl if y < BAND else wh
    tube(part, PAINT, [w_.p(2.35, y, 0.2), w_.p(2.85, y, 0.2)], 0.022, RUST, 4)

# ---- north: the old coal side
n_, nl, nh = F["N"], P["N_low"], P["N_high"]
box(nl, PAINT, n_, 1.2, 3.2, 1.5, 2.6, 0.0, 0.1, RUST2, 0, ('back',))             # coal hatch
tube(nl, PAINT, [n_.p(1.0, 2.62, 0.1), n_.p(3.4, 2.62, 0.1)], 0.05, STEEL, 5)
for k in range(8):              # soot out of the hatch
    a = 1.25 + 0.26 * k
    l = R.uniform(0.4, 1.1)
    nl.poly(PAINT, [n_.p(a, 1.5, 0.014), n_.p(a + 0.07, 1.5 - l, 0.014), n_.p(a + 0.17, 1.5 - l, 0.014), n_.p(a + 0.25, 1.5, 0.014)], SOOT)
for (cx, r, h) in ((2.2, 1.0, 0.7), (3.1, 0.7, 0.45), (1.4, 0.6, 0.4)):            # coal heap
    n = 9
    ring = [n_.p(cx + r * math.cos(6.283 * k / n) * R.uniform(.8, 1.1), 0.0, 0.75 + 0.6 * r * math.sin(6.283 * k / n)) for k in range(n)]
    top = n_.p(cx, h, 0.7)
    for k in range(n):
        g = R.uniform(0.012, 0.035)
        nl.poly(PAINT, [ring[k], ring[(k + 1) % n], top], (g, g, g * 1.1, 0.0))
        nl.poly(PAINT, [ring[(k + 1) % n], ring[k], top], (g, g, g * 1.1, 0.0))

# ---- roof: saw-tooth with lit glass towards the default camera (south-east)
up = P["Upper"]
G = Face((0, 0, 1), 0)
t = H + 0.24
n = 3
for i in range(n):
    x0, x1 = -W / 2 + 0.35 + (W - 0.7) * i / n, -W / 2 + 0.35 + (W - 0.7) * (i + 1) / n
    z0, z1, hh = -D / 2 + 0.35, D / 2 - 0.35, 1.35
    m = 6
    for k in range(m):          # sheets, old and newer
        a, b = z0 + (z1 - z0) * k / m, z0 + (z1 - z0) * (k + 1) / m
        c = (RUST2, (0.16, 0.15, 0.145), RUST, (0.13, 0.125, 0.12))[(k + i) % 4]
        up.poly(PAINT, [(x0, t, a), (x0, t, b), (x1, t + hh, b), (x1, t + hh, a)], c)      # once: the material shows both sides
    f = Face((1, 0, 0), x1)
    for k in range(8):          # glass; some panes are sheet metal by now
        a, b = z0 + (z1 - z0) * k / 8, z0 + (z1 - z0) * (k + 1) / 8
        q = R.random()
        pts = [(x1, t, b), (x1, t, a), (x1, t + hh, a), (x1, t + hh, b)]
        if q < 0.62:
            up.poly(GLOW, pts, [tuple(v * 0.22 for v in WARM)] * 2 + [tuple(v * 0.5 for v in WARM)] * 2)
        else:
            up.poly(PAINT, pts, (PLY, RUST, (0.03, 0.03, 0.032, 0.0))[R.randrange(3)])
        box(up, PAINT, f, -b - 0.03, -b + 0.03, t, t + hh, 0.0, 0.06, GREEN, 0, ('back', 'bottom'))
    box(up, PAINT, f, -z1, -z0, t + hh - 0.04, t + hh + 0.06, -0.1, 0.12, FLASH, 0)
    for z, flip in ((z0, False), (z1, True)):
        tri = [(x0, t, z), (x1, t + hh, z), (x1, t, z)]
        up.poly(CON, tri if flip else tri[::-1], (0.5, 0.36, 0.30, 0.3))
for k in range(4):              # vents, a tarp and a tyre
    x, z = -3.6 + 2.2 * k, R.uniform(-2.5, 2.5)
    tube(up, PAINT, [(x, t + 0.3, z), (x, t + 1.5, z)], 0.16, STEEL, 7)
    tube(up, PAINT, [(x, t + 1.5, z), (x, t + 1.62, z)], 0.27, FLASH, 7)

# ---- chimney: iron bands, a sooty top, a ladder, a red lamp
cx, cz, base, ch = -W / 2 + 1.35, -D / 2 + 1.35, H, 8.0
rad = lambda y: 0.95 - 0.33 * (y - base) / ch
for y in (7.4, 8.9, 10.4, 11.9, 13.2):
    tube(up, PAINT, [(cx, y, cz), (cx, y + 0.16, cz)], rad(y) + 0.05, RUST2, 14)
nn = 14
for (y0, y1, c) in ((12.6, 14.42, SOOT), (11.4, 12.6, (0.05, 0.035, 0.028, 0.0))):
    for k in range(nn):
        a, b = 6.283 * k / nn, 6.283 * (k + 1) / nn
        j = R.uniform(-0.35, 0.2) if y1 < 14 else 0.0
        q = [(cx + (rad(y) + 0.02) * math.cos(v), y, cz + (rad(y) + 0.02) * math.sin(v)) for v, y in ((b, y0 + j), (a, y0 + j), (a, y1), (b, y1))]
        up.poly(PAINT, q, c)
tube(up, PAINT, [(cx, 14.3, cz), (cx, 14.55, cz)], 0.74, DARK, 14)
for k in range(17):
    y = H + 1.6 + 0.38 * k
    r_ = rad(y) + 0.14
    tube(up, PAINT, [(cx + r_ * 0.72 - 0.17, y, cz + r_ * 0.72 + 0.17), (cx + r_ * 0.72 + 0.17, y, cz + r_ * 0.72 - 0.17)], 0.022, RUST, 4)
box(up, GLOW, G, cx + 0.5, cx + 0.68, 14.4, 14.65, cz + 0.4, cz + 0.58, (1.0, 0.10, 0.06), 0)
tube(up, PAINT, [(cx + 0.5, 13.6, cz), (cx - 0.2, 12.2, cz + 2.0), (-W / 2, 11.0, cz + 4.0)], 0.03, DARK, 3)      # cable towards Block 4

tot, total = [], 0
for n_, part in list(P.items()):
    if n_.endswith("_low"):
        continue
    if False:
        detail = Part("UpperDetail")
        detail.faces = {m: v for m, v in part.faces.items() if m != CON}
        part.faces = {CON: part.faces[CON]}
        parts = [part, detail]
    else:
        parts = [part]
    for q in parts:
        if q.faces:
            _, tr, su = q.to_object()
            total += tr
            tot.append("%s %d/%d" % (q.name, tr, su))
unfight.clean([o for o in bpy.data.objects if o.type == 'MESH'])
bpy.ops.export_scene.gltf(filepath=os.environ.get("BH_OUT") or os.path.join(MODELS, "boiler_house.glb"), export_format='GLB', export_yup=True, export_apply=True,
                          export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=True)
print("BOILER", total, *tot)
