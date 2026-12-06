"""The boiler house grow kit (night plan 4, step 5d): pots, drying rack, grow lamp rig, water tank and fan as real models.
    blender -b --factory-startup -P art_src/grow/build_grow.py                     (all)
    blender -b --factory-startup -P art_src/grow/build_grow.py -- plants grow_tent  (some)
Writes assets/models/grow/<kind>.glb: one merged mesh per kind, vertex colours only (no textures: under the 512 px prop cap),
slots PRP_painted (vertex colour), PRP_concrete and PRP_bulb (the lamp's light face; GrowView / the boiler house give it a glow).
W6 adds plant_stage_0..3, drying_bundle (greyscale vertex colours: the game tints them by ripeness) and grow_tent. Sizes match GrowView's old plain shapes so stations and colliders stay where they were:
pots 0.36 m high from y 0.02 with the soil disc at 0.365-0.405; the rack's posts at x = +-0.9, 1.6 m high, bar at y 1.56;
the lamp rig as BuildingAssembler's frame (posts at z = +-1.75, beam at 1.86).
Look (art bible): worn, practical Swedish basement workshop: faded plastic, galvanised steel with rust, grime low down.
Godot space (kit.py): x right, y up, z towards the viewer; feet on y = 0, centred on x = z = 0."""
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

P, CON, BULB = "PRP_painted", "PRP_concrete", "PRP_bulb"
OUT = os.path.join(MODELS, "grow")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def lin(h):
    """sRGB hex to the linear values vertex colours carry."""
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


class Kit(Model):
    def lathe(self, mat, profile, col, n=18, wobble=0.0, seed=1, x=0.0, z=0.0):
        """Turns a profile [(radius, y), ...] round the y axis; the first ring is closed at the bottom, the last one too
        (pots: outer wall up, over the rim, inner wall down to the soil floor)."""
        rnd = random.Random(seed)
        bm = self.bm(mat)
        noise = [[rnd.uniform(-wobble, wobble) for _ in range(n)] for _ in profile]
        rings = []
        for j, (r, y) in enumerate(profile):
            ring = []
            for k in range(n):
                a = 2 * math.pi * k / n
                rr = r * (1 + noise[j][k])
                ring.append(bm.verts.new(to_b((x + math.cos(a) * rr, y, z + math.sin(a) * rr))))
            rings.append(ring)
        fs = []
        for A, B in zip(rings, rings[1:]):
            for k in range(n):
                fs.append(bm.faces.new([A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]]))
        fs.append(bm.faces.new(rings[0][::-1]))
        fs.append(bm.faces.new(rings[-1]))
        self.paint(bm, fs, col)
        return fs

    def finish(self, grime=0.32, grime_h=0.28, spread=0.07, seed=3):
        """Worn: each face a little lighter or darker, and dirt rising from the floor."""
        rnd = random.Random(seed)
        for m, bm in self.bms.items():
            if m == BULB:
                continue
            lay = bm.loops.layers.float_color["Col"]
            for f in bm.faces:
                k = 1 + rnd.uniform(-spread, spread)
                for lp in f.loops:
                    h = lp.vert.co.z
                    t = max(0.0, min(1.0, h / grime_h))
                    g = (1 - grime) + grime * (t * t * (3 - 2 * t))
                    c = lp[lay]
                    dirt = (0.09, 0.075, 0.06)
                    lp[lay] = (*(mix(dirt, c[:3], g)[i] * k for i in range(3)), 1.0)

    def save(self):
        """kit.Model.export, with unfight.clean() before the glTF is written."""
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
        shift = Vector((-(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2, -min(zs)))   # AGENTS.md: XY centred, lowest point 0
        for v in me.vertices:
            v.co += shift
        me.set_sharp_from_angle(angle=math.radians(getattr(self, "sharp", 40)))     # plants: 70, so the bud lumps shade round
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
        print("GROW %-14s tris=%5d surfaces=%d size x %.2f z %.2f h %.2f  min y %.3f  centre %.3f %.3f"
              % (self.name, len(me.loop_triangles), len(me.materials), max(xs) - min(xs), max(ys) - min(ys), max(zs), min(zs),
                 (max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2))
        bpy.data.objects.remove(ob, do_unlink=True)


# ------------------------------------------------------------------ pots (0.36 m high from y 0.02, soil at 0.365-0.405)
def saucer(m, r, col):
    m.lathe(P, [(r - .02, 0.0), (r - .005, .004), (r + .008, .026), (r - .004, .026), (r - .018, .011)], col, n=18)


def pot_basic():
    m = Kit("pot_basic")
    terra = lin("#5A3A2A")
    saucer(m, .195, mix(terra, (0, 0, 0), .25))
    m.lathe(P, [(.172, .02), (.181, .034), (.231, .338), (.246, .345), (.248, .38), (.229, .38), (.216, .33), (.206, .30)], terra, n=18)
    # a sun-bleached price sticker and a moulded band under the rim
    m.box(P, (0, .25, .227), (.06, .04, .006), lin("#B9B2A0"), pitch=-9)
    m.finish(grime=.38, grime_h=.2)
    m.save()


def pot_fabric():
    m = Kit("pot_fabric")
    felt = lin("#26292C")
    m.lathe(P, [(.236, .0), (.249, .03), (.256, .17), (.253, .33), (.247, .362), (.252, .372), (.243, .384), (.231, .376), (.226, .35), (.222, .30)],
            felt, n=20, wobble=.018, seed=7)
    for sx in (-1, 1):    # carry handles: straps sewn on the sides
        m.box(P, (sx * .262, .33, 0), (.014, .03, .14), lin("#1A1C1E"))
        m.box(P, (sx * .270, .395, 0), (.012, .03, .14), lin("#1A1C1E"))
        for dz in (-.06, .06):
            m.box(P, (sx * .266, .362, dz), (.012, .06, .022), lin("#1A1C1E"))
    m.box(P, (0, .2, .259), (.012, .3, .008), lin("#3A3D40"))     # the seam
    m.finish(grime=.45, grime_h=.16, spread=.05)
    m.save()


def pot_tub():
    m = Kit("pot_tub")
    blue = lin("#2F5E7E")
    m.lathe(P, [(.262, .0), (.276, .025), (.326, .336), (.348, .344), (.35, .38), (.326, .38), (.314, .33), (.304, .30)], blue, n=22)
    for sx in (-1, 1):    # moulded lugs to lift it by
        m.box(P, (sx * .362, .356, 0), (.04, .028, .16), mix(blue, (0, 0, 0), .15), bevel=.006)
    for k in range(6):    # stiffening ribs down the wall
        a = 2 * math.pi * (k + .5) / 6
        r = .30
        m.box(P, (math.cos(a) * r, .19, math.sin(a) * r), (.02, .26, .02), mix(blue, (0, 0, 0), .1), yaw=-math.degrees(a), pitch=0)
    m.finish(grime=.4, grime_h=.22)
    m.save()


# ------------------------------------------------------------------ drying rack (posts at x = +-0.9, bar at 1.56)
def drying_rack():
    m = Kit("drying_rack")
    steel = lin("#6B6E70")
    rust = lin("#5A3A24")
    for sx in (-.9, .9):
        m.box(P, (sx, .83, 0), (.055, 1.58, .055), steel)                        # square tube upright (thick enough for 2 px at game distance)
        m.box(P, (sx, .03, 0), (.05, .04, .62), mix(steel, rust, .35))          # foot
        for dz in (-.31, .31):
            m.box(P, (sx, .018, dz), (.055, .036, .04), lin("#1A1A1A"))           # rubber cap
        for dz in (-1, 1):                                                       # brace from foot to upright
            m.tube(P, [(sx, .05, dz * .26), (sx, .36, dz * .02)], .011, steel, 6)
        m.box(P, (sx, 1.61, 0), (.046, .02, .046), lin("#202020"))                # plastic end cap
    m.tube(P, [(-.94, 1.56, 0), (.94, 1.56, 0)], .026, steel, 8)                  # the hanging bar
    m.tube(P, [(-.9, .34, 0), (.9, .34, 0)], .013, mix(steel, rust, .2), 6)      # lower stay
    for i in range(4):                                                           # S-hooks where the bundles hang (GrowView)
        x = -.6 + .4 * i
        pts = [(x, 1.585, -.01), (x, 1.59, .02), (x, 1.56, .03), (x, 1.535, .0), (x, 1.515, -.02), (x, 1.49, .0)]
        m.tube(P, pts, .006, lin("#4A4C4E"), 5, cap=True)
    m.finish(grime=.3, grime_h=.35, spread=.1)
    m.save()


# ------------------------------------------------------------------ grow lamp rig (as BuildingAssembler's frame)
def grow_lamp():
    m = Kit("grow_lamp")
    steel = lin("#5E6164")
    dark = lin("#1E2022")
    for pz in (-1.75, 1.75):
        m.box(P, (0, .95, pz), (.05, 1.82, .05), steel)
        m.box(P, (0, .02, pz), (.46, .04, .06), mix(steel, lin("#5A3A24"), .3))
        for dx in (-1, 1):
            m.tube(P, [(dx * .2, .05, pz), (0, .34, pz)], .01, steel, 6)
    m.box(P, (0, 1.88, 0), (.08, .06, 3.6), steel)                      # top beam
    for pz in (-.9, .9):                                               # two LED panels on ratchet hangers
        m.box(P, (0, 1.55, pz), (.30, .05, 1.20), dark, bevel=.008)
        for k in range(5):                                             # cooling fins on top
            m.box(P, (-.1 + .05 * k, 1.585, pz), (.012, .02, 1.1), mix(dark, steel, .35))
        m.box(BULB, (0, 1.519, pz), (.26, .008, 1.12), (1.0, 1.0, 1.0))    # the light face, below the housing
        for dx in (-.12, .12):
            for dz in (-.5, .5):
                m.tube(P, [(dx * .3, 1.85, pz + dz * .9), (dx, 1.577, pz + dz)], .006, lin("#2A2A2A"), 4)
        m.box(P, (0, 1.70, pz), (.06, .04, .1), lin("#2B2B2B"))           # ratchet
    m.box(P, (.02, 1.82, -1.3), (.12, .07, .24), lin("#3A3C3E"))          # driver box on the beam
    m.tube(P, [(.03, 1.82, -1.45), (.03, 1.82, -1.74), (.03, .12, -1.74), (.03, .05, -1.79)], .008, dark, 5)   # mains lead
    m.finish(grime=.25, grime_h=.4)
    m.save()


# ------------------------------------------------------------------ water tank: a 200 l barrel on two blocks, a tap and a hose
def water_tank():
    m = Kit("water_tank")
    blue = lin("#3E5C6E")
    for dz in (-.16, .16):
        m.box(CON, (0, .1, dz), (.44, .2, .19), lin("#8B8A84"))          # breeze blocks
    m.lathe(P, [(.27, .2), (.29, .23), (.29, .45), (.302, .47), (.29, .49), (.29, .79), (.302, .81), (.29, .83), (.29, 1.04), (.27, 1.07),
                (.08, 1.08)], blue, n=22)
    m.cyl(P, (.12, 1.085, -.05), .055, .03, lin("#2C4250"), n=12)       # screw lid
    m.cyl(P, (0, .3, .305), .018, .05, lin("#8C7A4A"), n=8, axis='z')      # brass tap
    m.box(P, (0, .3, .335), (.04, .014, .014), lin("#8C1E1A"))
    # green garden hose coiled on a hook on the side
    m.box(P, (.30, .86, 0), (.03, .03, .06), lin("#3A3A3A"))
    pts = []
    for k in range(29):
        a = 2 * math.pi * k / 14
        pts.append((.33 + .012 * (k / 28), .74 + math.sin(a) * .13, math.cos(a) * .13))
    m.tube(P, pts, .013, lin("#2F5A30"), 5)
    m.finish(grime=.35, grime_h=.45)
    m.save()


# ------------------------------------------------------------------ fan: an old floor fan, yellowed plastic
def fan():
    m = Kit("fan")
    plastic = lin("#B8B2A2")
    m.lathe(P, [(.17, 0.0), (.175, .015), (.16, .045), (.05, .06)], plastic, n=18)            # round foot
    m.cyl(P, (0, .58, 0), .016, 1.04, lin("#8E8C86"), n=8)                                     # pole
    m.cyl(P, (0, 1.06, 0), .03, .06, plastic, n=10)                                            # collar
    m.cyl(P, (0, 1.12, .02), .075, .17, plastic, n=14, axis='z')                               # motor
    m.cyl(P, (0, 1.12, -.075), .05, .04, plastic, n=12, axis='z')                              # back cap
    c = (0, 1.12, .17)
    for dz, r in ((-.035, .225), (.035, .225)):                                                 # the guard's two rims
        m.ring(P, (c[0], c[1], c[2] + dz), r, .014, plastic, seg=24, n=4)
    m.tube(P, [(0, c[1], c[2] - .035), (0, c[1], c[2] + .035)], [.215, .215], mix(plastic, (0, 0, 0), .55), 24, cap=False)   # the guard's band
    # the wire guard as two shallow domes, darker than the plastic: single wires are thinner than a pixel at game distance and blink
    for sgn in (-1, 1):
        prof = [(.215, c[2] + sgn * .035), (.16, c[2] + sgn * .055), (.08, c[2] + sgn * .066), (.0, c[2] + sgn * .068)]
        bm = m.bm(P)
        rings = []
        for r, zz in prof[:-1]:
            rings.append([bm.verts.new(to_b((math.cos(2 * math.pi * k / 24) * r, c[1] + math.sin(2 * math.pi * k / 24) * r, zz))) for k in range(24)])
        tip = bm.verts.new(to_b((0, c[1], prof[-1][1])))
        fs = [bm.faces.new([A[k], A[(k + 1) % 24], B[(k + 1) % 24], B[k]]) for A, B in zip(rings, rings[1:]) for k in range(24)]
        fs += [bm.faces.new([rings[-1][k], rings[-1][(k + 1) % 24], tip]) for k in range(24)]
        m.paint(bm, fs, mix(plastic, (0, 0, 0), .45))
    m.cyl(P, (0, c[1], c[2] + .06), .035, .012, plastic, n=12, axis='z')                       # badge on the front
    for k in range(3):                                                                         # blades
        a = 2 * math.pi * k / 3
        tip = (math.cos(a) * .19, c[1] + math.sin(a) * .19, c[2])
        side = (math.cos(a + .55) * .17, c[1] + math.sin(a + .55) * .17, c[2] + .012)
        m.quad(P, [(0, c[1], c[2] - .005), side, tip, (math.cos(a - .25) * .09, c[1] + math.sin(a - .25) * .09, c[2] - .008)], lin("#9A9686"))
    m.box(P, (.0, .03, .19), (.05, .012, .03), lin("#6A2A20"))                                 # switch on the foot
    m.finish(grime=.3, grime_h=.15)
    m.save()




# ------------------------------------------------------------------ W6: plants, drying bundle, grow tent
# Plants and the bundle carry GREYSCALE vertex colours: GrowView multiplies them by a green that changes with ripeness.
# Leaves are single triangles (the leaf material draws both sides): never a face twice.
STEM = (0.45, 0.45, 0.45)


def _g(v):
    v = max(0.0, min(1.0, v))
    return (v, v, v)


def tris(m, mat, pts, vals, faces):
    """Triangles from Godot-space points, one grey value per point."""
    bm = m.bm(mat)
    lay = bm.loops.layers.float_color["Col"]
    vs = [bm.verts.new(to_b(p)) for p in pts]
    out = []
    for f in faces:
        try:
            fa = bm.faces.new([vs[i] for i in f])
        except ValueError:
            continue
        for lp, i in zip(fa.loops, f):
            lp[lay] = (*_g(vals[i]), 1.0)
        out.append(fa)
    return out


def leaflet(pts, vals, faces, base, d, u, L, W, shade, droop, K, rise=0.08, crease=0.22, tipboost=0.22):
    """One serrated leaflet along d (up u): midrib at K stations, a tooth at each inner station and a notch between."""
    w = d.cross(u).normalized()
    def mid(t):
        return base + d * (L * t) + u * (L * (rise * t - droop * t * t))
    def width(t):
        return W * math.sin(math.pi * min(1.0, t ** 0.85)) if 0 < t < 1 else 0.0
    i0 = len(pts)
    M = []
    for j in range(K + 1):
        t = j / K
        M.append(len(pts)); pts.append(mid(t)); vals.append(max(.5, shade + tipboost * t))
    for side in (-1, 1):
        E = {}
        for h in range(1, 2 * K):
            t = h / (2 * K)
            tooth = h % 2 == 0
            tt = min(.97, t + (.035 if tooth else 0))
            wd = width(tt) * (1.0 if tooth else 0.62)
            E[h] = len(pts)
            pts.append(mid(tt) + w * (side * wd) - u * (crease * wd))
            vals.append(max(.5, shade + tipboost * tt + .03))
        for j in range(K):
            a, b = M[j], M[j + 1]
            n = E[2 * j + 1]
            ta = E.get(2 * j)
            tb = E.get(2 * j + 2)
            fs = []
            if ta is not None:
                fs.append((a, ta, n))
            fs.append((a, n, b))
            if tb is not None:
                fs.append((b, n, tb))
            for f in fs:
                faces.append(f if side > 0 else (f[0], f[2], f[1]))
    return i0


def fan_leaf(m, base, fwd, up, size, fingers, shade, droop=0.3, step=0.5, width=0.16, K=None, rnd=None):
    """A palmate fan leaf: `fingers` leaflets fanning from base round fwd, in the plane across up."""
    f = Vector(fwd).normalized()
    u = Vector(up) - f * Vector(up).dot(f)
    u = u.normalized() if u.length > 1e-6 else Vector((0, 1, 0))
    s = f.cross(u).normalized()
    pts, vals, faces = [], [], []
    half = (fingers - 1) / 2
    for i in range(fingers):
        k = i - half
        a = k * step
        L = size * max(.25, 1 - 0.23 * abs(k))
        d = f * math.cos(a) + s * math.sin(a)
        kk = K if K else (3 if L > .1 else 2)
        j = rnd.uniform(-.025, .025) if rnd else 0
        leaflet(pts, vals, faces, Vector(base), d, u, L, L * width, shade + j - .05 * abs(k) / max(1, half), droop * (1 + .3 * abs(k) / max(1, half)), kk)
    return tris(m, P, pts, vals, faces)


def blob(m, c, axis, ra, rc, rnd, light=(.86, 1.0), speck=.16):
    """A bud lump: an icosahedron stretched along axis, light grey, a few darker faces for the pistils."""
    bm = m.bm(P)
    lay = bm.loops.layers.float_color["Col"]
    ax = Vector(axis).normalized()
    p = ax.orthogonal().normalized(); q = ax.cross(p)
    spin = rnd.uniform(0, 6.3)
    p, q = p * math.cos(spin) + q * math.sin(spin), q * math.cos(spin) - p * math.sin(spin)
    res = bmesh.ops.create_icosphere(bm, subdivisions=0, radius=1.0)
    for v in res["verts"]:
        x, y, z = v.co.x, v.co.y, v.co.z
        k = 1 + rnd.uniform(-.12, .12)
        v.co = to_b(Vector(c) + (ax * (z * ra) + p * (x * rc) + q * (y * rc)) * k)
    for fa in {f for v in res["verts"] for f in v.link_faces}:
        g = .72 if rnd.random() < speck else rnd.uniform(*light)
        for lp in fa.loops:
            lp[lay] = (*_g(g), 1.0)


def cola(m, tip, axis, length, r, rnd, n=None, sugar=3, shade=.62, side=.45):
    """A dense bud cola from tip along axis: overlapping lumps tapering to the top, calyx lumps on the sides,
    little sugar leaves poking out."""
    ax = Vector(axis).normalized()
    p = ax.orthogonal().normalized(); q = ax.cross(p)
    n = n or max(3, int(length / (r * 1.05)))
    sp = length / n
    for j in range(n):
        t = (j + .5) / n
        rr = r * (1 - .4 * t)
        a = rnd.uniform(0, 6.3)
        off = (p * math.cos(a) + q * math.sin(a)) * (rr * .3)
        blob(m, Vector(tip) + ax * (length * t) + off, ax, max(sp * .95, rr * 1.1) * rnd.uniform(.9, 1.15), rr * rnd.uniform(.85, 1.1), rnd)
        if rnd.random() < side:
            a += math.pi * rnd.uniform(.7, 1.3)
            side = p * math.cos(a) + q * math.sin(a)
            blob(m, Vector(tip) + ax * (length * t) + side * (rr * .75), ax * .7 + side * .3, rr * .7, rr * .5, rnd)
    blob(m, Vector(tip) + ax * (length + r * .25), ax, r * .45, r * .3, rnd)      # the pointed top
    for j in range(sugar):
        a = 2 * math.pi * j / sugar + rnd.uniform(-.4, .4)
        out = p * math.cos(a) + q * math.sin(a)
        b = Vector(tip) + ax * (length * rnd.uniform(.15, .75)) + out * r * .55
        fan_leaf(m, b, out * .7 + ax * .7, ax, r * 1.5, 3, shade, droop=.15, step=.45, width=.16, K=2, rnd=rnd)


def fit_height(m, h):
    """Scales the whole model so its top is at h (Godot y = Blender z); proportions stay."""
    top = max(v.co.z for bm in m.bms.values() for v in bm.verts)
    low = min(v.co.z for bm in m.bms.values() for v in bm.verts)
    k = h / (top - low)
    for bm in m.bms.values():
        for v in bm.verts:
            v.co *= k
    return k


def _bezier(a, b, c, t):
    return a * (1 - t) ** 2 + b * (2 * t * (1 - t)) + c * (t * t)


def _leaf_pair(m, at, yaw, el, size, fingers, shade, droop, rnd, petiole=.5, tilt=.25, count=2):
    """Opposite fan leaves on stalks from a stem node (count 1: just one)."""
    for side in (0, math.pi)[:count]:
        a = yaw + side + rnd.uniform(-.2, .2)
        e = el + rnd.uniform(-.12, .12)
        out = Vector((math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)))
        base = Vector(at) + out * (size * petiole)
        m.tube(P, [tuple(at), tuple(base)], max(.0012, size * .018), STEM, 3, cap=False)
        up = Vector((0, 1, 0)) + Vector((math.cos(a), 0, -math.sin(a))) * rnd.uniform(-tilt, tilt)
        fan_leaf(m, base, out, up, size, fingers, shade, droop=droop, rnd=rnd)


STAGES = [
    # h: height (m); nodes: main-stem leaf pairs bottom to top (leaflet length m, fingers); stem: radius at the foot;
    # shoots: nodes with small side shoots; branches: nodes with a branch each side; colas: flowering
    dict(h=.15, nodes=[(.045, 3), (.05, 5)], stem=.0022, shoots=(), branches=(), colas=False),
    dict(h=.40, nodes=[(.06, 5), (.1, 7), (.12, 7), (.11, 7), (.07, 5)], stem=.0045, shoots=(1, 2), branches=(), colas=False),
    dict(h=.65, nodes=[(.11, 7), (.14, 7), (.15, 7), (.14, 7), (.11, 7), (.07, 5)], stem=.0075, shoots=(0,), branches=(1, 2, 3), colas=False),
    dict(h=.85, nodes=[(.13, 7), (.15, 7), (.15, 7), (.13, 7), (.1, 5), (.07, 5)], stem=.0095, shoots=(), branches=(1, 2, 3), colas=True),
]


def plant(stage):
    S = STAGES[stage]
    rnd = random.Random(40 + stage)
    m = Kit("plant_stage_%d" % stage)
    m.sharp = 70
    H = S["h"]
    n = len(S["nodes"])
    top = H * (.78 if S["colas"] else .88)
    lean = Vector((rnd.uniform(-.015, .015), 0, rnd.uniform(-.015, .015))) * H
    def stem_at(t):
        return Vector((0, top * t, 0)) + lean * (t * t)
    sr = S["stem"]
    m.tube(P, [tuple(stem_at(k / 6)) for k in range(7)], [sr * (1 - .6 * k / 6) for k in range(7)], STEM, 5)
    if stage == 0:       # the two round seed leaves, low down
        at = stem_at(.22)
        for side in (0, math.pi):
            out = Vector((math.sin(side + .3), .2, math.cos(side + .3))).normalized()
            fan_leaf(m, at, out, (0, 1, 0), .02, 1, .6, droop=.1, width=.4, K=3, rnd=rnd)
    for i, (size, fingers) in enumerate(S["nodes"]):
        hf = i / max(1, n - 1)
        t = (.5 + .4 * hf) if stage == 0 else (.07 + .89 * hf ** .95)
        at = stem_at(t)
        yaw = i * math.pi / 2 + .4
        shade = .52 + .26 * hf
        _leaf_pair(m, at, yaw, .2 + .5 * hf, size, fingers, shade, .4 - .22 * hf, rnd, petiole=.5 - .25 * hf)
        if i in S["shoots"]:
            _leaf_pair(m, at + Vector((0, .006, 0)), yaw + math.pi / 2, .9, .035, 3, shade + .12, .1, rnd, petiole=.4)
        if i in S["branches"]:
            for side in (0, math.pi):
                a = yaw + side + math.pi / 2 + rnd.uniform(-.25, .25)
                out = Vector((math.sin(a), 0, math.cos(a)))
                bl = H * ((.62 - .1 * i) * .95 if S["colas"] else .52 - .07 * i)
                p0 = at
                p1 = at + out * (bl * .4) + Vector((0, bl * .12, 0))
                p2 = at + out * (bl * .5) + Vector((0, bl * .88, 0))
                path = [_bezier(p0, p1, p2, k / 4) for k in range(5)]
                m.tube(P, [tuple(p) for p in path], [sr * .55 * (1 - .5 * k / 4) for k in range(5)], STEM, 4)
                mid = _bezier(p0, p1, p2, .45)
                bsize = size * .72
                if S["colas"]:      # a big fan leaf just under the cola, sticking out between the colas
                    _leaf_pair(m, _bezier(p0, p1, p2, .62), a + math.pi / 2 + rnd.uniform(-.5, .5), .35, size * .85, 7, shade + .08, .3, rnd, petiole=.35, count=1)
                    d = (p2 - p1).normalized()
                    cola(m, path[-1] - d * .02, d, bl * .36, .032, rnd, sugar=2, shade=.66)
                else:
                    _leaf_pair(m, mid, a + math.pi / 2, .3 + .2 * hf, size * .85, 7, shade + .05, .3, rnd, petiole=.35)
                    _leaf_pair(m, path[-1], a, .75, size * .62, 5, shade + .16, .15, rnd, petiole=.15)
    tip = stem_at(1.0)
    if S["colas"]:
        cola(m, tip - Vector((0, .03, 0)), (lean.x * 3, 1, lean.z * 3), .2, .045, rnd, sugar=3, shade=.66)
    else:      # the new growth at the top: small upright leaves
        _leaf_pair(m, tip, 1.3, 1.0, S["nodes"][-1][0] * .6, 3 if stage < 2 else 5, .82, .1, rnd, petiole=.1)
    fit_height(m, H)
    m.save()


def plants():
    for s in range(4):
        plant(s)


# ------------------------------------------------------------------ the drying bundle: cut branches hanging head down from a tie
def drying_bundle():
    rnd = random.Random(77)
    m = Kit("drying_bundle")
    m.sharp = 70
    knot = Vector((0, .36, 0))
    for i in range(5):
        a = 2 * math.pi * i / 5 + rnd.uniform(-.3, .3)
        out = Vector((math.sin(a), 0, math.cos(a)))
        L = rnd.uniform(.27, .32)
        lo = knot + out * (L * rnd.uniform(.18, .28)) - Vector((0, L, 0))
        mid = knot + out * .02 - Vector((0, L * .4, 0))
        path = [_bezier(knot + Vector((0, .02, 0)) + out * .004, mid, lo, k / 4) for k in range(5)]
        m.tube(P, [tuple(p) for p in path], [.0045, .004, .0035, .003, .0028], STEM, 4)
        d = (lo - mid).normalized()
        # the cola at the branch tip (now the bottom), and smaller buds up the stem
        cola(m, lo - d * .11, d, .11, .018, rnd, n=5, sugar=1, shade=.6, side=.3)
        for t in (.6,):
            p = _bezier(knot, mid, lo, t)
            blob(m, p + out * .01, d, .02, .011, rnd, light=(.8, .95))
        # dried leaves hanging limp along the stem
        for t in (.42,):
            p = _bezier(knot, mid, lo, t)
            b = a + rnd.uniform(-1, 1)
            o2 = Vector((math.sin(b), 0, math.cos(b)))
            fan_leaf(m, p + o2 * .006, o2 * .45 + Vector((0, -1, 0)), o2, .06, 3, .58, droop=-.15, step=.35, width=.13, K=2, rnd=rnd)
    # the string: wound round the stems, a loop over the hook
    grey = (.3, .3, .3)
    for dy in (0.0, .01):
        _ring_y(m, P, (0, .345 + dy, 0), .014, .0025, grey, seg=8, n=3)
    pts = []
    for k in range(9):
        a = math.pi * 2 * k / 8
        pts.append((0, .37 + .022 - math.cos(a) * .022, math.sin(a) * .016))
    m.tube(P, pts, .0022, grey, 3, closed=True)
    m.save()


# ------------------------------------------------------------------ grow tent: 1.2 x 1.2 x 2.0 m, black outside, silver inside, front half open
def _panel(m, o, a, b, nu, nv, col, bulge=0.0, nrm=(0, 0, 0), wob=0.0, rnd=None):
    """A grid from corner o along a and b; bulge pushes the middle along nrm, wob wrinkles the inner points."""
    bm = m.bm(P)
    o, a, b, nrm = Vector(o), Vector(a), Vector(b), Vector(nrm)
    V = []
    for j in range(nv + 1):
        row = []
        for i in range(nu + 1):
            s, t = i / nu, j / nv
            p = o + a * s + b * t + nrm * (bulge * math.sin(math.pi * s) * math.sin(math.pi * t))
            if wob and 0 < i < nu and 0 < j < nv:
                p += nrm * rnd.uniform(-wob, wob)
            row.append(bm.verts.new(to_b(p)))
        V.append(row)
    fs = [bm.faces.new([V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]]) for j in range(nv) for i in range(nu)]
    m.paint(bm, fs, col)
    return fs


def grow_tent():
    rnd = random.Random(12)
    m = Kit("grow_tent")
    black, silver, edge = lin("#1B1C1E"), lin("#A9ADB2"), lin("#2C2D30")
    W, D, Hh, T = .6, .6, 2.0, .012                 # half width, half depth, height, fabric gap (outside to lining)
    # outside: back, left, right, top
    _panel(m, (-W, 0, -D), (2 * W, 0, 0), (0, Hh, 0), 4, 8, black, .02, (0, 0, -1), .004, rnd)
    _panel(m, (-W, 0, D), (0, 0, -2 * D), (0, Hh, 0), 4, 8, black, .02, (-1, 0, 0), .004, rnd)
    _panel(m, (W, 0, -D), (0, 0, 2 * D), (0, Hh, 0), 4, 8, black, .02, (1, 0, 0), .004, rnd)
    _panel(m, (-W, Hh, -D), (2 * W, 0, 0), (0, 0, 2 * D), 4, 4, mix(black, lin("#5A5650"), .3), -.025, (0, 1, 0), .004, rnd)   # dust on top
    # lining: the same walls a little inside, the floor tray too
    w, d = W - T, D - T
    _panel(m, (-w, T, -d), (2 * w, 0, 0), (0, Hh - 2 * T, 0), 4, 8, silver, .02, (0, 0, -1), .003, rnd)
    _panel(m, (-w, T, d), (0, 0, -2 * d), (0, Hh - 2 * T, 0), 4, 8, silver, .02, (-1, 0, 0), .003, rnd)
    _panel(m, (w, T, -d), (0, 0, 2 * d), (0, Hh - 2 * T, 0), 4, 8, silver, .02, (1, 0, 0), .003, rnd)
    _panel(m, (-w, Hh - T, -d), (2 * w, 0, 0), (0, 0, 2 * d), 4, 4, silver, -.025, (0, 1, 0), .0, rnd)
    _panel(m, (-w, T, -d), (2 * w, 0, 0), (0, 0, 2 * d), 4, 4, mix(silver, lin("#5A5248"), .35))
    # the front: a U-zipped door (x -0.5..0.5); the left half closed, the right half rolled up to the top
    x0, x1, y0, y1 = -.5, .5, .1, 1.78
    for (xa, xb, ya, yb, nu, nv) in ((-W, x0, 0, Hh, 1, 8), (x1, W, 0, Hh, 1, 8), (x0, x1, y1, Hh, 4, 1), (x0, x1, 0, y0, 4, 1), (x0, 0.0, y0, y1, 2, 7)):
        _panel(m, (xa, ya, D), (xb - xa, 0, 0), (0, yb - ya, 0), nu, nv, black)
        _panel(m, (xa, max(ya, T), d), (xb - xa, 0, 0), (0, min(yb, Hh - T) - max(ya, T), 0), nu, nv, silver)
    # the cut edges of the opening (the fabric's thickness)
    for a, b in (((0, y0, D), (0, y1, D)), ((x1, y0, D), (x1, y1, D)), ((0, y0, D), (x1, y0, D)), ((0, y1, D), (x1, y1, D))):
        a, b = Vector(a), Vector(b)
        m.quad(P, [tuple(a), tuple(b), tuple(b - Vector((0, 0, T))), tuple(a - Vector((0, 0, T)))], edge)
    # the rolled-up flap, its two toggle straps, silver showing at the roll's ends
    m.cyl(P, (.25, y1 - .015, D + .055), .055, .5, black, n=10, axis='x')
    for sx in (.03, .47):
        m.cyl(P, (sx - .015 if sx < .1 else sx + .015, y1 - .015, D + .055), .045, .004, silver, n=10, axis='x')
    for sx in (.1, .4):
        m.box(P, (sx, y1 + .05, D + .062), (.025, .2, .006), edge)
        m.box(P, (sx, y1 - .07, D + .111), (.025, .03, .006), edge)
    # zips: the U round the door and the seam down the middle, the pull hanging off the open side
    zip_c = lin("#3E3F42")
    m.box(P, (x0, (y0 + y1) / 2 + .03, D + .004), (.012, y1 - y0 + .06, .006), zip_c)
    m.box(P, (x1, (y0 + y1) / 2 + .03, D + .004), (.012, y1 - y0 + .06, .006), zip_c)
    m.box(P, (-.25, y0, D + .004), (.5, .012, .006), zip_c)
    m.box(P, (0.0, (y0 + y1) / 2, D + .004), (.012, y1 - y0, .006), zip_c)
    m.box(P, (.25, y0 - .004, D + .004), (.5, .012, .006), zip_c)
    m.box(P, (.52, .62, D + .012), (.014, .05, .008), lin("#8A8C8E"))
    # the poles show as ridges at the corners, the duct sleeve on top at the back
    for sx in (-W, W):
        for sz in (-D, D):
            m.box(P, (sx, Hh / 2, sz), (.03, Hh, .03), edge)
    for (a, b, c) in (((0, Hh, -D), (2 * W, .03, .03), 0), ((0, Hh, D), (2 * W, .03, .03), 0), ((-W, Hh, 0), (.03, .03, 2 * D), 0), ((W, Hh, 0), (.03, .03, 2 * D), 0)):
        m.box(P, a, b, edge)
    sl = [(.11, Hh - .02), (.115, Hh + .06), (.105, Hh + .14), (.11, Hh + .16), (.1, Hh + .17), (.085, Hh + .15)]
    m.lathe(P, sl, black, n=12, wobble=.04, seed=5, x=.2, z=-.25)
    _ring_y(m, P, (.2, Hh + .135, -.25), .108, .006, edge, seg=12, n=4)
    # a logo patch, a silver tape repair on the side, dust low down
    m.box(P, (-.35, 1.92, D + .003), (.14, .05, .004), lin("#6E6F6A"))
    m.box(P, (W + .003, .55, .15), (.004, .05, .22), lin("#8D9196"), pitch=0, roll=12)
    m.finish(grime=.35, grime_h=.5, spread=.08, seed=9)
    m.save()


def _ring_y(self, mat, c, r, tube_r, col, seg=14, n=3):
    pts = [(c[0] + math.cos(2 * math.pi * k / seg) * r, c[1], c[2] + math.sin(2 * math.pi * k / seg) * r) for k in range(seg)]
    self.tube(mat, pts, tube_r, col, n, closed=True)


KINDS = {f.__name__: f for f in (pot_basic, pot_fabric, pot_tub, drying_rack, grow_lamp, water_tank, fan, plants, drying_bundle, grow_tent)}
want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(KINDS)
for k in want:
    KINDS[k]()
print("GROW DONE")
