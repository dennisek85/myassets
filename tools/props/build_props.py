"""Street props for Rosengard. Run: blender -b --factory-startup -P art_src/props/build_props.py
Slots: PRP_painted (vertex colour), PRP_concrete, PRP_glass, PRP_sign, PRP_text, PRP_bulb."""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
from kit import Model
from mathutils import Vector, Matrix

P, GALV, DARK, WOOD = "PRP_painted", (0.23, 0.24, 0.245), (0.045, 0.047, 0.05), (0.20, 0.115, 0.06)


def jit(c, a=0.18):
    k = 1 + random.uniform(-a, a)
    return tuple(v * k for v in c)


# --- Bare November trees: recursive branching, thin triangular twigs -------------------------
def tree(name, seed, height):
    random.seed(seed)
    m = Model(name)
    bark = (0.085, 0.068, 0.055)

    def grow(p, d, length, r, depth):
        steps = 4 if depth == 0 else 3 if depth < 3 else 2
        pts, rad, pos, dr = [tuple(p)], [r], Vector(p), Vector(d).normalized()
        kids = []
        for i in range(steps):
            wob = 0.10 if depth == 0 else 0.24
            dr = (dr + Vector((random.uniform(-wob, wob), random.uniform(-0.04, 0.12 if depth else 0.0), random.uniform(-wob, wob)))).normalized()
            pos = pos + dr * (length / steps)
            rr = r * (1 - 0.62 * (i + 1) / steps)
            pts.append(tuple(pos))
            rad.append(max(rr, 0.006))
            if depth < 3 and (depth > 0 or i >= 1):
                kids.append((pos.copy(), dr.copy(), rr))
        if depth == 0:
            pts.insert(0, (p[0], p[1] - 0.05, p[2]))
            rad.insert(0, r * 1.55)
        sides = 7 if depth == 0 else 4 if depth == 1 else 3
        m.tube(P, pts, rad, jit(bark, 0.12), sides, cap=depth < 2)
        for (kp, kd, kr) in kids:
            for _ in range(2 if depth in (0, 1) else 1):
                a = random.uniform(0, 2 * math.pi)
                out = Vector((math.cos(a), 0, math.sin(a)))
                tilt = random.uniform(0.55, 0.95)
                nd = (kd * (1 - tilt * 0.55) + out * tilt + Vector((0, 0.18, 0))).normalized()
                grow(kp, nd, length * random.uniform(0.46, 0.66), max(kr * 0.62, 0.008), depth + 1)

    grow((0, 0, 0), (random.uniform(-0.06, 0.06), 1, random.uniform(-0.06, 0.06)), height * 0.62, 0.15, 0)
    m.export()


tree("tree_bare_a", 11, 7.2)
tree("tree_bare_b", 23, 6.4)
tree("tree_bare_c", 37, 7.8)

# --- Bicycle rack with parked bikes ---------------------------------------------------------------
random.seed(5)


def bike(m, x, z, yaw, lean, col, basket):
    """Wheel plane along local z after yaw; built at origin then placed."""
    t = Matrix.Translation(Vector((x, 0, z))) @ Matrix.Rotation(yaw, 4, 'Y') @ Matrix.Rotation(lean, 4, 'Z')

    def pt(px, py, pz):
        v = t @ Vector((px, py, pz))
        return (v.x, v.y, v.z)
    tyre, chrome = (0.022, 0.022, 0.022), (0.22, 0.22, 0.22)
    for cz in (-0.53, 0.53):
        for rad, w, c, n in ((0.335, 0.020, tyre, 3), (0.305, 0.008, chrome, 3)):
            m.tube(P, [pt(0, 0.345 + math.sin(2 * math.pi * k / 16) * rad, cz + math.cos(2 * math.pi * k / 16) * rad) for k in range(16)], w, c, n, closed=True)
        for k in range(5):
            a = math.pi * k / 5
            m.tube(P, [pt(0, 0.345 + math.sin(a) * 0.30, cz + math.cos(a) * 0.30), pt(0, 0.345 - math.sin(a) * 0.30, cz - math.cos(a) * 0.30)], 0.004, chrome, 3, cap=False)
        # mudguard
        m.tube(P, [pt(0, 0.345 + math.sin(a) * 0.375, cz + math.cos(a) * 0.375) for a in [math.radians(d) for d in ((20, 60, 100, 140, 175) if cz < 0 else (5, 40, 80, 120, 150))]], 0.016, col, 3, cap=False)
    bb, seat, head, rear = (0, 0.30, -0.06), (0, 0.82, -0.22), (0, 0.80, 0.34), (0, 0.345, -0.53)
    front = (0, 0.345, 0.53)
    for a, b, r in ((bb, seat, 0.019), (bb, head, 0.021), ((0, 0.62, -0.16), (0, 0.72, 0.36), 0.019), (rear, seat, 0.012), (rear, bb, 0.013), (head, front, 0.016)):
        m.tube(P, [pt(*a), pt(*b)], r, col, 4)
    m.tube(P, [pt(*seat), pt(0, 0.93, -0.25)], 0.012, chrome, 4)
    m.tube(P, [pt(0, 0.95, -0.37), pt(0, 0.965, -0.22), pt(0, 0.95, -0.10)], [0.07, 0.055, 0.02], (0.03, 0.024, 0.02), 4)
    m.tube(P, [pt(*head), pt(0, 0.99, 0.30)], 0.013, chrome, 4)
    m.tube(P, [pt(-0.27, 1.0, 0.14), pt(-0.22, 1.02, 0.28), pt(0, 1.0, 0.31), pt(0.22, 1.02, 0.28), pt(0.27, 1.0, 0.14)], 0.013, chrome, 4)
    m.tube(P, [pt(-0.13, 0.40, -0.08), pt(0, 0.30, -0.06), pt(0.13, 0.20, -0.04)], 0.010, chrome, 3)
    if basket:
        c = (0.15, 0.10, 0.055)
        for y, w in ((0.80, 0.13), (0.90, 0.15), (1.0, 0.165)):
            m.tube(P, [pt(-w, y, 0.42), pt(w, y, 0.42), pt(w, y, 0.68), pt(-w, y, 0.68)], 0.009, c, 3, closed=True)
        for sx in (-1, 0, 1):
            for zz in (0.42, 0.68):
                m.tube(P, [pt(sx * 0.13, 0.80, zz), pt(sx * 0.165, 1.0, zz)], 0.006, c, 3)
    else:
        m.tube(P, [pt(0.07, 0.72, -0.62), pt(0.07, 0.73, -0.28), pt(-0.07, 0.73, -0.28), pt(-0.07, 0.72, -0.62)], 0.008, chrome, 3, closed=True)


def rack(name, seed, bikes):
    random.seed(seed)
    m = Model(name)
    for z in (-0.26, 0.26):
        m.tube(P, [(-1.45, 0.05, z), (1.45, 0.05, z)], 0.028, GALV, 5)
    for i in range(7):
        x = -1.26 + i * 0.42
        m.tube(P, [(x, 0.05, -0.26), (x, 0.40, -0.14), (x, 0.50, 0.0), (x, 0.40, 0.14), (x, 0.05, 0.26)], 0.013, GALV, 4)
    cols = [(0.16, 0.02, 0.018), (0.02, 0.055, 0.12), (0.05, 0.08, 0.045), (0.16, 0.15, 0.13), (0.035, 0.035, 0.038), (0.14, 0.09, 0.02)]
    random.shuffle(cols)
    for k, slot in enumerate(bikes):
        bike(m, -1.26 + slot * 0.42 + 0.05, random.uniform(0.28, 0.42), random.uniform(-0.10, 0.10), random.uniform(0.05, 0.14) * random.choice((-1, 1)), cols[k % 6], k % 2 == 0)
    m.export()


rack("bike_rack_a", 3, (0, 2, 3, 5))
rack("bike_rack_b", 8, (1, 4, 6))

# --- Tall sodium street lamp ----------------------------------------------------------------------
random.seed(2)
m = Model("lamp_sodium")
m.tube(P, [(0, 0, 0), (0, 0.05, 0), (0, 1.2, 0), (0, 1.22, 0), (0, 5.2, 0)], [0.115, 0.095, 0.092, 0.070, 0.052], GALV, 10)
m.cyl(P, (0, 0.03, 0), 0.19, 0.06, jit(GALV), 10)
m.box(P, (0, 0.62, 0.088), (0.11, 0.34, 0.02), jit(GALV, 0.3), 0.006)
arm = [(0, 5.2 + 0.72 * math.sin(math.radians(a)), 0.95 - 0.95 * math.cos(math.radians(a))) for a in (0, 18, 36, 54, 72, 90)]
m.tube(P, arm + [(0, 5.95, 1.15)], [0.050, 0.047, 0.044, 0.042, 0.040, 0.038, 0.038], GALV, 8)
m.tube(P, [(0, 5.945, 0.98), (0, 5.965, 1.10), (0, 5.97, 1.40), (0, 5.95, 1.66), (0, 5.93, 1.72)], [0.06, 0.105, 0.135, 0.095, 0.03], (0.16, 0.165, 0.17), 8)
m.tube("PRP_bulb", [(0, 5.875, 1.06), (0, 5.862, 1.18), (0, 5.858, 1.42), (0, 5.875, 1.62)], [0.03, 0.15, 0.16, 0.05], (1, 1, 1), 8)
m.box(P, (0.0, 1.62, 0.066), (0.16, 0.21, 0.012), (0.34, 0.30, 0.20), 0.0, 4)     # taped notice
m.box(P, (0.012, 1.40, 0.071), (0.11, 0.15, 0.008), (0.30, 0.10, 0.08), 0.0, -6)
m.export()

# --- Recycling shed --------------------------------------------------------------------------------
random.seed(9)
m = Model("recycling_shed")
PX, PZ = 2.02, 0.95
for x in (-PX, 0, PX):
    for z, h in ((-PZ, 2.02), (PZ, 2.36)):
        m.box(P, (x, h / 2, z), (0.10, h, 0.10), jit(WOOD), 0.012)
for z, h in ((-PZ, 2.02), (PZ, 2.36)):
    m.box(P, (0, h, z), (2 * PX + 0.2, 0.12, 0.09), jit(WOOD), 0.01)
for side in (-1, 1):
    for i in range(13):
        z = -PZ + 0.09 + i * 0.148
        m.box(P, (side * PX, 0.98 + random.uniform(-0.02, 0.02), z), (0.024, 1.72, 0.115), jit(WOOD, 0.32), 0.0, 0, 0, random.uniform(-0.6, 0.6))
    for y in (0.35, 1.6):
        m.box(P, (side * (PX - 0.04), y, 0), (0.05, 0.09, 1.9), jit(WOOD), 0.0)
for i in range(27):
    x = -PX + 0.09 + i * 0.148
    m.box(P, (x, 0.98 + random.uniform(-0.02, 0.02), -PZ), (0.115, 1.72, 0.024), jit(WOOD, 0.32), 0.0)
# corrugated roof: folded sheet
bm_pts, n = [], 46
W2 = 2.28
for i in range(n + 1):
    x = -W2 + 2 * W2 * i / n
    dy = 0.022 if i % 2 else -0.022
    bm_pts.append((x, dy))
for i in range(n):
    (x0, d0), (x1, d1) = bm_pts[i], bm_pts[i + 1]
    c = jit((0.10, 0.105, 0.11) if (i // 8) % 3 else (0.135, 0.12, 0.105), 0.10)
    m.quad(P, [(x0, 2.10 + d0, -1.22), (x1, 2.10 + d1, -1.22), (x1, 2.53 + d1, 1.30), (x0, 2.53 + d0, 1.30)][::-1], c)
m.box(P, (0, 2.50, 1.30), (2 * W2, 0.11, 0.03), DARK, 0.0)
m.box(P, (0, 2.06, -1.22), (2 * W2, 0.10, 0.03), DARK, 0.0)
m.tube(P, [(-W2, 2.02, -1.28), (W2, 2.0, -1.28)], 0.05, GALV, 6)
m.tube(P, [(W2 - 0.1, 2.0, -1.28), (W2 - 0.1, 0.1, -1.2)], 0.035, GALV, 6)
m.box("PRP_concrete", (0, 0.05, 0), (4.3, 0.10, 2.2), (1, 1, 1), 0.02)
for i, (body, lid) in enumerate((((0.035, 0.075, 0.045), (0.03, 0.06, 0.04)), ((0.035, 0.075, 0.045), (0.16, 0.13, 0.02)), ((0.06, 0.062, 0.066), (0.05, 0.05, 0.053)), ((0.02, 0.06, 0.20), (0.018, 0.05, 0.17)), ((0.085, 0.055, 0.035), (0.07, 0.045, 0.03)))):
    x, z, yw = -1.55 + i * 0.77, 0.22 + random.uniform(-0.12, 0.10), random.uniform(-7, 7)
    m.box(P, (x, 0.60, z), (0.60, 0.86, 0.68), body, 0.05, yw, 0, 0, 2)
    m.box(P, (x, 1.07, z + 0.01), (0.66, 0.09, 0.76), lid, 0.035, yw, 4, 0, 2)
    m.box(P, (x, 1.03, z + 0.40), (0.46, 0.05, 0.05), lid, 0.012, yw)
    m.box(P, (x, 0.72, z + 0.349), (0.22, 0.26, 0.006), (0.42, 0.42, 0.38), 0.0, yw)
    for sx in (-0.25, 0.25):
        m.cyl(P, (x + sx, 0.19, z - 0.28), 0.10, 0.06, DARK, 10, 'x')
m.box(P, (1.75, 0.34, 0.95), (0.5, 0.36, 0.4), (0.24, 0.16, 0.09), 0.02, 17)        # wet cardboard
m.box(P, (1.6, 0.16, 1.18), (0.46, 0.16, 0.34), (0.21, 0.14, 0.08), 0.02, -12)
m.box(P, (-PX - 0.02, 1.75, 0.55), (0.02, 0.26, 0.6), (0.05, 0.16, 0.10), 0.0)
m.export(open_faces=())

# --- Bus stop 7 -------------------------------------------------------------------------------------
random.seed(4)
m = Model("bus_stop")
FR = (0.085, 0.09, 0.095)
for x in (-1.9, -0.63, 0.63, 1.9):
    m.box(P, (x, 1.17, -0.68), (0.065, 2.34, 0.065), FR, 0.01)
for x in (-1.9, 1.9):
    m.box(P, (x, 1.17, 0.55), (0.065, 2.34, 0.065), FR, 0.01)
    for y in (0.22, 2.30):
        m.box(P, (x, y, -0.07), (0.05, 0.05, 1.2), FR, 0.008)
for y in (0.22, 2.30):
    m.box(P, (0, y, -0.68), (3.8, 0.05, 0.05), FR, 0.008)
for i in range(3):
    x0 = -1.87 + i * 1.27
    m.quad("PRP_glass", [(x0, 0.25, -0.68), (x0 + 1.2, 0.25, -0.68), (x0 + 1.2, 2.27, -0.68), (x0, 2.27, -0.68)], (1, 1, 1))
m.quad("PRP_glass", [(-1.9, 0.25, 0.52), (-1.9, 0.25, -0.65), (-1.9, 2.27, -0.65), (-1.9, 2.27, 0.52)], (1, 1, 1))
# shallow barrel roof with ribs
prof = [(-0.95, 2.36), (-0.5, 2.46), (0.0, 2.50), (0.5, 2.46), (0.92, 2.36)]
for i in range(len(prof) - 1):
    (z0, y0), (z1, y1) = prof[i], prof[i + 1]
    for k in range(3):
        xa, xb = -2.06 + k * 1.373, -2.06 + (k + 1) * 1.373
        m.box(P, ((xa + xb) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (xb - xa - 0.015, 0.03, math.hypot(z1 - z0, y1 - y0) + 0.01), jit((0.11, 0.115, 0.12), 0.08), 0.0, 0, -math.degrees(math.atan2(y1 - y0, z1 - z0)))
for z in (-0.95, 0.92):
    m.tube(P, [(-2.08, 2.35, z), (2.08, 2.35, z)], 0.035, FR, 6)
for i in range(4):                                                                    # bench slats
    m.box(P, (-0.45, 0.47, -0.56 + i * 0.095), (2.2, 0.035, 0.08), jit(WOOD, 0.2), 0.008)
for x in (-1.35, 0.45):
    m.box(P, (x, 0.24, -0.42), (0.05, 0.46, 0.32), FR, 0.0)
m.box(P, (1.9, 1.24, -0.06), (0.16, 1.90, 1.24), (0.14, 0.14, 0.145), 0.025, 0, 0, 0, 2)   # ad case
for sx in (-1, 1):
    m.box("PRP_ad", (1.9 + sx * 0.082, 1.26, -0.06), (0.008, 1.70, 1.06), (1.0, 0.86, 0.66))
    m.box("PRP_ad", (1.9 + sx * 0.088, 1.62, -0.06), (0.006, 0.74, 0.96), (0.30, 0.42, 0.50))
    m.box("PRP_ad", (1.9 + sx * 0.092, 1.50, 0.02), (0.006, 0.42, 0.40), (0.85, 0.48, 0.20))
    m.box("PRP_ad", (1.9 + sx * 0.088, 0.92, -0.06), (0.006, 0.10, 0.82), (0.20, 0.14, 0.10))
    m.box("PRP_ad", (1.9 + sx * 0.088, 0.74, -0.06), (0.006, 0.05, 0.60), (0.30, 0.24, 0.18))
m.tube(P, [(-1.95, 0, 0.78), (-1.95, 2.95, 0.78)], 0.032, GALV, 8)                   # stop pole
m.box("PRP_sign", (-1.95, 2.66, 0.79), (0.48, 0.48, 0.05), (1, 1, 1), 0.02, 0, 0, 0, 2)
m.text("PRP_dark", "7", (-1.95, 2.66, 0.825), 0.30, (0.02, 0.02, 0.02))
m.box(P, (-1.95, 1.55, 0.79), (0.30, 0.46, 0.04), (0.34, 0.34, 0.32), 0.01)
m.cyl(P, (-1.45, 0.42, 0.72), 0.16, 0.62, (0.07, 0.09, 0.08), 12)                    # litter bin
m.cyl(P, (-1.45, 0.75, 0.72), 0.18, 0.05, DARK, 12)
m.box(P, (0.9, 0.01, 0.1), (0.14, 0.01, 0.2), (0.34, 0.33, 0.30), 0.0, 33)
m.box(P, (-0.6, 1.5, -0.66), (0.34, 0.46, 0.006), (0.30, 0.31, 0.33), 0.0)
m.export(open_faces=("PRP_glass",))

# --- Planter with a dead shrub ----------------------------------------------------------------------
random.seed(6)
m = Model("planter")
m.box("PRP_concrete", (0, 0.30, 0), (1.62, 0.60, 1.62), (1, 1, 1), 0.05, 0, 0, 0, 2)
for (cx, cz, sx, sz) in ((0, 0.74, 1.66, 0.18), (0, -0.74, 1.66, 0.18), (0.74, 0, 0.18, 1.34), (-0.74, 0, 0.18, 1.34)):
    m.box("PRP_concrete", (cx, 0.64, cz), (sx, 0.14, sz), (1, 1, 1), 0.03, 0, 0, 0, 2)
m.box(P, (0, 0.58, 0), (1.36, 0.10, 1.36), (0.030, 0.024, 0.018), 0.0)
for k in range(46):
    a, r0 = random.uniform(0, 6.283), random.uniform(0.0, 0.5)
    bx, bz = math.cos(a) * r0, math.sin(a) * r0
    h = random.uniform(0.28, 0.72)
    lx, lz = math.cos(a) * random.uniform(0.05, 0.38), math.sin(a) * random.uniform(0.05, 0.38)
    c = jit((0.075, 0.050, 0.030), 0.3)
    m.tube(P, [(bx, 0.6, bz), (bx + lx * 0.4, 0.6 + h * 0.6, bz + lz * 0.4), (bx + lx, 0.6 + h, bz + lz)], [0.013, 0.009, 0.004], c, 3, cap=False)
    for j in range(5):
        t = random.uniform(0.4, 1.0)
        p = Vector((bx + lx * t, 0.6 + h * t, bz + lz * t))
        u = Vector((random.uniform(-1, 1), random.uniform(-0.4, 0.8), random.uniform(-1, 1))).normalized() * random.uniform(0.07, 0.13)
        v = Vector((random.uniform(-1, 1), random.uniform(-0.6, 0.6), random.uniform(-1, 1))).normalized() * random.uniform(0.05, 0.09)
        m.quad(P, [tuple(p), tuple(p + u + v * 0.5), tuple(p + u * 2), tuple(p + u - v * 0.5)], jit(random.choice(((0.26, 0.12, 0.045), (0.18, 0.13, 0.06), (0.22, 0.17, 0.06))), 0.3))
m.export()

# --- Bench ---------------------------------------------------------------------------------------------
random.seed(12)
m = Model("bench")
for x in (-0.72, 0.72):
    m.box("PRP_concrete", (x, 0.21, 0), (0.12, 0.42, 0.46), (1, 1, 1), 0.025, 0, 0, 0, 2)
    m.box(P, (x, 0.64, -0.25), (0.05, 0.50, 0.05), DARK, 0.0, 0, -10)
for i in range(4):
    m.box(P, (0, 0.45, -0.17 + i * 0.12), (1.85, 0.045, 0.10), jit(WOOD, 0.25), 0.01)
for i in range(2):
    m.box(P, (0, 0.66 + i * 0.16, -0.25 - i * 0.03), (1.85, 0.11, 0.04), jit(WOOD, 0.25), 0.01, 0, -10)
m.export()
