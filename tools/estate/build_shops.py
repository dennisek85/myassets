"""Shop row centrum_east: Tobak, Sol & Naglar, closed bank with Bankomat. Exports assets/models/centrum_east.glb.
blender -b --factory-startup -P art_src/estate/build_shops.py"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import unfight
from estate_kit import Part, Face, rect, level, side, box, tube, holed, CON, PAINT, GLOW, MODELS, STEEL, DARK, FLASH, RAIL, sh

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
random.seed(11)
L, D, CAN, SOF, TOP = 16.5, 7.2, 1.2, 2.95, 3.75
SIGN, TEXT, GLASS = "EST_sign", "EST_text", "EST_glass"
ALU, OSB = (0.20, 0.195, 0.185), (0.235, 0.155, 0.075)
p, d = Part("Shops"), Part("ShopsDetail")
F, B = Face((0, 0, 1), D / 2), Face((0, 0, -1), D / 2)
R, LF = Face((1, 0, 0), L / 2), Face((-1, 0, 0), L / 2)
Z = Face((0, 0, 1), 0.0)
pid = [0]


def pan(k=1.0):
    pid[0] = (pid[0] * 7 + 5) % 31
    t = k * random.uniform(0.92, 1.05)
    return (t, t * 0.985, t * 0.965, (pid[0] + 0.5) / 32)


def text(body, u, y, o, height, col, font, maxw):
    fc = bpy.data.curves.new("t", 'FONT')
    fc.body, fc.align_x, fc.align_y, fc.resolution_u, fc.offset = body, 'CENTER', 'CENTER', 2, 0.008
    if not os.path.exists(font):  # another font would quietly change the shop signs
        raise SystemExit("Font missing: %s" % font)
    fc.font = bpy.data.fonts.load(font)
    fo = bpy.data.objects.new("t", fc)
    bpy.context.scene.collection.objects.link(fo)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(fo.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    k = min(height / (max(ys) - min(ys)), maxw / (max(xs) - min(xs)))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    for f in me.polygons:
        if f.normal.z > 0 or fc.extrude == 0:
            d.poly(TEXT, [F.p(u + (me.vertices[i].co.x - cx) * k, y + (me.vertices[i].co.y - cy) * k, o) for i in f.vertices], col)
    bpy.data.objects.remove(fo, do_unlink=True)


ARIAL, SCRIPT = r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoescb.ttf"

# --- front wall: concrete piers, two shopfronts, the bank ----------------------------------------
X = [-L / 2, -7.85, -3.10, -2.45, 2.45, 3.05, 8.05, L / 2]
for a, b in ((X[0], X[1]), (X[2], X[3]), (X[4], X[5]), (X[6], X[7])):
    rect(p, CON, F, a, b, 0, SOF, 0, pan())
rect(p, CON, F, X[5], X[6], 0, SOF, -0.05, pan(0.85))
for a, b in ((X[1], X[2]), (X[3], X[4])):
    rect(p, CON, F, a, b, 0, 0.32, 0, pan(0.7))
    level(p, CON, F, a, b, -0.3, 0, 0.32, pan(0.7))
    rect(p, CON, F, a, b, 2.72, SOF, 0, pan(0.9))
    level(p, CON, F, a, b, -0.3, 0, 2.72, pan(0.5), False)
    side(p, CON, F, a, 0.32, 2.72, -0.3, 0, pan(0.8), True)
    side(p, CON, F, b, 0.32, 2.72, -0.3, 0, pan(0.8), False)


def shopfront(a, b, n, door, frame):
    z = -0.16
    w = (b - a) / n
    for i in range(n + 1):
        u = a + i * w
        box(d, PAINT, F, u - 0.035, u + 0.035, 0.32, 2.72, z - 0.05, z + 0.05, frame, 0, ('back', 'bottom'))
    for y in (0.32, 2.22, 2.65):
        box(d, PAINT, F, a, b, y, y + 0.07, z - 0.05, z + 0.05, frame, 0, ('back',))
    u = a + door * w
    rect(d, PAINT, F, u + 0.05, u + w - 0.05, 0.36, 0.62, z + 0.02, sh(frame, 0.7))
    box(d, PAINT, F, u + 0.12, u + w - 0.12, 1.28, 1.33, z + 0.02, z + 0.09, STEEL, 0)
    rect(d, GLASS, F, a, b, 0.32, 2.72, z - 0.01, (1, 1, 1))


shopfront(X[1], X[2], 4, 2, (0.10, 0.115, 0.16))
shopfront(X[3], X[4], 4, 0, (0.24, 0.23, 0.22))


# --- interiors (unlit, light baked in the colours) -------------------------------------------------
def room(a, b, wall, floor, tile, lamps, tint):
    def lit(u, y, z):
        s = 0.16
        for lu, lz in lamps:
            s += 0.75 / (1 + 0.7 * ((u - lu) ** 2 + (z - lz) ** 2 + (y - 2.4) ** 2 * 0.5))
        return min(1.15, s)

    def c(col, u, y, z):
        k = lit(u, y, z)
        return tuple(min(1.0, v * k * t) for v, t in zip(col, tint))
    z0, z1 = 0.3, D / 2 - 0.3
    nu, nz = int((b - a) / 0.5), int((z1 - z0) / 0.5)
    for i in range(nu):
        for j in range(nz):
            u, z = a + (i + 0.5) * (b - a) / nu, z0 + (j + 0.5) * (z1 - z0) / nz
            k = floor if (i + j) % 2 or not tile else tile
            level(d, GLOW, Z, a + i * (b - a) / nu, a + (i + 1) * (b - a) / nu, z0 + j * (z1 - z0) / nz, z0 + (j + 1) * (z1 - z0) / nz, 0.33, c(k, u, 0.3, z))
    for i in range(nu):
        for y0, y1 in ((0.33, 1.2), (1.2, 2.1), (2.1, 2.95)):
            u = a + (i + 0.5) * (b - a) / nu
            rect(d, GLOW, Z, a + i * (b - a) / nu, a + (i + 1) * (b - a) / nu, y0, y1, z0, c(wall, u, (y0 + y1) / 2, z0))
    for u, r in ((a, True), (b, False)):
        for j in range(4):
            q0, q1 = z0 + j * (z1 - z0) / 4, z0 + (j + 1) * (z1 - z0) / 4
            side(d, GLOW, Z, u, 0.33, 2.95, q0, q1, c(wall, u, 1.4, (q0 + q1) / 2), r)

    def put(u, y, z, su, sy, sz, col):
        k = c(col, u, y, z)
        box(d, GLOW, Z, u - su / 2, u + su / 2, y, y + sy, z - sz / 2, z + sz / 2, k, 0, ('bottom', 'back'))
    for lu, lz in lamps:
        box(d, GLOW, Z, lu - 0.6, lu + 0.6, 2.82, 2.88, lz - 0.08, lz + 0.08, (1.0, 0.95, 0.85))
    return put


GOODS = [(0.75, 0.12, 0.08), (0.85, 0.65, 0.15), (0.15, 0.35, 0.65), (0.2, 0.5, 0.2), (0.8, 0.78, 0.7), (0.5, 0.2, 0.45), (0.9, 0.45, 0.1)]
put = room(X[1], X[2], (0.62, 0.56, 0.42), (0.36, 0.33, 0.28), (0.28, 0.26, 0.23), [(-6.8, 2.3), (-4.4, 2.3), (-5.5, 1.2)], (1.0, 0.92, 0.76))
for k in range(3):                              # wall of tobacco and scratch cards
    y = 0.9 + k * 0.62
    put(-5.5, y - 0.05, 0.5, 4.4, 0.04, 0.35, (0.25, 0.18, 0.12))
    for i in range(16):
        put(-7.5 + i * 0.27, y, 0.5, 0.22, random.uniform(0.22, 0.42), 0.22, random.choice(GOODS))
put(-5.2, 0.33, 1.25, 2.6, 0.95, 0.55, (0.18, 0.28, 0.5))
put(-5.2, 1.28, 1.25, 2.7, 0.06, 0.65, (0.5, 0.45, 0.38))
for i in range(8):
    put(-6.2 + i * 0.28, 1.34, 1.35, 0.2, 0.16, 0.2, random.choice(GOODS))
for u in (-7.35, -6.5):                         # magazine racks by the window
    for k in range(3):
        put(u, 0.45 + k * 0.42, 2.75 - k * 0.14, 0.7, 0.3, 0.06, random.choice(GOODS))
put(-3.6, 0.33, 1.2, 0.7, 1.9, 0.6, (0.14, 0.14, 0.15))
put(-3.6, 0.55, 1.5, 0.56, 1.45, 0.06, (0.75, 0.9, 1.0))
for i in range(3):
    put(-4.3 + i * 0.3, 0.33, 2.7, 0.26, 0.5, 0.26, random.choice(GOODS))

put = room(X[3], X[4], (0.70, 0.40, 0.52), (0.46, 0.36, 0.38), None, [(-1.2, 2.2), (1.2, 2.2), (0.0, 1.0)], (1.0, 0.72, 0.84))
put(-1.6, 0.33, 1.4, 1.2, 1.0, 0.5, (0.85, 0.8, 0.8))
for u in (0.3, 1.8):                            # nail tables, chairs, lamps
    put(u, 0.95, 2.3, 0.9, 0.06, 0.5, (0.9, 0.86, 0.84))
    put(u, 0.33, 2.3, 0.1, 0.62, 0.1, (0.3, 0.3, 0.3))
    put(u - 0.2, 1.01, 2.3, 0.12, 0.22, 0.12, (1.0, 0.95, 0.9))
    for dz in (-0.6, 0.6):
        put(u, 0.72, 2.3 + dz * 0.8, 0.42, 0.07, 0.4, (0.35, 0.12, 0.2))
        put(u, 0.78, 2.3 + dz * 1.1, 0.42, 0.5, 0.06, (0.35, 0.12, 0.2))
put(0.6, 0.45, 0.9, 2.2, 0.35, 0.8, (0.55, 0.5, 0.6))       # sunbed, glowing violet
box(d, GLOW, Z, -0.45, 1.65, 0.82, 0.87, 0.55, 1.25, (0.55, 0.45, 1.0))
box(d, GLOW, Z, -0.45, 1.65, 1.25, 1.38, 0.45, 1.1, (0.35, 0.28, 0.6))
for u, z in ((2.15, 2.9), (-2.15, 2.8)):        # palms
    put(u, 0.33, z, 0.3, 0.4, 0.3, (0.3, 0.2, 0.15))
    for k in range(6):
        a = k * 1.05
        d.poly(GLOW, [(u, 1.0, z), (u + math.cos(a) * 0.4, 1.5, z + math.sin(a) * 0.4), (u + math.cos(a + 0.5) * 0.35, 1.25, z + math.sin(a + 0.5) * 0.35)], (0.06, 0.20, 0.07))

# --- the closed bank ---------------------------------------------------------------------------------
for i, (a, b) in enumerate(((3.15, 4.38), (4.40, 5.63), (5.65, 6.80))):
    k = random.uniform(0.85, 1.1)
    box(d, PAINT, F, a, b, 0.25 + random.uniform(-0.03, 0.03), 2.6, -0.05, 0.0, (*sh(OSB, k), 0.0), 0, ('back',))
    for y in (0.4, 2.45):
        for u in (a + 0.08, b - 0.08):
            rect(d, PAINT, F, u - 0.015, u + 0.015, y, y + 0.03, 0.004, DARK)
box(d, PAINT, F, 3.15, 6.8, 1.35, 1.46, 0.0, 0.035, (*sh(OSB, 0.75), 0.0), 0, ('back',))
box(d, PAINT, F, 7.0, 7.9, 0.55, 2.15, -0.05, 0.08, (0.10, 0.14, 0.20), 0.02, ('back',))       # cash machine
box(d, GLOW, F, 7.16, 7.60, 1.42, 1.74, 0.075, 0.085, (0.35, 0.62, 0.95), 0, ('back',))
box(d, PAINT, F, 7.14, 7.76, 1.06, 1.16, 0.06, 0.26, STEEL, 0.01, ('back',))
box(d, GLOW, F, 7.05, 7.85, 1.92, 2.08, 0.075, 0.085, (0.16, 0.34, 0.75), 0, ('back',))
rect(d, PAINT, F, 7.66, 7.78, 1.45, 1.68, 0.085, DARK)

# --- canopy, fascia, columns ---------------------------------------------------------------------------
half, zf = L / 2 + 0.2, D / 2 + CAN
p.poly(CON, [(-half, 3.5, zf), (half, 3.5, zf), (half, 3.5, -D / 2), (-half, 3.5, -D / 2)], (1, 1, 1, 0.5))      # roof
p.poly(PAINT, [(-half, SOF, D / 2), (half, SOF, D / 2), (half, SOF, zf), (-half, SOF, zf)][::-1], (0.12, 0.105, 0.09))
for a in range(int(half * 2 / 0.42)):
    u = -half + a * 0.42
    level(d, PAINT, Z, u, u + 0.02, D / 2, zf, SOF - 0.004, DARK, False)
n = 6
for i in range(n):
    a, b = -half + i * 2 * half / n, -half + (i + 1) * 2 * half / n
    box(p, CON, Z, a + 0.012, b - 0.012, SOF - 0.03, TOP, zf - 0.07, zf + 0.07, pan(0.95), 0.025)
    box(p, CON, Z, a + 0.012, b - 0.012, SOF - 0.03, TOP, -D / 2 - 0.10, -D / 2 + 0.04, pan(0.95), 0.025)
    for z in (zf, -D / 2 - 0.03):
        box(d, PAINT, Z, a - 0.005, b + 0.005, TOP - 0.01 + random.uniform(-0.006, 0.006), TOP + 0.045, z - 0.13, z + 0.13, FLASH, 0.012)
for f, s in ((R, 1), (LF, -1)):
    for i in range(4):
        a, b = -D / 2 + i * (D + CAN) / 4, -D / 2 + (i + 1) * (D + CAN) / 4
        u0, u1 = (-b, -a) if s > 0 else (a, b)
        box(p, CON, f, u0 + 0.012, u1 - 0.012, SOF - 0.03, TOP, 0.06, 0.20, pan(0.95), 0.025)
        box(d, PAINT, f, u0, u1, TOP - 0.01, TOP + 0.045, 0.0, 0.26, FLASH, 0.012)
for u in (-8.0, -2.78, 2.75, 8.0):
    box(p, CON, Z, u - 0.14, u + 0.14, 0, SOF, zf - 0.34, zf - 0.06, pan(0.95), 0.03)
    box(p, CON, Z, u - 0.20, u + 0.20, 0, 0.12, zf - 0.40, zf, pan(0.7), 0.02)
for u in (-7.0, -5.5, -4.0, -1.4, 0.0, 1.4, 4.2, 7.4):        # soffit lights
    c = (1.0, 0.78, 0.46) if u < -3 else ((1.0, 0.55, 0.75) if u < 3 else (0.5, 0.42, 0.3))
    level(d, GLOW, Z, u - 0.35, u + 0.35, D / 2 + 0.6, D / 2 + 0.72, SOF - 0.012, c, False)

# --- signs -------------------------------------------------------------------------------------------------
SY = (SOF + TOP) / 2


def lightbox(a, b, col, label, tcol):
    box(d, PAINT, Z, a - 0.05, b + 0.05, SY - 0.34, SY + 0.34, zf + 0.07, zf + 0.24, ALU, 0.02, ('back',))
    m = 4
    for i in range(m):
        k = (1.0, 0.88, 0.97, 0.9)[i]
        u0, u1 = a + i * (b - a) / m, a + (i + 1) * (b - a) / m
        box(d, SIGN, Z, u0 + 0.006, u1 - 0.006, SY - 0.30, SY + 0.30, zf + 0.22, zf + 0.262, sh(col, k), 0, ('back', 'bottom'))
    text(label, (a + b) / 2, SY, zf - D / 2 + 0.275, 0.34, tcol, ARIAL, b - a - 0.5)


lightbox(-7.9, -3.0, (0.012, 0.085, 0.60), "TOBAK · LOTTO", (1, 1, 1))
lightbox(5.0, 7.95, (0.02, 0.09, 0.24), "BANKOMAT", (0.75, 0.85, 1.0))
box(d, PAINT, Z, -2.35, 2.35, SY - 0.36, SY + 0.36, zf + 0.07, zf + 0.15, (0.018, 0.016, 0.02), 0.02, ('back',))
text("Sol & Naglar", 0, SY - 0.02, zf - D / 2 + 0.185, 0.52, (1.0, 0.11, 0.42), SCRIPT, 3.9)
for y in (SY - 0.31, SY + 0.31):
    tube(d, TEXT, [F.p(-2.25, y, zf - D / 2 + 0.18), F.p(2.25, y, zf - D / 2 + 0.18)], 0.012, (0.9, 0.10, 0.38), 4)
rect(d, PAINT, Z, 3.2, 4.8, SY - 0.22, SY + 0.22, zf + 0.073, (0.16, 0.155, 0.15))             # ghost of the bank's sign

# --- sides and back --------------------------------------------------------------------------------------------
for f in (R, LF):
    for i in range(3):
        a, b = -D / 2 + i * D / 3, -D / 2 + (i + 1) * D / 3
        if i == 1 and f is LF:
            holed(p, f, a, b, 0, SOF, 0, ((a + b) / 2, 1.4, 1.2, 0.8), pan())
            rect(d, PAINT, f, (a + b) / 2 - 0.6, (a + b) / 2 + 0.6, 1.4, 2.2, -0.14, DARK)
        else:
            rect(p, CON, f, a, b, 0, SOF, 0, pan())
        if i:
            rect(d, PAINT, f, a - 0.014, a + 0.014, 0.4, SOF, 0.004, DARK)
for i in range(6):
    a, b = -L / 2 + i * L / 6, -L / 2 + (i + 1) * L / 6
    m = (a + b) / 2
    if i in (1, 4):
        holed(p, B, a, b, 0, SOF, 0, (m, 0.08, 1.05, 2.15), pan())
        c = (0.07, 0.10, 0.085) if i == 1 else (0.14, 0.06, 0.03)
        rect(d, PAINT, B, m - 0.525, m + 0.525, 0.08, 2.23, -0.12, c)
        box(d, PAINT, B, m + 0.3, m + 0.36, 1.05, 1.25, -0.12, -0.05, STEEL, 0)
        box(d, GLOW, B, m - 0.12, m + 0.12, 2.42, 2.54, 0.0, 0.1, (0.8, 0.6, 0.35), 0)
    elif i in (2, 5):
        holed(p, B, a, b, 0, SOF, 0, (m, 1.5, 1.3, 0.75), pan())
        rect(d, PAINT, B, m - 0.65, m + 0.65, 1.5, 2.25, -0.13, (0.02, 0.022, 0.025))
        for k in range(8):
            box(d, PAINT, B, m - 0.6 + k * 0.17, m - 0.58 + k * 0.17, 1.5, 2.25, -0.03, -0.01, STEEL, 0, ('back', 'bottom'))
    else:
        rect(p, CON, B, a, b, 0, SOF, 0, pan())
    if i:
        rect(d, PAINT, B, a - 0.014, a + 0.014, 0.4, SOF, 0.004, DARK)
for f, h in ((F, L / 2), (B, L / 2), (R, D / 2), (LF, D / 2)):
    if f is not F:
        rect(p, CON, f, -h - 0.04, h + 0.04, 0, 0.34, 0.04, pan(0.7))
        level(p, CON, f, -h - 0.04, h + 0.04, 0, 0.04, 0.34, pan(0.7))
for u, f in ((-L / 2 + 0.35, B), (L / 2 - 0.35, B), (-D / 2 + 0.3, R), (D / 2 - 0.3, LF)):
    tube(d, PAINT, [f.p(u, 0.1, 0.1), f.p(u, SOF, 0.1)], 0.05, FLASH, 6)
box(d, PAINT, B, 2.0, 2.6, 0.9, 1.7, 0, 0.18, STEEL, 0.02, ('back',))

# --- roof ---------------------------------------------------------------------------------------------------------
t = 3.5
for x, z, w, h in ((-5.2, -1.2, 1.1, 0.75), (0.6, -1.8, 0.95, 0.65), (5.8, -0.6, 1.2, 0.8)):      # fans, AC
    box(d, PAINT, Z, x - w / 2, x + w / 2, t + 0.1, t + h, z - 0.4, z + 0.4, (0.22, 0.22, 0.21), 0.025)
    level(d, PAINT, Z, x - w * 0.32, x + w * 0.32, z - 0.28, z + 0.28, t + h + 0.005, DARK)
    for lx in (-0.4, 0.4):
        box(d, PAINT, Z, x + lx - 0.04, x + lx + 0.04, t, t + 0.1, z - 0.42, z + 0.42, DARK, 0)
for x, z in ((-7.2, 1.0), (-2.9, 1.4), (2.6, 0.4), (3.4, -2.6), (7.3, -2.2)):
    tube(d, PAINT, [(x, t, z), (x, t + 0.5, z)], 0.09, STEEL, 7)
    tube(d, PAINT, [(x, t + 0.5, z), (x, t + 0.6, z)], 0.16, FLASH, 7)
for x in (-1.2, -0.0):
    box(p, CON, Z, x - 0.5, x + 0.5, t, t + 0.22, 0.6, 1.7, pan(0.9), 0.02)
    box(d, GLOW, Z, x - 0.42, x + 0.42, t + 0.22, t + 0.27, 0.68, 1.62, (0.20, 0.09, 0.14), 0)
tube(d, PAINT, [(-6.6, t, 2.6), (-6.6, t + 0.9, 2.6)], 0.03, STEEL, 5)
for i in range(6):
    box(d, PAINT, Z, -3.0 + i * 0.8, -2.25 + i * 0.8, t + 0.04, t + 0.08, -2.9, -2.8, STEEL, 0)
for i in range(3):
    box(d, PAINT, Z, 4.0 + i * 0.1, 5.6 + i * 0.1, t + 0.02 + i * 0.05, t + 0.06 + i * 0.05, 2.2 + i * 0.05, 2.38 + i * 0.05, (0.2, 0.11, 0.055), 0)

for part in (p, d):
    ob, tris, surf = part.to_object()
    print("EST", part.name, tris, surf)
unfight.clean([o for o in bpy.data.objects if o.type == 'MESH'])
bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, "centrum_east.glb"), export_format='GLB', export_yup=True, export_apply=True,
                          export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=False)
