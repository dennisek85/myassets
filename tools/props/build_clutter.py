"""Street clutter (step D4). Run: blender -b --factory-startup -P art_src/props/build_clutter.py"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
from kit import Model

P, GALV, DARK = "PRP_painted", (0.23, 0.24, 0.245), (0.045, 0.047, 0.05)


def jit(c, a=0.15):
    k = 1 + random.uniform(-a, a)
    return tuple(v * k for v in c)


random.seed(3)
m = Model("electrical_box")
m.box("PRP_concrete", (0, 0.06, 0), (1.14, 0.12, 0.52), (1, 1, 1), 0.02)
for x in (-0.27, 0.27):
    m.box(P, (x, 0.66, 0), (0.53, 1.08, 0.42), (0.13, 0.15, 0.135), 0.02, 0, 0, 0, 2)
    m.box(P, (x + (0.2 if x < 0 else -0.2), 0.72, 0.222), (0.03, 0.12, 0.03), DARK, 0.005)
    for k in range(4):
        m.box(P, (x, 0.28 + k * 0.035, 0.214), (0.34, 0.012, 0.01), DARK)
m.box(P, (0, 1.23, 0), (1.14, 0.06, 0.48), (0.11, 0.125, 0.115), 0.02, 0, 0, 0, 2)
m.box(P, (0.27, 0.95, 0.214), (0.13, 0.11, 0.006), (0.50, 0.40, 0.05))
m.export()

random.seed(8)
m = Model("crate_stack")


def crate(x, y, z, yaw, col):
    a = math.radians(yaw)

    def at(dx, dz):
        return (x + dx * math.cos(a) + dz * math.sin(a), z - dx * math.sin(a) + dz * math.cos(a))
    m.box(P, (x, y + 0.02, z), (0.40, 0.03, 0.30), col, 0, yaw)
    for sx, sz, dx, dz in ((0.40, 0.02, 0, 0.15), (0.40, 0.02, 0, -0.15), (0.02, 0.30, 0.2, 0), (0.02, 0.30, -0.2, 0)):
        px, pz = at(dx, dz)
        m.box(P, (px, y + 0.06, pz), (sx, 0.09, sz), col, 0, yaw)
        m.box(P, (px, y + 0.25, pz), (sx, 0.06, sz), col, 0, yaw)
    for dx, dz in ((0.18, 0.13), (-0.18, 0.13), (0.18, -0.13), (-0.18, -0.13)):
        px, pz = at(dx, dz)
        m.box(P, (px, y + 0.15, pz), (0.04, 0.26, 0.04), col, 0, yaw)
    for i in range(4):
        px, pz = at(-0.13 + i * 0.09, random.uniform(-0.06, 0.06))
        m.cyl(P, (px, y + 0.15, pz), 0.033, 0.24, (0.03, 0.055, 0.03), 6)


for (x, z, n, yaw) in ((-0.28, 0.0, 4, 3), (0.20, 0.05, 2, -8), (0.62, -0.05, 1, 22)):
    for k in range(n):
        crate(x + random.uniform(-0.02, 0.02), k * 0.285, z + random.uniform(-0.02, 0.02), yaw + random.uniform(-4, 4), jit(random.choice(((0.16, 0.025, 0.02), (0.02, 0.06, 0.15), (0.17, 0.12, 0.02)))))
for k in range(7):                                                                  # flat pizza boxes
    m.box(P, (0.62, 0.30 + k * 0.043, -0.04), (0.36, 0.036, 0.36), jit((0.27, 0.19, 0.11), 0.2), 0.004, 20 + random.uniform(-7, 7))
m.box(P, (-0.3, 0.02, 0.42), (0.6, 0.012, 0.34), (0.22, 0.15, 0.085), 0, 14)
m.export()

random.seed(5)
m = Model("shopping_trolley")
W, W2 = 0.27, 0.21
B = [(-W2, 0.42, -0.42), (W2, 0.42, -0.42), (W2 * 0.9, 0.46, 0.40), (-W2 * 0.9, 0.46, 0.40)]
T = [(-W, 0.96, -0.46), (W, 0.96, -0.46), (W * 0.85, 0.86, 0.50), (-W * 0.85, 0.86, 0.50)]
lerp = lambda a, b, t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
for t in (0, 0.25, 0.5, 0.75, 1):
    m.tube(P, [lerp(B[i], T[i], t) for i in range(4)], 0.010 if t in (0, 1) else 0.005, GALV, 3, closed=True)
for i in range(4):
    a0, a1, b0, b1 = B[i], B[(i + 1) % 4], T[i], T[(i + 1) % 4]
    for k in range(8 if i % 2 else 5):
        u = k / (8 if i % 2 else 5)
        m.tube(P, [lerp(a0, a1, u), lerp(b0, b1, u)], 0.005, GALV, 3, cap=False)
for k in range(5):
    m.tube(P, [lerp(B[0], B[3], k / 4), lerp(B[1], B[2], k / 4)], 0.005, GALV, 3, cap=False)
for sx in (-1, 1):
    m.tube(P, [(sx * W, 0.96, -0.46), (sx * 0.25, 0.42, -0.50), (sx * 0.25, 0.14, -0.46), (sx * 0.22, 0.14, 0.42)], 0.013, GALV, 4)
    for z in (-0.44, 0.40):
        m.cyl(P, (sx * 0.24, 0.065, z), 0.065, 0.03, DARK, 10, 'x')
        m.box(P, (sx * 0.24, 0.12, z), (0.035, 0.06, 0.05), DARK)
m.tube(P, [(-0.30, 0.99, -0.52), (0.30, 0.99, -0.52)], 0.018, (0.16, 0.03, 0.02), 6)
m.box(P, (0.02, 0.53, 0.1), (0.28, 0.16, 0.34), (0.24, 0.17, 0.10), 0.01, 16)
m.box(P, (-0.08, 0.66, -0.18), (0.20, 0.20, 0.20), (0.04, 0.10, 0.24), 0.05, 33, 0, 0, 2)
m.export()

random.seed(6)
m = Model("a_board")
for s in (-1, 1):
    m.box(P, (0, 0.46, s * 0.15), (0.62, 0.92, 0.03), (0.10, 0.075, 0.055), 0.008, 0, -s * 17)
    m.box(P, (0, 0.50, s * 0.168), (0.52, 0.74, 0.012), (0.028, 0.030, 0.030), 0, 0, -s * 17)
for k, (w, y) in enumerate(((0.36, 0.74), (0.42, 0.62), (0.28, 0.50), (0.38, 0.36))):
    m.box(P, (random.uniform(-0.03, 0.03), y, 0.182 + (0.50 - y) * 0.306), (w, 0.045 if k else 0.06, 0.006), (0.40, 0.38, 0.32) if k % 2 == 0 else (0.40, 0.10, 0.07), 0, 0, -17)
m.tube(P, [(0.28, 0.3, -0.2), (0.28, 0.26, 0.2)], 0.006, DARK, 3)
m.export()
