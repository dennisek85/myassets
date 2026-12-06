"""Version 1 city layout generator (sketch 3 -> a concrete, checkable layout). Not game data yet.

    python art_src/city/layout_v1.py [--seed N] [--no-png]

Writes art_src/city/layout_v1.json and docs/concept_art/version1_layout_generated.png, and prints the checks.
Plain Python 3 + Pillow; the same seed always gives the same layout.

Units are metres in GAME coordinates seen from above: x to the east (right), z to the south (down).
Today's block keeps its place around (0, 0), so its chunk data, spawns and saves stay valid.
Yaw is Godot's rotation about Y in degrees; a building's local -Z (forward) points at the street it fronts.
Decisions: docs/decisions/2026-12-02-version1-city.md. Shape: docs/concept_art/version1_layout_sketch3.png.
"""
import argparse, heapq, json, math, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT_JSON = os.path.join(HERE, "layout_v1.json")
OUT_PNG = os.path.join(ROOT, "docs", "concept_art", "version1_layout_generated.png")
CHUNKS = os.path.join(ROOT, "data", "rosengard", "chunks")
DISTRICT = os.path.join(ROOT, "data", "rosengard", "district.json")

MAP = (-100.0, -130.0, 600.0, 470.0)        # x0, z0, x1, z1: 700 x 600 m
ESTATE = (-100.0, -130.0, 100.0, 140.0)     # top-left corner, 200 x 270 m
TODAY = (-47.5, -47.5, 47.5, 47.5)          # today's block (district.json world_bounds)
RUN_SPEED, SPRINT_SPEED = 4.70, 7.06        # Kim's run and sprint (syndicate_player.gd GAITS)
CHUNK = 48.0                                # ChunkStreamer.CHUNK_SIZE
N_TYPES = 20                                # Tripo city block types
# The baked block models (source_art/city_v1/BAKE_LOG.md, measured by art_src/city/glb_facts.py): frontage along the
# street and depth, in metres. The game scales a model to its plot in X and Z (never Y); outside about 0.8-1.25 it shows.
MODEL_SIZE = {1: (22.3, 13.0), 2: (35.9, 13.0), 3: (25.2, 13.0), 4: (25.3, 13.0), 5: (37.7, 13.0), 6: (24.8, 16.0),
              7: (24.5, 14.5), 8: (17.9, 16.0), 9: (43.3, 16.0), 10: (21.3, 22.0), 11: (23.1, 19.3), 12: (26.2, 21.0),
              13: (29.8, 13.0), 14: (31.7, 13.0), 15: (19.8, 14.6), 16: (40.0, 14.5), 17: (35.2, 16.0), 18: (32.6, 15.4),
              19: (22.7, 13.0), 20: (19.0, 13.0)}
TOWER_TYPES = (10, 11, 12)
CORNER_TYPES = (6, 7, 8)                    # modelled as corner buildings: only on plots that turn a block corner
SCALE_X = (0.8, 1.25)
SCALE_Z = (0.8, 1.25)

# Street grid. Columns and rows of street centre lines (nominal); nodes are jittered so streets bend at crossings.
XS = [-96, 8, 109, 196, 280, 362, 438, 508, 596]
ZS = [-126, -50, 24, 92, 149, 222, 300, 382, 466]
ANGLED_V3 = [0, 0, 0, 0, 8, 18, 26, 18, 6]  # street 3 leans east in the south: the angled street
SMOOTH = {("v", 1), ("v", 2), ("h", 4), ("h", 5)}  # curved streets (the boulevard, one bow, one arc)

# Street classes: width of the carriageway incl. parking lanes, sidewalk each side.
CLASSES = {
    "boulevard": dict(width=16.0, sidewalk=4.0, parking="both", median=True, trees=True),
    "avenue": dict(width=14.0, sidewalk=4.0, parking="none", median=False, trees=True),
    "main": dict(width=11.0, sidewalk=3.5, parking="both", median=False, trees=False),
    "street": dict(width=9.0, sidewalk=3.0, parking="one_side", median=False, trees=False),
    "edge": dict(width=8.0, sidewalk=2.5, parking="none", median=False, trees=False),
    "quay": dict(width=8.0, sidewalk=2.0, parking="none", median=False, trees=False),
    "lane": dict(width=6.5, sidewalk=1.5, parking="none", median=False, trees=False),
}

FRONTAGE = (20.0, 32.0)      # city plot frontage range
DEPTH = (13.0, 16.0)         # city plot depth range (per block)
MIN_FRONTAGE = 14.0

# Special places. Sizes from the decisions file (small 14-18 x 12, medium 28-34 x 20, large 45 x 30, baths 60 x 32).
# (id, label, category, frontage, depth, storeys, target point the sketch puts it near)
STANDALONE = [
    ("coke_l_baths", "Baths: coke L", "coke", 60, 32, 2, (321, 300)),
    ("weed_l", "Weed L", "weed", 45, 30, 2, (-60, 270)),
    ("kvist_yard", "Kvist yard", "kvist", 40, 32, 1, (508, 185)),
    ("football", "Football pitch", "green", 52, 34, 0, (473, 424)),
    ("bus_terminal", "Bus terminal", "city", 56, 24, 1, (-60, 466)),
    ("supermarket", "Supermarket", "city", 40, 28, 1, (50, 345)),
    ("supermarket_parking", "Parking", "parking", 30, 20, 0, (80, 345)),
    ("petrol", "Petrol station", "city", 30, 22, 1, (160, 466)),
    ("coke_m", "Coke M", "coke", 30, 20, 2, (400, 300)),
    ("police", "Police station", "police", 30, 20, 3, (109, -100)),
    ("coke_s", "Coke S", "coke", 16, 12, 2, (430, 24)),
]
SAME_BLOCK_OK = {"supermarket_parking": "supermarket"}
# Ground-floor units in city plots: (id, label, category, target)
GROUND = [
    ("barber", "Barber (front)", "front", (-16, 149)),
    ("solarium", "Solarium / nails (front)", "front", (40, 149)),
    ("cafe_shisha", "Cafe / shisha (front)", "front", (125, 160)),
    ("phone_shop", "Phone shop", "shop", (180, 149)),
    ("pawn_shop", "Pawn shop", "shop", (246, 149)),
    ("hardware", "Hardware store", "shop", (-9, 222)),
    ("grow_shop", "Grow shop (coca supplier)", "shop", (46, 222)),
    ("estate_office", "Estate agent", "place", (190, 92)),
    ("clinic", "Clinic", "place", (316, 24)),
    ("gym_boxing", "Gym / boxing", "place", (375, 24)),
    ("tram_2", "Tramadol store 2", "tram", (306, 92)),
]
GENERIC_SHOPS = ["pizzeria", "kebab", "grocery", "hairdresser", "tobacco", "cafe", "laundromat", "empty unit", "empty unit"]
REQUIRED = [
    "vesuvio", "kiosk", "boiler_house_weed_s", "block4_laundry", "police", "parcel_lockers",
    "weed_m", "weed_l", "tram_1", "tram_2", "amph_s", "amph_m", "amph_l", "coke_s", "coke_m", "coke_l_baths",
    "car_wash", "barber", "solarium", "cafe_shisha", "hardware", "grow_shop", "pawn_shop", "phone_shop", "chop_shop",
    "estate_office", "clinic", "youth_club", "gym_boxing", "night_warehouse_wc", "kvist_yard", "chem_foreman", "quay",
    "petrol", "supermarket", "bus_terminal", "football", "city_park", "square", "elefantparken", "allotments",
]


# ---------------------------------------------------------------- geometry
def sub(a, b): return (a[0] - b[0], a[1] - b[1])
def add(a, b): return (a[0] + b[0], a[1] + b[1])
def mul(a, s): return (a[0] * s, a[1] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1]
def cross(a, b): return a[0] * b[1] - a[1] * b[0]
def vlen(a): return math.hypot(a[0], a[1])
def dist(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])
def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def unit(a):
    l = vlen(a)
    return (a[0] / l, a[1] / l) if l > 1e-12 else (0.0, 0.0)
def left(d): return (-d[1], d[0])          # left normal; with this polygon winding the inside is on the left


def area(poly):
    return 0.5 * sum(cross(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def centroid(poly):
    a = area(poly)
    if abs(a) < 1e-9:
        return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    cx = cz = 0.0
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        c = cross(p, q)
        cx += (p[0] + q[0]) * c
        cz += (p[1] + q[1]) * c
    return (cx / (6 * a), cz / (6 * a))


def bbox(poly, m=0.0):
    xs = [p[0] for p in poly]; zs = [p[1] for p in poly]
    return (min(xs) - m, min(zs) - m, max(xs) + m, max(zs) + m)


def bb_hit(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def seg_inter(p1, p2, p3, p4):
    r, s = sub(p2, p1), sub(p4, p3)
    d = cross(r, s)
    if abs(d) < 1e-12:
        return None
    qp = sub(p3, p1)
    return cross(qp, s) / d, cross(qp, r) / d


def point_in_poly(pt, poly):
    x, z = pt; inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > z) != (b[1] > z):
            xc = a[0] + (z - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x < xc:
                inside = not inside
    return inside


def dist_point_seg(p, a, b):
    ab = sub(b, a); l2 = dot(ab, ab)
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, dot(sub(p, a), ab) / l2))
    return dist(p, add(a, mul(ab, t))), t


def shrink(poly, m):
    c = centroid(poly)
    return [add(p, mul(unit(sub(c, p)), m)) for p in poly]


def edges_cross(A, B):
    for i in range(len(A)):
        a1, a2 = A[i], A[(i + 1) % len(A)]
        for j in range(len(B)):
            r = seg_inter(a1, a2, B[j], B[(j + 1) % len(B)])
            if r and 1e-9 < r[0] < 1 - 1e-9 and 1e-9 < r[1] < 1 - 1e-9:
                return True
    return False


def overlap(A, B, tol=0.05):
    """True when two simple polygons share area (touching edges allowed)."""
    if not bb_hit(bbox(A), bbox(B)):
        return False
    A2, B2 = shrink(A, tol), shrink(B, tol)
    if edges_cross(A2, B2):
        return True
    return any(point_in_poly(p, B2) for p in A2) or any(point_in_poly(p, A2) for p in B2)


def inside(A, C, tol=0.05):
    A2 = shrink(A, tol)
    return all(point_in_poly(p, C) for p in A2) and not edges_cross(A2, C)


def poly_dist(A, B):
    if overlap(A, B):
        return 0.0
    best = 1e9
    for P, Q in ((A, B), (B, A)):
        for p in P:
            for j in range(len(Q)):
                best = min(best, dist_point_seg(p, Q[j], Q[(j + 1) % len(Q)])[0])
    return best


def rect(cx, cz, w, d, yaw):
    """Footprint corners; same formula as art_src/layout/draw_estate_map.py and Godot's Y rotation."""
    a = math.radians(yaw)
    return [(cx + u * math.cos(a) + v * math.sin(a), cz - u * math.sin(a) + v * math.cos(a))
            for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def chord_rect(a, b, depth, push=0.0):
    n = left(unit(sub(b, a)))
    a2, b2 = add(a, mul(n, push)), add(b, mul(n, push))
    return [a2, b2, add(b2, mul(n, depth)), add(a2, mul(n, depth))]


def yaw_of_inward(n):
    """Yaw whose local -Z points opposite to n (n points from the street into the building)."""
    return math.degrees(math.atan2(n[0], n[1]))


def smooth(pts, n=8):
    """Catmull-Rom through the points (passes exactly through every control point)."""
    out = []
    q = [pts[0]] + list(pts) + [pts[-1]]
    for a, b, c, e in zip(q, q[1:], q[2:], q[3:]):
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - e[i]) * t * t
                                   + (3 * b[i] - a[i] - 3 * c[i] + e[i]) * t ** 3) for i in (0, 1)))
    return out + [tuple(pts[-1])]


def polylen(pts):
    return sum(dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def point_at(pts, s):
    for i in range(len(pts) - 1):
        l = dist(pts[i], pts[i + 1])
        if s <= l or i == len(pts) - 2:
            t = 0.0 if l < 1e-9 else max(0.0, min(1.0, s / l))
            return lerp(pts[i], pts[i + 1], t), unit(sub(pts[i + 1], pts[i]))
        s -= l
    return pts[-1], unit(sub(pts[-1], pts[-2]))


def cut_at(pts, axis, value):
    """First point where the polyline crosses x = value (axis 0) or z = value (axis 1)."""
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if (a[axis] - value) * (b[axis] - value) <= 0 and a[axis] != b[axis]:
            return lerp(a, b, (value - a[axis]) / (b[axis] - a[axis]))
    raise ValueError("polyline does not reach %s = %s" % ("xz"[axis], value))


def thick(pts, hw):
    """Convex pieces covering a polyline of half width hw: one box per segment, an octagon per inner bend."""
    out = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if dist(a, b) < 1e-6:
            continue
        n = left(unit(sub(b, a)))
        out.append([add(a, mul(n, hw)), add(b, mul(n, hw)), sub(b, mul(n, hw)), sub(a, mul(n, hw))])
    for p in pts[1:-1]:
        out.append([(p[0] + hw * math.cos(k * math.pi / 4), p[1] + hw * math.sin(k * math.pi / 4)) for k in range(8)])
    return out


def clip_half(poly, attrs, a, b, keep_left, clip_attr):
    """Sutherland-Hodgman against one half plane, keeping which street each edge belongs to."""
    out, oat = [], []
    def s(p):
        v = cross(sub(b, a), sub(p, a))
        return v if keep_left else -v
    n = len(poly)
    for k in range(n):
        P, Q = poly[k], poly[(k + 1) % n]
        sp, sq = s(P), s(Q)
        if sp >= 0:
            out.append(P); oat.append(attrs[k])
            if sq < 0:
                out.append(lerp(P, Q, sp / (sp - sq))); oat.append(clip_attr)
        elif sq >= 0:
            out.append(lerp(P, Q, sp / (sp - sq))); oat.append(attrs[k])
    i = 0
    while i < len(out) and len(out) > 2:
        j = (i + 1) % len(out)
        if dist(out[i], out[j]) < 0.01:
            del out[i]; del oat[i]
        else:
            i += 1
    return out, oat


def inset(poly, attrs, off):
    n = len(poly); lines = []
    for k in range(n):
        d = unit(sub(poly[(k + 1) % n], poly[k]))
        lines.append((add(poly[k], mul(left(d), off[attrs[k]])), d))
    out = []
    for k in range(n):
        p1, d1 = lines[k - 1]; p2, d2 = lines[k]
        c = cross(d1, d2)
        if abs(c) < 0.03:
            out.append(add(poly[k], mul(left(d2), off[attrs[k]])))
        else:
            out.append(add(p1, mul(d1, cross(sub(p2, p1), d2) / c)))
    return out


def r2(p):
    return [round(p[0], 2), round(p[1], 2)]


# ---------------------------------------------------------------- layout
class Layout:
    def __init__(self, seed):
        self.seed = seed
        self.rng = random.Random(seed)
        self.streets = []        # dicts: id, role, cls, points
        self.paths = []          # footpaths, passages, alleys
        self.blocks = []
        self.plots = []
        self.specials = []
        self.areas = []
        self.estate_slabs = []
        self.lots = []
        self.notes = []

    # -- streets --------------------------------------------------------
    def street(self, sid, role, cls, pts):
        s = dict(id=sid, role=role, cls=cls, points=[tuple(p) for p in pts], **CLASSES[cls])
        self.streets.append(s)
        return s

    def sid_of(self, sid):
        return next(s for s in self.streets if s["id"] == sid)

    def build_grid(self):
        rng = self.rng
        def city(ci, cj):
            if not (0 <= ci < 8 and 0 <= cj < 8):
                return False
            if ci < 2 and cj < 4:
                return False                      # the estate
            if ci == 7 and 3 <= cj <= 5:
                return False                      # the harbour
            return True
        self.city = city
        N = {}
        def bend(k, n):
            # alternate sides along a street so every crossing is a visible bend (3-6 m off the line);
            # edge streets only bend inwards so they stay on the map
            v = rng.uniform(3.0, 6.0)
            if k == 0:
                return v if n % 2 else 0.0
            if k == 8:
                return -v if n % 2 else 0.0
            return v if (n + k) % 2 else -v
        for i, x in enumerate(XS):
            for j, z in enumerate(ZS):
                jx = bend(i, j)
                jz = bend(j, i)
                x2 = x + jx + (ANGLED_V3[j] if i == 3 else 0)
                if i == 1 and j >= 4:
                    x2 += 10 * math.sin(math.pi * (z - 149) / (466 - 149))     # the bowed street
                z2 = z + jz
                if j == 5 and 2 <= i <= 7:
                    z2 += 14 * math.sin(math.pi * (x - 109) / (508 - 109))     # the arc
                N[(i, j)] = (x2, z2)
        self.N = N

        def cls_of(axis, k, seg):
            if axis == "v" and k == 2 and seg < 4: return "boulevard"
            if axis == "h" and k == 4 and seg < 2: return "boulevard"
            if k in (0, 8): return "edge"
            if (axis == "v" and k in (2, 4)) or (axis == "h" and k in (3, 4, 6)): return "main"
            return "street"

        self.seg = {}
        for axis in ("v", "h"):
            for k in range(9):
                segs = []
                for m in range(8):
                    if axis == "v":
                        exists = city(k - 1, m) or city(k, m)
                    else:
                        exists = city(m, k - 1) or city(m, k)
                    segs.append(cls_of(axis, k, m) if exists else None)
                m = 0; part = 0
                while m < 8:
                    if segs[m] is None:
                        m += 1; continue
                    c = segs[m]; m0 = m
                    while m < 8 and segs[m] == c:
                        m += 1
                    idx = list(range(m0, m + 1))
                    ctrl = [N[(k, q)] if axis == "v" else N[(q, k)] for q in idx]
                    if (axis, k) in SMOOTH:
                        nn = 8
                        pts = smooth(ctrl, nn)
                        pos = {q: (n_ * nn) for n_, q in enumerate(idx)}
                    else:
                        # a long span gets a soft bend in the middle as well ("nothing straight longer than ~100 m")
                        pts = [ctrl[0]]; pos = {idx[0]: 0}
                        mid_map = ((MAP[0] + MAP[2]) / 2, (MAP[1] + MAP[3]) / 2)
                        for n_ in range(1, len(ctrl)):
                            a, b = ctrl[n_ - 1], ctrl[n_]
                            if dist(a, b) > 85 or k in (0, 8):
                                m_ = lerp(a, b, 0.5)
                                v = mul(left(unit(sub(b, a))), rng.uniform(2.5, 4.0) * (1 if (k + idx[n_]) % 2 else -1))
                                if k in (0, 8):
                                    v = mul(unit(v), 9.0)
                                    if dot(v, sub(mid_map, m_)) < 0:
                                        v = mul(v, -1)
                                pts.append(add(m_, v))
                            pts.append(b); pos[idx[n_]] = len(pts) - 1
                    sid = "%s%d%s" % (axis, k, "abcdef"[part])
                    role = {"boulevard": "boulevard", "edge": "edge street", "main": "main street"}.get(c, "street")
                    self.street(sid, role, c, pts)
                    for q in idx[:-1]:
                        self.seg[(axis, k, q)] = (sid, pos[q], pos[q + 1])
                    part += 1

    def side_pts(self, axis, k, q, reverse):
        sid, a, b = self.seg[(axis, k, q)]
        pts = self.sid_of(sid)["points"][a:b + 1]
        return sid, (pts[::-1] if reverse else pts)

    # -- blocks ---------------------------------------------------------
    def build_blocks(self):
        self.off = {s["id"]: s["width"] / 2 + s["sidewalk"] for s in self.streets}
        for ci in range(8):
            for cj in range(8):
                if not self.city(ci, cj):
                    continue
                poly, at = [], []
                for axis, k, q, rev in (("h", cj, ci, False), ("v", ci + 1, cj, False), ("h", cj + 1, ci, True), ("v", ci, cj, True)):
                    sid, pts = self.side_pts(axis, k, q, rev)
                    for p in pts[:-1]:
                        poly.append(p); at.append(sid)
                assert area(poly) > 0
                self.blocks.append(dict(id="b%d_%d" % (ci, cj), cell=[ci, cj], poly=poly, attrs=at, program="perimeter",
                                        obstacles=[], plots=[], specials=[]))

    def build_diagonal(self):
        rng = self.rng
        S, E = (60.0, 466.0), self.N[(4, 6)]
        hits = []
        for s in self.streets:
            p = s["points"]
            for i in range(len(p) - 1):
                r = seg_inter(S, E, p[i], p[i + 1])
                if r and 0.02 < r[0] < 0.98 and 0 <= r[1] <= 1:
                    hits.append((r[0], i, p))
        hits.sort(key=lambda h: h[0])
        moved = []
        for n, (t, i, p) in enumerate(hits):
            # slide each crossing along the crossed street, alternating, so the avenue bends at every crossing
            seglen = dist(p[i], p[i + 1])
            u = seg_inter(S, E, p[i], p[i + 1])[1] * seglen + (1 if n % 2 else -1) * rng.uniform(6, 9)
            moved.append((t, lerp(p[i], p[i + 1], min(max(u, 2.0), seglen - 2.0) / seglen)))
        hits = moved
        pts = [S] + [h[1] for h in hits] + [E]
        self.street("diag", "diagonal avenue", "avenue", pts)
        self.off["diag"] = CLASSES["avenue"]["width"] / 2 + CLASSES["avenue"]["sidewalk"]
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
            mid = lerp(a, b, 0.5)
            blk = next((bl for bl in self.blocks if point_in_poly(mid, bl["poly"])), None)
            if blk is None:
                continue
            self.blocks.remove(blk)
            for tag, keep in (("a", True), ("b", False)):
                poly, at = clip_half(blk["poly"], blk["attrs"], a, b, keep, "diag")
                if len(poly) < 3 or area(poly) < 300:
                    continue
                nb = dict(blk, id=blk["id"] + tag, poly=poly, attrs=at, obstacles=[], plots=[], specials=[], split_by_diagonal=True)
                self.blocks.append(nb)
        for bl in self.blocks:
            bl["inset"] = inset(bl["poly"], bl["attrs"], self.off)
            bl["sides"] = self.sides_of(bl)
            ok = area(bl["inset"]) >= 600 and all(point_in_poly(p, bl["poly"]) for p in bl["inset"])
            if not ok:
                # a sliver left by the avenue: paving and a tree, no building line
                bl["program"] = "green"
                bl["inset_valid"] = area(bl["inset"]) > 50 and all(point_in_poly(p, bl["poly"]) for p in bl["inset"])
        # street and sidewalk pieces near each block: oblique crossings spread sidewalks past the building line
        pcs = [(q, bbox(q)) for s in self.streets for q in thick(s["points"], self.off[s["id"]])]
        for bl in self.blocks:
            bb = bbox(bl["poly"], 2)
            bl["street_pcs"] = [q for q, b in pcs if bb_hit(bb, b)]

    def sides_of(self, bl):
        poly, at = bl["inset"], bl["attrs"]
        n = len(poly)
        start = next((k for k in range(n) if at[k] != at[k - 1]), 0)
        sides, cur = [], None
        for m in range(n + 1):
            k = (start + m) % n
            if m == n or at[k] != (cur["street"] if cur else None):
                if cur:
                    cur["pts"].append(poly[k])
                    sides.append(cur)
                if m < n:
                    cur = dict(street=at[k], pts=[poly[k]])
            else:
                cur["pts"].append(poly[k])
        # a street that bends (at a crossing or mid-span) splits the side: plots chain along each straight piece
        out = []
        for sd in sides:
            pts = sd["pts"]; cur = [pts[0]]
            for k in range(1, len(pts)):
                cur.append(pts[k])
                if 0 < k < len(pts) - 1:
                    d1, d2 = unit(sub(pts[k], pts[k - 1])), unit(sub(pts[k + 1], pts[k]))
                    if abs(math.degrees(math.asin(max(-1.0, min(1.0, cross(d1, d2)))))) > 4.0:
                        out.append(dict(street=sd["street"], pts=cur)); cur = [pts[k]]
            out.append(dict(street=sd["street"], pts=cur))
        for sd in out:
            sd["len"] = polylen(sd["pts"])
        return [sd for sd in out if sd["len"] > 1.0]

    def blocked(self, bl, poly):
        return any(overlap(poly, o) for o in bl["obstacles"]) or any(overlap(poly, q) for q in bl["street_pcs"])

    def block_at(self, p):
        return next((b for b in self.blocks if point_in_poly(p, b["poly"])), None)

    # -- special places in city blocks ------------------------------------
    def place_footprint(self, bl, F, D, target):
        """Front on a block side (on the building line), nearest the target. Returns (poly, side, front, inward) or None."""
        cands = []
        for sd in bl["sides"]:
            L = sd["len"]
            if L < F + 1:
                continue
            t = F / 2
            while t <= L - F / 2 + 1e-6:
                a, _ = point_at(sd["pts"], t - F / 2)
                b, _ = point_at(sd["pts"], t + F / 2)
                cands.append((dist(lerp(a, b, .5), target), a, b, sd))
                t += 3.0
        cands.sort(key=lambda c: c[0])
        for _, a, b, sd in cands[:80]:
            for push in (0.0, 0.5, 1.0, 2.0, 3.0):
                poly = chord_rect(a, b, D, push)
                if inside(poly, bl["inset"]) and not self.blocked(bl, poly):
                    return poly, sd, (a, b), left(unit(sub(b, a)))
        return None

    def place_standalone(self):
        for sid, label, cat, F, D, storeys, target in STANDALONE:
            order = sorted(self.blocks, key=lambda b: dist(centroid(b["inset"]), target))
            done = False
            for bl in order[:12]:
                if bl["program"] in ("square", "park", "green"):
                    continue
                if bl["specials"] and not all(SAME_BLOCK_OK.get(sid) == s for s in bl["specials"]):
                    continue
                r = self.place_footprint(bl, F, D, target)
                if not r:
                    continue
                poly, sd, (a, b), n = r
                c = centroid(poly)
                kind = "area" if cat in ("green", "parking") else "standalone"
                self.specials.append(dict(id=sid, label=label, category=cat, kind=kind, center=c, yaw=yaw_of_inward(n),
                                          width=F, depth=D, storeys=storeys, polygon=poly, block=bl["id"], street=sd["street"],
                                          front=[a, b]))
                bl["obstacles"].append(poly); bl["specials"].append(sid)
                done = True
                break
            if not done:
                self.notes.append("could not place " + sid)

    def programs(self):
        rng = self.rng
        sq = self.block_at(lerp(self.N[(4, 5)], self.N[(5, 6)], 0.5))
        sq["program"] = "square"
        pk = self.block_at(lerp(self.N[(3, 2)], self.N[(4, 3)], 0.5))
        pk["program"] = "park"
        for bl, aid, kind in ((sq, "square", "square"), (pk, "city_park", "park")):
            self.areas.append(dict(id=aid, kind=kind, polygon=bl["inset"], block=bl["id"]))
            c = bl["inset"]
            self.paths.append(dict(id=aid + "_path1", kind="path", width=3.0, points=[c[0], centroid(c), c[len(c) // 2]]))
        self.specials.append(dict(id="square", label="Square", category="green", kind="area", center=centroid(sq["inset"]), polygon=sq["inset"], block=sq["id"]))
        self.specials.append(dict(id="city_park", label="Park", category="green", kind="area", center=centroid(pk["inset"]), polygon=pk["inset"], block=pk["id"]))
        for bl in self.blocks:
            if bl["program"] == "green" and bl.get("inset_valid"):
                self.areas.append(dict(id="green_" + bl["id"], kind="green", polygon=bl["inset"], block=bl["id"]))

    def passages(self):
        rng = self.rng
        free = [b for b in self.blocks if b["program"] == "perimeter" and not b["specials"] and not b.get("split_by_diagonal")]
        rng.shuffle(free)
        for n, bl in enumerate(free):
            sides = sorted(bl["sides"], key=lambda s: -s["len"])
            if len(sides) < 3:
                continue
            A = sides[0]
            ma, da = point_at(A["pts"], A["len"] / 2)
            B = max(bl["sides"], key=lambda s: dist(point_at(s["pts"], s["len"] / 2)[0], ma))
            mb, db = point_at(B["pts"], B["len"] / 2)
            sw_a = self.sid_of(A["street"])["sidewalk"]; sw_b = self.sid_of(B["street"])["sidewalk"]
            pa = sub(ma, mul(left(da), sw_a)); pb = sub(mb, mul(left(db), sw_b))
            if n < 6:
                bl["program"] = "split"
                pts, kind, w = [pa, pb], "alley", 6.0
            elif n < 6 + len(free) * 0.4:
                pts, kind, w = [pa, centroid(bl["inset"]), pb], "passage", 5.0
            else:
                continue
            pid = "%s_%s" % (kind, bl["id"])
            self.paths.append(dict(id=pid, kind=kind, width=w, points=pts, block=bl["id"]))
            bl["obstacles"].extend(thick(pts, w / 2))
            bl["passage"] = pid

    # -- ordinary plots ---------------------------------------------------
    def fill_plots(self):
        rng = self.rng
        for bl in self.blocks:
            if bl["program"] in ("square", "park", "green"):
                continue
            depth = round(rng.uniform(*DEPTH), 1)
            base = rng.randint(5, 8)
            accepted = []
            for sd in bl["sides"]:
                L, t = sd["len"], 0.0

                def fits(t0, f):
                    a, _ = point_at(sd["pts"], t0)
                    b, _ = point_at(sd["pts"], t0 + f)
                    for push in (0.0, 0.5, 1.0, 2.0):
                        poly = chord_rect(a, b, depth, push)
                        if inside(poly, bl["inset"]) and not self.blocked(bl, poly)                                 and not any(overlap(poly, q["polygon"]) for q in accepted):
                            return a, b, poly
                    return None

                while t < L - MIN_FRONTAGE + 0.01:
                    if not fits(t, MIN_FRONTAGE):
                        t += 1.0                            # slide to the first start that fits (past a corner)
                        continue
                    want = min(rng.uniform(*FRONTAGE), L - t)
                    if L - t - want < MIN_FRONTAGE:
                        want = L - t                        # take the rest of the side rather than leave a sliver
                    f = want; got = None
                    while f >= MIN_FRONTAGE - 1e-6:
                        got = fits(t, f)
                        if got:
                            break
                        f -= 1.0
                    if not got:
                        f = MIN_FRONTAGE; got = fits(t, f)
                    a, b, poly = got
                    n = left(unit(sub(b, a)))
                    pl = dict(id="p%03d" % (len(self.plots) + 1), block=bl["id"], street=sd["street"],
                              front=[a, b], polygon=poly, center=centroid(poly), yaw=yaw_of_inward(n),
                              frontage=round(dist(a, b), 1), depth=depth,
                              storeys=max(5, min(8, base + rng.choice((-1, 0, 0, 1)))),
                              type=None, tower=False, corner=(t < depth + 4 or t + f > L - 4), ground_floor=None)
                    accepted.append(pl); self.plots.append(pl); bl["plots"].append(pl["id"])
                    t += f

    def towers(self):
        rng = self.rng
        cands = [p for p in self.plots if p["corner"] and p["frontage"] >= 18]
        rng.shuffle(cands)
        chosen = []
        for p in cands:
            if len(chosen) >= 8:
                break
            if any(dist(p["center"], q["center"]) < 120 for q in chosen):
                continue
            f = min(p["frontage"], 20.0)
            a, b = p["polygon"][0], p["polygon"][1]      # the front as placed (it may have been pushed in)
            m = lerp(a, b, 0.5); d = unit(sub(b, a))
            a2, b2 = sub(m, mul(d, f / 2)), add(m, mul(d, f / 2))
            p.update(front=[a2, b2], polygon=chord_rect(a2, b2, p["depth"]), frontage=round(f, 1), tower=True,
                     storeys=rng.randint(12, 16))
            p["center"] = centroid(p["polygon"])
            chosen.append(p)

    def ground_floors(self):
        rng = self.rng
        busy = set()
        for gid, label, cat, target in GROUND:
            cands = [p for p in self.plots if not p["tower"] and p["frontage"] >= 16 and p["id"] not in busy]
            p = min(cands, key=lambda p: dist(lerp(*p["front"], 0.5), target))
            busy.add(p["id"])
            p["ground_floor"] = dict(kind=cat, place=gid)
            self.specials.append(dict(id=gid, label=label, category=cat, kind="ground_floor", plot=p["id"], block=p["block"],
                                      street=p["street"], center=lerp(*p["front"], 0.5), yaw=p["yaw"], front=p["front"]))
        for p in self.plots:
            if p["ground_floor"] or p["tower"]:
                continue
            wide = self.sid_of(p["street"])["width"] >= 11 or p["street"] == "diag"
            if rng.random() < (0.55 if wide else 0.15):
                p["ground_floor"] = dict(kind="shop", place=rng.choice(GENERIC_SHOPS))

    def courtyard_lots(self):
        for bl in self.blocks:
            if bl["program"] != "perimeter" or "passage" not in bl or self.rng.random() > 0.5:
                continue
            c = centroid(bl["inset"])
            d = unit(sub(bl["sides"][0]["pts"][-1], bl["sides"][0]["pts"][0]))
            yaw = yaw_of_inward(left(d))
            # the lot sits where the passage meets the courtyard, so only buildings count as obstacles
            obst = [self.plot_by[p]["polygon"] for p in bl["plots"]]
            for w, h in ((32, 20), (28, 18), (24, 16), (20, 14), (16, 12)):
                poly = rect(c[0], c[1], w, h, yaw)
                big = rect(c[0], c[1], w + 2, h + 2, yaw)
                if inside(big, bl["inset"]) and not any(overlap(big, o) for o in obst):
                    stalls = int(w / 2.5) * (2 if h >= 16 else 1)
                    self.areas.append(dict(id="lot_" + bl["id"], kind="parking", polygon=poly, block=bl["id"], stalls=stalls,
                                           access=bl["passage"]))
                    break

    # -- types ------------------------------------------------------------
    def assign_types(self):
        rng = self.rng
        P = self.plots
        near = {p["id"]: [] for p in P}
        soft = {p["id"]: [] for p in P}
        for i, a in enumerate(P):
            for b in P[i + 1:]:
                dc = dist(a["center"], b["center"])
                if dc > 60:
                    continue
                if poly_dist(a["polygon"], b["polygon"]) < 2.0:
                    near[a["id"]].append(b["id"]); near[b["id"]].append(a["id"])
                elif dc < 45:
                    soft[a["id"]].append(b["id"]); soft[b["id"]].append(a["id"])
        by = {p["id"]: p for p in P}
        count = [0] * (N_TYPES + 1)
        for p in P:
            hard = {by[q]["type"] for q in near[p["id"]]}
            sof = [by[q]["type"] for q in soft[p["id"]]]
            best = min((t for t in range(1, N_TYPES + 1) if t not in hard),
                       key=lambda t: (count[t] * 10 + sof.count(t) * 6 + rng.random()))
            p["type"] = best; count[best] += 1
        self.near = near
        self.type_count = count[1:]

    # -- types by width (night 4) ---------------------------------------------
    def fit_models(self):
        """Give each plot a block type whose model fits it (X scale 0.8-1.25, Z scale 0.8-1.25), merging plots no
        type fits into a neighbour on the same side, and making tower plots deep and wide enough for a tower model.
        Uses its own random stream so the rest of the layout stays as it was. Rules: towers only take tower types and
        tower types only go on towers; corner types only on true corners (a touching plot turned 45-135 degrees);
        no two touching plots share a type; the least-used type wins, then the one closest to scale 1."""
        rng = random.Random(self.seed * 31 + 7)
        P = self.plots
        bl_by = {b["id"]: b for b in self.blocks}
        lots = {}
        for a in self.areas:
            if a.get("block"):
                lots.setdefault(a["block"], []).append(a["polygon"])
        specials_on = {s["plot"] for s in self.specials if s["kind"] == "ground_floor"}

        def free_poly(p, poly, ignore=()):
            bl = bl_by[p["block"]]
            if not inside(poly, bl["inset"]) or self.blocked(bl, poly):
                return False
            if any(overlap(poly, o) for o in lots.get(p["block"], [])):
                return False
            return not any(q is not p and q["id"] not in ignore and overlap(poly, q["polygon"]) for q in P)

        def scale_ok(f, d, t):
            F, D = MODEL_SIZE[t]
            return SCALE_X[0] <= f / F <= SCALE_X[1] and SCALE_Z[0] <= d / D <= SCALE_Z[1]

        # 1. Towers: as wide (up to 22 m) and deep (up to 18 m) as the plot allows, so the tower models fit.
        self.tower_log = []
        for p in P:
            if not p["tower"]:
                continue
            a, b = p["polygon"][0], p["polygon"][1]
            m = lerp(a, b, 0.5)
            d = unit(sub(b, a))
            best = None
            for f in (22.0, 21.5, 21.0, 20.0):
                for dep in (18.0, 17.6, 17.0, 16.5, p["depth"]):
                    if dep < p["depth"]:
                        continue
                    a2, b2 = sub(m, mul(d, f / 2)), add(m, mul(d, f / 2))
                    poly = chord_rect(a2, b2, dep)
                    if free_poly(p, poly):
                        n_fit = sum(scale_ok(f, dep, t) for t in TOWER_TYPES)
                        if best is None or n_fit > best[0] or (n_fit == best[0] and f * dep > best[1] * best[2]):
                            best = (n_fit, f, dep, a2, b2, poly)
            if best:
                _, f, dep, a2, b2, poly = best
                self.tower_log.append((p["id"], p["frontage"], p["depth"], f, dep))
                p.update(front=[a2, b2], polygon=poly, frontage=round(f, 1), depth=dep, center=centroid(poly))

        # 2. True corners.
        def touching():
            near = {p["id"]: [] for p in P}
            for i, a in enumerate(P):
                for b in P[i + 1:]:
                    if dist(a["center"], b["center"]) < 70 and poly_dist(a["polygon"], b["polygon"]) < 2.0:
                        near[a["id"]].append(b["id"])
                        near[b["id"]].append(a["id"])
            return near

        def turn(a, b):
            return abs((a["yaw"] - b["yaw"] + 180.0) % 360.0 - 180.0)

        def options(p):
            if p["tower"]:
                return [t for t in TOWER_TYPES if scale_ok(p["frontage"], p["depth"], t)]
            return [t for t in range(1, N_TYPES + 1) if t not in TOWER_TYPES and (t not in CORNER_TYPES or p["true_corner"])
                    and scale_ok(p["frontage"], p["depth"], t)]

        by = {p["id"]: p for p in P}
        near = touching()
        for p in P:
            p["true_corner"] = any(45.0 <= turn(p, by[q]) <= 135.0 for q in near[p["id"]])

        # 3. Merge plots that no type fits (or only one) into a neighbour on the same side.
        self.merged = []
        changed = True
        while changed:
            changed = False
            for p in sorted(P, key=lambda p: p["frontage"]):
                if p["tower"] or len(options(p)) >= 2 or p["id"] in specials_on:
                    continue
                best = None
                for qid in near[p["id"]]:
                    q = by[qid]
                    if q["tower"] or q["id"] in specials_on or q["block"] != p["block"] or turn(p, q) > 4.0:
                        continue
                    # order along the street: each front runs polygon[0] -> polygon[1]
                    if dist(p["polygon"][1], q["polygon"][0]) < 1.0:
                        first, second = p, q
                    elif dist(q["polygon"][1], p["polygon"][0]) < 1.0:
                        first, second = q, p
                    else:
                        continue
                    a2, b2 = first["polygon"][0], second["polygon"][1]
                    dep = min(p["depth"], q["depth"])
                    poly = chord_rect(a2, b2, dep)
                    f = dist(a2, b2)
                    if not free_poly(p, poly, ignore=(q["id"],)):
                        continue
                    cand = dict(p, frontage=round(f, 1), depth=dep, polygon=poly)
                    cand["true_corner"] = p["true_corner"] or q["true_corner"]
                    n = len(options(cand))
                    if n and (best is None or n > best[0]):
                        best = (n, q, first, a2, b2, poly, f, dep)
                if not best:
                    continue
                _, q, first, a2, b2, poly, f, dep = best
                self.merged.append((p["id"], p["frontage"], q["id"], q["frontage"], round(f, 1)))
                keep, drop = (p, q) if p is first else (q, p)
                keep.update(front=[a2, b2], polygon=poly, frontage=round(f, 1), depth=dep, center=centroid(poly),
                            yaw=yaw_of_inward(left(unit(sub(b2, a2)))), true_corner=p["true_corner"] or q["true_corner"],
                            ground_floor=keep["ground_floor"] or drop["ground_floor"],
                            storeys=max(keep["storeys"], drop["storeys"]))
                P.remove(drop)
                bl = bl_by[drop["block"]]
                bl["plots"] = [x for x in bl["plots"] if x != drop["id"]]
                by = {x["id"]: x for x in P}
                near = touching()
                changed = True
                break
        self.plot_by = by

        # 4. Types: the most constrained plots first.
        soft = {p["id"]: [] for p in P}
        for i, a in enumerate(P):
            for b in P[i + 1:]:
                if b["id"] not in near[a["id"]] and dist(a["center"], b["center"]) < 45:
                    soft[a["id"]].append(b["id"])
                    soft[b["id"]].append(a["id"])
        for p in P:
            p["type"] = None
        count = [0] * (N_TYPES + 1)
        self.unfit = []
        order = sorted(P, key=lambda p: (len(options(p)), rng.random()))
        for p in order:
            hard = {by[q]["type"] for q in near[p["id"]]}
            opts = [t for t in options(p) if t not in hard]
            if not opts:
                # Nothing fits: a narrow plot alone on a short side or a bend (no neighbour to merge with), or a tower
                # plot that could not be deepened. Take the free type of the right kind closest to scale 1 in both axes.
                kind = [t for t in range(1, N_TYPES + 1) if t not in hard and (t in TOWER_TYPES) == p["tower"]]
                def off(t):
                    F, D = MODEL_SIZE[t]
                    return max(abs(math.log(p["frontage"] / F)), abs(math.log(p["depth"] / D)))
                opts = [min(kind, key=off)]
                F, D = MODEL_SIZE[opts[0]]
                self.unfit.append((p["id"], opts[0], round(p["frontage"] / F, 2), round(p["depth"] / D, 2)))
            sof = [by[q]["type"] for q in soft[p["id"]]]

            def score(t):
                return (count[t] * 10 + sof.count(t) * 6 + abs(math.log(p["frontage"] / MODEL_SIZE[t][0])) * 25
                        + rng.random())
            best = min(opts, key=score)
            p["type"] = best
            count[best] += 1
        for p in P:
            p["corner"] = p.pop("true_corner")
        self.near = near
        self.type_count = [c for t, c in enumerate(count) if t > 0 and t]

    # -- estate -----------------------------------------------------------
    def build_estate(self):
        D = json.load(open(DISTRICT, encoding="utf8"))
        for r in D["roads"]:
            self.street(r["id"], "estate road (today)", "lane", [tuple(p) for p in r["points"]])
            s = self.streets[-1]; s["width"] = r["width"]; s["sidewalk"] = 0.0; s["today"] = True
        bv = self.sid_of("v2a")["points"]; h4 = self.sid_of("h4a")["points"]
        lanes = {
            "lane_east": [(41.5, -12.0), (58, -20), (78, -21), cut_at(bv, 1, -16.0)],
            "lane_south": [(-14.0, 35.0), (-24, 62), (-18, 95), (-6, 124), cut_at(h4, 0, -4.0)],
            "lane_north": [(-40.0, -39.0), (-58, -62), (-55, -95), (-25, -112), (20, -114), (55, -100), (75, -72), (78, -21)],
            "lane_west": [(-43.6, 12.0), (-62, 22), (-80, 55), (-74, 90), (-50, 100), (-18, 95)],
            "lane_southwest": [(-74, 90), (-80, 125), cut_at(h4, 0, -84.0)],
        }
        for lid, pts in lanes.items():
            self.street(lid, "estate lane", "lane", smooth(pts, 6) if len(pts) > 2 else pts)
        for pid, pts in (("path_centrum_north", [(-2.0, -43.0), (0, -80), (-25, -112)]),
                         ("path_tram1", [(-55, -95), (-78, -108)]),
                         ("path_elefantparken", [(-4.2, 18.5), (8, 48), (25, 75), (55, 100), (70, 141)]),
                         ("path_allotments", [(-50, 100), (-50, 108)])):
            self.paths.append(dict(id=pid, kind="path", width=3.0, points=smooth(pts, 6) if len(pts) > 2 else pts))

        # today's buildings, read from the chunk files (positions and sizes stay the game's)
        found = {}
        for fn in sorted(os.listdir(CHUNKS)):
            ch = json.load(open(os.path.join(CHUNKS, fn), encoding="utf8"))
            for b in ch.get("buildings", []):
                w = float(b.get("width", b.get("length", 10)))
                d = float(b.get("depth", 8))
                found[b["id"]] = dict(pos=(b["pos"][0], b["pos"][2]), yaw=float(b.get("yaw", 0)), w=w, d=d, chunk=fn,
                                      floors=int(b.get("floors", 1)), kind=b.get("kind"), laundry=bool(b.get("has_laundry")))
            for p in ch.get("props", []):
                if p.get("kind") in ("kiosk", "parcel_lockers"):
                    found[p["kind"]] = dict(pos=(p["pos"][0], p["pos"][2]), yaw=float(p.get("yaw", 0)),
                                            w=3.2 if p["kind"] == "kiosk" else 2.4, d=2.4 if p["kind"] == "kiosk" else 0.8,
                                            chunk=fn, floors=1, kind=p["kind"], laundry=False)
        self.today = found
        named = {"centrum_vesuvio": ("vesuvio", "Vesuvio (front)", "existing"),
                 "boiler_house": ("boiler_house_weed_s", "Boiler house: weed S", "weed"),
                 "block4_slab_4f": ("block4_laundry", "Block 4 + laundry", "existing"),
                 "kiosk": ("kiosk", "Kiosk", "existing"),
                 "parcel_lockers": ("parcel_lockers", "Parcel lockers (Dino)", "existing")}
        self.estate_buildings = []
        for bid, b in found.items():
            if bid == "police_station":
                continue                          # moves to the boulevard (decision: police station near the boulevard)
            poly = rect(b["pos"][0], b["pos"][1], b["w"], b["d"], b["yaw"])
            e = dict(id=bid, kind=b["kind"], center=b["pos"], yaw=b["yaw"], width=b["w"], depth=b["d"], storeys=b["floors"],
                     polygon=poly, source="data/rosengard/chunks/" + b["chunk"], today=True)
            if bid not in ("kiosk", "parcel_lockers"):
                self.estate_buildings.append(e)
            if bid in named:
                sid, label, cat = named[bid]
                self.specials.append(dict(id=sid, label=label, category=cat, kind="existing", center=b["pos"], yaw=b["yaw"],
                                          width=b["w"], depth=b["d"], polygon=poly, source=e["source"], building=bid))
        bvx = min(cut_at(bv, 1, z)[0] for z in (-120, -112, -104)) - self.off["v2a"] - 3.0
        new = [("youth_club", "Youth club", "place", (bvx - 11, -112), 22, 14, 0.0, 1),
               ("weed_m", "Weed M", "weed", (40, 124), 30, 20, 180.0, 2),
               ("tram_1", "Tramadol store 1", "tram", (-82, -115), 12, 9, 0.0, 1)]
        for sid, label, cat, c, w, d, yaw, st in new:
            poly = rect(c[0], c[1], w, d, yaw)
            self.estate_buildings.append(dict(id=sid, kind="special", center=c, yaw=yaw, width=w, depth=d, storeys=st, polygon=poly))
            self.specials.append(dict(id=sid, label=label, category=cat, kind="estate", center=c, yaw=yaw, width=w, depth=d,
                                      storeys=st, polygon=poly))
        for aid, label, c, w, d in (("elefantparken", "Elefantparken", (25, 75), 46, 34), ("allotments", "Allotments", (-50, 121), 36, 24)):
            poly = rect(c[0], c[1], w, d, 0)
            self.areas.append(dict(id=aid, kind="park" if aid == "elefantparken" else "allotments", polygon=poly))
            self.specials.append(dict(id=aid, label=label, category="green", kind="area", center=c, polygon=poly))

        # low slabs on the curved lanes
        rng = self.rng
        lane_ids = ["lane_north", "lane_west", "lane_east", "lane_south", "lane_southwest"]
        ex = (ESTATE[0] + 4, ESTATE[1] + 4, ESTATE[2] - 4, ESTATE[3] - 4)
        box = [(ex[0], ex[1]), (ex[2], ex[1]), (ex[2], ex[3]), (ex[0], ex[3])]
        road_pieces = [(s, thick(s["points"], s["width"] / 2 + max(s["sidewalk"], 1.5) + 2.0)) for s in self.streets]
        path_pieces = [thick(p["points"], p["width"] / 2 + 1.5) for p in self.paths]
        def free(poly, clear):
            big = shrink(poly, -clear) if clear else poly
            if not inside(poly, box):
                return False
            if any(overlap(big, b["polygon"]) for b in self.estate_buildings + self.estate_slabs):
                return False
            if any(overlap(poly, a["polygon"]) for a in self.areas if a["kind"] in ("park", "allotments", "parking")):
                return False
            for s, pcs in road_pieces:
                if any(overlap(poly, q) for q in pcs):
                    return False
            return not any(overlap(poly, q) for pcs in path_pieces for q in pcs)
        for lid in lane_ids:
            pts = self.sid_of(lid)["points"]
            L = polylen(pts); s = 8.0
            while s < L - 8:
                p, d = point_at(pts, s)
                for sign in (1, -1):
                    n = mul(left(d), sign)
                    yaw = yaw_of_inward(n)
                    first = rng.choice((44, 38, 34))
                    done = False
                    for w in (first, 30, 26, 22):
                        for yard in (5.0, 8.0, 12.0):
                            dep = 11.0
                            c = add(p, mul(n, 3.25 + 1.5 + yard + dep / 2))
                            poly = rect(c[0], c[1], w, dep, yaw)
                            if free(poly, 5.0):
                                self.estate_slabs.append(dict(id="estate_slab_%02d" % (len(self.estate_slabs) + 1), lane=lid,
                                                              center=c, yaw=yaw, width=w, depth=dep,
                                                              storeys=rng.choice((3, 3, 4, 4, 5)), polygon=poly))
                                done = True
                                break
                        if done:
                            break
                s += 8.0
        # estate parking lots next to lanes
        for lid in lane_ids:
            pts = self.sid_of(lid)["points"]
            L = polylen(pts); s = 20.0; made = 0
            while s < L - 10 and made < 1:
                p, d = point_at(pts, s)
                for sign in (1, -1):
                    n = mul(left(d), sign)
                    c = add(p, mul(n, 3.25 + 1.5 + 8.0))
                    poly = rect(c[0], c[1], 26, 16, yaw_of_inward(n))
                    if free(poly, 3.0):
                        self.areas.append(dict(id="lot_" + lid, kind="parking", polygon=poly, stalls=20, access=lid))
                        made += 1
                        break
                s += 12.0

    # -- harbour ----------------------------------------------------------
    def build_harbour(self):
        v7 = [s for s in self.streets if s["id"].startswith("v7")]
        v7pts = [p for s in v7 for p in s["points"]]
        h3 = self.sid_of(self.seg[("h", 3, 7)][0])["points"]
        h6 = self.sid_of(self.seg[("h", 6, 7)][0])["points"]
        off3 = self.off[self.seg[("h", 3, 7)][0]]; off6 = self.off[self.seg[("h", 6, 7)][0]]
        zN = max(p[1] for p in h3 if p[0] >= 500) + off3
        zS = min(p[1] for p in h6 if p[0] >= 500) - off6
        hv = [p for p in v7pts if zN - 20 <= p[1] <= zS + 20]
        xw = max(p[0] for p in hv) + self.off[v7[0]["id"]]
        QX = 561.0
        zN0 = cut_at(h3, 0, QX)[1]; zS0 = cut_at(h6, 0, QX)[1]
        qpts = [(QX, zN0), (QX + 2.5, zN0 + 70), (QX - 1.5, zS0 - 70), (QX, zS0)]
        self.street("quay_lane", "harbour quay lane", "quay", qpts)
        self.off["quay_lane"] = 6.0
        xe = min(p[0] for p in qpts) - 6.0
        assert xe - xw >= 30 + 1, "harbour band too narrow for amph L"
        self.harbour = dict(bounds=[r2((xw, zN)), r2((600.0, zS))], street_front_x=round(xw, 2), quay_front_x=xe)
        west = [("night_warehouse_wc", "Night warehouse (Gittan, w-c)", "warehouse", 30, 20),
                ("car_wash", "Car wash (front)", "front", 18, 12),
                ("chop_shop", "Chop shop", "shop", 24, 16),
                ("amph_l", "Amph L", "amph", 45, 30),
                ("chem_foreman", "Chemical foreman", "supplier", 18, 12)]
        gap = (zS - zN - sum(w[3] for w in west)) / (len(west) + 1)
        z = zN + gap; zpos = {}
        for hid, label, cat, F, D in west:
            # front on the building line of the harbour street right here (the street bends)
            xl = max(cut_at(v7[0]["points"], 1, zz)[0] for zz in [z + F * q / 8 for q in range(9)]) + self.off[v7[0]["id"]] + 1.0
            c = (xl + D / 2, z + F / 2)
            self.harbour_item(hid, label, cat, c, F, D, 90.0, v7[0]["id"], [(xl, z), (xl, z + F)])
            zpos[hid] = z; z += F + gap
        for hid, label, cat, F, D, beside in (("amph_s", "Amph S", "amph", 16, 12, "car_wash"), ("amph_m", "Amph M", "amph", 30, 20, "chem_foreman")):
            z0 = min(zpos[beside], zS - F - 1)
            c = (xe - D / 2, z0 + F / 2)
            self.harbour_item(hid, label, cat, c, F, D, -90.0, "quay_lane", [(xe, z0 + F), (xe, z0)])
        qx0 = max(p[0] for p in qpts) + 6.0; qx1 = qx0 + 13.0
        qpoly = [(qx0, zN), (qx1, zN), (qx1, zS), (qx0, zS)]
        self.areas.append(dict(id="quay", kind="quay", polygon=qpoly))
        self.specials.append(dict(id="quay", label="Quay + containers", category="quay", kind="area", center=centroid(qpoly), polygon=qpoly))
        self.areas.append(dict(id="water", kind="water", polygon=[(qx1, zN - 2), (MAP[2], zN - 2), (MAP[2], zS + 2), (qx1, zS + 2)]))

    def harbour_item(self, hid, label, cat, c, F, D, yaw, street, front):
        poly = rect(c[0], c[1], F, D, yaw)
        self.specials.append(dict(id=hid, label=label, category=cat, kind="harbour", center=c, yaw=yaw, width=F, depth=D,
                                  storeys=1, polygon=poly, street=street, front=front))

    # -- run ----------------------------------------------------------------
    def generate(self):
        self.build_grid()
        self.build_blocks()
        self.build_diagonal()
        self.programs()
        self.place_standalone()
        self.passages()
        self.fill_plots()
        self.plot_by = {p["id"]: p for p in self.plots}
        self.towers()
        self.ground_floors()
        self.courtyard_lots()
        self.assign_types()
        self.build_estate()
        self.build_harbour()
        self.fit_models()          # last: the random stream of everything above stays as it was
        return self


# ---------------------------------------------------------------- checks
def walk_graph(L, include_paths=True):
    lines = [(s["id"], s["points"], s["width"] / 2) for s in L.streets]
    if include_paths:
        lines += [(p["id"], p["points"], p["width"] / 2) for p in L.paths]
    cum = []
    for _, pts, _ in lines:
        c = [0.0]
        for i in range(len(pts) - 1):
            c.append(c[-1] + dist(pts[i], pts[i + 1]))
        cum.append(c)
    splits = [[(cum[k][i], p) for i, p in enumerate(pts)] for k, (_, pts, _) in enumerate(lines)]
    extra = []
    for a, (_, pa, _) in enumerate(lines):
        bba = bbox(pa, 12)
        for b, (_, pb, hwb) in enumerate(lines):
            if a == b or not bb_hit(bba, bbox(pb, 12)):
                continue
            for i in range(len(pa) - 1):
                for j in range(len(pb) - 1):
                    r = seg_inter(pa[i], pa[i + 1], pb[j], pb[j + 1])
                    if r and 0 < r[0] < 1 and 0 < r[1] < 1 and a < b:
                        p = lerp(pa[i], pa[i + 1], r[0])
                        splits[a].append((cum[a][i] + r[0] * dist(pa[i], pa[i + 1]), p))
                        splits[b].append((cum[b][j] + r[1] * dist(pb[j], pb[j + 1]), p))
            for end in (0, len(pa) - 1):
                best = None
                for j in range(len(pb) - 1):
                    dd, t = dist_point_seg(pa[end], pb[j], pb[j + 1])
                    if best is None or dd < best[0]:
                        best = (dd, j, t)
                if best and best[0] < max(12.0, hwb + 4):
                    dd, j, t = best
                    p = lerp(pb[j], pb[j + 1], t)
                    splits[b].append((cum[b][j] + t * dist(pb[j], pb[j + 1]), p))
                    if dd > 1e-6:
                        extra.append((pa[end], p))
    key = lambda p: (round(p[0], 1), round(p[1], 1))
    G = {}
    def link(p, q):
        kp, kq = key(p), key(q)
        if kp == kq:
            return
        w = dist(p, q)
        G.setdefault(kp, {}); G.setdefault(kq, {})
        G[kp][kq] = min(G[kp].get(kq, 1e18), w); G[kq][kp] = G[kp][kq]
    for sp in splits:
        sp.sort(key=lambda x: x[0])
        for (s1, p1), (s2, p2) in zip(sp, sp[1:]):
            link(p1, p2)
    for p, q in extra:
        link(p, q)
    return G


def components(G):
    seen, comps = set(), []
    for n in G:
        if n in seen:
            continue
        stack, comp = [n], 0
        seen.add(n)
        while stack:
            u = stack.pop(); comp += 1
            for v in G[u]:
                if v not in seen:
                    seen.add(v); stack.append(v)
        comps.append(comp)
    return sorted(comps, reverse=True)


def shortest(G, a, b):
    na = min(G, key=lambda k: dist(k, a)); nb = min(G, key=lambda k: dist(k, b))
    D = {na: 0.0}; pq = [(0.0, na)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == nb:
            return d + dist(a, na) + dist(b, nb)
        if d > D.get(u, 1e18):
            continue
        for v, w in G[u].items():
            nd = d + w
            if nd < D.get(v, 1e18):
                D[v] = nd; heapq.heappush(pq, (nd, v))
    return float("inf")


def longest_straight(pts, tol=1.0):
    best = (0.0, None)
    n = len(pts)
    for i in range(n - 1):
        for j in range(i + 1, n):
            ok = all(dist_point_seg(pts[k], pts[i], pts[j])[0] <= tol for k in range(i + 1, j))
            if not ok:
                break
            l = dist(pts[i], pts[j])
            if l > best[0]:
                best = (l, (pts[i], pts[j]))
    return best


def run_checks(L):
    out = {}
    buildings = [("plot", p["id"], p["polygon"]) for p in L.plots]
    buildings += [("special", s["id"], s["polygon"]) for s in L.specials if s["kind"] in ("standalone", "harbour", "estate")]
    buildings += [("estate", b["id"], b["polygon"]) for b in L.estate_buildings if b.get("today")]
    buildings += [("estate_slab", b["id"], b["polygon"]) for b in L.estate_slabs]
    areas = [("area", a["id"], a["polygon"]) for a in L.areas if a["kind"] not in ("water",)]
    areas += [("area", s["id"], s["polygon"]) for s in L.specials if s["kind"] == "area" and s["id"] in ("football", "supermarket_parking")]
    street_pcs = []
    for s in L.streets:
        hw = s["width"] / 2 + s["sidewalk"]
        for q in thick(s["points"], hw):
            street_pcs.append((s["id"], q, bbox(q)))
    path_pcs = []
    for p in L.paths:
        for q in thick(p["points"], p["width"] / 2):
            path_pcs.append((p["id"], q, bbox(q)))
    bad = {"building/building": [], "building/street": [], "building/footpath": [], "area/building": [], "area/street": []}
    allowed = {("estate", "estate")}  # today's buildings are the game's; listed for information only
    for i, (ka, ia, A) in enumerate(buildings):
        bba = bbox(A)
        for kb, ib, B in buildings[i + 1:]:
            if overlap(A, B):
                bad["building/building"].append((ia, ib))
        for sid, q, bq in street_pcs:
            if bb_hit(bba, bq) and overlap(A, q):
                bad["building/street"].append((ia, sid)); break
        for pid, q, bq in path_pcs:
            if bb_hit(bba, bq) and overlap(A, q):
                bad["building/footpath"].append((ia, pid)); break
    for ka, ia, A in areas:
        bba = bbox(A)
        for kb, ib, B in buildings:
            if overlap(A, B):
                bad["area/building"].append((ia, ib))
        for sid, q, bq in street_pcs:
            if bb_hit(bba, bq) and overlap(A, q):
                bad["area/street"].append((ia, sid)); break
    # today's buildings against today's roads are the game's business, not this layout's
    today_ids = {b["id"] for b in L.estate_buildings if b.get("today")}
    today_roads = {s["id"] for s in L.streets if s.get("today")}
    info = [x for x in bad["building/street"] if x[0] in today_ids and x[1] in today_roads]
    bad["building/street"] = [x for x in bad["building/street"] if x not in info]
    out["overlaps"] = {k: len(v) for k, v in bad.items()}
    out["overlap_examples"] = {k: v[:12] for k, v in bad.items() if v}
    out["today_on_today_roads"] = len(info)

    # special places placed exactly once
    ids = [s["id"] for s in L.specials]
    out["specials_placed"] = len(set(ids) & set(REQUIRED))
    out["specials_required"] = len(REQUIRED)
    out["specials_missing"] = [r for r in REQUIRED if r not in ids]
    out["specials_duplicated"] = sorted({i for i in ids if ids.count(i) > 1})
    out["notes"] = L.notes

    # reachability: every plot fronts a street; the street network is one piece
    st = {s["id"]: s for s in L.streets}
    far = []
    for p in L.plots + [s for s in L.specials if s.get("front")]:
        s = st[p["street"]]
        m = lerp(p["front"][0], p["front"][1], 0.5)
        d = min(dist_point_seg(m, s["points"][i], s["points"][i + 1])[0] for i in range(len(s["points"]) - 1))
        if d - s["width"] / 2 > s["sidewalk"] + 6.5:
            far.append((p["id"], round(d, 1)))
    out["plots_fronting_a_street"] = "%d/%d" % (len(L.plots) - len([f for f in far if f[0].startswith("p")]), len(L.plots))
    out["not_fronting"] = far
    est_far = []
    lines = [(s["points"], s["width"] / 2) for s in L.streets] + [(p["points"], p["width"] / 2) for p in L.paths]
    for b in L.estate_buildings + L.estate_slabs:
        best = min(min(dist_point_seg(v, pts[i], pts[i + 1])[0] for v in b["polygon"] for i in range(len(pts) - 1)) - hw
                   for pts, hw in lines)
        if best > 14:
            est_far.append((b["id"], round(best, 1)))
    out["estate_far_from_lane"] = est_far
    G_road = walk_graph(L, include_paths=False)
    G_walk = walk_graph(L, include_paths=True)
    out["road_network_pieces"] = components(G_road)[:5]
    out["walk_network_pieces"] = components(G_walk)[:5]
    lots = [a for a in L.areas if a["kind"] == "parking"] + [s for s in L.specials if s["id"] == "supermarket_parking"]
    out["parking_lots"] = len(lots)

    # longest straight street
    straights = []
    for s in L.streets:
        l, seg = longest_straight(s["points"])
        straights.append((round(l, 1), s["id"]))
    straights.sort(reverse=True)
    out["longest_straight"] = straights[:5]
    out["straights_over_100m"] = [x for x in straights if x[0] > 100]

    # walking times
    sp = {s["id"]: s for s in L.specials}
    home = sp["boiler_house_weed_s"]["center"]
    routes = [("boiler house -> Gittan's warehouse", home, sp["night_warehouse_wc"]["center"]),
              ("boiler house -> Kvist yard", home, sp["kvist_yard"]["center"]),
              ("boiler house -> baths (coke L)", home, sp["coke_l_baths"]["center"]),
              ("boiler house -> grow shop", home, sp["grow_shop"]["center"]),
              ("boiler house -> police", home, sp["police"]["center"]),
              ("boiler house -> bus terminal", home, sp["bus_terminal"]["center"]),
              ("west edge -> east edge (z 340)", (-96.0, 340.0), (596.0, 340.0)),
              ("north edge -> south edge (x 240)", (240.0, -126.0), (240.0, 466.0)),
              ("corner NW estate -> SE corner", (-80.0, -115.0), (596.0, 466.0))]
    rt = []
    for name, a, b in routes:
        d = shortest(G_walk, a, b)
        rt.append(dict(route=name, metres=round(d), run_s=round(d / RUN_SPEED), sprint_s=round(d / SPRINT_SPEED),
                       straight_m=round(dist(a, b))))
    out["walks"] = rt

    # types
    tc = L.type_count
    same_adj = sum(1 for p in L.plots for q in L.near[p["id"]] if L.plot_by[q]["type"] == p["type"]) // 2
    md = 1e9
    for i, p in enumerate(L.plots):
        for q in L.plots[i + 1:]:
            if p["type"] == q["type"]:
                md = min(md, dist(p["center"], q["center"]))
    out["types"] = dict(count_min=min(tc), count_max=max(tc), same_type_touching=same_adj, nearest_same_type_m=round(md, 1))
    return out


def chunk_stats(L):
    def ck(p):
        return (math.floor(p[0] / CHUNK), math.floor(p[1] / CHUNK))
    per = {}
    for p in L.plots:
        per.setdefault(ck(p["center"]), []).append(p)
    for s in L.specials:
        if s["kind"] in ("standalone", "harbour", "estate"):
            per.setdefault(ck(s["center"]), []).append(s)
    for b in L.estate_buildings + L.estate_slabs:
        per.setdefault(ck(b["center"]), []).append(b)
    cx = (math.floor(MAP[0] / CHUNK), math.floor((MAP[2] - 0.01) / CHUNK))
    cz = (math.floor(MAP[1] / CHUNK), math.floor((MAP[3] - 0.01) / CHUNK))
    total = (cx[1] - cx[0] + 1) * (cz[1] - cz[0] + 1)
    counts = sorted((len(v) for v in per.values()), reverse=True)
    # buildings within the 5 x 5 chunk window (load radius 2) around the busiest spot
    worst = 0
    for i in range(cx[0], cx[1] + 1):
        for j in range(cz[0], cz[1] + 1):
            n = sum(len(per.get((i + a, j + b), [])) for a in range(-2, 3) for b in range(-2, 3))
            worst = max(worst, n)
    return dict(chunk_size=CHUNK, chunks_x=list(cx), chunks_z=list(cz), chunks_total=total, chunks_with_buildings=len(per),
                buildings_per_chunk_max=counts[0], buildings_per_chunk_mean=round(sum(counts) / len(counts), 1),
                buildings_in_5x5_window_max=worst)


# ---------------------------------------------------------------- output
def to_json(L, checks, chunks):
    def poly(p):
        return [r2(q) for q in p]
    streets = [dict(id=s["id"], role=s["role"], width=s["width"], sidewalk=s["sidewalk"], kerbs=True, parking=s["parking"],
                    median=s["median"], trees=s["trees"], today=bool(s.get("today")), points=poly(s["points"])) for s in L.streets]
    paths = [dict(id=p["id"], kind=p["kind"], width=p["width"], points=poly(p["points"])) for p in L.paths]
    blocks = [dict(id=b["id"], cell=b["cell"], program=b["program"], streets=sorted(set(b["attrs"])),
                   polygon=poly(b["poly"]), building_line=poly(b["inset"]), plots=b["plots"], specials=b["specials"],
                   passage=b.get("passage")) for b in L.blocks]
    plots = [dict(id=p["id"], block=p["block"], street=p["street"], type=p["type"], frontage=p["frontage"], depth=p["depth"],
                  storeys=p["storeys"], tower=p["tower"], corner=p["corner"], center=r2(p["center"]), yaw=round(p["yaw"], 1),
                  front=poly(p["front"]), polygon=poly(p["polygon"]), ground_floor=p["ground_floor"]) for p in L.plots]
    def spec(s):
        d = {k: v for k, v in s.items() if k not in ("polygon", "center", "front")}
        d["center"] = r2(s["center"])
        if "yaw" in d:
            d["yaw"] = round(d["yaw"], 1)
        if s.get("polygon"):
            d["polygon"] = poly(s["polygon"])
        if s.get("front"):
            d["front"] = poly(s["front"])
        return d
    specials = [spec(s) for s in L.specials]
    areas = [dict({k: v for k, v in a.items() if k != "polygon"}, polygon=poly(a["polygon"])) for a in L.areas]
    estate = dict(bounds=list(ESTATE), today_block_bounds=list(TODAY),
                  today_buildings=[spec(b) for b in L.estate_buildings if b.get("today")],
                  new_buildings=[spec(b) for b in L.estate_buildings if not b.get("today")],
                  slabs=[spec(b) for b in L.estate_slabs],
                  moved=[dict(id="police_station", note="today at (13, 33) in chunk_0_0; moves to the 'police' plot by the boulevard")])
    return dict(
        meta=dict(generator="art_src/city/layout_v1.py", seed=L.seed, version=1,
                  units="metres, game coordinates from above: x east, z south; today's block stays around (0, 0)",
                  yaw="Godot degrees about Y; local -Z (forward) points at the street the building fronts",
                  map_bounds=list(MAP), run_speed=RUN_SPEED, n_types=N_TYPES,
                  status="layout proposal, not game data"),
        streets=streets, footpaths=paths, blocks=blocks, plots=plots, specials=specials, areas=areas,
        estate=estate, harbour=L.harbour, checks=checks, chunks=chunks)


# ---------------------------------------------------------------- render
CAT_COL = {
    "existing": (78, 98, 150), "police": (68, 70, 160), "weed": (76, 150, 70), "tram": (212, 196, 70),
    "amph": (90, 160, 215), "coke": (214, 84, 84), "front": (170, 110, 200), "shop": (232, 146, 60),
    "place": (64, 170, 170), "warehouse": (160, 110, 76), "kvist": (122, 36, 40), "supplier": (150, 140, 120),
    "city": (206, 194, 160), "green": (140, 168, 108), "quay": (172, 152, 110), "parking": (176, 178, 192),
}
CAT_NAME = [("existing", "exists today (Vesuvio, kiosk, Block 4 + laundry, lockers)"), ("police", "police station (moved)"),
            ("weed", "weed: boiler house (S), M, L"), ("tram", "tramadol: two small stores"),
            ("amph", "amphetamine: three harbour labs"), ("coke", "cocaine: S, M, the baths (L)"),
            ("front", "fronts: car wash, barber, solarium, cafe/shisha"), ("shop", "shops: hardware, grow, pawn, phone, chop shop"),
            ("place", "places: clinic, gym, youth club, estate agent"), ("warehouse", "night warehouse (Gittan, w-c)"),
            ("supplier", "chemical foreman"), ("kvist", "Kvist yard (final goal)"),
            ("city", "ordinary city: petrol, supermarket, bus terminal"), ("green", "park, square, pitch, allotments"),
            ("quay", "quay with containers"), ("parking", "parking lot")]


def render(L, checks, chunks, path):
    from PIL import Image, ImageDraw, ImageFont
    K = 2.4; OX = OY = 40
    W = int((MAP[2] - MAP[0]) * K); H = int((MAP[3] - MAP[1]) * K)
    SIDE = 640
    im = Image.new("RGB", (OX * 2 + W + SIDE, OY + H + 80), (216, 208, 192))
    d = ImageDraw.Draw(im)
    fonts = {}
    def font(s, bold=False):
        k = (s, bold)
        if k not in fonts:
            for n in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
                try:
                    fonts[k] = ImageFont.truetype(n, s); break
                except OSError:
                    pass
            else:
                fonts[k] = ImageFont.load_default()
        return fonts[k]
    def P(p):
        return (OX + (p[0] - MAP[0]) * K, OY + (p[1] - MAP[1]) * K)
    def poly(pts, fill, outline=None, width=1):
        d.polygon([P(q) for q in pts], fill=fill, outline=outline, width=width)
    def line(pts, w_m, col):
        q = [P(p) for p in pts]
        wpx = max(1, int(round(w_m * K)))
        d.line(q, fill=col, width=wpx, joint="curve")
        r = wpx / 2
        for x, y in q:
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    INK = (28, 26, 30)
    # ground
    d.rectangle([P((MAP[0], MAP[1])), P((MAP[2], MAP[3]))], fill=(184, 180, 170))
    poly([(ESTATE[0], ESTATE[1]), (ESTATE[2], ESTATE[1]), (ESTATE[2], ESTATE[3]), (ESTATE[0], ESTATE[3])], (138, 148, 104))
    hb = L.harbour["bounds"]
    poly([(hb[0][0], hb[0][1]), (hb[1][0], hb[0][1]), (hb[1][0], hb[1][1]), (hb[0][0], hb[1][1])], (150, 150, 150))
    for bl in L.blocks:
        if bl["program"] == "green" and not bl.get("inset_valid"):
            continue
        col = {"park": CAT_COL["green"], "green": (150, 170, 120), "square": (196, 184, 160)}.get(bl["program"], (150, 146, 140))
        poly(bl["inset"], col)
    for a in L.areas:
        col = {"park": CAT_COL["green"], "allotments": (166, 176, 120), "parking": CAT_COL["parking"], "quay": CAT_COL["quay"],
               "water": (68, 104, 140), "square": (196, 184, 160), "green": (150, 170, 120)}.get(a["kind"], (150, 150, 150))
        poly(a["polygon"], col, outline=INK if a["kind"] in ("parking", "allotments") else None)
        if a["kind"] == "parking":
            c = centroid(a["polygon"])
            x, y = P(c)
            d.text((x, y), "P", font=font(13, True), fill=(60, 60, 80), anchor="mm")
    # streets: sidewalk, carriageway, markings
    for s in L.streets:
        line(s["points"], s["width"] + 2 * s["sidewalk"], (196, 192, 184) if s["role"] != "estate lane" else (176, 172, 150))
    for s in L.streets:
        line(s["points"], s["width"], (58, 58, 66))
    for s in L.streets:
        if s["median"]:
            line(s["points"], 1.6, (120, 140, 96))
        if s["trees"]:
            for side in (1, -1):
                pts = s["points"]; Ls = polylen(pts); t = 6.0
                while t < Ls - 6:
                    p, dd = point_at(pts, t)
                    q = P(add(p, mul(left(dd), side * (s["width"] / 2 + s["sidewalk"] * 0.5))))
                    d.ellipse([q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3], fill=(96, 120, 78))
                    t += 12.0
    for p in L.paths:
        col = {"alley": (120, 116, 112), "passage": (226, 214, 180), "path": (226, 214, 180)}[p["kind"]]
        line(p["points"], p["width"], col)
    # buildings
    for p in L.plots:
        shade = (82, 80, 84) if p["tower"] else {5: (132, 126, 122), 6: (122, 117, 114), 7: (112, 108, 106), 8: (102, 98, 98)}[p["storeys"]]
        poly(p["polygon"], shade, outline=INK, width=1)
        c = P(p["center"])
        d.text(c, str(p["type"]), font=font(11, True), fill=(238, 232, 220), anchor="mm")
    for b in L.estate_buildings + L.estate_slabs:
        if b.get("kind") == "special":
            continue
        col = CAT_COL["existing"] if b.get("today") else (128, 124, 120)
        poly(b["polygon"], col, outline=INK, width=1)
    labels = []
    for s in L.specials:
        col = CAT_COL.get(s["category"], (200, 200, 200))
        if s["kind"] == "ground_floor":
            a, b = s["front"]
            n = left(unit(sub(b, a)))
            m = lerp(a, b, 0.5)
            q = [add(m, mul(unit(sub(b, a)), -5)), add(m, mul(unit(sub(b, a)), 5))]
            box = chord_rect(q[0], q[1], 6)
            poly(box, col, outline=INK, width=2)
            labels.append((s, centroid(box)))
        elif s.get("polygon") and s["kind"] != "existing" or s["id"] in ("vesuvio", "boiler_house_weed_s", "block4_laundry"):
            if s["kind"] in ("standalone", "harbour", "estate", "existing") or s["id"] in ("football", "supermarket_parking"):
                poly(s["polygon"], col, outline=INK, width=2)
            labels.append((s, centroid(s["polygon"])))
        else:
            labels.append((s, s["center"]))
    placed = []
    for s, c in labels:
        if s["id"] in ("supermarket_parking",):
            continue
        x, y = P(c)
        f = font(14, True)
        t = s["label"]
        l, tp, r, bt = d.textbbox((x, y), t, font=f, anchor="mm")
        for _ in range(8):                      # nudge a label down until it clears the ones already drawn
            if not any(l < b[2] + 3 and b[0] < r + 3 and tp < b[3] + 2 and b[1] < bt + 2 for b in placed):
                break
            y += bt - tp + 5
            l, tp, r, bt = d.textbbox((x, y), t, font=f, anchor="mm")
        placed.append((l, tp, r, bt))
        d.rectangle([l - 3, tp - 2, r + 3, bt + 2], fill=(244, 240, 228), outline=INK)
        d.text((x, y), t, font=f, fill=INK, anchor="mm")
    # today's block frame and the estate label
    d.rectangle([P((TODAY[0], TODAY[1])), P((TODAY[2], TODAY[3]))], outline=(250, 250, 240), width=3)
    d.text(P((ESTATE[0] + 4, ESTATE[1] + 3)), "THE ESTATE", font=font(18, True), fill=INK)
    d.text(P((hb[0][0] + 2, hb[0][1] - 1)), "HARBOUR", font=font(16, True), fill=INK)
    d.rectangle([P((MAP[0], MAP[1])), P((MAP[2], MAP[3]))], outline=INK, width=3)
    # scale bar
    y = OY + H + 30
    d.line([OX, y, OX + 100 * K, y], fill=INK, width=5)
    d.text((OX + 100 * K + 12, y - 10), "100 m", font=font(18, True), fill=INK)
    d.text((OX + 100 * K + 110, y - 10), "x east, z south (game coordinates); white frame = today's block (95 x 95 m)",
           font=font(16), fill=INK)
    # legend
    x = OX * 2 + W; y = OY
    d.text((x, y), "Version 1 layout (generated)", font=font(30, True), fill=INK); y += 42
    d.text((x, y), "art_src/city/layout_v1.py, seed %d" % L.seed, font=font(17), fill=INK); y += 34
    for c, t in CAT_NAME:
        d.rectangle([x, y, x + 30, y + 20], fill=CAT_COL[c], outline=INK)
        d.text((x + 42, y + 1), t, font=font(16), fill=INK); y += 27
    y += 8
    for col, t in (((132, 126, 122), "city building, 5 storeys (number = block type 1-20)"),
                   ((102, 98, 98), "city building, 8 storeys"), ((82, 80, 84), "tower, 12-16 storeys"),
                   ((128, 124, 120), "estate slab, 3-5 storeys"), ((58, 58, 66), "street; wide = boulevard, avenue"),
                   ((226, 214, 180), "footpath / passage through a block (no cars)"), ((120, 116, 112), "alley through a split block"),
                   ((196, 184, 160), "square"), ((68, 104, 140), "water")):
        d.rectangle([x, y, x + 30, y + 20], fill=col, outline=INK)
        d.text((x + 42, y + 1), t, font=font(16), fill=INK); y += 27
    y += 14
    ov = checks["overlaps"]
    tc = checks["types"]
    lines = [
        "Checks",
        "plots: %d city buildings + %d specials in plots" % (len(L.plots), sum(1 for s in L.specials if s["kind"] == "standalone")),
        "types 1-20: %d to %d each; same type touching: %d" % (tc["count_min"], tc["count_max"], tc["same_type_touching"]),
        "overlaps: %d" % sum(ov.values()),
        "special places: %d / %d placed once" % (checks["specials_placed"], checks["specials_required"]),
        "plots fronting a street: %s" % checks["plots_fronting_a_street"],
        "road network pieces: %s" % checks["road_network_pieces"][:3],
        "longest straight street: %.0f m (%s)" % checks["longest_straight"][0],
        "",
        "Walking at 4.70 m/s (along streets and paths)",
    ]
    for w in checks["walks"]:
        lines.append("%s: %d m, %d s" % (w["route"], w["metres"], w["run_s"]))
    lines += ["", "Chunks of %d m: %d in all, %d with buildings" % (CHUNK, chunks["chunks_total"], chunks["chunks_with_buildings"]),
              "max %d buildings in one chunk, %d in a 5 x 5 window" % (chunks["buildings_per_chunk_max"], chunks["buildings_in_5x5_window_max"])]
    for t in lines:
        d.text((x, y), t, font=font(17 if t in ("Checks",) or t.startswith("Walking") else 15, t == "Checks" or t.startswith("Walking")), fill=INK)
        y += 22
    im.save(path, optimize=True)
    return im.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--no-png", action="store_true")
    a = ap.parse_args()
    L = Layout(a.seed).generate()
    checks = run_checks(L)
    chunks = chunk_stats(L)
    with open(OUT_JSON, "w", encoding="utf8") as f:
        json.dump(to_json(L, checks, chunks), f, indent=1, ensure_ascii=False)
    print("seed", L.seed)
    print("streets %d, footpaths %d, blocks %d, plots %d, towers %d, specials %d, estate slabs %d, parking lots %d" % (
        len(L.streets), len(L.paths), len(L.blocks), len(L.plots), sum(p["tower"] for p in L.plots), len(L.specials),
        len(L.estate_slabs), checks["parking_lots"]))
    for k in ("overlaps", "overlap_examples", "today_on_today_roads", "specials_placed", "specials_required", "specials_missing",
              "specials_duplicated", "notes", "plots_fronting_a_street", "not_fronting", "estate_far_from_lane",
              "road_network_pieces", "walk_network_pieces", "longest_straight", "straights_over_100m", "types"):
        print("%-26s %s" % (k, checks[k]))
    print("walking times at %.2f m/s (sprint %.2f):" % (RUN_SPEED, SPRINT_SPEED))
    for w in checks["walks"]:
        print("  %-38s %5d m  run %4d s  sprint %4d s  (straight line %d m)" % (w["route"], w["metres"], w["run_s"], w["sprint_s"], w["straight_m"]))
    print("chunks", chunks)
    print("wrote", OUT_JSON)
    if not a.no_png:
        print("wrote", OUT_PNG, render(L, checks, chunks, OUT_PNG))


if __name__ == "__main__":
    main()
