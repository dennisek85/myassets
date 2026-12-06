"""The cocaine rooms (K6): the coca bush in four stages, the leaf tarps, soak tubs, presses, misting, steel tubs, the brick
table and a piece of the old baths' pool kerb as real models.
    blender -b --factory-startup -P art_src/coca/build_coca.py                           (all)
    blender -b --factory-startup -P art_src/coca/build_coca.py -- plants soak_tub        (some)
Writes assets/models/coca/<kind>.glb: one merged mesh per kind, vertex colours only (no textures: under the 512 px prop
cap), slot PRP_painted (RoomView / SurfaceLibrary.dress_props give it the props' vertex-colour material).
coca_stage_0..3 carry GREYSCALE vertex colours like art_src/grow/build_grow.py's plant_stage_0..3: RoomView puts
shaders/plant_sway.gdshader on them (vertex colour times a tint, sway growing with height from the foot at y = 0).
Leaves there are single triangles (the leaf material draws both sides): never a face twice.
State pairs keep the same footprint so a swap does not shift: leaf_tarp(_dry) share tarp and rake, soak_tub(_done) share
tub, paddle and bucket.
Look (art bible): a humid, makeshift tropical grow hidden in a run-down Swedish building: green plastic tubs, worn wood,
blue tarps, rusty steel, white buckets, grime low down. Godot space (kit.py): x right, y up, z towards the viewer; feet on
y = 0, centred on x = z = 0; fronts face +z."""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "estate"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import unfight  # noqa: E402
from kit import MODELS, Model, to_b  # noqa: E402

P = "PRP_painted"
OUT = os.path.join(MODELS, "coca")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def lin(h):
    """sRGB hex to the linear values vertex colours carry."""
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def rot_y(x, z, yaw):
    """A local (x, z) offset turned by a box's yaw (kit.box turns about Blender Z = Godot y)."""
    a = math.radians(yaw)
    return x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)


STEEL = lin("#8E9499")
DARK = lin("#34373A")
RUST = lin("#7A4426")
WOOD = lin("#7E6448")
WHITE_PL = lin("#DEDDD4")
MURK = lin("#4A4824")


class Kit(Model):
    def lathe(self, mat, profile, col, n=16, wobble=0.0, seed=1, x=0.0, z=0.0, cols=None, sx=1.0, sz=1.0):
        """Turns a profile [(radius, y), ...] round the y axis (as art_src/amph/build_amph.py), both ends closed.
        cols: one colour per band between rings; the end caps take the nearest band's."""
        rnd = random.Random(seed)
        bm = self.bm(mat)
        rings = []
        for r, y in profile:
            ring = []
            for k in range(n):
                a = 2 * math.pi * k / n
                rr = r * (1 + rnd.uniform(-wobble, wobble))
                ring.append(bm.verts.new(to_b((x + math.cos(a) * rr * sx, y, z + math.sin(a) * rr * sz))))
            rings.append(ring)
        bands = cols or [col] * (len(profile) - 1)
        for j, (A, B) in enumerate(zip(rings, rings[1:])):
            self.paint(bm, [bm.faces.new([A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]]) for k in range(n)], bands[j])
        self.paint(bm, [bm.faces.new(rings[0][::-1])], bands[0])
        self.paint(bm, [bm.faces.new(rings[-1])], bands[-1])

    def rlathe(self, mat, profile, hx, hz, col, x=0.0, z=0.0, ch=.03, cols=None, rust=0.0, seed=1):
        """lathe() for a rectangular tub: each ring a rectangle of half sizes (hx + d, hz + d) with chamfered corners,
        profile [(d, y), ...]. rust: the chance that a face is mottled with rust."""
        rnd = random.Random(seed)
        bm = self.bm(mat)
        rings = []
        for d, y in profile:
            a, b = hx + d, hz + d
            c = min(ch, a * .4, b * .4)
            pts = [(a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b)]
            rings.append([bm.verts.new(to_b((x + px, y, z + pz))) for px, pz in pts])
        n = 8
        bands = cols or [col] * (len(profile) - 1)
        for j, (A, B) in enumerate(zip(rings, rings[1:])):
            for k in range(n):
                f = bm.faces.new([A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]])
                c = bands[j]
                if rnd.random() < rust:
                    c = mix(c, RUST, rnd.uniform(.25, .6))
                self.paint(bm, [f], c)
        self.paint(bm, [bm.faces.new(rings[0][::-1])], bands[0])
        self.paint(bm, [bm.faces.new(rings[-1])], bands[-1])

    def hring(self, mat, c, r, tube_r, col, seg=12, n=3):
        """A flat ring lying in the xz plane (a hoop, a rim, a clamp)."""
        pts = [(c[0] + math.cos(2 * math.pi * k / seg) * r, c[1], c[2] + math.sin(2 * math.pi * k / seg) * r) for k in range(seg)]
        self.tube(mat, pts, tube_r, col, n, closed=True)

    def grid(self, mat, pt, nu, nv, colfn, face=(0, 1, 0)):
        """A grid of quads: pt(i, j) gives the Godot-space point for i in 0..nu, j in 0..nv; colfn(i, j) the quad's colour.
        face: the Godot direction the quads look (the prop material shows one side only); each quad is turned to it."""
        bm = self.bm(mat)
        want = Vector(to_b(face))
        V = [[bm.verts.new(to_b(pt(i, j))) for j in range(nv + 1)] for i in range(nu + 1)]
        for i in range(nu):
            for j in range(nv):
                f = bm.faces.new([V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]])
                f.normal_update()
                if f.normal.dot(want) < 0:
                    f.normal_flip()
                self.paint(bm, [f], colfn(i, j))

    def flat_leaf(self, c, yaw, L, W, col, tilt=0.0, curl=0.0):
        """A small loose leaf lying flat (tarp, liquid): base, tip, a raised midrib point and two edge points; curl lifts
        the edges (dried leaves)."""
        bm = self.bm(P)
        a, t = math.radians(yaw), math.radians(tilt)
        def put(lx, ly, lz):
            ly2 = ly + lx * math.sin(t)
            return to_b((c[0] + lx * math.cos(a) + lz * math.sin(a), c[1] + ly2, c[2] - lx * math.sin(a) + lz * math.cos(a)))
        v = [bm.verts.new(put(*p)) for p in ((-L / 2, 0, 0), (L / 2, 0, 0), (0, W * .12, 0),
                                              (-L * .05, curl, W / 2), (-L * .05, curl, -W / 2))]
        fs = [bm.faces.new([v[0], v[3], v[2]]), bm.faces.new([v[2], v[3], v[1]]),  # wound to face up
              bm.faces.new([v[0], v[2], v[4]]), bm.faces.new([v[2], v[1], v[4]])]
        self.paint(bm, fs, col)

    def finish(self, grime=0.3, grime_h=0.3, spread=0.07, seed=3):
        """Worn: each face a little lighter or darker, and dirt rising from the floor (as art_src/amph/build_amph.py)."""
        rnd = random.Random(seed)
        for bm in self.bms.values():
            lay = bm.loops.layers.float_color["Col"]
            for f in bm.faces:
                k = 1 + rnd.uniform(-spread, spread)
                for lp in f.loops:
                    t = max(0.0, min(1.0, lp.vert.co.z / grime_h))
                    g = (1 - grime) + grime * (t * t * (3 - 2 * t))
                    c = lp[lay]
                    lp[lay] = (*(mix((0.09, 0.075, 0.06), c[:3], g)[i] * k for i in range(3)), 1.0)

    def save(self):
        """kit.Model.export, with unfight.clean() before the glTF is written; XY centred, lowest point 0."""
        me = bpy.data.meshes.new(self.name)
        final = bmesh.new()
        final.loops.layers.float_color.new("Col")
        for i, (m, bm) in enumerate(self.bms.items()):
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            for f in bm.faces:
                f.material_index, f.smooth = i, True
            t = bpy.data.meshes.new("tmp")
            bm.to_mesh(t)
            bm.free()
            final.from_mesh(t)
            me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        final.to_mesh(me)
        final.free()
        xs, ys, zs = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices], [v.co.z for v in me.vertices]
        shift = Vector((-(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2, -min(zs)))
        for v in me.vertices:
            v.co += shift
        me.set_sharp_from_angle(angle=math.radians(getattr(self, "sharp", 40)))     # plants: 70, leaves shade round
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = me.color_attributes.find("Col")
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        unfight.clean([ob])
        ob.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
        for o in bpy.context.scene.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, self.name + ".glb"), export_format='GLB', use_selection=True, export_yup=True,
                                  export_apply=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=False)
        me.calc_loop_triangles()
        xs, ys, zs = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices], [v.co.z for v in me.vertices]
        print("COCA %-14s tris=%5d surfaces=%d size x %.3f z %.3f h %.3f  min y %.4f  centre %.4f %.4f"
              % (self.name, len(me.loop_triangles), len(me.materials), max(xs) - min(xs), max(ys) - min(ys), max(zs), min(zs),
                 (max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2))
        bpy.data.objects.remove(ob, do_unlink=True)


# ------------------------------------------------------------------ the coca bush: greyscale, tinted by RoomView's sway shader
# A woody shrub: thin straight stems branching upward, small oval leaves alternating along the twigs and clustered toward
# their ends (no serrated fan leaves). As build_grow.py: grey values only, leaves single triangles.
STEM_G = 0.36
UP = Vector((0, 1, 0))


def _g(v):
    v = max(0.0, min(1.0, v))
    return (v, v, v)


def tris(m, mat, pts, vals, faces):
    """Triangles from Godot-space points, one grey value per point."""
    bm = m.bm(mat)
    lay = bm.loops.layers.float_color["Col"]
    vs = [bm.verts.new(to_b(p)) for p in pts]
    for f in faces:
        try:
            fa = bm.faces.new([vs[i] for i in f])
        except ValueError:
            continue
        for lp, i in zip(fa.loops, f):
            lp[lay] = (*_g(vals[i]), 1.0)


def coca_leaf(pts, vals, faces, base, d, u, L, W, shade):
    """One flat oval leaf from base along d (its face towards u): base, a midrib point, the tip and two edge points a
    side, six triangles, a shallow V along the midrib and the tip a little lighter."""
    w = d.cross(u).normalized()
    def mid(t):
        return base + d * (L * t) + u * (L * (.08 * t - .12 * t * t))
    b = len(pts); pts.append(mid(0)); vals.append(shade - .04)
    c = len(pts); pts.append(mid(.5) + u * (W * .06)); vals.append(shade)
    tip = len(pts); pts.append(mid(1)); vals.append(shade + .1)
    for side in (-1, 1):
        e1 = len(pts); pts.append(mid(.3) + w * (side * W * .5) - u * (W * .1)); vals.append(shade + .03)
        e2 = len(pts); pts.append(mid(.7) + w * (side * W * .4) - u * (W * .1)); vals.append(shade + .06)
        for f in ((b, e1, c), (c, e1, e2), (c, e2, tip)):
            faces.append(f if side > 0 else (f[0], f[2], f[1]))


def _basis(d):
    p = d.orthogonal().normalized()
    return p, d.cross(p).normalized()


def shoot(m, p0, d, L, r, depth, rnd, S, leaves, ends):
    """A straight-ish twig from p0 along d, bending a little upward; leaves alternate along its outer part and crowd at
    the end; side twigs if depth > 0."""
    path = [Vector(p0)]
    dr = Vector(d).normalized()
    for _ in range(3):
        dr = (dr + UP * S["bend"]).normalized()
        path.append(path[-1] + dr * (L / 3))
    m.tube(P, [tuple(p) for p in path], [r, r * .8, r * .6, r * .4], (STEM_G,) * 3, 4 if r > .003 else 3)
    def at(t):
        s = min(2.999, t * 3)
        k = int(s)
        return path[k] + (path[k + 1] - path[k]) * (s - k)
    def dir_at(t):
        k = min(2, int(t * 3))
        return (path[k + 1] - path[k]).normalized()
    n = max(2, int(round(S["leaves"] * L / S["twig"])))
    phi = rnd.uniform(0, 6.3)
    for i in range(n):
        t = S["leaf_from"] + (1 - S["leaf_from"]) * (i / (n - 1)) ** .7       # crowding toward the end
        phi += 2.4 + rnd.uniform(-.3, .3)                                         # alternate, spiralling round the twig
        td = dir_at(t)
        p, q = _basis(td)
        o = p * math.cos(phi) + q * math.sin(phi)
        ld = (td * rnd.uniform(.35, .7) + o).normalized()
        u = UP - ld * UP.dot(ld)
        u = u.normalized() if u.length > 1e-4 else p
        size = S["leaf"] * (.65 + .45 * math.sin(math.pi * min(1.0, .25 + .75 * i / n))) * rnd.uniform(.85, 1.1)
        if i == n - 1:
            size *= .6
        leaves.append((at(t) + o * r * .5, ld, u, size, .5 + .22 * t + rnd.uniform(-.04, .04)))
    ends.append((path[-1], dr))
    if depth > 0:
        for k in range(S["kids"]):
            t = .38 + .42 * k / max(1, S["kids"] - 1)
            td = dir_at(t)
            p, q = _basis(td)
            a = phi + k * 2.2 + rnd.uniform(-.4, .4)
            o = p * math.cos(a) + q * math.sin(a)
            cd = (td + o * .8 + UP * .15).normalized()
            shoot(m, at(t), cd, L * S["kid_len"] * rnd.uniform(.85, 1.1), r * .5, depth - 1, rnd, S, leaves, ends)


def fit_height(m, h):
    """Scales the whole model so its top is at h (Godot y = Blender z); proportions stay."""
    top = max(v.co.z for bm in m.bms.values() for v in bm.verts)
    low = min(v.co.z for bm in m.bms.values() for v in bm.verts)
    k = h / (top - low)
    for bm in m.bms.values():
        for v in bm.verts:
            v.co *= k


STAGES = [
    # h: height; stem: main stem (length, radius); shoots: count, length, elevation (deg); depth/kids/kid_len: side twigs;
    # leaves: leaves per `twig` metres of twig; leaf: leaf length (m); berries: tiny berries near the twig ends
    dict(h=.18, stem=(.15, .0035), shoots=0, sl=0, el=0, depth=0, kids=0, kid_len=0, leaves=0, twig=1, leaf=.045,
         leaf_from=.5, bend=.1, berries=0),
    dict(h=.40, stem=(.17, .005), shoots=3, sl=.24, el=55, depth=0, kids=0, kid_len=0, leaves=10, twig=.24, leaf=.042,
         leaf_from=.3, bend=.2, berries=0),
    dict(h=.62, stem=(.2, .008), shoots=5, sl=.38, el=50, depth=1, kids=2, kid_len=.5, leaves=12, twig=.38, leaf=.048,
         leaf_from=.3, bend=.2, berries=0),
    dict(h=.80, stem=(.22, .011), shoots=7, sl=.5, el=46, depth=1, kids=3, kid_len=.5, leaves=14, twig=.5, leaf=.052,
         leaf_from=.32, bend=.2, berries=10),
]


def coca_plant(stage):
    S = STAGES[stage]
    rnd = random.Random(60 + stage)
    m = Kit("coca_stage_%d" % stage)
    m.sharp = 70
    sl, sr = S["stem"]
    lean = Vector((rnd.uniform(-.02, .02), 0, rnd.uniform(-.02, .02)))
    stem = [Vector((0, sl * k / 4, 0)) + lean * (k / 4) ** 2 for k in range(5)]
    m.tube(P, [tuple(p) for p in stem], [sr, sr * .92, sr * .85, sr * .78, sr * .72], (STEM_G,) * 3, 5)
    leaves, ends = [], []
    if stage == 0:
        # a rooted cutting: a cut stick with three leaves from a node near the top and a tiny new bud
        top = stem[-1]
        for k, a in enumerate((.3, 2.4, 4.4)):
            o = Vector((math.sin(a), 0, math.cos(a)))
            ld = (o + UP * (.6 + .15 * k)).normalized()
            u = (UP - ld * UP.dot(ld)).normalized()
            leaves.append((top - UP * (.012 + .008 * k) + o * sr, ld, u, S["leaf"] * (1 - .12 * k), .58 + .06 * k))
        leaves.append((top + UP * .002, (UP + Vector((.2, 0, .1))).normalized(), Vector((1, 0, 0)), .016, .78))
    else:
        for k in range(S["shoots"]):
            a = 2 * math.pi * k / S["shoots"] + rnd.uniform(-.3, .3)
            el = math.radians(S["el"] + rnd.uniform(-10, 10))
            d = Vector((math.sin(a) * math.cos(el), math.sin(el), math.cos(a) * math.cos(el)))
            t = .55 + .45 * k / max(1, S["shoots"] - 1)
            s = min(3.999, t * 4)
            j = int(s)
            base = stem[j] + (stem[j + 1] - stem[j]) * (s - j)
            shoot(m, base, d, S["sl"] * rnd.uniform(.85, 1.1), sr * .55, S["depth"], rnd, S, leaves, ends)
        for k in range(3 if stage == 1 else 2):                 # a few leaves on the main stem's top
            a = rnd.uniform(0, 6.3)
            o = Vector((math.sin(a), 0, math.cos(a)))
            ld = (o + UP * .8).normalized()
            leaves.append((stem[-1] - UP * .01 * k, ld, (UP - ld * UP.dot(ld)).normalized(), S["leaf"] * .8, .72))
    pts, vals, faces = [], [], []
    for base, ld, u, size, shade in leaves:
        coca_leaf(pts, vals, faces, base, ld, u, size, size * .45, shade)
    tris(m, P, pts, vals, faces)
    if S["berries"]:                                           # small berries on short stalks near the twig ends
        bm = m.bm(P)
        lay = bm.loops.layers.float_color["Col"]
        for p, d in rnd.sample(ends, min(S["berries"], len(ends))):
            c = p - d * rnd.uniform(.03, .08) + Vector((rnd.uniform(-.01, .01), -.012, rnd.uniform(-.01, .01)))
            res = bmesh.ops.create_icosphere(bm, subdivisions=0, radius=1.0)
            for v in res["verts"]:
                v.co = to_b(c + Vector((v.co.x, v.co.z * 1.3, v.co.y)) * .0055)
            for fa in {f for v in res["verts"] for f in v.link_faces}:
                for lp in fa.loops:
                    lp[lay] = (*_g(.3), 1.0)
    fit_height(m, S["h"])
    m.save()


def plants():
    for s in range(4):
        coca_plant(s)


def coca_stage_0():
    coca_plant(0)


def coca_stage_1():
    coca_plant(1)


def coca_stage_2():
    coca_plant(2)


def coca_stage_3():
    coca_plant(3)


# ------------------------------------------------------------------ leaf tarps: a blue tarp on the floor, leaves on it, a rake
TW, TD = 1.1, .8


def tarp_h(x, z):
    """The tarp's height: a few low creases, a fold across, the edges turned up a little."""
    e = min(TW / 2 - abs(x), TD / 2 - abs(z))
    h = .004 + .003 * (math.sin(x * 9.0 + 1.0) * math.sin(z * 7.0) + 1) / 2
    h += .007 * math.exp(-((x - .28) / .03) ** 2)
    return h + .018 * max(0.0, 1 - e / .07) ** 2


def _tarp(m, rnd):
    blue, blue2 = lin("#2C5C9A"), lin("#264F86")
    nu, nv = 22, 16
    m.grid(P, lambda i, j: (-TW / 2 + TW * i / nu, tarp_h(-TW / 2 + TW * i / nu, -TD / 2 + TD * j / nv), -TD / 2 + TD * j / nv),
           nu, nv, lambda i, j: mix(blue, blue2, rnd.uniform(0, 1)))
    # the rolled hem round the edge and the steel eyelets at the corners and halfway
    edge = []
    for k in range(12):
        x = -TW / 2 + TW * k / 12
        edge.append((x, -TD / 2))
    for k in range(8):
        edge.append((TW / 2, -TD / 2 + TD * k / 8))
    for k in range(12):
        edge.append((TW / 2 - TW * k / 12, TD / 2))
    for k in range(8):
        edge.append((-TW / 2, TD / 2 - TD * k / 8))
    m.tube(P, [(x, tarp_h(x, z), z) for x, z in edge], .006, mix(blue2, DARK, .2), 3, closed=True)
    for sx in (-1, 0, 1):
        for sz in (-1, 1):
            x, z = sx * (TW / 2 - .03), sz * (TD / 2 - .03)
            m.hring(P, (x, tarp_h(x, z) + .004, z), .008, .0025, lin("#B8B4A8"), seg=6)


def _rake(m):
    """A wooden leaf rake lying across the tarp, head down in the leaves."""
    a, b = Vector((-.42, .055, .28)), Vector((.3, .05, -.22))
    m.tube(P, [tuple(a), tuple(b)], .013, WOOD, 6)
    d = (b - a).normalized()
    s = Vector((-d.z, 0, d.x))
    yaw = math.degrees(math.atan2(-d.z, d.x))
    hc = b + d * .02
    m.box(P, tuple(hc), (.04, .03, .3), mix(WOOD, DARK, .15), yaw=yaw)
    for k in range(7):
        t = hc + s * (-.13 + .26 * k / 6) + d * .045
        m.box(P, (t.x, .04, t.z), (.06, .012, .012), mix(WOOD, DARK, .1), yaw=yaw)
    m.cyl(P, (a.x, a.y, a.z), .016, .02, DARK, n=6, axis='x')


def leaf_tarp():
    m = Kit("leaf_tarp")
    rnd = random.Random(31)
    _tarp(m, rnd)
    greens = [lin(h) for h in ("#4E8A2E", "#5E9A34", "#3F7A28", "#6BA63C", "#467F2A")]
    for _ in range(420):
        x, z = rnd.uniform(-.5, .5), rnd.uniform(-.34, .34)
        heap = .035 * math.exp(-((x + .1) / .28) ** 2 - (z / .2) ** 2)          # heaped higher in the middle
        y = tarp_h(x, z) + .004 + rnd.uniform(0, .008) + heap * rnd.uniform(.4, 1.0)
        L = rnd.uniform(.025, .05)
        m.flat_leaf((x, y, z), rnd.uniform(0, 360), L, L * rnd.uniform(.42, .5), rnd.choice(greens),
                    tilt=rnd.uniform(-12, 12), curl=L * .04)
    _rake(m)
    m.finish(grime=.15, grime_h=.05, spread=.06)
    m.save()


def leaf_tarp_dry():
    m = Kit("leaf_tarp_dry")
    rnd = random.Random(32)
    _tarp(m, rnd)
    olives = [lin(h) for h in ("#7A7A3A", "#8A8248", "#6B6A34", "#8E8A56", "#74703C")]
    for _ in range(330):
        x, z = rnd.uniform(-.5, .5), rnd.uniform(-.34, .34)
        heap = .012 * math.exp(-((x + .1) / .32) ** 2 - (z / .24) ** 2)
        y = tarp_h(x, z) + .004 + rnd.uniform(0, .005) + heap * rnd.uniform(.3, 1.0)
        L = rnd.uniform(.024, .042)
        W = L * rnd.uniform(.3, .38)
        m.flat_leaf((x, y, z), rnd.uniform(0, 360), L, W, rnd.choice(olives), tilt=rnd.uniform(-15, 15), curl=W * .45)
    _rake(m)
    m.finish(grime=.15, grime_h=.05, spread=.06)
    m.save()


# ------------------------------------------------------------------ soak tubs: a blue plastic tub (soaking / drained, paste)
TUB_X = -.12
BUCKET = (.4, .2)


def _tub_wall(y):
    """The inner wall's radius at height y (it tapers to the floor)."""
    return .285 + .05 * (y - .06) / .46


def _tub(m, floor_y, cols_in):
    blue = lin("#2D6A9A")
    inner = mix(blue, lin("#BFD0D8"), .25)
    prof = [(.3, 0.0), (.31, .012), (.35, .52), (.362, .53), (.362, .55), (.338, .55), (_tub_wall(.52), .52)]
    cols = [blue, blue, blue, blue, blue, inner]
    for y, c in cols_in:                                         # down the inner wall, the stain bands given
        prof.append((_tub_wall(y), y))
        cols.append(c)
    prof.append((_tub_wall(floor_y), floor_y))
    cols.append(inner)
    m.lathe(P, prof, blue, n=20, x=TUB_X, cols=cols)
    for s in (-1, 1):                                            # moulded handles under the rim
        m.box(P, (TUB_X + s * .37, .5, 0), (.03, .03, .16), mix(blue, DARK, .2), bevel=.006)


def _bucket(m, fill_y, fill_col):
    """A white 20 l bucket beside the tub, filled to fill_y."""
    bx, bz = BUCKET
    prof = [(.12, 0.0), (.125, .01), (.145, .33), (.152, .335), (.152, .35), (.14, .35), (.137, .33), (.12 + .017 * (fill_y - .02) / .31, fill_y - .02)]
    m.lathe(P, prof, WHITE_PL, n=14, x=bx, z=bz)
    r = .12 + .017 * (fill_y - .01) / .31 + .002
    m.lathe(P, [(r, fill_y - .01), (r, fill_y)], fill_col, n=14, x=bx, z=bz)
    m.hring(P, (bx, .3, bz), .148, .004, mix(WHITE_PL, DARK, .1), seg=14)            # a moulded hoop
    m.tube(P, [(bx - .152, .32, bz), (bx - .11, .42, bz + .02), (bx, .45, bz + .03), (bx + .11, .42, bz + .02), (bx + .152, .32, bz)],
           .003, lin("#9A9A94"), 4)                                                     # the wire handle


def _paddle(m):
    """A wooden stirring paddle leaning in the tub."""
    a, b = (TUB_X - .1, .3, -.08), (TUB_X - .33, .9, -.2)
    m.tube(P, [a, b], .014, WOOD, 6)
    m.box(P, (TUB_X - .08, .25, -.07), (.09, .16, .015), mix(WOOD, DARK, .25), yaw=-27, roll=-21)


def soak_tub():
    m = Kit("soak_tub")
    rnd = random.Random(41)
    level = .5
    stain = mix(lin("#2D6A9A"), MURK, .5)
    _tub(m, level - .03, [(level + .006, stain)])
    r = _tub_wall(level) + .002
    m.lathe(P, [(r, level - .01), (r, level)], MURK, n=20, x=TUB_X)                    # the murky liquid, opaque
    leafc = [lin(h) for h in ("#4F6A26", "#5D7428", "#435A22", "#6A7A30")]
    for _ in range(46):
        a, rr = rnd.uniform(0, 6.3), .29 * math.sqrt(rnd.random())
        L = rnd.uniform(.025, .045)
        m.flat_leaf((TUB_X + math.cos(a) * rr, level + .002 + rnd.uniform(0, .004), math.sin(a) * rr), rnd.uniform(0, 360),
                    L, L * .45, rnd.choice(leafc), tilt=rnd.uniform(-6, 6), curl=L * .05)
    _paddle(m)
    # the bucket full of fresh leaves waiting to go in
    _bucket(m, .3, lin("#3F7428"))
    greens = [lin(h) for h in ("#4E8A2E", "#5E9A34", "#3F7A28", "#6BA63C")]
    for _ in range(26):
        a, rr = rnd.uniform(0, 6.3), .13 * math.sqrt(rnd.random())
        L = rnd.uniform(.025, .045)
        m.flat_leaf((BUCKET[0] + math.cos(a) * rr, .302 + rnd.uniform(0, .02), BUCKET[1] + math.sin(a) * rr), rnd.uniform(0, 360),
                    L, L * .45, rnd.choice(greens), tilt=rnd.uniform(-15, 15), curl=L * .05)
    m.finish(grime=.3, grime_h=.25, spread=.05)
    m.save()


def soak_tub_done():
    m = Kit("soak_tub_done")
    rnd = random.Random(42)
    inner = mix(lin("#2D6A9A"), lin("#BFD0D8"), .25)
    tide = mix(inner, MURK, .55)
    _tub(m, .06, [(.506, mix(inner, MURK, .3)), (.494, tide), (.3, mix(inner, MURK, .25)), (.12, mix(inner, MURK, .4))])
    # the pale paste settled on the floor: a lumpy cake with a wet darker skin at the edge, a few spent leaves in it
    paste = lin("#D8CFB4")
    m.lathe(P, [(.272, .055), (.275, .1), (.25, .118), (.17, .13), (.06, .135), (.01, .135)], paste, n=16, x=TUB_X, wobble=.05,
            seed=5, cols=[mix(paste, MURK, .35), mix(paste, MURK, .15), paste, mix(paste, lin("#F2EEE2"), .4), paste])
    for _ in range(14):
        a, rr = rnd.uniform(0, 6.3), .23 * math.sqrt(rnd.random())
        L = rnd.uniform(.02, .035)
        y = .135 - .03 * (rr / .24) ** 2 + .004
        m.flat_leaf((TUB_X + math.cos(a) * rr, y, math.sin(a) * rr), rnd.uniform(0, 360), L, L * .4, lin("#4A3E22"),
                    tilt=rnd.uniform(-10, 10), curl=L * .1)
    _paddle(m)
    _bucket(m, .17, MURK)                                     # the drained liquid
    m.finish(grime=.3, grime_h=.25, spread=.05)
    m.save()


# ------------------------------------------------------------------ coca_press: a red H-frame with a bottle jack (the upgrade)
def coca_press():
    m = Kit("coca_press")
    red, red2 = lin("#A8261E"), lin("#8E1F19")
    for s in (-1, 1):
        m.box(P, (s * .22, .03, 0), (.09, .06, .42), red2)                                 # feet
        m.box(P, (s * .22, .47, 0), (.06, .82, .08), red)                                  # posts (tops inside the beam)
        for sz in (-1, 1):                                                                  # braces from the feet
            m.tube(P, [(s * .22, .06, sz * .18), (s * .22, .26, sz * .04)], .012, red2, 4)
    m.box(P, (0, .86, 0), (.56, .08, .12), red)                                            # the top beam
    m.box(P, (0, .08, 0), (.36, .04, .2), mix(red2, DARK, .3))                             # base plate between the posts
    for s in (-1, 1):
        m.box(P, (s * .22, .867, .062), (.07, .05, .004), lin("#E0D7B8"))                 # bolt plates at the beam ends
    # the bottle jack: yellow body, steel ram, saddle, pump lever out to the front
    yel = lin("#C9A21E")
    m.lathe(P, [(.055, .1), (.06, .11), (.06, .14), (.045, .15), (.045, .29), (.035, .3)], yel, n=12)
    m.cyl(P, (0, .335, 0), .025, .08, lin("#B9BEC2"), n=10)                               # the ram
    m.cyl(P, (0, .379, 0), .032, .008, DARK, n=10)                                         # saddle
    m.cyl(P, (.05, .13, .03), .012, .04, DARK, n=6)                                        # pump socket
    m.tube(P, [(.05, .15, .03), (.12, .2, .18), (.16, .24, .32)], .009, lin("#2A2B2D"), 6)  # the lever
    m.cyl(P, (-.05, .125, .04), .008, .02, lin("#6A6E72"), n=6, axis='z')                  # release valve
    # moving platen on the ram, two return springs to the beam
    m.box(P, (0, .398, 0), (.36, .03, .16), STEEL)
    for s in (-1, 1):
        pts = [(s * .15 + .012 * math.cos(k * 1.1), .413 + .405 * k / 36, .05 + .012 * math.sin(k * 1.1)) for k in range(37)]
        m.tube(P, pts, .0025, lin("#9A9EA2"), 3)
    # the steel mould box with its lid block and a spacer to the beam
    mould = lin("#5E6469")
    m.rlathe(P, [(0, .413), (0, .6), (-.012, .6), (-.012, .47)], .08, .08, mould, ch=.005, rust=.25, seed=3)
    m.box(P, (0, .575, 0), (.15, .05, .15), lin("#E9E7DE"))                               # the pressed cake showing
    m.box(P, (0, .625, 0), (.17, .05, .17), mould)                                         # lid block
    m.box(P, (0, .735, 0), (.1, .17, .1), lin("#4C5156"))                                  # spacer
    m.finish(grime=.3, grime_h=.3, spread=.05)
    m.save()


# ------------------------------------------------------------------ press_basic: a hand screw press on a wooden stool
def press_basic():
    m = Kit("press_basic")
    wood, wood2 = lin("#7E6448"), lin("#6A523A")
    m.box(P, (0, .34, 0), (.38, .04, .34), wood, bevel=.006)                              # seat
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box(P, (sx * .145, .16, sz * .125), (.04, .34, .04), wood2, pitch=sz * 4, roll=-sx * 4)
    for sz in (-1, 1):                                                                      # stretchers
        m.box(P, (0, .1, sz * .132), (.3, .03, .025), wood2)
    m.box(P, (.155, .1, 0), (.025, .03, .25), wood2)
    # the press: cast iron base, two posts, cross head, the screw with a T-bar, the follower plate and a small mould
    iron, iron2 = lin("#2F3A36"), lin("#3E4A45")
    m.box(P, (0, .37, 0), (.26, .02, .18), iron)
    for sx in (-1, 1):
        m.cyl(P, (sx * .1, .47, 0), .011, .18, STEEL, n=8)
        m.cyl(P, (sx * .1, .568, 0), .017, .014, DARK, n=6)                               # nuts on top
    m.box(P, (0, .545, 0), (.25, .032, .06), iron2)                                       # cross head
    m.cyl(P, (0, .545, 0), .026, .05, iron2, n=10)                                         # its boss
    m.cyl(P, (0, .53, 0), .009, .14, lin("#A4A8AA"), n=8)                                 # the screw
    m.cyl(P, (0, .595, 0), .014, .02, DARK, n=8)
    m.cyl(P, (0, .595, 0), .007, .3, lin("#A4A8AA"), n=6, axis='x')                       # the T-bar
    for sx in (-1, 1):
        m.cyl(P, (sx * .155, .595, 0), .012, .015, lin("#1E1F20"), n=6, axis='x')
    m.box(P, (0, .465, 0), (.12, .015, .12), STEEL)                                        # follower plate
    m.rlathe(P, [(0, .38), (0, .45), (-.008, .45), (-.008, .41)], .065, .065, lin("#5E6469"), ch=.004, rust=.3, seed=4)
    m.box(P, (0, .43, 0), (.11, .04, .11), lin("#E9E7DE"))                                 # the cake inside
    m.finish(grime=.32, grime_h=.25, spread=.06)
    m.save()


# ------------------------------------------------------------------ misting: water barrel, pump, hose up a pole, three nozzles
def misting():
    m = Kit("misting")
    bx = -.12
    white = lin("#E2E2DA")
    m.lathe(P, [(.2, 0.0), (.215, .015), (.225, .1), (.232, .12), (.225, .14), (.225, .5), (.232, .52), (.225, .54),
                (.222, .6), (.2, .62)], white, n=16, x=bx)
    m.cyl(P, (bx + .08, .628, .05), .04, .02, lin("#2C5E9A"), n=10)                       # filler cap
    m.cyl(P, (bx - .07, .626, -.06), .02, .014, lin("#2C5E9A"), n=8)                       # vent
    m.box(P, (bx, .35, .222), (.14, .1, .004), lin("#C9C2A8"), yaw=0)                      # a scrawled tape label
    m.cyl(P, (bx + .12, .05, .19), .018, .04, DARK, n=6, axis='z')                         # outlet tap low down
    # the pump on the floor in front of the barrel, its suction hose from the tap
    px, pz = .22, .16
    m.box(P, (px, .03, pz), (.18, .06, .12), DARK)                                         # base
    m.cyl(P, (px - .03, .1, pz), .05, .1, lin("#2B4E7A"), n=10, axis='x')                 # motor
    m.cyl(P, (px + .045, .1, pz), .04, .05, lin("#3A3D40"), n=8, axis='x')                # pump head
    m.box(P, (px - .03, .16, pz), (.06, .03, .05), lin("#2A2B2D"))                         # terminal box
    m.tube(P, [(bx + .12, .05, .21), (.06, .03, .23), (px + .07, .06, pz + .03)], .009, lin("#1E1F20"), 5)
    m.tube(P, [(px - .08, .07, pz - .04), (px - .2, .01, pz - .2), (px - .5, .01, pz - .3)], .004, lin("#18191A"), 4)  # mains
    # the pole clamped to the barrel's side, the hose winding up it, a T-bar with three nozzles at the top
    ox, oz = .125, -.04
    m.cyl(P, (ox, .86, oz), .013, 1.48, STEEL, n=8)
    for y in (.25, .5):
        m.box(P, (ox - .02, y, oz), (.05, .025, .04), lin("#5A5E62"))                       # strap clamps
    hose = [(px + .07, .12, pz)]
    for k in range(14):
        y = .2 + 1.28 * k / 13
        a = k * 1.3
        hose.append((ox + .03 * math.cos(a), y, oz + .03 * math.sin(a)))
    m.tube(P, hose, .006, lin("#202325"), 4)
    m.cyl(P, (ox, 1.575, oz), .02, .02, DARK, n=8)
    m.cyl(P, (ox, 1.56, oz), .009, .44, STEEL, n=6, axis='z')                               # the bar
    for dz in (-.2, 0, .2):
        if dz:
            m.cyl(P, (ox, 1.55, oz + dz), .012, .03, lin("#B8B2A2"), n=6)                    # nozzles pointing down
        else:
            m.cyl(P, (ox + .02, 1.55, oz), .012, .03, lin("#B8B2A2"), n=6)
    m.finish(grime=.3, grime_h=.3, spread=.05)
    m.save()


# ------------------------------------------------------------------ steel_tubs: two steel soaking tubs side by side (upgrade)
def steel_tubs():
    m = Kit("steel_tubs")
    rnd = random.Random(51)
    steel = lin("#7E8489")
    for k, (x, lvl) in enumerate(((-.32, .4), (.32, .34))):
        hx, hz = .29, .215
        inner = mix(steel, DARK, .15)
        m.rlathe(P, [(-.02, 0.0), (0, .02), (0, .47), (.01, .485), (.01, .5), (-.012, .5), (-.018, .48), (-.018, lvl - .03)],
                 hx, hz, steel, x=x, ch=.03, rust=.18, seed=7 + k,
                 cols=[steel, steel, steel, steel, steel, inner, inner])
        m.rlathe(P, [(-.0175, lvl - .01), (-.0175, lvl)], hx, hz, MURK, x=x, ch=.03)        # the liquid, opaque
        for _ in range(26):
            L = rnd.uniform(.025, .045)
            m.flat_leaf((x + rnd.uniform(-.24, .24), lvl + .002 + rnd.uniform(0, .004), rnd.uniform(-.17, .17)), rnd.uniform(0, 360),
                        L, L * .45, mix(lin("#4F6A26"), lin("#6A6030"), rnd.random()), tilt=rnd.uniform(-6, 6), curl=L * .05)
        m.cyl(P, (x + .12, .06, .245), .015, .04, STEEL, n=6, axis='z')                        # drain tap at the front
        m.box(P, (x + .12, .085, .26), (.012, .04, .012), lin("#B8281E"))
        m.box(P, (x - .1, .3, .227), (.12, .05, .004), mix(steel, RUST, .6))                   # a rust streak
    m.finish(grime=.3, grime_h=.3, spread=.05)
    m.save()


# ------------------------------------------------------------------ brick_table: a worn table, scale, bricks, film, a powder tray
def brick_table():
    m = Kit("brick_table")
    rnd = random.Random(61)
    wood, wood2 = lin("#8A6E4E"), lin("#6E5640")
    m.box(P, (0, .83, 0), (1.4, .04, .7), wood, bevel=.006)                               # top
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box(P, (sx * .64, .405, sz * .29), (.06, .81, .06), wood2)                   # legs
    for sz in (-1, 1):
        m.box(P, (0, .76, sz * .3), (1.2, .1, .025), wood2)                                 # aprons
        m.box(P, (0, .15, sz * .29), (1.22, .04, .03), wood2)                               # low stretchers
    for sx in (-1, 1):
        m.box(P, (sx * .64, .76, 0), (.025, .1, .52), wood2)
    m.box(P, (0, .172, 0), (1.22, .012, .55), mix(wood2, DARK, .2))                         # bottom shelf
    m.box(P, (.35, .228, -.05), (.3, .1, .22), lin("#9A8058"))                              # a cardboard box on it
    for _ in range(6):                                                                       # stains and knife marks on the top
        m.box(P, (rnd.uniform(-.6, .6), .8505, rnd.uniform(-.3, .3)), (rnd.uniform(.05, .15), .001, rnd.uniform(.03, .1)),
              mix(wood, DARK, rnd.uniform(.25, .45)), yaw=rnd.uniform(0, 180))
    # the digital scale: body, steel platform, a slanted display with a green readout
    m.box(P, (-.45, .868, -.08), (.24, .036, .28), lin("#2C2E31"), bevel=.006)
    m.box(P, (-.45, .892, -.12), (.2, .012, .17), lin("#B9BEC2"))
    m.box(P, (-.45, .9, .03), (.18, .03, .05), lin("#1E1F21"), pitch=-25)
    m.box(P, (-.45, .906, .045), (.1, .016, .004), lin("#6FB34A"), pitch=-25)
    # three pressed bricks wrapped in film, a brown tape band and a stamp on each
    film, tape = lin("#E7E6DE"), lin("#A8823C")
    for k, yaw in enumerate((6, -4, 11)):
        y = .85 + .028 + k * .056
        m.box(P, (.02, y, -.08), (.22, .055, .13), mix(film, lin("#D9D6C8"), rnd.random()), bevel=.008, yaw=yaw)
        ox, oz = rot_y(.05, 0, yaw)
        m.box(P, (.02 + ox, y, -.08 + oz), (.035, .059, .134), tape, yaw=yaw)
        ox, oz = rot_y(-.05, .01, yaw)
        m.box(P, (.02 + ox, y + .0285, -.08 + oz), (.04, .002, .04), lin("#2A2A2C"), yaw=yaw)
    # the cling film roll
    m.cyl(P, (.15, .886, .2), .035, .3, lin("#D8DCDA"), n=12, axis='x')
    m.cyl(P, (.15, .886, .2), .018, .31, lin("#9A7E52"), n=8, axis='x')
    m.box(P, (.15, .852, .26), (.28, .002, .09), lin("#E2E6E4"))                            # a pulled-out sheet
    # the tray of white powder, a card and a spoon
    steel = lin("#A3A9AD")
    tx, tz = .45, -.05
    m.box(P, (tx, .854, tz), (.34, .008, .25), mix(steel, DARK, .15))
    for sz in (-1, 1):
        m.box(P, (tx, .866, tz + sz * .128), (.35, .032, .008), steel)
    for sx in (-1, 1):
        m.box(P, (tx + sx * .174, .866, tz), (.008, .032, .25), steel)
    powder = lin("#F2F1EC")
    m.lathe(P, [(.13, .857), (.1, .866), (.05, .878), (.01, .882)], powder, n=12, x=tx - .02, z=tz, wobble=.12, seed=9, sz=.75)
    m.box(P, (tx + .1, .8605, tz + .07), (.085, .002, .054), lin("#3E6FA8"), yaw=20)       # a plastic card
    m.tube(P, [(tx - .2, .855, tz + .2), (tx - .1, .858, tz + .14)], .004, lin("#B9BEC2"), 4)
    m.lathe(P, [(.004, .856), (.016, .858), (.018, .862)], lin("#B9BEC2"), n=8, x=tx - .09, z=tz + .135)
    m.finish(grime=.3, grime_h=.35, spread=.05)
    m.save()


# ------------------------------------------------------------------ pool_kerb: 4 m of tiled pool edge with a rusty ladder rail
def pool_kerb():
    m = Kit("pool_kerb")
    rnd = random.Random(71)
    L, H, D = 4.0, .235, .165                                   # length, body height, half depth (the nosing adds .015)
    white, blue, chip, grout = lin("#DCE6E6"), lin("#2F6FA8"), lin("#7C7A72"), lin("#B5BDBA")
    nx = 32                                                      # 12.5 cm tiles along the kerb
    def tile(base, i, j):
        if rnd.random() < .07:
            return mix(chip, DARK, rnd.uniform(0, .3))           # a chipped tile, the concrete showing
        c = mix(base, grout, .25) if (i + j) % 2 else base
        return mix(c, lin("#A79F86"), rnd.uniform(0, .2))       # yellowed
    # top: three rows across, the front row blue (the pool edge stripe)
    m.grid(P, lambda i, j: (-L / 2 + L * i / nx, H, -D + 2 * D * j / 3), nx, 3,
           lambda i, j: tile(blue if j == 2 else white, i, j))
    # front (+z, the pool side): blue band at the top, white below
    m.grid(P, lambda i, j: (-L / 2 + L * i / nx, H * j / 2, D), nx, 2, lambda i, j: tile(blue if j == 1 else white, i, j), face=(0, 0, 1))
    # back (-z): white tiles, dirtier
    m.grid(P, lambda i, j: (-L / 2 + L * i / nx, H * j / 2, -D), nx, 2, lambda i, j: mix(tile(white, i, j), DARK, .15), face=(0, 0, -1))
    for sx in (-1, 1):                                          # the cut ends: bare concrete
        m.grid(P, lambda i, j, sx=sx: (sx * L / 2, H * j, -D + 2 * D * i), 1, 1, lambda i, j: lin("#8A877E"), face=(sx, 0, 0))
    m.tube(P, [(-L / 2 + .001, H, D), (L / 2 - .001, H, D)], .015, mix(blue, white, .3), 6)   # the rounded nosing
    # a rusty ladder rail: two handrails rising from the top and curving down over the pool side, two treads
    rust = mix(lin("#8A8E90"), RUST, .55)
    for sx in (-.22, .22):
        x = 1.1 + sx
        m.cyl(P, (x, H + .006, -.06), .035, .012, mix(rust, DARK, .3), n=8)                # the escutcheon
        m.tube(P, [(x, H, -.06), (x, .62, -.06), (x, .84, .0), (x, .88, .14), (x, .8, .27), (x, .58, .33), (x, .3, .34), (x, .06, .34)],
               .02, rust, 6)
    for y in (.42, .16):
        m.box(P, (1.1, y, .34), (.42, .025, .07), mix(rust, DARK, .2))
    m.finish(grime=.35, grime_h=.15, spread=.06)
    m.save()


KINDS = {f.__name__: f for f in (plants, coca_stage_0, coca_stage_1, coca_stage_2, coca_stage_3, leaf_tarp, leaf_tarp_dry,
                                  soak_tub, soak_tub_done, coca_press, press_basic, misting, steel_tubs, brick_table, pool_kerb)}
DEFAULT = [k for k in KINDS if not k.startswith("coca_stage_")]
want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else DEFAULT
for k in want:
    KINDS[k]()
print("COCA DONE")
