"""Concrete estate kit (Phase 3.0b step F). Parts: wall and window bays, loggia balconies, stair bays with
entrances, gables, roof edge, roof clutter. build_estate.py puts them together from the district JSON.

Godot local space: x right, y up, z towards the front. Vertex colour: rgb = tint with baked shade,
a = panel id (concrete) or window data (see estate_window.gdshader). Faces are flat shaded; visible
edges are chamfered."""
import bpy, math, os, random
import unfight

MODELS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "models")
H = 2.8                                   # storey height, as BuildingAssembler.STOREY_H
CON, PAINT, WIN, GLOW = "EST_concrete", "EST_painted", "EST_window", "EST_interior"
LOGGIA, OUT, STAIR_OUT = 0.85, 0.75, 0.32  # recess, balcony overhang, stair bay projection
RAIL = (0.075, 0.08, 0.085)
STEEL, DARK, FLASH = (0.16, 0.165, 0.17), (0.035, 0.037, 0.04), (0.055, 0.058, 0.062)


class Part:
    """One output object: faces per material with colours and, for windows, uvs."""

    def __init__(self, name):
        self.name, self.faces = name, {}

    def poly(self, mat, pts, cols, uv=None, uv2=None):
        self.faces.setdefault(mat, []).append((pts, cols, uv, uv2))

    def to_object(self):
        verts, faces, cols, uv1, uv2, mi = [], [], [], [], [], []
        mats = list(self.faces)
        for m, name in enumerate(mats):
            for pts, c, a, b in self.faces[name]:
                i = len(verts)
                verts += [(p[0], -p[2], p[1]) for p in pts]
                faces.append(tuple(range(i, i + len(pts))))
                c = c if isinstance(c, list) else [c] * len(pts)
                cols += [x if len(x) == 4 else (*x, 1.0) for x in c]
                uv1 += [(p[0], 1 - p[1]) for p in a] if a else [(0, 0)] * len(pts)
                uv2 += [(b[0], 1 - b[1])] * len(pts) if b else [(0, 0)] * len(pts)
                mi.append(m)
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(verts, [], faces)
        for name in mats:
            me.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
        me.polygons.foreach_set("material_index", mi)
        me.polygons.foreach_set("use_smooth", [False] * len(faces))
        ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'CORNER')
        ca.data.foreach_set("color", [v for c in cols for v in c])
        for nm, data in (("UVMap", uv1), ("UV2", uv2)):
            me.uv_layers.new(name=nm).data.foreach_set("uv", [v for c in data for v in c])
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.calc_loop_triangles()
        return ob, len(me.loop_triangles), len(mats)


class Face:
    """A wall plane. u runs right seen from outside, y up, o outwards."""

    def __init__(self, n, dist):
        self.n, self.dist = n, dist
        self.r = (n[2], 0, -n[0])

    def p(self, u, y, o=0.0):
        o += self.dist
        return (self.r[0] * u + self.n[0] * o, y, self.r[2] * u + self.n[2] * o)


def sh(c, k, a=None):
    c = tuple(v * k for v in c[:3]) + tuple(c[3:])
    return c if a is None else (*c[:3], a)


def rect(part, mat, f, u0, u1, y0, y1, o, col):
    """Flat wall piece; col may be 4 colours (lower left, lower right, upper right, upper left)."""
    if u1 - u0 > 1e-4 and y1 - y0 > 1e-4:
        part.poly(mat, [f.p(u0, y0, o), f.p(u1, y0, o), f.p(u1, y1, o), f.p(u0, y1, o)], col)


def level(part, mat, f, u0, u1, o0, o1, y, col, up=True):
    pts = [f.p(u0, y, o1), f.p(u1, y, o1), f.p(u1, y, o0), f.p(u0, y, o0)]
    part.poly(mat, pts if up else pts[::-1], col)


def side(part, mat, f, u, y0, y1, o0, o1, col, right=True):
    """Wall across the face at u, seen from +u when right."""
    pts = [f.p(u, y0, o1), f.p(u, y0, o0), f.p(u, y1, o0), f.p(u, y1, o1)]
    part.poly(mat, pts if right else pts[::-1], col)


def box(part, mat, f, u0, u1, y0, y1, o0, o1, col, ch=0.0, skip=()):
    """Box in face space. ch = chamfer of the outer, upper and side edges. skip: any of 'back','bottom'."""
    if ch <= 0:
        rect(part, mat, f, u0, u1, y0, y1, o1, col)
        side(part, mat, f, u1, y0, y1, o0, o1, col, True)
        side(part, mat, f, u0, y0, y1, o0, o1, col, False)
        level(part, mat, f, u0, u1, o0, o1, y1, col, True)
        if 'bottom' not in skip:
            level(part, mat, f, u0, u1, o0, o1, y0, sh(col, 0.7), False)
        if 'back' not in skip:
            part.poly(mat, [f.p(u1, y0, o0), f.p(u0, y0, o0), f.p(u0, y1, o0), f.p(u1, y1, o0)], col)
        return
    c = ch
    rect(part, mat, f, u0 + c, u1 - c, y0 + c, y1 - c, o1, col)
    if 'back' not in skip:
        part.poly(mat, [f.p(u1 - c, y0 + c, o0), f.p(u0 + c, y0 + c, o0), f.p(u0 + c, y1 - c, o0), f.p(u1 - c, y1 - c, o0)], col)
    side(part, mat, f, u1, y0 + c, y1 - c, o0 + c, o1 - c, col, True)
    side(part, mat, f, u0, y0 + c, y1 - c, o0 + c, o1 - c, col, False)
    level(part, mat, f, u0 + c, u1 - c, o0 + c, o1 - c, y1, col, True)
    level(part, mat, f, u0 + c, u1 - c, o0 + c, o1 - c, y0, sh(col, 0.7), False)
    for (o, oi), s in (((o1, o1 - c), 1), ((o0, o0 + c), -1)):
        if s < 0 and 'back' in skip:
            continue
        E = [([(u0 + c, y1 - c, o), (u1 - c, y1 - c, o), (u1 - c, y1, oi), (u0 + c, y1, oi)], 1),
             ([(u0 + c, y0, oi), (u1 - c, y0, oi), (u1 - c, y0 + c, o), (u0 + c, y0 + c, o)], 1),
             ([(u1 - c, y0 + c, o), (u1, y0 + c, oi), (u1, y1 - c, oi), (u1 - c, y1 - c, o)], 1),
             ([(u0, y0 + c, oi), (u0 + c, y0 + c, o), (u0 + c, y1 - c, o), (u0, y1 - c, oi)], 1)]
        for q, _ in E:
            pts = [f.p(*v) for v in q]
            part.poly(mat, pts if s > 0 else pts[::-1], col)
        for u, ui, w in ((u0, u0 + c, -1), (u1, u1 - c, 1)):       # corner triangles
            for y, yi, v in ((y0, y0 + c, -1), (y1, y1 - c, 1)):
                t = [f.p(ui, yi, o), f.p(u, yi, oi), f.p(ui, y, oi)]
                part.poly(mat, t if s * w * v > 0 else t[::-1], col)
    for u, ui, w in ((u0, u0 + c, -1), (u1, u1 - c, 1)):           # edges along o
        for y, yi, v in ((y0, y0 + c, -1), (y1, y1 - c, 1)):
            q = [f.p(u, yi, o1 - c), f.p(u, yi, o0 + c), f.p(ui, y, o0 + c), f.p(ui, y, o1 - c)]
            part.poly(mat, q if w * v > 0 else q[::-1], sh(col, 0.9) if v < 0 else col)


def tube(part, mat, pts, r, col, n=5):
    """n-gon tube through points in world space."""
    import mathutils
    P = [mathutils.Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(P):
        t = (P[min(len(P) - 1, i + 1)] - P[max(0, i - 1)]).normalized()
        ref = mathutils.Vector((0, 1, 0)) if abs(t.y) < 0.9 else mathutils.Vector((1, 0, 0))
        a = (ref - t * ref.dot(t)).normalized()
        b = t.cross(a)
        rings.append([tuple(p + (a * math.cos(6.28318 * k / n) + b * math.sin(6.28318 * k / n)) * r) for k in range(n)])
    for A, B in zip(rings, rings[1:]):
        for k in range(n):
            part.poly(mat, [A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]], col)
    part.poly(mat, rings[-1], col)


def pane(part, f, uc, y0, w, h, o, lit, ra, rb):
    part.poly(WIN, [f.p(uc - w / 2, y0, o), f.p(uc + w / 2, y0, o), f.p(uc + w / 2, y0 + h, o), f.p(uc - w / 2, y0 + h, o)],
              (ra, 1.0 if lit else 0.0, rb, 0.0), [(0, 1), (1, 1), (1, 0), (0, 0)], (w, h))


def holed(part, f, u0, u1, y0, y1, o, hole, col, depth=0.14):
    """Wall piece with one opening (u centre, y0, width, height), its reveals and a metal sill."""
    uc, wy, w, h = hole
    a, b, t = uc - w / 2, uc + w / 2, wy + h
    rect(part, CON, f, u0, a, y0, y1, o, col)
    rect(part, CON, f, b, u1, y0, y1, o, col)
    rect(part, CON, f, a, b, y0, wy, o, col)
    rect(part, CON, f, a, b, t, y1, o, col)
    side(part, CON, f, a, wy, t, o - depth, o, sh(col, 0.75), True)
    side(part, CON, f, b, wy, t, o - depth, o, sh(col, 0.75), False)
    level(part, CON, f, a, b, o - depth, o, t, sh(col, 0.5), False)
    box(part, PAINT, f, a - 0.04, b + 0.04, wy - 0.045, wy, o - depth, o + 0.05, STEEL, 0, ('back',))


class Block:
    """A slab or point block. spec = the building's district JSON entry."""

    def __init__(self, spec):
        self.s = spec
        self.W, self.D, self.floors = float(spec["width"]), float(spec["depth"]), int(spec["floors"])
        self.top = self.floors * H
        self.rng = random.Random(spec["id"])
        self.g, self.up = Part("Ground"), Part("Upper")
        self.front = Face((0, 0, 1), self.D / 2)
        self.back = Face((0, 0, -1), self.D / 2)
        self.right = Face((1, 0, 0), self.W / 2)
        self.left = Face((-1, 0, 0), self.W / 2)
        self.pid = 0
        self.lights = []

    def panel(self, k=1.0):
        """Colour of a new cast panel: slightly different shade, own patch of the concrete texture."""
        self.pid = (self.pid * 7 + 5) % 31
        t = k * self.rng.uniform(0.93, 1.05)
        return (t, t * self.rng.uniform(0.985, 1.0), t * self.rng.uniform(0.96, 1.0), (self.pid + 0.5) / 32)

    def bays(self, pattern, width):
        """pattern: letters with standard widths, scaled to fit, or a list of (letter, metres)."""
        w = {"W": 3.1, "B": 4.6, "S": 2.6, "w": 2.4}
        items = pattern if isinstance(pattern, list) else [(c, w[c]) for c in pattern]
        k = width / sum(x for _, x in items)
        u, out = -width / 2, []
        for c, x in items:
            out.append((c, u, u + x * k))
            u += x * k
        return out

    def open_ground(self, f, u0, u1):
        """True where the game builds the ground floor itself (laundry room in the +X half)."""
        x = f.p((u0 + u1) / 2, 0)[0]
        return self.s.get("has_laundry", False) and x > 0

    def groove(self, f, u, y0, y1, o=0.0):
        """Dark vertical joint between panels, as a thin strip on the wall."""
        part = self.g if y1 <= H + 0.01 else self.up
        rect(part, PAINT, f, u - 0.014, u + 0.014, y0, y1, o + 0.004, DARK)

    def flat_window(self, part, f, uc, y, w, h, o):
        r = self.rng
        lit = r.random() < 0.36
        ra, rb = r.random(), r.random()
        pane(part, f, uc, y, w, h, o, lit, ra, rb)
        if lit and ra <= 0.88:
            x = r.random()
            if x < 0.16:
                self.star(part, f, uc + r.uniform(-0.2, 0.2) * w, y + h * 0.66, o + 0.05, 0.24)
            elif x < 0.36:
                for i in range(7):      # electric advent candlestick
                    dx = (i - 3) * 0.075
                    cy = y + 0.12 + (3 - abs(i - 3)) * 0.07
                    rect(part, GLOW, f, uc + dx - 0.018, uc + dx + 0.018, cy, cy + 0.07, o + 0.05, (1.0, 0.72, 0.38))

    def star(self, part, f, u, y, o, r):
        pts = []
        for i in range(14):
            a = math.pi * i / 7
            k = r if i % 2 == 0 else r * 0.42
            pts.append((u + math.sin(a) * k, y + math.cos(a) * k))
        for i in range(14):
            a, b = pts[i], pts[(i + 1) % 14]
            c = (0.85, 0.34, 0.10) if i % 2 else (0.6, 0.22, 0.06)
            part.poly(GLOW, [f.p(u, y, o + 0.02), f.p(b[0], b[1], o), f.p(a[0], a[1], o)], c)

    # --- bays -------------------------------------------------------------------------------
    def window_bay(self, f, u0, u1, s, w=1.9):
        part = self.g if s == 0 else self.up
        y, uc = s * H, (u0 + u1) / 2
        col = self.panel()
        if s == 0:
            rect(part, CON, f, u0, u1, 0, H, 0, col)
            for du in (-0.5, 0.5):     # cellar vents
                rect(part, PAINT, f, uc + du - 0.22, uc + du + 0.22, 0.58, 0.82, 0.012, DARK)
        else:
            ww = min(w, u1 - u0 - 0.7)
            holed(part, f, u0, u1, y, y + H, 0, (uc, y + 0.92, ww, 1.38), col)
            self.flat_window(part, f, uc, y + 0.92, ww, 1.38, -0.14)

    def balcony_bay(self, f, u0, u1, s):
        y, uc, r = s * H, (u0 + u1) / 2, self.rng
        if s == 0:
            holed(self.g, f, u0, u1, 0, H, 0, (uc, 1.1, 2.0, 1.2), self.panel())
            self.flat_window(self.g, f, uc, 1.1, 2.0, 1.2, -0.14)
            return
        p = self.up
        warm = self.render
        c = self.panel()
        wall = [sh(warm, 0.62, c[3]), sh(warm, 0.62, c[3]), sh(warm, 0.34, c[3]), sh(warm, 0.34, c[3])]
        rect(p, CON, f, u0, u1, y, y + H, -LOGGIA, wall)
        for u, rt in ((u0, True), (u1, False)):
            front, deep = sh(c, 0.85), sh(c, 0.42)
            side(p, CON, f, u, y, y + H, -LOGGIA, 0, [front, deep, deep, front] if rt else [front, deep, deep, front][::1], rt)
        # window and balcony door
        flip = -1 if r.random() < 0.5 else 1
        lit = r.random() < 0.42
        ra, rb = r.random(), r.random()
        pane(p, f, uc + flip * 0.45, y + 0.88, 2.0, 1.32, -LOGGIA + 0.03, lit, ra, rb)
        pane(p, f, uc - flip * 1.1, y + 0.06, 0.86, 2.14, -LOGGIA + 0.03, lit, 0.3, 0.8 if rb > 0.4 else 0.5)
        if lit and r.random() < 0.22:
            self.star(p, f, uc + flip * 0.45, y + 1.75, -LOGGIA + 0.1, 0.26)
        # slab, parapet, rail
        box(p, CON, f, u0, u1, y - 0.17, y, -LOGGIA, OUT, sh(c, 0.92), 0, ('back',))
        pc = self.panel(1.06)
        pc = (pc[0] * self.balcony[0], pc[1] * self.balcony[1], pc[2] * self.balcony[2], pc[3])
        box(p, CON, f, u0 + 0.02, u1 - 0.02, y - 0.24, y + 0.78, OUT - 0.02, OUT + 0.09, pc, 0.025)
        for a, b in ((u0 + 0.02, u0 + 0.10), (u1 - 0.10, u1 - 0.02)):
            box(p, CON, f, a, b, y, y + 0.78, 0, OUT - 0.02, sh(pc, 0.85), 0, ('back', 'bottom'))
        rail = [f.p(u0 + 0.06, y + 0.98, 0.02), f.p(u0 + 0.06, y + 0.98, OUT + 0.03), f.p(u1 - 0.06, y + 0.98, OUT + 0.03), f.p(u1 - 0.06, y + 0.98, 0.02)]
        for a, b in zip(rail, rail[1:]):
            tube(p, PAINT, [a, b], 0.022, RAIL, 4)
        for k in range(5):
            u = u0 + 0.06 + (u1 - u0 - 0.12) * k / 4
            box(p, PAINT, f, u - 0.015, u + 0.015, y + 0.76, y + 0.97, OUT + 0.015, OUT + 0.045, STEEL, 0, ('bottom',))
        # drain spout: the rust shader streak starts here
        tube(p, PAINT, [f.p(u0 + 0.5, y - 0.12, OUT), f.p(u0 + 0.5, y - 0.16, OUT + 0.26)], 0.03, STEEL, 5)
        self.clutter(p, f, u0 + 0.2, u1 - 0.2, y, s)

    def clutter(self, p, f, u0, u1, y, s):
        r = self.rng
        span = u1 - u0
        for _ in range(r.choice((0, 1, 1, 2, 3))):
            u = u0 + r.uniform(0.1, 0.9) * span
            kind = r.choice(("box", "chair", "plant", "cloth", "cloth", "screen"))
            if kind == "box":
                box(p, PAINT, f, u - 0.3, u + 0.3, y, y + r.uniform(0.35, 0.9), 0.0, 0.5, r.choice(((0.22, 0.15, 0.08), (0.10, 0.12, 0.14), (0.05, 0.10, 0.17))), 0, ('bottom',))
            elif kind == "chair":
                w = r.choice(((0.36, 0.36, 0.34, 0.0), (0.05, 0.12, 0.06, 0.0), (0.10, 0.10, 0.11, 0.0)))
                box(p, PAINT, f, u - 0.24, u + 0.24, y + 0.40, y + 0.44, 0.0, 0.46, w, 0)
                box(p, PAINT, f, u - 0.24, u + 0.24, y + 0.44, y + 0.85, 0.0, 0.05, w, 0, ('bottom',))
            elif kind == "plant":
                box(p, PAINT, f, u - 0.35, u + 0.35, y + 0.80, y + 0.97, OUT - 0.2, OUT - 0.03, (0.20, 0.09, 0.05), 0)
                for k in range(5):
                    a = u - 0.3 + 0.15 * k
                    p.poly(PAINT, [f.p(a - 0.09, y + 0.96, OUT - 0.12), f.p(a + 0.09, y + 0.96, OUT - 0.08), f.p(a + r.uniform(-.1, .1), y + r.uniform(1.12, 1.3), OUT - 0.1)], (0.07, 0.06, 0.03))
            elif kind == "cloth":       # duvet or towel over the rail
                w, h2 = r.uniform(0.5, 1.1), r.uniform(0.35, 0.6)
                c = r.choice(((0.24, 0.05, 0.04, 0.0), (0.30, 0.28, 0.25, 0.0), (0.06, 0.13, 0.22, 0.0), (0.26, 0.19, 0.08, 0.0)))
                rect(p, PAINT, f, u - w / 2, u + w / 2, y + 1.0 - h2, y + 1.01, OUT + 0.115, [sh(c, 0.8), sh(c, 0.7), c, c])
                level(p, PAINT, f, u - w / 2, u + w / 2, OUT - 0.02, OUT + 0.115, y + 1.01, c)
            elif kind == "screen":      # privacy cloth inside the rail
                c = r.choice(((0.10, 0.13, 0.10, 0.0), (0.30, 0.28, 0.24, 0.0), (0.08, 0.10, 0.15, 0.0)))
                rect(p, PAINT, f, u0, u0 + span * 0.5, y + 0.78, y + 0.97, OUT + 0.0, c)
        if r.random() < 0.24:
            self.dish(p, f, r.choice((u0 + 0.05, u1 - 0.05)), y + 1.05, OUT + 0.2)

    def dish(self, p, f, u, y, o, r=0.42):
        tube(p, PAINT, [f.p(u, y - 0.45, OUT), f.p(u, y, OUT), f.p(u, y, o)], 0.022, STEEL, 4)
        n = 12
        tilt, yaw = 0.35, self.rng.uniform(-0.5, 0.5)
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            du, dy = math.cos(a) * r, math.sin(a) * r
            ring.append(f.p(u + du * math.cos(yaw), y + dy * math.cos(tilt), o + 0.12 + du * math.sin(yaw) - dy * math.sin(tilt)))
        mid = f.p(u, y, o)
        for k in range(n):
            p.poly(PAINT, [mid, ring[k], ring[(k + 1) % n]], (0.34, 0.335, 0.32, 0.0))
        tube(p, PAINT, [f.p(u, y - r * 0.9, o + 0.2), f.p(u, y - 0.02, o + 0.5)], 0.014, STEEL, 3)

    def stair_bay(self, f, u0, u1, s):
        y, uc = s * H, (u0 + u1) / 2
        p = self.g if s == 0 else self.up
        c = self.panel(0.93)
        if s == 0:
            holed(p, f, u0, u1, 0, H, STAIR_OUT, (uc, 0.16, 1.7, 2.14), c, 0.5)
            pane(p, f, uc, 0.16, 1.7, 2.14, STAIR_OUT - 0.5, True, 0.3, 0.8)
            for u in (uc - 0.82, uc, uc + 0.82):     # door frame
                box(p, PAINT, f, u - 0.035, u + 0.035, 0.16, 2.3, STAIR_OUT - 0.5, STAIR_OUT - 0.44, (0.10, 0.045, 0.02), 0, ('back', 'bottom'))
            rect(p, PAINT, f, uc - 0.82, uc + 0.82, 0.16, 0.42, STAIR_OUT - 0.46, (0.10, 0.045, 0.02))
            # the step: its collider (o STAIR_OUT..STAIR_OUT + 1.0) is in the chunk JSON; tests/layout/check_layout.gd checks it
            box(p, CON, f, uc - 1.3, uc + 1.3, 0, 0.16, STAIR_OUT - 0.5, STAIR_OUT + 1.0, self.panel(0.85), 0.025, ('back',))
            box(p, CON, f, uc - 1.35, uc + 1.35, 2.42, 2.62, STAIR_OUT - 0.02, STAIR_OUT + 1.15, self.panel(0.9), 0.025, ('back',))
            box(p, PAINT, f, uc - 1.38, uc + 1.38, 2.60, 2.66, STAIR_OUT, STAIR_OUT + 1.18, FLASH, 0, ('back', 'bottom'))
            box(p, GLOW, f, uc - 0.3, uc + 0.3, 2.36, 2.42, STAIR_OUT + 0.3, STAIR_OUT + 0.55, (0.9, 0.68, 0.4), 0)
            rect(p, PAINT, f, uc + 0.95, uc + 1.13, 1.25, 1.6, STAIR_OUT + 0.02, (0.30, 0.30, 0.29))   # intercom
            rect(p, PAINT, f, uc - 1.15, uc - 0.95, 1.9, 2.15, STAIR_OUT + 0.02, (0.03, 0.07, 0.20))   # house number
            rect(p, PAINT, f, uc - 1.09, uc - 1.01, 1.95, 2.10, STAIR_OUT + 0.03, (0.6, 0.6, 0.58))
            q = f.p(uc, 2.0, STAIR_OUT + 1.0)
            self.lights.append([round(v, 2) for v in q])
        else:
            holed(p, f, u0, u1, y, y + H, STAIR_OUT, (uc, y + 0.45, 1.25, 1.75), c)
            pane(p, f, uc, y + 0.45, 1.25, 1.75, STAIR_OUT - 0.14, True, 0.3, 0.8)
            box(p, PAINT, f, uc - 0.02, uc + 0.02, y + 0.45, y + 2.2, STAIR_OUT - 0.13, STAIR_OUT - 0.09, STEEL, 0, ('back', 'bottom'))
        side(p, CON, f, u1, y, y + H, 0, STAIR_OUT, sh(c, 0.9), True)
        side(p, CON, f, u0, y, y + H, 0, STAIR_OUT, sh(c, 0.9), False)

    def plinth(self, f, u0, u1):
        c = self.panel(0.72)
        rect(self.g, CON, f, u0, u1, 0, 0.40, 0.05, c)
        self.g.poly(CON, [f.p(u0, 0.40, 0.05), f.p(u1, 0.40, 0.05), f.p(u1, 0.45, 0), f.p(u0, 0.45, 0)], c)

    # --- whole building ---------------------------------------------------------------------
    def build(self, front, back, sides=None, render=(0.80, 0.74, 0.62), balcony=(1.0, 1.0, 1.0)):
        self.render, self.balcony = render, balcony
        faces = [(self.front, front, self.W), (self.back, back, self.W)]
        if sides:
            faces += [(self.right, sides, self.D), (self.left, sides, self.D)]
        for f, pattern, width in faces:
            bays = self.bays(pattern, width)
            for i, (c, u0, u1) in enumerate(bays):
                low = self.open_ground(f, u0, u1)
                for s in range(1 if low else 0, self.floors):
                    if c == "S":
                        self.stair_bay(f, u0, u1, s)
                    elif c == "B":
                        self.balcony_bay(f, u0, u1, s)
                    else:
                        self.window_bay(f, u0, u1, s, 1.9 if c == "W" else 1.15)
                if c == "B":            # ceiling over the top balcony
                    box(self.up, CON, f, u0, u1, self.top - 0.2, self.top, -LOGGIA, OUT + 0.06, self.panel(0.95), 0, ('back',))
                    level(self.up, CON, f, u0, u1, -LOGGIA, 0, H, self.panel(), True)
                if c == "S":            # cap of the projecting stair shaft
                    box(self.up, CON, f, u0, u1, self.top, self.top + 0.5, -0.2, STAIR_OUT, self.panel(), 0.025, ())
                    for u in (u0 - 0.07, u1 + 0.07):
                        for part, a, b in ((self.g, 0.1, H), (self.up, H, self.top)):
                            tube(part, PAINT, [f.p(u, a, 0.08), f.p(u, b, 0.08)], 0.05, FLASH, 6)
                elif not low:
                    self.plinth(f, u0, u1)
                if c != "S":
                    if i:
                        for a, b in ((0.45, H), (H, self.top))[1 if low else 0:]:
                            if bays[i - 1][0] not in "SB" and c != "B":
                                self.groove(f, u0, a, b)
        if not sides:
            for f in (self.right, self.left):
                self.gable(f)
        self.roof()
        return self

    def gable(self, f):
        half = self.D / 2
        n = 3
        low = self.open_ground(f, -half, half)
        for s in range(1 if low else 0, self.floors):
            part, y = (self.g, 0) if s == 0 else (self.up, s * H)
            for k in range(n):
                u0, u1 = -half + 2 * half * k / n, -half + 2 * half * (k + 1) / n
                c = self.panel()
                if k == 1 and s > 0:
                    holed(part, f, u0, u1, y, y + H, 0, ((u0 + u1) / 2, y + 1.0, 0.95, 1.2), c)
                    self.flat_window(part, f, (u0 + u1) / 2, y + 1.0, 0.95, 1.2, -0.14)
                else:
                    rect(part, CON, f, u0, u1, y, y + H, 0, c)
        for k in (1, 2):
            u = -half + 2 * half * k / n
            if not low:
                self.groove(f, u, 0.45, H)
            self.groove(f, u, H, self.top)
        if not low:
            self.plinth(f, -half - 0.05, half + 0.05)

    def roof(self):
        p, W2, D2, t, r = self.up, self.W / 2, self.D / 2, self.top, self.rng
        c = (1, 1, 1, 0.5)
        p.poly(CON, [(-W2, t, D2), (W2, t, D2), (W2, t, -D2), (-W2, t, -D2)], c)
        for f, half in ((self.front, W2), (self.back, W2), (self.right, D2 - 0.26), (self.left, D2 - 0.26)):
            box(p, CON, f, -half, half, t - 0.02, t + 0.36, -0.26, 0.0, self.panel(0.95), 0, ('bottom',))
            box(p, PAINT, f, -half - 0.03, half + 0.03, t + 0.35, t + 0.41, -0.30, 0.05, FLASH, 0.015)
        F = Face((0, 0, 1), 0.0)
        for u, uw in ((-W2 * 0.45, 2.3), (W2 * 0.45, 1.6)):     # lift and fan houses
            z = -0.6
            box(p, CON, F, u - uw, u + uw, t, t + 2.25, z - 1.6, z + 1.6, self.panel(0.9), 0.03)
            box(p, PAINT, F, u - uw - 0.12, u + uw + 0.12, t + 2.22, t + 2.34, z - 1.72, z + 1.72, FLASH, 0.02)
            rect(p, PAINT, F, u - 0.5, u + 0.4, t + 0.05, t + 2.05, z + 1.615, (0.08, 0.10, 0.09))
            for k in range(6):
                rect(p, PAINT, F, u + 0.7, u + 1.4, t + 1.0 + k * 0.13, t + 1.08 + k * 0.13, z + 1.62, STEEL if k % 2 else DARK)
        for _ in range(int(self.W / 3)):                        # vents
            x, z = r.uniform(-W2 + 1.2, W2 - 1.2), r.uniform(-D2 + 1.2, D2 - 1.2)
            if r.random() < 0.5:
                h = r.uniform(0.5, 0.9)
                tube(p, PAINT, [(x, t, z), (x, t + h, z)], 0.11, STEEL, 7)
                tube(p, PAINT, [(x, t + h + 0.05, z), (x, t + h + 0.13, z)], 0.19, FLASH, 7)
            else:
                box(p, PAINT, F, x - 0.45, x + 0.45, t, t + 0.55, z - 0.35, z + 0.35, STEEL, 0.02)
                box(p, PAINT, F, x - 0.52, x + 0.52, t + 0.55, t + 0.62, z - 0.42, z + 0.42, FLASH, 0, ('bottom',))
        x = W2 * 0.1                                            # aerial
        tube(p, PAINT, [(x, t, -1), (x, t + 3.4, -1)], 0.035, STEEL, 5)
        for k in range(5):
            y = t + 2.2 + k * 0.25
            tube(p, PAINT, [(x - 0.55 + k * 0.06, y, -1), (x + 0.55 - k * 0.06, y, -1)], 0.014, STEEL, 3)

    def export(self, name):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        tot = []
        parts = []
        for part in (self.g, self.up):      # only concrete casts shadows: the rest is its own object
            detail = Part(part.name + "Detail")
            detail.faces = {m: f for m, f in part.faces.items() if m != CON}
            part.faces = {CON: part.faces[CON]}
            parts += [part, detail]
        for part in parts:
            _, tris, surf = part.to_object()
            tot.append("%s %d tris %d surfaces" % (part.name, tris, surf))
        unfight.clean([o for o in bpy.data.objects if o.type == 'MESH'])
        bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, name + ".glb"), export_format='GLB', export_yup=True, export_apply=True,
                                  export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=True)
        print("EST", name, *tot, "lights", self.lights)
