"""Modular people: one skeleton, two bodies (m, f), swappable parts.

Space: x = the person's left, y up, z forward, metres. Every part is its own skinned mesh on the shared
skeleton. The game (CharacterBuilder) merges the chosen parts into one mesh and bakes the colours:
  COLOR.rgb  shade, or the literal colour when the channel is 0;  COLOR.a = sheen (0 wool .. 1 wet leather)
  UV.x       palette channel / 16: 0 literal, 1 skin, 2 hair, 3 primary, 4 secondary, 5 accent
Shape key "heavy" = a heavier build."""
import bpy, math, os
from mathutils import Vector

MODELS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "models", "people")
LIT, SKIN, HAIR, PRI, SEC, ACC = range(6)

A28 = math.radians(28)
DIR = Vector((math.sin(A28), -math.cos(A28), 0))
S, E, W = Vector((0.175, 1.415, 0)), None, None
E = S + DIR * 0.285
W = E + DIR * 0.255
JOINTS = {   # bone: (head, tail, parent)
    "root": ((0, 0, 0), (0, 0.1, 0), None),
    "hips": ((0, 0.96, 0), (0, 1.06, 0), "root"),
    "spine": ((0, 1.06, 0), (0, 1.22, 0), "hips"),
    "chest": ((0, 1.22, 0), (0, 1.45, 0), "spine"),
    "neck": ((0, 1.45, -0.005), (0, 1.54, 0.005), "chest"),
    "head": ((0, 1.54, 0.005), (0, 1.77, 0.005), "neck"),
}
for sd, sg in (("L", 1), ("R", -1)):
    def m(v, sg=sg):
        return (v[0] * sg, v[1], v[2])
    JOINTS["clav." + sd] = (m((0.03, 1.43, 0)), m(S), "chest")
    JOINTS["arm." + sd] = (m(S), m(E), "clav." + sd)
    JOINTS["fore." + sd] = (m(E), m(W), "arm." + sd)
    JOINTS["hand." + sd] = (m(W), m(W + DIR * 0.09), "fore." + sd)
    JOINTS["fingers." + sd] = (m(W + DIR * 0.09), m(W + DIR * 0.175), "hand." + sd)
    JOINTS["thigh." + sd] = (m((0.092, 0.93, 0)), m((0.098, 0.51, 0.008)), "hips")
    JOINTS["shin." + sd] = (m((0.098, 0.51, 0.008)), m((0.102, 0.085, -0.015)), "thigh." + sd)
    JOINTS["foot." + sd] = (m((0.102, 0.085, -0.015)), m((0.108, 0.025, 0.115)), "shin." + sd)


def to_b(p):
    return (p[0], -p[2], p[1])


def build_armature():
    arm = bpy.data.armatures.new("People")
    ob = bpy.data.objects.new("People", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (h, t, par) in JOINTS.items():
        b = arm.edit_bones.new(n)
        b.head, b.tail = to_b(h), to_b(t)
        b.roll = 0
        if par:
            b.parent = arm.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def table(rows, y):
    """Linear interpolation in rows sorted by first column."""
    if y <= rows[0][0]:
        return rows[0][1:]
    for r0, r1 in zip(rows, rows[1:]):
        if y <= r1[0]:
            t = (y - r0[0]) / (r1[0] - r0[0])
            return tuple(lerp(a, b, t) for a, b in zip(r0[1:], r1[1:]))
    return rows[-1][1:]


# y, half width, front z, back z
TORSO = {
    "m": [(0.80, 0.150, 0.110, -0.120), (0.90, 0.160, 0.115, -0.130), (0.98, 0.156, 0.112, -0.118), (1.08, 0.142, 0.108, -0.098),
          (1.20, 0.152, 0.112, -0.102), (1.32, 0.172, 0.122, -0.115), (1.39, 0.178, 0.112, -0.118), (1.435, 0.150, 0.080, -0.105),
          (1.465, 0.095, 0.052, -0.080), (1.49, 0.062, 0.050, -0.066)],
    "f": [(0.80, 0.155, 0.108, -0.130), (0.90, 0.168, 0.112, -0.140), (0.98, 0.155, 0.106, -0.118), (1.08, 0.124, 0.098, -0.088),
          (1.20, 0.134, 0.116, -0.094), (1.29, 0.148, 0.138, -0.102), (1.34, 0.152, 0.122, -0.106), (1.39, 0.156, 0.100, -0.108),
          (1.435, 0.132, 0.072, -0.098), (1.465, 0.084, 0.048, -0.072), (1.49, 0.054, 0.044, -0.058)],
}
HEAVY = [(0.80, 0.022, 0.03, -0.025), (0.95, 0.045, 0.075, -0.03), (1.08, 0.062, 0.105, -0.03), (1.22, 0.048, 0.075, -0.028), (1.36, 0.026, 0.028, -0.02), (1.47, 0.01, 0.01, -0.008)]
HEAD = [(0.000, 0.022, 0.076, 0.035), (0.010, 0.041, 0.087, 0.008), (0.032, 0.056, 0.091, -0.045), (0.056, 0.063, 0.089, -0.070), (0.080, 0.069, 0.085, -0.085),
        (0.104, 0.073, 0.083, -0.095), (0.128, 0.074, 0.079, -0.100), (0.146, 0.075, 0.087, -0.102), (0.172, 0.076, 0.085, -0.102), (0.198, 0.072, 0.075, -0.096),
        (0.222, 0.058, 0.052, -0.078), (0.238, 0.036, 0.022, -0.048)]
CHIN = 1.535


class Part:
    def __init__(self, name):
        self.name, self.v, self.hv, self.w, self.c, self.u, self.f = name, [], [], [], [], [], []

    def vert(self, p, w, col, ch, sheen=0.0, heavy=None):
        self.v.append(Vector(p))
        self.hv.append(Vector(heavy if heavy is not None else p))
        self.w.append(w)
        self.c.append((*col, sheen))
        self.u.append(ch)
        return len(self.v) - 1

    def loft(self, rings, closed=True, cap0=False, cap1=False):
        """rings: lists of vertex indices, going up; points counter-clockwise seen from above."""
        for A, B in zip(rings, rings[1:]):
            n = len(A)
            for k in range(n if closed else n - 1):
                self.f.append((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
        for flag, ring, rev in ((cap0, rings[0], True), (cap1, rings[-1], False)):
            if flag:
                c = sum((self.v[i] for i in ring), Vector()) / len(ring)
                h = sum((self.hv[i] for i in ring), Vector()) / len(ring)
                m = self.vert(c, self.w[ring[0]], self.c[ring[0]][:3], self.u[ring[0]], self.c[ring[0]][3], h)
                for k in range(len(ring)):
                    q = (ring[k], ring[(k + 1) % len(ring)], m)
                    self.f.append(q[::-1] if rev else q)

    def object(self, arm):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([to_b(p) for p in self.v], [], self.f)
        ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'CORNER')
        uv = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                ca.data[li].color = self.c[vi]
                uv.data[li].uv = ((self.u[vi] + 0.5) / 16.0, 0.5)
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = 0
        me.materials.append(bpy.data.materials.get("PEOPLE") or bpy.data.materials.new("PEOPLE"))
        me.update()
        me.set_sharp_from_angle(angle=math.radians(62))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        for n in JOINTS:
            ob.vertex_groups.new(name=n)
        for i, w in enumerate(self.w):
            tot = sum(w.values())
            for b, x in w.items():
                if x > 0.004:
                    ob.vertex_groups[b].add([i], x / tot, 'REPLACE')
        ob.shape_key_add(name="Basis")
        k = ob.shape_key_add(name="heavy")
        for i, p in enumerate(self.hv):
            k.data[i].co = to_b(p)
        ob.parent = arm
        ob.modifiers.new("Armature", 'ARMATURE').object = arm
        return ob


def ell(a, w, zf, zb, n=2.4):
    """Point on a rounded section. a = 0 front, rising towards the person's left (+x)."""
    s, c = math.sin(a), math.cos(a)
    mid = (zf + zb) / 2
    e = 2 / n
    return math.copysign(abs(s) ** e, s) * w, mid + math.copysign(abs(c) ** e, c) * (zf - mid)


def wt_torso(p):
    y = p[1]
    h = 1 - smooth(0.98, 1.12, y)
    c = smooth(1.12, 1.30, y)
    w = {"hips": h, "spine": max(0.0, 1 - h - c), "chest": c}
    x = abs(p[0])
    if y > 1.33 and x > 0.10:
        k = smooth(0.10, 0.19, x) * smooth(1.33, 1.40, y) * 0.55
        w["clav.L" if p[0] > 0 else "clav.R"] = k
    if y > 1.44:
        w["neck"] = smooth(1.44, 1.52, y) * 0.6
    return w


def wt_skirt(p, strength=0.8, top=0.98):
    k = smooth(top, top - 0.42, p[1]) * strength if False else strength * min(1, max(0, (top - p[1]) / 0.42))
    s = min(1, max(-1, p[0] / 0.11))
    l, r = 0.5 + 0.5 * s, 0.5 - 0.5 * s
    below = min(1, max(0, (0.56 - p[1]) / 0.15)) * 0.0
    return {"hips": 1 - k + below, "thigh.L": k * l, "thigh.R": k * r}


def torso_pt(body, y, a, inflate, n=2.5):
    w, zf, zb = table(TORSO[body], y)
    hw, hf, hb = table(HEAVY, y)
    p = ell(a, w + inflate, zf + inflate, zb - inflate, n)
    h = ell(a, w + hw + inflate, zf + hf + inflate, zb + hb - inflate, n)
    return Vector((p[0], y, p[1])), Vector((h[0], y, h[1]))


def torso(part, body, ys, inflate, col, ch, seg=28, arc=0.0, sheen=0.0, skirt=False, n=2.5, flare=None, wave=None):
    """Shell around the trunk. arc = half angle left open at the front (radians), a number or f(y)."""
    rings = []
    for i, y in enumerate(ys):
        op = arc(y) if callable(arc) else arc
        inf = inflate(y) if callable(inflate) else inflate
        ring = []
        cnt = seg + 1 if op > 0 or (callable(arc)) else seg
        for k in range(cnt):
            a = op + (2 * math.pi - 2 * op) * k / seg
            p, h = torso_pt(body, max(0.80, y), a, inf, n)
            for q in (p, h):
                q.y = y
                if flare:
                    f = flare(y)
                    q.x *= 1 + f
                    q.z = q.z * (1 + f)
                if wave:
                    dx, dz = wave(a, y)
                    q.x += dx
                    q.z += dz
            w = wt_skirt(p) if skirt and y < 1.0 else wt_torso(p)
            c = col(a, y) if callable(col) else col
            chan = ch(a, y) if callable(ch) else ch
            ring.append(part.vert(p, w, c, chan, sheen, h))
        rings.append(ring)
    part.loft(rings, closed=not (callable(arc) or arc > 0))
    return rings


def limb(part, pts, radii, wfun, col, ch, side=1, seg=10, sheen=0.0, flat=1.0, cap0=False, cap1=False, heavy=0.0):
    """Tube along pts (person's left side); mirrored when side = -1. flat squeezes it in z."""
    rings = []
    for i, p in enumerate(pts):
        a = Vector(pts[max(0, i - 1)])
        b = Vector(pts[min(len(pts) - 1, i + 1)])
        t = (b - a).normalized()
        u = Vector((0, 0, 1))
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        r = radii[i]
        rx, rz = (r if isinstance(r, tuple) else (r, r * flat))
        ring = []
        for k in range(seg):
            g = 2 * math.pi * k / seg
            off = v * math.cos(g) * rx + u * math.sin(g) * rz
            q = Vector(p) + off
            hq = q + off * heavy
            f = wfun(Vector(p), i)
            c = col(i, g) if callable(col) else col
            chan = ch(i, g) if callable(ch) else ch
            if side < 0:
                q, hq = Vector((-q.x, q.y, q.z)), Vector((-hq.x, hq.y, hq.z))
                f = {b.replace(".L", ".R"): x for b, x in f.items()}
            ring.append(part.vert(q, f, c, chan, sheen, hq))
        rings.append(ring if side > 0 else ring[::-1])
    # make faces point outwards whichever way the tube runs
    n = len(rings[0])
    up = Vector(pts[-1]) - Vector(pts[0])
    c0 = sum((part.v[i] for i in rings[0]), Vector()) / n
    e1, e2 = part.v[rings[0][1]] - part.v[rings[0][0]], part.v[rings[1][0]] - part.v[rings[0][0]]
    if e1.cross(e2).dot(part.v[rings[0][0]] - c0) < 0:
        rings = [r[::-1] for r in rings]
    part.loft(rings, cap0=cap0, cap1=cap1)
    return rings


def wt_arm(p, i=0):
    t = (p - S).dot(DIR)
    up = smooth(-0.03, 0.05, t)
    el = smooth(0.285 - 0.05, 0.285 + 0.05, t)
    hd = smooth(0.54 - 0.02, 0.54 + 0.02, t)
    return {"chest": (1 - up) * 0.3, "clav.L": (1 - up) * 0.7, "arm.L": up * (1 - el), "fore.L": el * (1 - hd), "hand.L": hd}


def wt_leg(p, i=0):
    hip = smooth(0.82, 0.96, p.y)
    kn = 1 - smooth(0.46, 0.56, p.y)
    an = 1 - smooth(0.07, 0.12, p.y)
    return {"hips": hip, "thigh.L": (1 - hip) * (1 - kn), "shin.L": kn * (1 - an), "foot.L": an * kn}


def box(part, c, s, w, col, ch, sheen=0.0, rot=None):
    i0 = len(part.v)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                o = Vector((sx * s[0] / 2, sy * s[1] / 2, sz * s[2] / 2))
                if rot:
                    o.rotate(rot)
                part.vert(Vector(c) + o, w, col, ch, sheen)
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        part.f.append(tuple(i0 + k for k in q))


# ------------------------------------------------------------------------------------------ body
def head_pt(y, a, grow=0.0, body="m", nose=True):
    w, zf, zb = table(HEAD, y)
    if body == "f":
        w *= 0.95 if y > 0.07 else 0.88
    x, z = ell(a, w + grow, zf + grow, zb - grow, 2.25)
    d = min(a, 2 * math.pi - a)
    if nose and d < 0.2:
        z += 0.026 * max(0, 1 - abs(y - 0.088) / 0.03) + 0.010 * max(0, 1 - abs(y - 0.12) / 0.03)
    if nose and 0.2 < d < 0.62:
        z -= 0.006 * max(0, 1 - abs(y - 0.128) / 0.02)
    return Vector((x, CHIN + y, z + 0.002))


def head(body, beard_shadow=0.0):
    p = Part("head_" + body)
    H = {"head": 1.0}
    ys = [r[0] for r in HEAD]
    rings = []
    for y in ys:
        ring = []
        for k in range(24):
            a = 2 * math.pi * k / 24
            d = min(a, 2 * math.pi - a)
            c = 1.0 - 0.10 * smooth(1.2, 2.6, d)
            col = [c, c * 0.99, c * 0.98]
            if d < 0.36 and 0.045 < y < 0.07:
                col = [c * 0.86, c * 0.58, c * 0.55]
            if 0.2 < d < 0.7 and 0.118 < y < 0.14:
                col = [c * 0.74, c * 0.66, c * 0.64]
            if 0.4 < d < 1.0 and 0.07 < y < 0.11:
                col = [c, c * 0.88, c * 0.85]
            if y < 0.012:
                col = [v * 0.8 for v in col]
            pt = head_pt(y, a, 0, body)
            ring.append(p.vert(pt, H, col, SKIN, 0.35, Vector((pt.x * (1.10 if y < 0.12 else 1.03), pt.y, pt.z + (0.004 if y < 0.04 else 0)))))
        rings.append(ring)
    p.loft(rings, cap0=True, cap1=True)
    for sx in (-1, 1):
        x = sx * 0.029 * (0.96 if body == "f" else 1)
        box(p, (x, CHIN + 0.127, 0.0785), (0.026, 0.011, 0.012), H, (0.62, 0.60, 0.57), LIT, 0.7)
        box(p, (x, CHIN + 0.127, 0.0815), (0.011, 0.0115, 0.009), H, (0.02, 0.025, 0.03), LIT, 0.9)
        box(p, (x * 1.03, CHIN + 0.147, 0.085), (0.036, 0.008 if body == "m" else 0.0055, 0.012), H, (0.75, 0.75, 0.75), HAIR, 0.1)
        i0 = [p.vert(Vector((sx * (0.073 + 0.016 * math.sin(math.pi * 0.5)), 0, 0)), H, (0.92, 0.82, 0.8), SKIN) for _ in range(0)]
        rr = []
        for j, (w, h, dx) in enumerate(((0.014, 0.026, 0.0), (0.018, 0.032, 0.010), (0.010, 0.022, 0.017))):
            rr.append([p.vert((sx * (0.070 + dx), CHIN + 0.112 + math.cos(g) * h, -0.012 + math.sin(g) * w - dx * 0.5), H, (0.95, 0.80, 0.77), SKIN, 0.3) for g in [2 * math.pi * k / 8 for k in range(8)]])
        rr = rr if sx < 0 else [r[::-1] for r in rr]
        p.loft([r[::-1] for r in rr], cap1=True)
    nk = []
    for y, r in ((1.43, 0.066), (1.47, 0.055), (1.52, 0.052), (1.57, 0.054)):
        k0 = smooth(1.44, 1.50, y)
        hw = smooth(1.50, 1.58, y)
        ww = {"chest": 1 - k0, "neck": k0 * (1 - hw), "head": hw}
        s = 0.9 if body == "f" else 1.0
        nk.append([p.vert((math.sin(a) * r * s, y, math.cos(a) * r * s * 1.05 - 0.012), ww, (0.86, 0.84, 0.83), SKIN, 0.3,
                          (math.sin(a) * r * s * 1.2, y, math.cos(a) * r * s * 1.25 - 0.008)) for a in [2 * math.pi * k / 14 for k in range(14)]])
    p.loft(nk)
    return p


def hands(body, gloves=False):
    p = Part(("gloves_" if gloves else "hands_") + body)
    k = 0.9 if body == "f" else 1.0
    g = 0.004 if gloves else 0
    ch = PRI if gloves else SKIN

    def wf(q, i):
        t = (q - W).dot(DIR)
        f = smooth(0.07, 0.11, t)
        return {"fore.L": 1 - smooth(-0.03, 0.005, t), "hand.L": smooth(-0.03, 0.005, t) * (1 - f), "fingers.L": f}
    for sd in (1, -1):
        pts = [W + DIR * t for t in (-0.05, 0.0, 0.035, 0.075, 0.10, 0.135, 0.165, 0.178)]
        rad = [(0.024, 0.026), (0.022, 0.028), (0.020, 0.037), (0.018, 0.041), (0.016, 0.040), (0.013, 0.036), (0.010, 0.027), (0.004, 0.012)]
        limb(p, pts, [((a + g) * k, (b + g) * k) for a, b in rad], wf, (0.95, 0.9, 0.88), ch, sd, 10, 0.3, cap1=True)
        th = [W + DIR * 0.025 + Vector((0, 0, 0.022)), W + DIR * 0.055 + Vector((0, 0, 0.045)), W + DIR * 0.085 + Vector((-0.006, 0, 0.056)), W + DIR * 0.105 + Vector((-0.010, 0, 0.058))]
        limb(p, th, [0.013 * k, 0.012 * k, 0.010 * k, 0.005], lambda q, i: {"hand.L": 1.0}, (0.95, 0.88, 0.86), ch, sd, 7, 0.3, cap1=True)
    return p


# ------------------------------------------------------------------------------------------ hair, beards, hats
def scalp(name, body, y0f, y0b, grow, ch=HAIR, col=(1, 1, 1), sheen=0.15, seg=26, extra=None, front=0.75, weights=None):
    """Cap over the skull; the lower edge runs from y0f in front to y0b at the back."""
    p = Part(name)
    H = weights or {"head": 1.0}
    rows = 8
    rings = []
    for j in range(rows):
        t = j / (rows - 1)
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            d = min(a, 2 * math.pi - a)
            edge = lerp(y0f, y0b, smooth(front, front + 0.75, d))
            y = lerp(edge, 0.236, 1 - (1 - t) ** 1.35)
            g = (grow(a, t) if callable(grow) else grow) * (1.0 if t > 0 else 0.25)
            q = head_pt(min(y, 0.238), a, g, body, False)
            if t > 0.85:
                q.y += g * 0.8
            if extra:
                q = extra(q, a, t)
            s = 0.8 + 0.2 * ((k * 7) % 5) / 4
            ring.append(p.vert(q, H, tuple(c * s for c in col), ch, sheen))
        rings.append(ring)
    p.loft(rings, cap1=True)
    return p


def hair_short(b):
    return scalp("hair_short_" + b, b, 0.190, 0.056, lambda a, t: 0.007 + 0.011 * smooth(0.3, 1, t) + 0.003 * math.sin(a * 5 + t * 3), front=0.78,
                 extra=lambda q, a, t: q + Vector((0.004 * math.sin(a * 3), 0, 0.012 * t * (1 if math.cos(a) > 0.3 else 0))))


def hair_buzz(b):
    return scalp("hair_buzz_" + b, b, 0.195, 0.065, 0.004, col=(0.8, 0.8, 0.8), sheen=0.05)


def hair_bob(b):
    p = scalp("hair_bob_" + b, b, 0.190, 0.085, lambda a, t: 0.016 + 0.010 * t, front=0.62)
    rings = []
    for j in range(6):
        t = j / 5
        y = 0.10 - 0.125 * t
        ring = []
        for k in range(19):
            a = 0.85 + (2 * math.pi - 1.7) * k / 18
            q = head_pt(max(0.05, y), a, 0.020 + 0.012 * math.sin(math.pi * t), b, False)
            q.y = CHIN + y
            q.z = min(q.z, 0.035)
            ring.append(p.vert(q, {"head": 1.0 - 0.3 * t, "neck": 0.3 * t}, (0.9 - 0.15 * ((k * 5) % 3) / 2,) * 3, HAIR, 0.2))
        rings.append(ring)
    p.loft([r for r in rings[::-1]], closed=False)
    return p


def hair_pony(b):
    p = scalp("hair_pony_" + b, b, 0.186, 0.062, lambda a, t: 0.009 + 0.005 * t, front=0.7)
    pts = [Vector(v) for v in ((0, CHIN + 0.19, -0.10), (0, CHIN + 0.20, -0.135), (0, CHIN + 0.16, -0.165), (0, CHIN + 0.08, -0.17), (0, CHIN - 0.01, -0.16), (0, CHIN - 0.07, -0.15))]
    limb(p, pts, [0.018, 0.026, 0.036, 0.034, 0.026, 0.006], lambda q, i: {"head": 1.0 - 0.1 * i, "neck": 0.1 * i}, (0.85, 0.85, 0.85), HAIR, 1, 9, 0.2, cap1=True)
    return p


def hair_long(b):
    p = scalp("hair_long_" + b, b, 0.190, 0.085, lambda a, t: 0.014 + 0.010 * t, front=0.6)
    rings = []
    for j in range(8):
        t = j / 7
        y = 0.12 - 0.27 * t
        ring = []
        for k in range(19):
            a = 1.0 + (2 * math.pi - 2.0) * k / 18
            q = head_pt(max(0.06, y), a, 0.020 + 0.010 * t, b, False)
            q.y = CHIN + y
            q.x *= 1 + 0.15 * t
            q.z = min(q.z, 0.02) - 0.03 * t
            ring.append(p.vert(q, {"head": 1 - 0.75 * t, "chest": 0.6 * t, "neck": 0.15 * t}, (0.92 - 0.2 * ((k * 5) % 3) / 2,) * 3, HAIR, 0.2))
        rings.append(ring)
    p.loft(rings[::-1], closed=False)
    return p


def beard(b, name, grow, low, top, ch=HAIR, tone=(0.9, 0.9, 0.9)):
    p = Part(name + "_" + b)
    rings = []
    for j in range(5):
        t = j / 4
        ring = []
        for k in range(15):
            a = -1.35 + 2.7 * k / 14
            d = abs(a)
            y = lerp(low, lerp(top, 0.105, smooth(0.5, 1.3, d)), t)
            g = grow * math.sin(math.pi * (0.2 + 0.7 * (1 - t)))
            q = head_pt(max(0.0, y), a % (2 * math.pi), g + 0.002, b, False)
            q.y = CHIN + y
            ring.append(p.vert(q, {"head": 1.0}, tone, ch, 0.1))
        rings.append(ring)
    p.loft(rings, closed=False)
    for sx in (-1, 1) if ch == HAIR else ():
        box(p, (sx * 0.016, CHIN + 0.070, 0.092), (0.034, 0.010, 0.012), {"head": 1.0}, (0.85, 0.85, 0.85), HAIR, 0.1)
    return p


def beanie(b):
    p = scalp("hat_beanie_" + b, b, 0.168, 0.095, lambda a, t: 0.020 + 0.010 * t, PRI, (1, 1, 1), 0.0, 28, front=0.6)
    rings = []
    for j, (dy, g) in enumerate(((-0.005, 0.022), (0.0, 0.030), (0.030, 0.032), (0.038, 0.024))):
        ring = []
        for k in range(28):
            a = 2 * math.pi * k / 28
            d = min(a, 2 * math.pi - a)
            e = lerp(0.166, 0.092, smooth(0.6, 1.35, d))
            q = head_pt(e + dy, a, g, b, False)
            ring.append(p.vert(q, {"head": 1.0}, ((0.8, 0.8, 0.8) if k % 2 else (0.95, 0.95, 0.95)), SEC, 0.0))
        rings.append(ring)
    p.loft(rings)
    return p


def cap(b):
    p = scalp("hat_cap_" + b, b, 0.172, 0.120, lambda a, t: 0.016 + 0.012 * t, PRI, (1, 1, 1), 0.1, 24, front=0.6)
    rows = []
    for r in (0.0, 0.5, 1.0):
        row = []
        for k in range(11):
            a = -1.0 + 2.0 * k / 10
            q = head_pt(0.172, a % (2 * math.pi), 0.014, b, False)
            q.z += r * 0.075 * math.cos(a) ** 0.5
            q.x *= 1 - 0.08 * r
            q.y -= 0.016 * r * r + 0.010 * a * a
            row.append(p.vert(q, {"head": 1.0}, (0.8, 0.8, 0.8), SEC, 0.15))
        rows.append(row)
    p.loft(rows, closed=False)
    return p


def glasses(b):
    p = Part("glasses_" + b)
    H = {"head": 1.0}
    for sx in (-1, 1):
        x = sx * 0.031
        for dy in (-0.016, 0.016):
            box(p, (x, CHIN + 0.126 + dy, 0.094), (0.044, 0.004, 0.005), H, (0.9, 0.9, 0.9), PRI, 0.8)
        for dx in (-0.021, 0.021):
            box(p, (x + dx, CHIN + 0.126, 0.094), (0.004, 0.034, 0.005), H, (0.9, 0.9, 0.9), PRI, 0.8)
        box(p, (sx * 0.072, CHIN + 0.132, 0.045), (0.004, 0.005, 0.10), H, (0.9, 0.9, 0.9), PRI, 0.8)
    box(p, (0, CHIN + 0.130, 0.097), (0.02, 0.004, 0.005), H, (0.9, 0.9, 0.9), PRI, 0.8)
    return p


# ------------------------------------------------------------------------------------------ clothes
def sleeves(p, radii, col, ch, sheen=0.0, end=0.525, cuff=None, seg=11, heavy=0.12, bulge=0.0):
    ts = [-0.065, -0.02, 0.03, 0.10, 0.17, 0.235, 0.285, 0.335, 0.40, 0.46, end]
    for sd in (1, -1):
        pts = [S + DIR * t + (Vector((-0.02, -0.040, 0)) if t < -0.05 else (Vector((-0.006, -0.018, 0)) if t < 0 else (Vector((0, -0.006, 0)) if t < 0.05 else Vector()))) for t in ts]
        rad = []
        for i, t in enumerate(ts):
            r = lerp(radii[0], radii[1], min(1, max(0, t / 0.285))) if t < 0.285 else lerp(radii[1], radii[2], (t - 0.285) / (end - 0.285))
            if t < 0:
                r *= 0.62 if t < -0.05 else 0.90
            if bulge:
                r += bulge * (1 if i % 2 else -0.4)
            rad.append(r)
        limb(p, pts, rad, wt_arm, lambda i, g: tuple(v * (0.82 if i in (5, 7) else 1.0) for v in col), ch, sd, seg, sheen, heavy=heavy, cap0=True)
        if cuff:
            q = [S + DIR * t for t in (end - 0.035, end - 0.03, end + 0.012, end + 0.014)]
            limb(p, q, [radii[2] * 0.9, radii[2] + 0.005, radii[2] + 0.004, radii[2] * 0.8], wt_arm, (0.85,) * 3, cuff, sd, seg, sheen)


def collar(p, b, y0, y1, inflate, spread, col, ch, open_a, sheen=0.0, lean=0.0):
    rings = []
    for j in range(4):
        t = j / 3
        ring = []
        for k in range(21):
            a = open_a + (2 * math.pi - 2 * open_a) * k / 20
            w, zf, zb = table(TORSO[b], 1.475)
            x, z = ell(a, w * 0.92 + inflate + spread * t, zf * 0.95 + inflate + spread * t, zb - inflate - spread * t * 0.6, 2.1)
            y = lerp(y0, y1, t) + (0.02 * smooth(1.2, 2.8, min(a, 2 * math.pi - a)))
            ring.append(p.vert((x, y, z + lean * t), {"chest": 0.6, "neck": 0.4}, tuple(v * lerp(0.75, 1, t) for v in col), ch, sheen))
        rings.append(ring)
    p.loft(rings, closed=False)


YS = [0.96, 1.01, 1.06, 1.12, 1.18, 1.24, 1.30, 1.35, 1.395, 1.43, 1.457, 1.48]


def sweater(p, b, ch=SEC, inflate=0.008):
    torso(p, b, [0.92] + YS, inflate, lambda a, y: (1.0 - 0.15 * (int(a * 40) % 2) * 0.3,) * 3, ch, 26)
    rings = []
    for j, (y, r) in enumerate(((1.46, 0.074), (1.49, 0.062), (1.515, 0.060), (1.52, 0.056))):
        rings.append([p.vert((math.sin(a) * r, y, math.cos(a) * r * 1.05 - 0.010), {"chest": 0.5, "neck": 0.5}, (0.9,) * 3, ch) for a in [2 * math.pi * k / 18 for k in range(18)]])
    p.loft(rings)


def top_coat(b):
    """Kim's thin wool overcoat over a quarter-zip."""
    p = Part("top_coat_" + b)
    sweater(p, b)
    box(p, (0, 1.40, table(TORSO[b], 1.40)[1] + 0.006), (0.012, 0.12, 0.012), {"chest": 1.0}, (0.25, 0.25, 0.27), LIT, 0.6)
    ys = [0.50, 0.58, 0.66, 0.74, 0.82, 0.90] + YS[:-1]
    arc = lambda y: 0.16 + 0.42 * smooth(1.16, 1.42, y) + 0.05 * smooth(0.95, 0.55, y)
    fl = lambda y: 0.10 + 0.17 * smooth(0.95, 0.52, y) if y < 0.95 else 0.10 * smooth(1.25, 0.95, y)
    torso(p, b, ys + [1.475], lambda y: 0.024 if y > 0.95 else 0.026, lambda a, y: (lerp(0.72, 1.0, smooth(0.5, 0.75, y)) * (0.94 + 0.06 * math.sin(a * 9)),) * 3, PRI, 30, arc, 0.08, True, 2.5, fl,
          wave=lambda a, y: (0.010 * math.sin(a * 6) * smooth(0.95, 0.5, y),) * 2)
    sleeves(p, (0.076, 0.064, 0.056), (1, 1, 1), PRI, 0.08, cuff=PRI)
    collar(p, b, 1.455, 1.56, 0.020, 0.020, (1, 1, 1), PRI, 0.55, 0.08, -0.005)
    for sd in (1, -1):       # lapels, pockets
        zf = table(TORSO[b], 1.33)[1]
        pts = [(0.030, 1.20, zf + 0.030), (0.105, 1.33, zf + 0.016), (0.075, 1.45, 0.075), (0.045, 1.44, 0.092)]
        idx = [p.vert((x * sd, y, z), {"chest": 1.0}, (0.82,) * 3, PRI, 0.1) for x, y, z in pts]
        p.f.append(tuple(idx if sd > 0 else idx[::-1]))
        w = wt_skirt(Vector((0.1 * sd, 0.88, 0)))
        box(p, (0.112 * sd, 0.93, table(TORSO[b], 0.93)[1] + 0.028), (0.10, 0.030, 0.012), w, (0.8,) * 3, PRI, 0.08)
    for y in (1.02, 1.12):
        box(p, (0.045, y, table(TORSO[b], y)[1] + 0.034), (0.018, 0.018, 0.008), wt_torso(Vector((0, y, 0))), (0.5,) * 3, PRI, 0.5)
    return p


def top_puffer(b):
    p = Part("top_puffer_" + b)
    ys, infl = [], {}
    y = 0.90
    rows = 8
    for i in range(rows):
        for f, g in ((0.05, 0.022), (0.5, 0.056), (0.95, 0.024)):
            yy = 0.90 + (i + f) * (1.42 - 0.90) / rows
            ys.append(yy)
            infl[yy] = g
    for yy, g in ((1.44, 0.030), (1.465, 0.022), (1.48, 0.012)):
        ys.append(yy)
        infl[yy] = g
    torso(p, b, ys, lambda q: infl[q], lambda a, q: (0.62 if infl[q] < 0.03 else 1.0,) * 3, PRI, 26, 0.0, 0.45)
    sleeves(p, (0.082, 0.074, 0.062), (1, 1, 1), PRI, 0.45, cuff=SEC, bulge=0.007)
    collar(p, b, 1.45, 1.555, 0.022, 0.014, (1, 1, 1), PRI, 0.22, 0.45)
    box(p, (0, 1.17, 0), (0.016, 0.001, 0.001), {"spine": 1.0}, (0.2,) * 3, LIT)
    for i in range(9):
        yy = 0.92 + i * 0.058
        w, zf, _ = table(TORSO[b], yy)
        hf = table(HEAVY, yy)[1]
        j = len(p.v)
        box(p, (0, yy, zf + 0.050), (0.020, 0.060, 0.014), wt_torso(Vector((0, yy, 0))), (0.22, 0.22, 0.23), LIT, 0.6)
        for q in range(j, j + 8):
            p.hv[q] = p.hv[q] + Vector((0, 0, hf))
    return p


def top_hoodie(b):
    p = Part("top_hoodie_" + b)
    torso(p, b, [0.90, 0.93, 0.95] + YS, lambda y: 0.012 if y < 0.94 else 0.026, lambda a, y: (0.8 if y < 0.94 else 1.0 - 0.06 * math.sin(y * 70),) * 3, PRI, 26)
    sleeves(p, (0.074, 0.064, 0.052), (1, 1, 1), PRI, 0.0, cuff=PRI)
    rings = []      # hood lying on the back
    for j in range(5):
        t = j / 4
        ring = []
        for k in range(17):
            a = 0.7 + (2 * math.pi - 1.4) * k / 16
            d = min(a, 2 * math.pi - a)
            r = 0.085 + 0.045 * math.sin(math.pi * t) * smooth(0.6, 2.4, d)
            ring.append(p.vert((math.sin(a) * r * 1.15, 1.455 + 0.075 * t + 0.01 * d, math.cos(a) * r - 0.018 - 0.045 * smooth(1.6, 3.1, d) * (1 - t * 0.4)), {"chest": 0.75, "neck": 0.25}, (0.9 - 0.2 * (t > 0.7),) * 3, PRI))
        rings.append(ring)
    p.loft(rings, closed=False)
    zf = table(TORSO[b], 1.0)[1]
    box(p, (0, 1.02, zf + 0.026), (0.20, 0.11, 0.02), {"hips": 0.5, "spine": 0.5}, (0.85,) * 3, PRI)
    for sd in (1, -1):
        box(p, (0.028 * sd, 1.36, table(TORSO[b], 1.36)[1] + 0.032), (0.006, 0.13, 0.006), {"chest": 1.0}, (1, 1, 1), SEC)
    return p


def top_vest(b):
    """Padded vest over a sweater."""
    p = Part("top_vest_" + b)
    sweater(p, b)
    sleeves(p, (0.066, 0.057, 0.047), (1, 1, 1), SEC, 0.0, cuff=SEC)
    ys, infl = [], {}
    for i in range(7):
        for f, g in ((0.05, 0.020), (0.5, 0.044), (0.95, 0.022)):
            yy = 0.92 + (i + f) * 0.49 / 7
            ys.append(yy)
            infl[yy] = g
    ys.append(1.44)
    infl[1.44] = 0.018
    torso(p, b, ys, lambda q: infl[q], lambda a, q: (0.66 if infl[q] < 0.025 else 1.0,) * 3, PRI, 28, lambda y: 0.10 + 0.25 * smooth(1.25, 1.44, y), 0.35)
    collar(p, b, 1.44, 1.53, 0.016, 0.014, (1, 1, 1), PRI, 0.45, 0.35)
    return p


def top_work(b):
    """Short work jacket with a reflective band."""
    p = Part("top_work_" + b)

    def ch(a, y):
        return ACC if 1.11 < y < 1.15 else PRI
    ys = [0.90, 0.94, 0.99, 1.04, 1.085, 1.112, 1.148, 1.175] + YS[5:]
    torso(p, b, ys, lambda y: 0.018 if y < 0.92 else 0.030, lambda a, y: (0.85 if y < 0.95 else 1.0,) * 3, ch, 26, 0.0, 0.2)
    sleeves(p, (0.076, 0.066, 0.055), (1, 1, 1), PRI, 0.2, cuff=SEC)
    collar(p, b, 1.45, 1.525, 0.018, 0.016, (0.9, 0.9, 0.9), SEC, 0.35, 0.2)
    zf = table(TORSO[b], 1.15)[1]
    box(p, (0, 1.20, zf + 0.034), (0.014, 0.44, 0.012), {"spine": 0.4, "chest": 0.6}, (0.2,) * 3, LIT, 0.5)
    for sd in (1, -1):
        box(p, (0.085 * sd, 1.30, table(TORSO[b], 1.30)[1] + 0.028), (0.085, 0.09, 0.014), {"chest": 1.0}, (0.85,) * 3, PRI, 0.2)
    return p


def legs(p, b, radii, col, ch, sheen=0.0, cuff=None, wide=0.0, hem=0.075):
    w0, zf, zb = table(TORSO[b], 0.90)
    torso(p, b, [0.865, 0.90, 0.95, 1.0, 1.04], 0.006, (0.95,) * 3, ch, 22, sheen=sheen)
    ys = [0.935, 0.88, 0.80, 0.70, 0.60, 0.545, 0.51, 0.475, 0.40, 0.30, 0.20, 0.13, hem]
    for sd in (1, -1):
        pts, rad = [], []
        for y in ys:
            t = (0.93 - y) / 0.845
            x = lerp(0.088, 0.103, t)
            z = lerp(-0.004, -0.016, t) + 0.018 * math.exp(-((y - 0.53) / 0.12) ** 2) - 0.012 * math.exp(-((y - 0.33) / 0.1) ** 2)
            pts.append(Vector((x, y, z)))
            r = table([(0.0, radii[2]), (0.50, radii[1]), (0.93, radii[0])], y)[0]
            rad.append((min(r, 0.084) if y > 0.8 else r, r * (1.18 if y > 0.75 else 1.05)))
        limb(p, pts, rad, wt_leg, lambda i, g: tuple(v * (0.62 if i >= 11 else (0.85 if i in (5, 7) else 1.0)) for v in col), ch, sd, 12, sheen, heavy=0.16)
        if cuff is not None:
            q = [Vector((0.103, y, -0.016)) for y in (hem + 0.05, hem + 0.045, hem - 0.005, hem - 0.01)]
            limb(p, q, [radii[2] * 0.95, radii[2] * 0.98, radii[2] * 0.82, radii[2] * 0.7], wt_leg, (0.8,) * 3, cuff, sd, 12)


def bottom_chinos(b):
    p = Part("bottom_chinos_" + b)
    legs(p, b, (0.086, 0.064, 0.056) if b == "m" else (0.088, 0.060, 0.050), (1, 1, 1), PRI)
    box(p, (0, 1.015, table(TORSO[b], 1.015)[1] + 0.010), (0.04, 0.03, 0.012), {"hips": 1.0}, (0.5, 0.48, 0.42), LIT, 0.7)
    return p


def bottom_joggers(b):
    p = Part("bottom_joggers_" + b)
    legs(p, b, (0.092, 0.074, 0.066), (1, 1, 1), PRI, cuff=PRI, hem=0.095)
    return p


def bottom_cargo(b):
    p = Part("bottom_cargo_" + b)
    legs(p, b, (0.092, 0.074, 0.068), (1, 1, 1), PRI, 0.1)
    for sd in (1, -1):
        box(p, (0.175 * sd, 0.66, 0.0), (0.028, 0.17, 0.13), {"thigh." + ("L" if sd > 0 else "R"): 1.0}, (0.85,) * 3, PRI, 0.1)
    return p


def bottom_skirt(b):
    p = Part("bottom_skirt_" + b)
    legs(p, b, (0.080, 0.054, 0.044), (0.9,) * 3, SEC, 0.15)
    torso(p, b, [0.50, 0.58, 0.66, 0.74, 0.82, 0.90, 0.97, 1.04], 0.014, lambda a, y: (0.85 + 0.15 * math.sin(a * 10),) * 3, PRI, 28, skirt=True, flare=lambda y: 0.22 * smooth(0.95, 0.5, y),
          wave=lambda a, y: (0.012 * math.sin(a * 8) * smooth(0.95, 0.5, y),) * 2)
    return p


def shoe(name, b, top, ch, sole, height, chunky=0.0):
    p = Part(name + "_" + b)

    def wf(q, i):
        s = smooth(0.09, 0.16, q.y)
        return {"foot.L": 1 - s, "shin.L": s}
    k = 0.92 if b == "f" else 1.0
    for sd in (1, -1):
        prof = [(-0.075, 0.026, 0.055), (-0.068, 0.036, 0.085), (-0.030, 0.042, 0.095), (0.020, 0.044, 0.085), (0.065, 0.048, 0.066), (0.110, 0.049, 0.055), (0.145, 0.040, 0.045), (0.163, 0.020, 0.032)]
        rings = []
        for z, w, h in prof:
            ring = []
            for g in range(12):
                a = 2 * math.pi * g / 12
                x = math.cos(a) * (w + chunky) * k
                y = math.sin(a)
                yy = 0.018 + (h * (0.5 + 0.5 * y) if y > -0.4 else 0.0) * (1.0 if y > 0 else 0.6)
                sole_v = y < -0.2
                q = Vector((0.105 + x + 0.004 * (z > 0.05), max(0.0, yy - (0.018 if sole_v else 0)), z * k - 0.006))
                f = {"foot.L": 1.0}
                if sd < 0:
                    q.x = -q.x
                    f = {"foot.R": 1.0}
                ring.append(p.vert(q, f, (0.9, 0.88, 0.85) if not sole_v else (0.75,) * 3, SEC if sole_v else ch, 0.35))
            rings.append(ring if sd > 0 else ring[::-1])
        c = sum((p.v[i] for i in rings[0]), Vector()) / 12
        e1, e2 = p.v[rings[0][1]] - p.v[rings[0][0]], p.v[rings[1][0]] - p.v[rings[0][0]]
        if e1.cross(e2).dot(p.v[rings[0][0]] - c) < 0:
            rings = [r[::-1] for r in rings]
        p.loft(rings, cap0=True, cap1=True)
        pts = [Vector((0.103, y, -0.020)) for y in (0.06, 0.09, top)]
        limb(p, pts, [0.046, 0.047, 0.050 + chunky], wf, (0.8,) * 3, ch, sd, 10, 0.35)
        if sole == "stripe":
            box(p, (0.150 * sd * (0.98), 0.055, 0.03), (0.006, 0.030, 0.05), {"foot." + ("L" if sd > 0 else "R"): 1.0}, (1, 1, 1), ACC, 0.3)
    return p


# ------------------------------------------------------------------------------------------ accessories
def lanyard(b):
    p = Part("acc_lanyard_" + b)
    z = lambda y: table(TORSO[b], y)[1] + 0.016
    for sd in (1, -1):
        pts = [(0.060, 1.475, 0.030), (0.052, 1.42, z(1.42)), (0.030, 1.33, z(1.33)), (0.006, 1.24, z(1.24) + 0.004)]
        for (x0, y0, z0), (x1, y1, z1) in zip(pts, pts[1:]):
            idx = [p.vert((sd * (x + o), y, q), {"chest": 1.0}, (1, 1, 1), PRI, 0.2) for x, y, q, o in ((x0, y0, z0, -0.006), (x0, y0, z0, 0.006), (x1, y1, z1, 0.006), (x1, y1, z1, -0.006))]
            p.f.append(tuple(idx if sd < 0 else idx[::-1]))
    box(p, (0, 1.195, z(1.20) + 0.008), (0.058, 0.082, 0.006), {"chest": 0.7, "spine": 0.3}, (0.75, 0.76, 0.76), LIT, 0.6)
    box(p, (0, 1.208, z(1.20) + 0.012), (0.026, 0.032, 0.004), {"chest": 0.7, "spine": 0.3}, (0.25, 0.18, 0.14), LIT, 0.5)
    box(p, (0, 1.172, z(1.20) + 0.012), (0.044, 0.010, 0.004), {"chest": 0.7, "spine": 0.3}, (1, 1, 1), PRI, 0.5)
    return p


def scarf(b):
    p = Part("acc_scarf_" + b)
    for ty, off in ((1.475, 0.0), (1.515, 0.006)):
        rings = []
        for k in range(18):
            a = 2 * math.pi * k / 18
            c = Vector((math.sin(a) * (0.078 - off), ty + 0.010 * math.cos(a * 2), math.cos(a) * (0.082 - off) - 0.012))
            ring = [p.vert(c + Vector((math.sin(a) * math.cos(g), 0, math.cos(a) * math.cos(g))) * 0.024 + Vector((0, math.sin(g) * 0.028, 0)), {"chest": 0.4, "neck": 0.6}, (0.85 + 0.15 * (k % 2),) * 3, PRI) for g in [2 * math.pi * j / 7 for j in range(7)]]
            rings.append(ring)
        rings.append(rings[0])
        p.loft([r[::-1] for r in rings])
    limb(p, [Vector((0.045, y, table(TORSO[b], max(1.1, y))[1] + 0.045)) for y in (1.47, 1.38, 1.28, 1.18, 1.14)], [(0.030, 0.012), (0.038, 0.013), (0.038, 0.013), (0.040, 0.012), (0.036, 0.004)], lambda q, i: {"chest": 1.0} if q.y > 1.25 else {"spine": 0.5, "chest": 0.5}, (0.9,) * 3, PRI, 1, 8, cap1=True)
    return p


def backpack(b):
    p = Part("acc_backpack_" + b)
    C = {"chest": 1.0}
    zb = table(TORSO[b], 1.25)[2]
    rings = []
    for y, w, d in ((1.00, 0.10, 0.04), (1.01, 0.135, 0.07), (1.10, 0.15, 0.085), (1.25, 0.15, 0.08), (1.36, 0.135, 0.065), (1.40, 0.09, 0.04)):
        rings.append([p.vert((math.copysign(abs(math.sin(a)) ** 0.6, math.sin(a)) * w, y, zb - 0.05 - d + math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a)) * d), C, (0.9,) * 3, PRI, 0.2) for a in [2 * math.pi * k / 14 for k in range(14)]])
    p.loft(rings, cap0=True, cap1=True)
    box(p, (0, 1.13, zb - 0.225), (0.20, 0.14, 0.03), C, (0.8,) * 3, PRI, 0.2)
    for sd in (1, -1):
        for y in (1.42, 1.36, 1.30, 1.24, 1.18):
            w, zf, _ = table(TORSO[b], y)
            box(p, (0.095 * sd, y, zf + 0.040 - 0.01 * (y > 1.4)), (0.034, 0.062, 0.012), {"chest": 1.0}, (0.8,) * 3, SEC, 0.2)
    return p


def all_parts(b):
    out = [head(b), hands(b), hands(b, True), hair_short(b), hair_buzz(b), hair_bob(b), hair_pony(b), hair_long(b), beanie(b), cap(b), glasses(b),
           top_coat(b), top_puffer(b), top_hoodie(b), top_vest(b), top_work(b), bottom_chinos(b), bottom_joggers(b), bottom_cargo(b),
           shoe("shoes_sneakers", b, 0.105, PRI, "stripe", 0.1), shoe("shoes_boots", b, 0.20, PRI, "", 0.2, 0.004), lanyard(b), scarf(b), backpack(b)]
    if b == "m":
        out += [beard(b, "beard_stubble", 0.001, 0.004, 0.044, SKIN, (0.62, 0.58, 0.57)), beard(b, "beard_full", 0.022, -0.012, 0.064)]
    else:
        out += [bottom_skirt(b)]
    return out
