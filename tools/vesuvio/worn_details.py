"""38 years of Zoran: wear, repairs and pride on Pizzeria Vesuvio. Run by build_vesuvio.py with its helpers in scope
(exec), before the meshes are assembled. One pixel is 2 cm at game distance, so nothing that matters is small.
Alpha 0 in a colour = cloth, wood or plastic (no rust). The brick shader ignores vertex colours; stains are shapes."""
rng = random.Random(38)
P_, I_, C_ = "VES_painted", "VES_interior", "VES_concrete"
RED0, CREAM0, TIN, PLY = (0.46, 0.04, 0.03, 0.0), (0.52, 0.47, 0.36, 0.0), (0.22, 0.215, 0.20), (0.33, 0.22, 0.115, 0.0)
BLACK, GREASE, TAPE = (0.022, 0.021, 0.02, 0.0), (0.028, 0.02, 0.014, 0.0), (0.46, 0.43, 0.34, 0.0)
TERRA, GRN = (0.30, 0.10, 0.045, 0.0), (0.06, 0.17, 0.07, 0.0)


def poly(mat, pts, col):
    """Flat piece; col may be one colour per corner."""
    bm = bms[mat]
    f = bm.faces.new([bm.verts.new(to_b(*p)) for p in pts])
    lay = bm.loops.layers.float_color["Col"]
    cols = col if isinstance(col, list) else [col] * len(pts)
    for lp, c in zip(f.loops, cols):
        lp[lay] = c if len(c) == 4 else (*c, 1.0)


def blob(mat, at, w, h, col, n=9, jag=0.25):
    """Ragged patch; at(a, b) maps metres on the surface to a point."""
    poly(mat, [at(w / 2 * math.cos(6.283 * k / n) * rng.uniform(1 - jag, 1 + jag), h / 2 * math.sin(6.283 * k / n) * rng.uniform(1 - jag, 1 + jag)) for k in range(n)], col)


def rope(pts, r, col, n=3):
    """Cable or pipe through points, as a thin prism."""
    for a, b in zip(pts, pts[1:]):
        A, B = Vector(a), Vector(b)
        t = (B - A).normalized()
        ref = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u)
        ring = [(u * math.cos(6.283 * k / n) + v * math.sin(6.283 * k / n)) * r for k in range(n)]
        for k in range(n):
            m = (k + 1) % n
            poly(P_, [tuple(A + ring[k]), tuple(A + ring[m]), tuple(B + ring[m]), tuple(B + ring[k])], col)


def lettering(body, c, w, h, col, yaw=0.0, tilt=0.0):
    """Hand-painted flat letters facing the street."""
    cu = bpy.data.curves.new("hand", 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u, cu.space_character = body, 1.0, 'CENTER', 'CENTER', 1, 1.1
    o = bpy.data.objects.new("hand", cu)
    scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    X, Y = [v.co.x for v in m.vertices], [v.co.y for v in m.vertices]
    kx, ky = w / (max(X) - min(X)), h / (max(Y) - min(Y))
    cx, cy = (max(X) + min(X)) / 2, (max(Y) + min(Y)) / 2
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    for f in m.polygons:
        pts = []
        for i in f.vertices:
            x, y = (m.vertices[i].co.x - cx) * kx, (m.vertices[i].co.y - cy) * ky
            y += 0.02 * math.sin(x * 5.1)
            pts.append((c[0] + x * ct - y * st, c[1] + x * st + y * ct, c[2]))
        poly(P_, pts, col)
    bpy.data.objects.remove(o, do_unlink=True)


FF = FZ + CAN + 0.12                     # just outside the fascia
fy0, fy1 = SOFFIT + 0.06, TOP - 0.06
fm = (fy0 + fy1) / 2

# ---- fascia: an old painted board, a birthday banner, dead and living bulbs, stains
box(P_, (-5.55, fm, FF), (3.5, 0.66, 0.05), 0.0, (0.36, 0.31, 0.21, 0.0), 1, 0, 0)
for i in range(3):      # boards of slightly different age
    box(P_, (-5.55, fm - 0.22 + 0.22 * i, FF + 0.028), (3.46, 0.19, 0.012), 0.0, ((0.44, 0.38, 0.26, 0.0), (0.40, 0.35, 0.25, 0.0), (0.47, 0.41, 0.29, 0.0))[i])
lettering("KEBAB 55:-", (-5.0, fm, FF + 0.045), 2.1, 0.36, (0.36, 0.025, 0.02, 0.0))
n = 12                  # painted pizza on the board
disc = lambda r, z, a0=0.0, a1=6.283, m=n: [(-6.75 + r * math.cos(a0 + (a1 - a0) * k / m), fm + r * math.sin(a0 + (a1 - a0) * k / m), z) for k in range(m)]
poly(P_, disc(0.29, FF + 0.040), (0.34, 0.17, 0.05, 0.0))
poly(P_, disc(0.24, FF + 0.044), (0.60, 0.38, 0.09, 0.0))
for a in (0.4, 1.7, 2.9, 4.2, 5.4):
    cx, cy = -6.75 + 0.14 * math.cos(a), fm + 0.14 * math.sin(a)
    poly(P_, [(cx + 0.055 * math.cos(1.047 * k), cy + 0.055 * math.sin(1.047 * k), FF + 0.048) for k in range(6)], (0.42, 0.03, 0.02, 0.0))
poly(P_, [(-2.55, fm - 0.36, FF + 0.02), (-0.05, fm - 0.27, FF + 0.02), (0.0, fm + 0.33, FF + 0.02), (-2.5, fm + 0.36, FF + 0.02)], [(0.40, 0.36, 0.29, 0.0)] * 2 + [(0.52, 0.48, 0.40, 0.0)] * 2)
lettering("ZORAN 38 ÅR!", (-1.28, fm, FF + 0.035), 2.1, 0.34, (0.42, 0.03, 0.025, 0.0), 0, 2)
poly(P_, [(-2.5, fm + 0.36, FF + 0.02), (-2.42, fm + 0.33, FF + 0.02), (-2.5, TOP + 0.05, FF + 0.0)], (0.03, 0.03, 0.03, 0.0))
LATE = []              # dark runs in the concrete itself (its shader multiplies by the vertex colour)
for x0, w, l in ((-7.75, 0.5, 0.8), (-3.45, 0.75, 0.8), (-2.85, 0.4, 0.6), (0.27, 0.45, 0.8), (7.75, 0.6, 0.8)):
    for i in range(4):
        u0, u1 = i / 4, (i + 1) / 4
        k = lambda u, t: 1 - 0.78 * t ** 0.8 * (1 - abs(2 * u - 1) ** 2)
        for t0, t1 in ((0.0, 0.5), (0.5, 1.0)):
            LATE.append(([(x0 - w / 2 + w * u, TOP - l + l * t, FF - 0.012) for u, t in ((u0, t0), (u1, t0), (u1, t1), (u0, t1))],
                         [(k(u, t), k(u, t) * 0.93, k(u, t) * 0.86) for u, t in ((u0, t0), (u1, t0), (u1, t1), (u0, t1))]))
pts = [(-7.9 + 0.55 * i, SOFFIT - 0.06 - (0.16 if i % 2 else 0.02), FF + 0.02) for i in range(16)]
rope(pts[:-1], 0.014, BLACK)
for i, q in enumerate(pts[:-1]):
    c = ((1.0, 0.55, 0.2), (0.25, 0.75, 0.3), (1.0, 0.16, 0.1), (0.3, 0.45, 1.0))[i % 4]
    box(I_, (q[0], q[1] - 0.06, q[2]), (0.09, 0.11, 0.09), 0.0, (0.05, 0.045, 0.04) if i in (3, 4, 9, 12) else c)

# ---- awning over the right end of the window: patched, and one strip has given up
x0, x1, zt, yt, zb, yb, n = 4.75, 7.75, FZ + CAN + 0.06, SOFFIT + 0.02, FZ + CAN + 0.82, SOFFIT - 0.36, 10
for i in range(n):
    a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
    sag = lambda t: 0.10 * math.sin(3.1416 * t)
    ya, yb_ = yb - sag(i / n), yb - sag((i + 1) / n)
    col = RED0 if i % 2 else CREAM0
    if i == 3:
        col = (0.05, 0.12, 0.30, 0.0)          # mended with tarpaulin
    if i == 7:                                 # torn loose: hangs from the top
        poly(P_, [(a, yt, zt), (b, yt, zt), (b - 0.05, yt - 0.55, zt + 0.12), (a + 0.1, yt - 0.68, zt + 0.1)], tuple(v * 0.8 for v in col[:3]) + (0.0,))
        continue
    k = 0.78 + 0.22 * ((i * 7) % 3) / 2
    poly(P_, [(a, ya, zb), (b, yb_, zb), (b, yt, zt), (a, yt, zt)], [tuple(v * k * 0.75 for v in col[:3]) + (0.0,)] * 2 + [tuple(v * k for v in col[:3]) + (0.0,)] * 2)
    poly(P_, [(a, ya - 0.17, zb), ((a + b) / 2, ya - 0.24, zb), (b, yb_ - 0.17, zb), (b, yb_, zb), (a, ya, zb)], tuple(v * k * 0.8 for v in col[:3]) + (0.0,))
for x in (x0, x1):
    rope([(x, yt - 0.6, FZ + 0.06), (x, yb, zb)], 0.022, TIN)
rope([(x0, yb + 0.02, zb - 0.01), (x1, yb + 0.02, zb - 0.01)], 0.02, TIN)

# ---- glass: tape, cardboard and plywood
zg = FZ - 0.10
for x, y, w, h in ((3.95, 1.25, 0.95, 1.25), (-0.95, 1.4, 0.75, 1.3)):
    for s in (-1, 1):
        poly(P_, [(x - s * w / 2 - 0.05, y - h / 2, zg), (x - s * w / 2 + 0.06, y - h / 2, zg), (x + s * w / 2 + 0.05, y + h / 2, zg), (x + s * w / 2 - 0.06, y + h / 2, zg)], TAPE)
box(P_, (-2.25, 1.15, FZ - 0.07), (0.94, 1.35, 0.03), 0.0, PLY)
box(P_, (-2.25, 1.15, FZ - 0.05), (1.15, 0.14, 0.03), 0.0, (0.25, 0.16, 0.08, 0.0), 1, 0, 0)
poly(P_, [(6.1, 2.3, zg), (7.4, 2.3, zg), (7.4, 2.68, zg), (6.1, 2.66, zg)], (0.30, 0.21, 0.11, 0.0))      # cardboard in the top light
for x, y, c in ((0.75, 0.9, (0.48, 0.10, 0.06, 0.0)), (0.82, 1.35, (0.10, 0.22, 0.42, 0.0)), (5.1, 0.65, (0.50, 0.44, 0.14, 0.0)), (7.1, 0.7, (0.46, 0.43, 0.38, 0.0))):
    poly(P_, [(x - 0.17, y - 0.23, zg), (x + 0.17, y - 0.21, zg), (x + 0.16, y + 0.23, zg), (x - 0.17, y + 0.21, zg)], c)

# ---- by the wall: menu board, crates, oil tins with geraniums, gas bottles, the delivery moped
box(P_, (-6.0, 1.62, FZ + 0.05), (0.62, 0.92, 0.05), 0.0, (0.16, 0.09, 0.045, 0.0))
box(P_, (-6.0, 1.62, FZ + 0.08), (0.54, 0.84, 0.012), 0.0, (0.02, 0.035, 0.028, 0.0))
for i in range(5):
    box(P_, (-6.03 + 0.03 * (i % 2), 1.92 - 0.15 * i, FZ + 0.09), (0.40 - 0.07 * (i % 3), 0.055, 0.006), 0.0, (0.48, 0.46, 0.40, 0.0))
crates = [(-5.25, 0), (-4.68, 0), (-4.1, 0), (-5.1, 1), (-4.5, 1), (-4.9, 2)]
for i, (x, lvl) in enumerate(crates):
    c = ((0.05, 0.16, 0.07, 0.0), (0.40, 0.05, 0.03, 0.0), (0.34, 0.24, 0.12, 0.0))[(i * 2 + lvl) % 3]
    y, z = 0.16 + 0.30 * lvl, FZ + 0.38 + 0.03 * (i % 2)
    box(P_, (x, y, z), (0.54, 0.27, 0.40), 0.0, c, 1, (i * 37) % 11 - 5)
    top = ((0.42, 0.04, 0.02, 0.0), (0.45, 0.38, 0.22, 0.0), (0.12, 0.22, 0.05, 0.0))[i % 3]
    if lvl == 2 or i in (2,):
        for k in range(5):
            cyl(P_, (x - 0.18 + 0.09 * k, y + 0.15, z + (0.07 if k % 2 else -0.07)), 0.075, 0.09, top, 6)
for x in (-3.45, -0.62, 0.05):         # geraniums in tomato tins: somebody cares
    cyl(P_, (x, 0.30, FZ + 0.34), 0.17, 0.36, (0.36, 0.33, 0.29) if x < -1 else (0.40, 0.05, 0.03), 8)
    cyl(P_, (x, 0.56, FZ + 0.34), 0.24, 0.20, GRN, 7, 'y', 0.13)
    for k in range(5):
        a = 1.256 * k + x
        box(P_, (x + 0.17 * math.cos(a), 0.64 + 0.05 * (k % 2), FZ + 0.34 + 0.17 * math.sin(a)), (0.10, 0.09, 0.10), 0.0, (0.55, 0.03, 0.04, 0.0))
# moped, parked along the wall: x from -2.65 to -1.0
mx, mz, mred = -1.85, FZ + 0.62, (0.46, 0.035, 0.03)
for dx in (-0.62, 0.60):
    cyl(P_, (mx + dx, 0.36, mz), 0.25, 0.12, BLACK, 10, 'z')
    cyl(P_, (mx + dx, 0.36, mz), 0.12, 0.14, TIN, 8, 'z')
box(P_, (mx + 0.08, 0.40, mz), (0.75, 0.10, 0.26), 0.0, mred)
box(P_, (mx - 0.42, 0.66, mz), (0.62, 0.34, 0.30), 0.03, mred)
box(P_, (mx - 0.38, 0.87, mz), (0.64, 0.10, 0.28), 0.0, BLACK)
box(P_, (mx + 0.50, 0.74, mz), (0.10, 0.62, 0.40), 0.0, mred, 1, 0, 0)
rope([(mx + 0.60, 0.40, mz), (mx + 0.46, 1.12, mz)], 0.05, TIN, 4)
rope([(mx + 0.44, 1.10, mz - 0.32), (mx + 0.44, 1.10, mz + 0.32)], 0.03, BLACK)
box(P_, (mx - 0.60, 1.18, mz), (0.52, 0.50, 0.50), 0.03, CREAM0)                  # pizza box
box(P_, (mx - 0.60, 1.18, mz + 0.257), (0.34, 0.26, 0.01), 0.0, RED0)
for i, x in enumerate((7.05, 7.4)):     # gas bottles at the right corner
    cyl(P_, (x, 0.48, FZ + 0.32), 0.15, 0.80, ((0.10, 0.20, 0.32), (0.34, 0.15, 0.04))[i], 8)
    cyl(P_, (x, 0.95, FZ + 0.32), 0.15, 0.14, ((0.10, 0.20, 0.32), (0.34, 0.15, 0.04))[i], 8, 'y', 0.06)

# ---- right end: the greasy flue, and what has come out of it
fx, fz = L / 2 + 0.24, 0.35
box(P_, (L / 2 + 0.10, 0.95, fz), (0.34, 0.62, 0.62), 0.02, TIN)
cyl(P_, (fx + 0.12, 2.5, fz), 0.16, 2.9, TIN, 9)
for y in (1.25, 2.0, 2.75, 3.5):
    cyl(P_, (fx + 0.12, y, fz), 0.185, 0.06, ALU_D, 9)
rope([(fx + 0.12, 3.9, fz), (fx + 0.22, 4.35, fz - 0.12), (fx + 0.12, 5.05, fz - 0.05)], 0.155, (0.17, 0.14, 0.12), 8)
cyl(P_, (fx + 0.12, 5.18, fz - 0.05), 0.30, 0.20, ALU_D, 9, 'y', 0.04)
wr = L / 2 + 0.022
at = lambda dx, yy: (lambda a, b: (wr + dx, yy + b, fz + a))
blob(P_, at(0, 1.9), 1.25, 2.1, (0.055, 0.034, 0.02, 0.0), 11, 0.18)
blob(P_, at(0.006, 1.6), 0.85, 1.7, GREASE, 10, 0.2)
for a, l in ((-0.35, 0.8), (0.1, 1.05), (0.42, 0.6)):
    poly(P_, [(wr + 0.01, 0.95, fz + a - 0.09), (wr + 0.01, 0.95 - l * 0.8, fz + a), (wr + 0.01, 0.95, fz + a + 0.09)], GREASE)
poly(P_, [(L / 2 + 0.19, TOP - 0.02, fz - 0.6), (L / 2 + 0.19, SOFFIT + 0.1, fz - 0.35), (L / 2 + 0.19, SOFFIT + 0.2, fz + 0.4), (L / 2 + 0.19, TOP - 0.02, fz + 0.65)], (0.04, 0.03, 0.022, 0.0))

# ---- left end and back: plaster over brick, rolled-over tags, a vent that has dripped
wl, wb = -L / 2 - 0.018, -FZ - 0.018
blob(P_, lambda a, b: (wl, 0.75 + b, 2.2 + a), 1.5, 1.0, (0.30, 0.29, 0.265, 0.0))
blob(P_, lambda a, b: (wl, 2.2 + b, -2.4 + a), 1.1, 1.0, (0.26, 0.25, 0.235, 0.0))
for x, w, c in ((2.9, 1.2, (0.38, 0.34, 0.25, 0.0)), (-4.3, 1.5, (0.31, 0.33, 0.31, 0.0))):
    for k in range(3):
        a, b = x - w / 2 + w * k / 3, x - w / 2 + w * (k + 1) / 3
        poly(P_, [(b, 0.6 + rng.uniform(-.1, .1), wb), (a, 0.6 + rng.uniform(-.1, .1), wb), (a, 1.8 + rng.uniform(-.15, .15), wb), (b, 1.8 + rng.uniform(-.15, .15), wb)], c)

# ---- the extension at the back: built by a cousin, painted by the grandchildren
ex0, ex1, ez0, ez1, eh0, eh1 = -1.9, 0.9, -FZ - 1.55, -FZ, 2.05, 2.45
cols = [(0.06, 0.24, 0.26, 0.0), (0.46, 0.30, 0.05, 0.0), (0.07, 0.26, 0.27, 0.0), (0.40, 0.07, 0.05, 0.0), (0.30, 0.31, 0.28, 0.0)]
nb = 8
for i in range(nb):     # upright boards
    a, b = ex0 + (ex1 - ex0) * i / nb, ex0 + (ex1 - ex0) * (i + 1) / nb
    if i in (2, 3):     # door opening, door of another colour
        continue
    poly(P_, [(b, 0.0, ez0), (a, 0.0, ez0), (a, eh0 + rng.uniform(-.04, .02), ez0), (b, eh0 + rng.uniform(-.04, .02), ez0)], cols[(i * 3) % 5])
da, db = ex0 + (ex1 - ex0) * 2 / nb, ex0 + (ex1 - ex0) * 4 / nb
poly(P_, [(db, 0.0, ez0 + 0.06), (da, 0.0, ez0 + 0.06), (da, 1.95, ez0 + 0.06), (db, 1.95, ez0 + 0.06)], (0.14, 0.05, 0.03, 0.0))
box(P_, (db - 0.1, 1.0, ez0), (0.06, 0.14, 0.06), 0.0, ALU_D)
poly(I_, [(0.65, 1.1, ez0 - 0.012), (0.05, 1.1, ez0 - 0.012), (0.05, 1.65, ez0 - 0.012), (0.65, 1.65, ez0 - 0.012)], (0.42, 0.26, 0.10))
box(P_, (0.35, 1.37, ez0 - 0.02), (0.05, 0.6, 0.03), 0.0, TIN)
for x, flip in ((ex0, 1), (ex1, -1)):
    for k in range(4):
        z0, z1 = ez0 + (ez1 - ez0) * k / 4, ez0 + (ez1 - ez0) * (k + 1) / 4
        y0, y1 = eh0 + (eh1 - eh0) * k / 4, eh0 + (eh1 - eh0) * (k + 1) / 4
        pts = [(x, 0.0, z0), (x, 0.0, z1), (x, y1, z1), (x, y0, z0)]
        poly(P_, pts if flip < 0 else pts[::-1], cols[(k * 2 + (x > 0)) % 5])
for i in range(10):     # corrugated roof, two sheets of different age
    a, b = ex0 - 0.15 + (ex1 - ex0 + 0.3) * i / 10, ex0 - 0.15 + (ex1 - ex0 + 0.3) * (i + 1) / 10
    poly(P_, [(a, eh0 + 0.02, ez0 - 0.2), (b, eh0 + 0.02, ez0 - 0.2), (b, eh1 + 0.05, ez1), (a, eh1 + 0.05, ez1)], ((0.23, 0.22, 0.21), (0.13, 0.08, 0.05))[i % 2] if i < 6 else ((0.20, 0.09, 0.04), (0.10, 0.055, 0.03))[i % 2])
cyl(P_, (-1.4, 2.65, ez0 + 0.8), 0.08, 1.1, TIN, 7)
for x, c in ((1.35, (0.05, 0.16, 0.07, 0.0)), (1.75, (0.03, 0.03, 0.034, 0.0))):  # bins
    cyl(P_, (x, 0.42, -FZ - 0.45), 0.2, 0.84, c, 8, 'y', 0.24)

# ---- roof: felt patches, the old pizza, a mended skylight
for x, z, w, d in ((-5.4, 2.6, 2.6, 1.3), (-0.9, 2.8, 2.2, 1.0), (6.2, -0.4, 1.8, 2.0), (-2.4, -1.6, 2.4, 1.5), (3.6, 2.95, 1.6, 0.9)):
    blob(P_, lambda a, b, x=x, z=z: (x + a, ROOF + 0.012, z - b), w, d, (0.085, 0.080, 0.076, 0.0), 12, 0.3)
    blob(P_, lambda a, b, x=x, z=z: (x + 0.1 + a, ROOF + 0.02, z - b), w * 0.72, d * 0.66, (0.055, 0.053, 0.052, 0.0), 9, 0.25)
for s in (-1, 1):       # tape over the cracked skylight
    poly(P_, [(5.6 - 0.5 * s - 0.06, ROOF + 0.34, 1.0), (5.6 - 0.5 * s + 0.06, ROOF + 0.34, 1.0), (5.6 + 0.5 * s + 0.06, ROOF + 0.34, 2.0), (5.6 + 0.5 * s - 0.06, ROOF + 0.34, 2.0)], TAPE)
pc, pr, tl, py = (-1.3, ROOF + 1.5, 2.2), 1.3, math.radians(20), math.radians(38)       # giant pizza of fibreglass, one slice short;
# turned between the street and the default camera, which looks from the right
def pz(r, a, o=0.0):
    x, y = r * math.cos(a), r * math.sin(a)
    z = -y * math.sin(tl) + o * math.cos(tl)
    return (pc[0] + x * math.cos(py) + z * math.sin(py), pc[1] + y * math.cos(tl) + o * math.sin(tl), pc[2] - x * math.sin(py) + z * math.cos(py))
m = 16
for k in range(m):
    a, b = 6.283 * k / m, 6.283 * (k + 1) / m
    if k in (2, 3):
        continue
    j = 0.85 + 0.15 * (k % 3) / 2
    poly(P_, [pz(0.0, 0, 0.02), pz(pr * 0.86, a, 0.02), pz(pr * 0.86, b, 0.02)], tuple(v * j for v in (0.58, 0.35, 0.08)) + (0.0,))
    poly(P_, [pz(pr * 0.86, a, 0.02), pz(pr, a, 0.10), pz(pr, b, 0.10), pz(pr * 0.86, b, 0.02)], (0.34, 0.16, 0.05, 0.0))
    poly(P_, [pz(pr, a, 0.10), pz(pr, a, -0.10), pz(pr, b, -0.10), pz(pr, b, 0.10)], (0.24, 0.11, 0.035, 0.0))
    poly(P_, [pz(0.0, 0, -0.10), pz(pr, b, -0.10), pz(pr, a, -0.10)], (0.20, 0.18, 0.15, 0.0))
    if k % 2 == 0:      # bulbs round the rim, some dead
        q = pz(pr * 1.0, (a + b) / 2, 0.15)
        box(I_, q, (0.10, 0.10, 0.10), 0.0, (0.05, 0.045, 0.04) if k in (4, 10) else (1.0, 0.62, 0.25))
for a, r in ((0.15, 0.62), (2.0, 0.35), (2.6, 0.72), (3.5, 0.45), (4.2, 0.78), (4.9, 0.3), (5.6, 0.66)):
    c = pz(r * pr * 0.95, a, 0.05)
    poly(P_, [tuple(Vector(c) + (Vector(pz(0.15, 6.283 * k / 7)) - Vector(pz(0, 0)))) for k in range(7)], (0.44, 0.03, 0.02, 0.0))
for a, r in ((1.75, 0.6), (3.0, 0.2), (5.2, 0.5)):
    c = pz(r * pr, a, 0.055)
    poly(P_, [tuple(Vector(c) + (Vector(pz(0.11, 6.283 * k / 5 + a)) - Vector(pz(0, 0)))) for k in range(5)], (0.05, 0.20, 0.06, 0.0))
turn = lambda x, y, z: (pc[0] + x * math.cos(py) + z * math.sin(py), y, pc[2] - x * math.sin(py) + z * math.cos(py))
for dx in (-0.6, 0.6):
    rope([turn(dx, ROOF, 0.05), turn(dx, pc[1] - 0.3, -0.05)], 0.05, TIN, 4)
    rope([turn(dx, ROOF, -1.15), turn(dx, pc[1] + 0.35, -0.3)], 0.035, TIN, 4)
rope([turn(0.9, ROOF + 0.9, 0.0), (1.5, ROOF + 0.5, 3.4), (SX - 2.6, TOP + 0.04, FZ + CAN)], 0.02, BLACK)


def slab(pts, col, col2=None):
    poly(P_, pts, col)


# pigeon loft: planks, a tin lid held down by bricks, a light on
lx0, lx1, lz0, lz1, lh = -6.9, -4.6, -2.7, -1.0, 1.55
wood = ((0.30, 0.19, 0.09, 0.0), (0.22, 0.14, 0.075, 0.0), (0.06, 0.13, 0.17, 0.0), (0.34, 0.25, 0.14, 0.0))
for k in range(5):
    a, b = lx0 + (lx1 - lx0) * k / 5, lx0 + (lx1 - lx0) * (k + 1) / 5
    slab([(a, ROOF, lz1), (b, ROOF, lz1), (b, ROOF + lh, lz1), (a, ROOF + lh, lz1)], wood[k % 4])
    slab([(b, ROOF, lz0), (a, ROOF, lz0), (a, ROOF + lh - 0.35, lz0), (b, ROOF + lh - 0.35, lz0)], wood[(k + 1) % 4])
for k in range(3):
    a, b = lz1 + (lz0 - lz1) * k / 3, lz1 + (lz0 - lz1) * (k + 1) / 3
    ya, yb = ROOF + lh - 0.35 * k / 3, ROOF + lh - 0.35 * (k + 1) / 3
    slab([(lx1, ROOF, a), (lx1, ROOF, b), (lx1, yb, b), (lx1, ya, a)], wood[(k + 2) % 4])
    slab([(lx0, ROOF, b), (lx0, ROOF, a), (lx0, ya, a), (lx0, yb, b)], wood[(k + 3) % 4])
for k in range(8):
    a, b = lx0 - 0.2 + (lx1 - lx0 + 0.4) * k / 8, lx0 - 0.2 + (lx1 - lx0 + 0.4) * (k + 1) / 8
    slab([(a, ROOF + lh + 0.08, lz1 + 0.3), (b, ROOF + lh + 0.08, lz1 + 0.3), (b, ROOF + lh - 0.32, lz0 - 0.15), (a, ROOF + lh - 0.32, lz0 - 0.15)], (0.24, 0.23, 0.21) if k % 2 else (0.17, 0.085, 0.045))
for x, z in ((-6.4, -1.3), (-5.2, -2.1), (-5.0, -1.2)):
    box(P_, (x, ROOF + lh + 0.08 - 0.23 * (lz1 - z + 0.3), z), (0.3, 0.14, 0.16), 0.0, (0.28, 0.09, 0.05, 0.0))
poly(I_, [(-5.6, ROOF + 0.65, lz1 + 0.012), (-4.95, ROOF + 0.65, lz1 + 0.012), (-4.95, ROOF + 1.15, lz1 + 0.012), (-5.6, ROOF + 1.15, lz1 + 0.012)], (0.62, 0.36, 0.12))
poly(I_, [(lx1 + 0.012, ROOF + 0.6, -1.5), (lx1 + 0.012, ROOF + 0.6, -2.0), (lx1 + 0.012, ROOF + 1.0, -2.0), (lx1 + 0.012, ROOF + 1.0, -1.5)], (0.52, 0.30, 0.10))
for k, x in enumerate((-6.6, -6.35, -6.1)):     # pigeons on the edge
    box(P_, (x, ROOF + lh + 0.2, lz1 + 0.22), (0.12, 0.16, 0.24), 0.0, ((0.30, 0.31, 0.34, 0.0), (0.5, 0.49, 0.47, 0.0), (0.16, 0.17, 0.2, 0.0))[k])

# rusty water tank on legs, nearest the default camera
tx, tz = 6.4, -1.5
for dx in (-0.5, 0.5):
    for dz in (-0.5, 0.5):
        box(P_, (tx + dx, ROOF + 0.35, tz + dz), (0.09, 0.7, 0.09), 0.0, TIN)
cyl(P_, (tx, ROOF + 1.35, tz), 0.78, 1.3, (0.19, 0.085, 0.045), 12)
cyl(P_, (tx, ROOF + 2.08, tz), 0.82, 0.18, (0.13, 0.065, 0.04), 12, 'y', 0.3)
for yy in (0.95, 1.7):
    cyl(P_, (tx, ROOF + yy, tz), 0.80, 0.07, (0.09, 0.05, 0.035), 12)
for k in range(6):      # ladder
    box(P_, (tx + 0.35, ROOF + 0.3 + 0.28 * k, tz + 0.82), (0.4, 0.035, 0.035), 0.0, TIN)
for dx in (0.15, 0.55):
    box(P_, (tx + dx, ROOF + 1.0, tz + 0.82), (0.045, 2.0, 0.045), 0.0, TIN)
rope([(tx - 0.6, ROOF + 0.75, tz + 0.3), (tx - 1.1, ROOF + 0.15, tz + 0.5), (4.75, ROOF + 0.12, -1.6)], 0.05, TIN, 4)

# Zoran's terrace: parasol, table, chairs, lights
px, pz_ = 4.0, 0.35
rope([(px, ROOF, pz_), (px + 0.12, ROOF + 2.2, pz_)], 0.04, CREAM0, 4)
for k in range(8):
    a, b = 6.283 * k / 8, 6.283 * (k + 1) / 8
    top, r0 = (px + 0.12, ROOF + 2.2, pz_), 1.25
    A, B = (px + 0.12 + r0 * math.cos(a), ROOF + 1.78 + 0.07 * math.cos(a), pz_ + r0 * math.sin(a)), (px + 0.12 + r0 * math.cos(b), ROOF + 1.78 + 0.07 * math.cos(b), pz_ + r0 * math.sin(b))
    if k != 5:          # one panel has blown away
        poly(P_, [top, B, A], RED0 if k % 2 else CREAM0)
box(P_, (px, ROOF + 0.7, pz_), (0.8, 0.05, 0.8), 0.0, CREAM0)
box(P_, (px, ROOF + 0.35, pz_), (0.1, 0.7, 0.1), 0.0, TIN)
box(P_, (px + 0.1, ROOF + 0.77, pz_ - 0.1), (0.34, 0.06, 0.34), 0.0, RED0, 1, 20)      # pizza box
for dx, dz, c in ((-0.85, 0.15, (0.48, 0.47, 0.44, 0.0)), (0.75, -0.75, (0.06, 0.16, 0.08, 0.0))):
    box(P_, (px + dx, ROOF + 0.4, pz_ + dz), (0.48, 0.06, 0.48), 0.0, c, 1, 15)
    box(P_, (px + dx - 0.2 * (1 if dx < 0 else -1), ROOF + 0.68, pz_ + dz), (0.06, 0.5, 0.46), 0.0, c, 1, 15)
    for ex in (-0.18, 0.18):
        box(P_, (px + dx + ex, ROOF + 0.2, pz_ + dz), (0.05, 0.4, 0.42), 0.0, tuple(v * 0.8 for v in c[:3]) + (0.0,))

# washing line: tablecloths and aprons
for x in (-3.9, 1.0):
    rope([(x, ROOF, -0.3), (x + 0.05, ROOF + 1.75, -0.3)], 0.04, TIN, 4)
rope([(-3.85, ROOF + 1.7, -0.3), (-1.4, ROOF + 1.52, -0.3), (1.05, ROOF + 1.7, -0.3)], 0.016, BLACK)
for x, w, h, kind in ((-3.5, 0.9, 1.0, 1), (-2.35, 0.55, 0.85, 0), (-1.6, 0.95, 0.95, 1), (-0.4, 0.5, 0.8, 0), (0.25, 0.5, 0.7, 2)):
    y1 = ROOF + 1.55
    if kind == 1:       # red and white squares
        for i in range(3):
            for j in range(3):
                a, b, c, d = x + w * i / 3, x + w * (i + 1) / 3, y1 - h * (j + 1) / 3, y1 - h * j / 3
                poly(P_, [(a, c, -0.3 + 0.05 * j), (b, c, -0.3 + 0.05 * j), (b, d, -0.3 + 0.05 * (j - 1)), (a, d, -0.3 + 0.05 * (j - 1))], RED0 if (i + j) % 2 else CREAM0)
    else:
        poly(P_, [(x, y1 - h, -0.24), (x + w, y1 - h + 0.06, -0.26), (x + w, y1, -0.3), (x, y1, -0.3)], (CREAM0, RED0, (0.07, 0.12, 0.3, 0.0))[kind])

# stacked crates and flour sacks
for x, y, z, c in ((-2.9, 0.18, -2.5, (0.05, 0.2, 0.07, 0.0)), (-2.3, 0.18, -2.45, RED0), (-2.6, 0.54, -2.48, (0.06, 0.12, 0.32, 0.0)), (-1.6, 0.16, -2.6, CREAM0), (-1.55, 0.44, -2.6, CREAM0)):
    box(P_, (x, ROOF + y, z), (0.55, 0.34, 0.45), 0.0, c, 1, rng.uniform(-14, 14))

# the edge is not straight any more: a brick parapet that has been mended, and one that has not
for z0, z1, h in ((-3.4, -2.2, 0.42), (-2.2, -1.5, 0.30), (-1.5, 0.1, 0.46), (0.1, 0.7, 0.16), (0.7, 1.9, 0.40), (2.4, 3.3, 0.34)):
    box("VES_brick", (L / 2 - 0.16, TOP + h / 2, (z0 + z1) / 2), (0.24, h, z1 - z0 - 0.02), 0.0)
for z in (0.3, 2.1):    # loose bricks
    box("VES_brick", (L / 2 - 0.7, ROOF + 0.07, z), (0.26, 0.12, 0.13), 0.0, (1, 1, 1), 1, 30 + 40 * z)
