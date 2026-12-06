"""The amphetamine lab (M6): the lab room props, upgrades and the cook's work states as real models.
    blender -b --factory-startup -P art_src/amph/build_amph.py                          (all)
    blender -b --factory-startup -P art_src/amph/build_amph.py -- reactor paste_tray    (some)
Writes assets/models/amph/<kind>.glb: one merged mesh per kind, vertex colours only (no textures: under the 512 px prop
cap), slot PRP_painted (RoomView / SurfaceLibrary.dress_props give it the props' vertex-colour material).
glassware, hotplates, cook_flask(_done) and paste_tray(_dry) stand on a work table (the room slot puts them at the table
top); fume_hood, tray_rack, reactor, drums, canisters_pure and mask_stand stand on the floor.
Look (art bible): a worn makeshift lab in a Swedish cellar or warehouse: scratched steel, blue chemical drums, cheap
glassware (opaque pale blue-grey: no transparency), grime low down. Godot space (kit.py): x right, y up, z towards the
viewer; feet on y = 0, centred on x = z = 0; fronts face +z."""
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
OUT = os.path.join(MODELS, "amph")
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


GLASS = lin("#AFC3CC")
STEEL = lin("#8E9499")
STAINLESS = lin("#B3B9BD")
DARK = lin("#34373A")


class Kit(Model):
    def lathe(self, mat, profile, col, n=16, wobble=0.0, seed=1, x=0.0, z=0.0, cols=None, sx=1.0, sz=1.0):
        """Turns a profile [(radius, y), ...] round the y axis (as art_src/grow/build_grow.py), both ends closed.
        cols: one colour per band between rings (the liquid in a flask); the end caps take the nearest band's."""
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

    def hring(self, mat, c, r, tube_r, col, seg=12, n=3):
        """A flat ring lying in the xz plane (a clamp ring, a drum hoop, a flange)."""
        pts = [(c[0] + math.cos(2 * math.pi * k / seg) * r, c[1], c[2] + math.sin(2 * math.pi * k / seg) * r) for k in range(seg)]
        self.tube(mat, pts, tube_r, col, n, closed=True)

    def finish(self, grime=0.3, grime_h=0.3, spread=0.07, seed=3):
        """Worn: each face a little lighter or darker, and dirt rising from the floor (as art_src/tram/build_tram.py)."""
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
        me.set_sharp_from_angle(angle=math.radians(40))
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
        print("AMPH %-16s tris=%5d size x %.3f z %.3f h %.3f  min y %.4f  centre %.4f %.4f"
              % (self.name, len(me.loop_triangles), max(xs) - min(xs), max(ys) - min(ys), max(zs), min(zs),
                 (max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2))
        bpy.data.objects.remove(ob, do_unlink=True)


def sphere_profile(r, cy, neck, y_top, steps=6):
    """A round-bottom flask: a bulb of radius r round height cy, opening into a neck of radius neck up to y_top."""
    prof = [(r * .18, cy - r * .995)]
    top = math.asin(min(.99, neck / r))
    for k in range(1, steps + 1):
        a = -math.pi / 2 + (math.pi - top) * k / steps          # from the bottom up to where the bulb meets the neck
        prof.append((r * math.cos(a), cy + r * math.sin(a)))
    prof[-1] = (neck, prof[-1][1])
    prof.append((neck, y_top - .006))
    prof.append((neck * 1.25, y_top))                            # the lip
    return prof


def liquid_bands(prof, level, liquid, glass):
    return [liquid if (a[1] + b[1]) / 2 < level else glass for a, b in zip(prof, prof[1:])]


def beaker(m, x, z, r, h, level, liquid, glass=GLASS):
    """An open beaker: outer wall up, over the rim, inner wall down to the liquid surface."""
    m.lathe(P, [(r * .96, 0.0), (r, .004), (r, h), (r * .93, h), (r * .93, level)], glass, n=10, x=x, z=z,
            cols=[glass, glass, glass, glass])
    m.lathe(P, [(r * .935, level - .004), (r * .935, level)], liquid, n=10, x=x, z=z)      # the liquid surface


# ------------------------------------------------------------------ glassware: flask on a ring stand, condenser, two beakers
def glassware():
    m = Kit("glassware")
    amber = lin("#C27C1C")
    # ring stand: a heavy base plate and a rod at the back left
    m.box(P, (-.1, .008, -.04), (.26, .016, .16), lin("#3B3F44"), bevel=.003)
    m.cyl(P, (-.19, .3, -.08), .007, .58, STEEL, n=8)
    # the flask: bulb in a support ring, neck held by a clamp
    fx, fz, fr, fcy = -.1, -.04, .075, .135
    prof = sphere_profile(fr, fcy, .016, .32)
    m.lathe(P, prof, GLASS, n=12, x=fx, z=fz, cols=liquid_bands(prof, .14, amber, GLASS))
    m.hring(P, (fx, .1, fz), .062, .005, STEEL, seg=12)                              # support ring under the bulb
    m.box(P, (-.145, .1, -.06), (.09, .01, .012), STEEL, yaw=-25)                       # its arm to the rod
    m.box(P, (-.185, .1, -.08), (.025, .025, .025), DARK)                               # boss head
    m.box(P, (-.145, .27, -.06), (.09, .01, .012), STEEL, yaw=-25)                      # clamp arm at the neck
    m.box(P, (-.185, .27, -.08), (.025, .025, .025), DARK)
    m.box(P, (fx, .27, fz), (.05, .025, .04), lin("#6A4A30"))                           # the cork-lined jaws
    # side arm from the neck and the condenser running down to the receiving beaker
    m.tube(P, [(fx, .29, fz), (fx + .04, .285, fz + .01)], .007, GLASS, 6)
    a, b = (fx + .04, .285, fz + .01), (.22, .15, .06)
    m.tube(P, [a, b], .019, GLASS, 6)                                                    # the water jacket
    m.tube(P, [b, (.235, .14, .065), (.24, .07, .065)], .006, GLASS, 6)                   # the drip end into the beaker
    for t, dy in ((.2, .03), (.85, .03)):                                                  # hose nipples on the jacket
        p = [a[i] + (b[i] - a[i]) * t for i in range(3)]
        m.tube(P, [p, (p[0], p[1] + dy, p[2] - .01)], .005, GLASS, 5)
        m.tube(P, [(p[0], p[1] + dy, p[2] - .01), (p[0] + .01, p[1] + dy + .04, p[2] - .06)], .006, lin("#7A2E22"), 5)
    # the receiving beaker (a little amber in it) and a second beaker in front
    beaker(m, .24, .065, .045, .1, .035, amber)
    beaker(m, .05, .1, .035, .08, .045, mix(amber, lin("#E8D9A8"), .45))
    m.box(P, (.11, .0025, .12), (.06, .005, .02), lin("#D8D4C8"), yaw=30)               # a paper label scrap
    m.finish(grime=.1, grime_h=.04, spread=.04)
    m.save()


# ------------------------------------------------------------------ hotplates: two plates side by side, a steel pot on one
def hotplates():
    m = Kit("hotplates")
    for k, x in enumerate((-.145, .145)):
        m.box(P, (x, .035, 0), (.27, .07, .3), lin("#45494D"))               # the body
        m.cyl(P, (x, .073, -.02), .095, .008, lin("#1E1F21"), n=12)                        # the cast plate
        m.hring(P, (x, .077, -.02), .095, .004, lin("#7E8287"), seg=10)                    # its steel rim
        m.cyl(P, (x - .06, .032, .155), .02, .016, lin("#A8231A"), n=8, axis='z')        # the red dial
        m.box(P, (x - .06, .032, .164), (.005, .024, .004), lin("#E8E4DC"))                # its pointer
        m.cyl(P, (x + .07, .035, .151), .007, .006, lin("#D26A1E") if k == 0 else lin("#3A2A22"), n=8, axis='z')  # pilot light
        m.tube(P, [(x, .02, -.15), (x + .02, .006, -.17)], .004, lin("#1A1A1C"), 5)          # mains lead
    # the steel pot on the left plate, two handles, a dark liquid
    px = -.145
    m.lathe(P, [(.085, .077), (.09, .082), (.09, .215), (.096, .22), (.084, .22), (.084, .16)], STAINLESS, n=12, x=px, z=-.02)
    m.lathe(P, [(.083, .156), (.083, .16)], lin("#6E5A2E"), n=12, x=px, z=-.02)
    for s in (-1, 1):
        m.tube(P, [(px + s * .088, .2, -.02), (px + s * .115, .202, -.02), (px + s * .118, .19, -.02)], .006, STEEL, 5)
    m.finish(grime=.12, grime_h=.05, spread=.05)
    m.save()


# ------------------------------------------------------------------ fume hood: white-grey steel cabinet, slanted sash, duct
def fume_hood():
    m = Kit("fume_hood")
    body, inner = lin("#D3D6D3"), lin("#B8BCBA")
    m.box(P, (0, .43, -.02), (.94, .86, .6), body)                                       # base cabinet
    m.box(P, (0, .045, .27), (.9, .08, .02), DARK)                                         # toe kick
    for s in (-1, 1):                                                                     # two doors with handles
        m.box(P, (s * .232, .47, .286), (.44, .74, .012), mix(body, lin("#FFFFFF"), .15))
        m.box(P, (s * .05, .7, .296), (.012, .12, .012), lin("#5A5E62"))
    m.box(P, (0, .885, 0), (.96, .05, .66), lin("#3A3E42"))                               # epoxy work top
    for s in (-1, 1):
        m.box(P, (s * .455, 1.45, 0), (.03, 1.08, .64), body)                             # side walls
    m.box(P, (0, 1.45, -.305), (.88, 1.08, .03), inner)                                   # back baffle
    m.box(P, (0, 2.04, 0), (.96, .1, .66), body)                                          # top box
    m.box(P, (0, 1.89, .295), (.88, .2, .05), body)                                       # front fascia
    m.box(P, (.33, 1.89, .322), (.12, .05, .006), lin("#2A2D30"))                         # airflow monitor
    m.cyl(P, (.37, 1.89, .326), .008, .006, lin("#4FA04A"), n=8, axis='z')
    m.box(P, (0, 1.89, .322), (.3, .04, .004), lin("#C47A1E"))                            # a hazard sticker
    # the slanted glass sash: bottom forward, top leaning back, with a steel handle bar along the bottom
    m.box(P, (0, 1.5, .29), (.86, .54, .012), GLASS, pitch=-7)
    m.box(P, (0, 1.24, .322), (.88, .035, .035), STEEL)
    for s in (-1, 1):
        m.box(P, (s * .432, 1.5, .29), (.02, .54, .02), STEEL, pitch=-7)
    # inside: a light strip and a couple of bottles on the work top
    m.box(P, (0, 1.97, -.1), (.7, .02, .06), lin("#EEF0E8"))
    m.cyl(P, (-.25, 1.0, -.15), .04, .19, lin("#5A3A20"), n=10)
    m.cyl(P, (-.25, 1.11, -.15), .015, .03, DARK, n=8)
    m.cyl(P, (-.12, .97, -.18), .045, .13, lin("#E8E8E2"), n=10)
    # the exhaust duct going up from the top
    m.cyl(P, (0, 2.235, -.12), .11, .29, lin("#9AA0A4"), n=14)
    m.hring(P, (0, 2.1, -.12), .112, .012, lin("#7E8488"), seg=14)
    m.hring(P, (0, 2.29, -.12), .112, .008, lin("#7E8488"), seg=14)
    m.finish(grime=.3, grime_h=.5, spread=.05)
    m.save()


# ------------------------------------------------------------------ tray rack: wheeled steel rack, six shelves of baking trays
def tray_rack():
    m = Kit("tray_rack")
    rnd = random.Random(4)
    W, D = .26, .21
    for sx in (-W, W):
        for sz in (-D, D):
            m.box(P, (sx, .82, sz), (.025, 1.5, .025), STEEL)                              # uprights
            m.box(P, (sx, .075, sz), (.05, .03, .05), DARK)                                 # caster plate and fork
            m.cyl(P, (sx, .04, sz), .035, .025, lin("#26282A"), n=6, axis='x')              # wheel
    for y in (.1, 1.56):                                                                    # bottom and top frames
        for sz in (-D, D):
            m.box(P, (0, y, sz), (2 * W, .025, .025), STEEL)
        for sx in (-W, W):
            m.box(P, (sx, y, 0), (.025, .025, 2 * D), STEEL)
    tray = lin("#A9AEB2")
    for k in range(6):
        y = .3 + k * .22
        for sx in (-W, W):
            m.box(P, (sx * .96, y - .012, 0), (.03, .008, 2 * D + .01), lin("#7A8086"))        # the runners
        dz = rnd.uniform(-.015, .015)
        m.box(P, (0, y, dz), (.47, .008, .4), mix(tray, DARK, rnd.uniform(0, .2)))           # tray floor
        for sz in (-1, 1):
            m.box(P, (0, y + .014, dz + sz * .196), (.47, .02, .008), tray)                  # its front and back lip
        if k in (1, 2, 4):                                                                    # white crumbs on some trays
            for _ in range(4):
                s = rnd.uniform(.02, .05)
                m.box(P, (rnd.uniform(-.18, .18), y + .006, dz + rnd.uniform(-.14, .14)), (s, .006, s * rnd.uniform(.6, 1.2)),
                      lin("#EEECE4"), yaw=rnd.uniform(0, 90))
    m.finish(grime=.25, grime_h=.35, spread=.06)
    m.save()


# ------------------------------------------------------------------ reactor: jacketed stainless vessel, motor, pipes, gauge
def reactor():
    m = Kit("reactor")
    prof = [(.08, .5), (.3, .56), (.4, .64), (.42, .72), (.42, 1.5), (.4, 1.58), (.3, 1.67), (.08, 1.72)]
    m.lathe(P, prof, STAINLESS, n=12)                                                         # the vessel
    m.lathe(P, [(.4, .74), (.445, .76), (.445, 1.36), (.4, 1.38)], lin("#9DA4A9"), n=12)      # the heating jacket
    m.hring(P, (0, 1.52, 0), .425, .015, lin("#868D92"), seg=12)                              # the lid flange
    for k in range(4):                                                                         # four legs on lugs, foot pads
        a = math.radians(45 + 90 * k)
        c, s = math.cos(a), math.sin(a)
        m.box(P, (c * .44, .95, s * .44), (.1, .14, .1), lin("#868D92"), yaw=-math.degrees(a))
        m.tube(P, [(c * .44, .95, s * .44), (c * .5, .05, s * .5)], .03, STEEL, 6)
        m.box(P, (c * .5, .012, s * .5), (.12, .024, .12), DARK)
    # bottom outlet: down, out to +x, a ball valve with its lever, a flange
    m.tube(P, [(0, .52, 0), (0, .3, 0), (.62, .3, 0)], .03, STAINLESS, 6)
    m.box(P, (.42, .3, 0), (.1, .08, .08), lin("#5C6166"))
    m.box(P, (.42, .36, 0), (.02, .05, .02), DARK)
    m.box(P, (.42, .385, .05), (.025, .015, .14), lin("#B8281E"))                             # the red valve lever
    m.cyl(P, (.6, .3, 0), .055, .02, lin("#868D92"), n=8, axis='x')
    # top: a gearbox and the drive motor (painted blue), a fan cover
    m.box(P, (0, 1.81, 0), (.3, .2, .3), lin("#3F5670"))
    m.cyl(P, (0, 2.06, 0), .13, .3, lin("#35506E"), n=10)
    m.cyl(P, (0, 2.235, 0), .11, .05, lin("#26292C"), n=8)
    m.box(P, (.15, 2.02, 0), (.06, .1, .1), lin("#2E4560"))                                  # terminal box
    m.tube(P, [(.18, 2.0, 0), (.3, 1.95, -.05), (.36, 1.7, -.1)], .012, lin("#1C1C1E"), 5)  # its cable
    # a feed pipe from a top nozzle over the side and down
    m.tube(P, [(.22, 1.66, -.15), (.22, 1.86, -.15), (.5, 1.86, -.15), (.5, .9, -.15)], .025, STAINLESS, 6)
    m.hring(P, (.22, 1.72, -.15), .04, .01, lin("#868D92"), seg=8)
    m.box(P, (.5, 1.3, -.15), (.07, .1, .07), lin("#5C6166"))                                # an inline valve
    m.cyl(P, (.5, 1.3, -.07), .045, .012, lin("#B8281E"), n=8, axis='z')                      # its handwheel
    # a manway and the pressure gauge on a stub, facing the room
    m.cyl(P, (-.16, 1.72, -.14), .11, .08, lin("#A2A9AE"), n=8)
    m.tube(P, [(-.2, 1.66, .2), (-.2, 1.88, .2)], .012, STEEL, 6)
    m.cyl(P, (-.2, 1.93, .215), .065, .04, DARK, n=10, axis='z')
    m.cyl(P, (-.2, 1.93, .236), .055, .004, lin("#ECEAE2"), n=10, axis='z')
    m.box(P, (-.185, 1.94, .24), (.04, .006, .003), lin("#B8281E"), roll=35)                  # the needle
    m.box(P, (0, 1.1, .445), (.16, .1, .004), lin("#E0D7B8"))                                 # a maker's plate
    m.finish(grime=.25, grime_h=.6, spread=.05)
    m.save()


# ------------------------------------------------------------------ drums: two blue chemical drums (one pumped), a red jerrycan
def drum(m, x, z, r, h, col, seed):
    m.lathe(P, [(r * .95, 0.0), (r, .02), (r * 1.035, h * .33), (r, h * .36), (r * 1.035, h * .66),
                (r, h - .02), (r * .97, h)], col, n=12, x=x, z=z, wobble=.004, seed=seed)
    m.cyl(P, (x + r * .55, h + .008, z + r * .2), .035, .02, mix(col, DARK, .3), n=10)       # the big bung
    m.cyl(P, (x - r * .6, h + .006, z - r * .1), .02, .016, mix(col, DARK, .3), n=8)          # the small bung


def drums():
    m = Kit("drums")
    blue, blue2 = lin("#2D5E9C"), lin("#27528A")
    drum(m, -.31, -.08, .27, .88, blue, 1)
    drum(m, .25, -.1, .27, .88, blue2, 2)
    # hand pump in the right drum's big bung
    bx, bz = .25 + .27 * .55, -.1 + .27 * .2
    m.cyl(P, (bx, .92, bz), .025, .08, lin("#4A4D50"), n=10)
    m.tube(P, [(bx, .94, bz), (bx - .13, .94, bz + .02), (bx - .15, .89, bz + .02)], .012, lin("#4A4D50"), 6)  # the spout
    m.tube(P, [(bx, .965, bz), (bx + .02, .97, bz + .1)], .008, STEEL, 5)                     # the crank
    m.cyl(P, (bx + .02, .97, bz + .12), .012, .04, lin("#B8281E"), n=8, axis='x')
    # a red jerrycan leaning in front between them
    jx, jz, yaw = .4, .2, 18
    m.box(P, (jx, .22, jz), (.3, .44, .16), lin("#AE2A20"), bevel=.02, yaw=yaw)
    for k in (-1, 0, 1):                                                                       # the three handle bars
        ox, oz = rot_y(k * .06, 0, yaw)
        m.box(P, (jx + ox, .455, jz + oz), (.025, .05, .03), lin("#AE2A20"), yaw=yaw)
    ox, oz = rot_y(0, 0, yaw)
    m.box(P, (jx + ox, .48, jz + oz), (.16, .02, .03), lin("#9A241C"), yaw=yaw)
    ox, oz = rot_y(-.12, 0, yaw)
    m.cyl(P, (jx + ox, .47, jz + oz), .022, .05, lin("#232426"), n=8)                         # the cap
    for r in (35, -35):                                                                         # embossed X on the front
        ox, oz = rot_y(0, .082, yaw)
        m.box(P, (jx + ox, .2, jz + oz), (.03, .3, .004), lin("#962219"), yaw=yaw, roll=r)
    a = math.radians(105)                                                                       # a hazard label on a flat face of the drum
    lx, lz = -.31 + math.cos(a) * .266, -.08 + math.sin(a) * .266
    m.box(P, (lx, .5, lz), (.11, .12, .004), lin("#E8E6DC"), yaw=-15)
    ox, oz = rot_y(0, .003, -15)
    m.box(P, (lx + ox, .5, lz + oz), (.045, .045, .003), lin("#E07020"), yaw=-15, roll=45)
    m.finish(grime=.3, grime_h=.35, spread=.05)
    m.save()


# ------------------------------------------------------------------ canisters_pure: three white canisters, orange hazard diamonds
def canisters_pure():
    m = Kit("canisters_pure")
    white = lin("#E4E4DC")
    rnd = random.Random(9)
    for k, (x, z, yaw) in enumerate(((-.25, .02, 6), (.0, -.03, -4), (.25, .03, 9))):
        h = .38 + rnd.uniform(-.02, .03)
        m.box(P, (x, h / 2, z), (.22, h, .3), mix(white, lin("#D8D2BC"), rnd.uniform(0, .5)), bevel=.025, yaw=yaw)
        ox, oz = rot_y(.05, .1, yaw)
        m.cyl(P, (x + ox, h + .015, z + oz), .025, .04, lin("#2C5E9A"), n=10)                  # the blue cap
        a, b = rot_y(-.06, -.12, yaw), rot_y(-.06, .03, yaw)
        m.tube(P, [(x + a[0], h - .01, z + a[1]), (x + a[0], h + .05, z + a[1]), (x + b[0], h + .05, z + b[1]),
                   (x + b[0], h - .01, z + b[1])], .014, white, 6)                              # the carry handle
        ox, oz = rot_y(0, .151, yaw)
        m.box(P, (x + ox, h * .5, z + oz), (.1, .1, .004), lin("#E06A1A"), yaw=yaw, roll=45)   # the orange diamond
        ox, oz = rot_y(0, .1535, yaw)
        m.box(P, (x + ox, h * .5, z + oz), (.03, .03, .003), lin("#1E1E1E"), yaw=yaw, roll=45)  # its black symbol
        ox, oz = rot_y(0, .152, yaw)
        m.box(P, (x + ox, h * .22, z + oz), (.14, .035, .003), lin("#F4F2EA"), yaw=yaw)        # a white label strip
    m.finish(grime=.25, grime_h=.2, spread=.05)
    m.save()


# ------------------------------------------------------------------ mask stand: a hook stand with two gas masks and yellow gloves
def gas_mask(m, x, y, z):
    rubber = lin("#2A2B2C")
    m.lathe(P, [(.02, y - .095), (.055, y - .08), (.072, y - .03), (.074, y + .02), (.062, y + .065), (.035, y + .09), (.012, y + .098)],
            rubber, n=8, x=x, z=z, sx=1.0, sz=.6)                                               # the facepiece
    for s in (-1, 1):
        m.cyl(P, (x + s * .033, y + .025, z + .036), .024, .016, lin("#4C5C64"), n=6, axis='z')  # eye lenses
    m.cyl(P, (x, y - .055, z + .045), .042, .055, lin("#5D6147"), n=8, axis='z')               # the round filter
    m.tube(P, [(x - .06, y + .03, z - .01), (x - .02, y + .13, z - .02), (x, y + .17, z - .005)], .006, rubber, 4)  # the strap
    m.tube(P, [(x + .06, y + .03, z - .01), (x + .02, y + .13, z - .02), (x, y + .17, z - .005)], .006, rubber, 4)


def glove(m, x, y, z, s):
    """A yellow rubber glove draped over the bar, the hand hanging down on the s side (+1 front, -1 back)."""
    yel = lin("#E0B41C")
    m.box(P, (x, y + .022, z), (.09, .012, .055), yel)                                          # the fold over the bar
    m.box(P, (x, y - .05, z + s * .03), (.09, .14, .016), yel, pitch=s * 4)                     # cuff and palm
    for k in range(4):
        m.box(P, (x - .033 + k * .022, y - .155 - (k % 3) * .006, z + s * .034), (.016, .075, .014), mix(yel, lin("#B08A10"), .15))
    m.box(P, (x + .052, y - .1, z + s * .034), (.016, .06, .014), yel, roll=-25)                # the thumb


def mask_stand():
    m = Kit("mask_stand")
    m.cyl(P, (0, .015, 0), .17, .03, DARK, n=12)                                                # weighted base
    m.cyl(P, (0, .87, 0), .016, 1.68, STEEL, n=8)                                               # pole
    m.cyl(P, (0, 1.715, 0), .022, .03, DARK, n=8)                                               # top cap
    m.cyl(P, (0, 1.62, 0), .012, .56, STEEL, n=8, axis='x')                                     # crossbar
    for x in (-.2, .2):                                                                         # hooks
        m.tube(P, [(x, 1.62, 0), (x, 1.6, .03), (x, 1.63, .045)], .006, STEEL, 5)
        gas_mask(m, x, 1.45, .05)
    glove(m, 0, 1.62, 0, 1)
    glove(m, 0, 1.62, 0, -1)
    m.finish(grime=.2, grime_h=.3, spread=.05)
    m.save()


# ------------------------------------------------------------------ cook flask: a round flask in a heating mantle (running / done)
def _cook(m, done):
    mantle = lin("#3A3C3F") if not done else lin("#2A2B2D")
    m.lathe(P, [(.09, 0.0), (.1, .008), (.104, .07), (.092, .086), (.075, .088), (.05, .07)], mantle, n=12)   # the mantle
    m.box(P, (0, .03, .1), (.08, .05, .03), lin("#2C2E31"))                                    # its control box
    m.cyl(P, (-.018, .032, .116), .012, .01, lin("#A8231A") if not done else lin("#5A2420"), n=8, axis='z')
    m.cyl(P, (.022, .032, .116), .006, .006, lin("#E07A20") if not done else lin("#3A2A22"), n=8, axis='z')
    m.hring(P, (0, .089, 0), .079, .004, lin("#F07A22") if not done else lin("#3E3028"), seg=12)  # the glowing rim
    prof = sphere_profile(.075, .135, .018, .3)
    if done:
        cols = liquid_bands(prof, .118, lin("#E9E5D6"), mix(GLASS, lin("#8E989C"), .25))        # white sludge settled, the rest clear
    else:
        cols = liquid_bands(prof, .16, lin("#D6BE56"), GLASS)                                    # cloudy yellow, boiling
    m.lathe(P, prof, GLASS, n=12, cols=cols)
    m.cyl(P, (0, .312, 0), .02, .03, lin("#7A5A44"), n=10, r2=.023)                             # the stopper
    m.tube(P, [(0, .32, 0), (.02, .345, 0), (.08, .34, .01), (.125, .25, .02), (.13, .01, .02)], .004, mix(GLASS, DARK, .2), 5)
    m.tube(P, [(-.09, .04, -.06), (-.12, .01, -.1)], .005, lin("#1A1A1C"), 5)                   # mains lead


def cook_flask():
    m = Kit("cook_flask")
    _cook(m, False)
    m.finish(grime=.1, grime_h=.04, spread=.04)
    m.save()


def cook_flask_done():
    m = Kit("cook_flask_done")
    _cook(m, True)
    m.finish(grime=.1, grime_h=.04, spread=.04)
    m.save()


# ------------------------------------------------------------------ paste trays: wet glossy lumps / dried, cracked, chalk white
def _tray(m):
    steel = lin("#A3A9AD")
    m.box(P, (0, .004, 0), (.47, .008, .32), mix(steel, DARK, .15))
    for sz in (-1, 1):
        m.box(P, (0, .0205, sz * .165), (.49, .039, .01), steel)
    for sx in (-1, 1):
        m.box(P, (sx * .24, .0205, 0), (.01, .039, .32), steel)


def paste_tray():
    m = Kit("paste_tray")
    _tray(m)
    rnd = random.Random(21)
    base, shine = lin("#DCD4BE"), lin("#F6F2E6")
    m.box(P, (0, .011, 0), (.46, .008, .31), mix(base, DARK, .08))                             # a wet film over the floor
    placed = []
    while len(placed) < 13:
        x, z, r = rnd.uniform(-.19, .19), rnd.uniform(-.12, .12), rnd.uniform(.03, .055)
        if any((x - a) ** 2 + (z - b) ** 2 < (r + c) ** 2 * .45 for a, b, c in placed):
            continue
        placed.append((x, z, r))
        h = rnd.uniform(.018, .04)
        prof = [(r, .012), (r * .8, .012 + h * .6), (r * .3, .012 + h)]
        m.lathe(P, prof, base, n=8, x=x, z=z, wobble=.12, seed=len(placed), sz=rnd.uniform(.7, 1.0),
                cols=[base, shine])
    m.finish(grime=.08, grime_h=.03, spread=.05)
    m.save()


def paste_tray_dry():
    m = Kit("paste_tray_dry")
    _tray(m)
    rnd = random.Random(22)
    chalk = lin("#EFEDE6")
    nx, nz = 5, 3
    for i in range(nx):                                                                         # the cracked cake: plates with gaps
        for j in range(nz):
            x = -.2 + .4 * (i + .5) / nx + rnd.uniform(-.006, .006)
            z = -.13 + .26 * (j + .5) / nz + rnd.uniform(-.006, .006)
            m.box(P, (x, .013 + rnd.uniform(0, .002), z), (.4 / nx - .012, .01, .26 / nz - .012),
                  mix(chalk, lin("#D9D4C6"), rnd.uniform(0, .4)), yaw=rnd.uniform(-5, 5), pitch=rnd.uniform(-2, 2))
    for _ in range(18):                                                                         # loose crumbs
        s = rnd.uniform(.006, .016)
        m.box(P, (rnd.uniform(-.22, .22), .02 + s * .3, rnd.uniform(-.15, .15)), (s, s * .7, s * rnd.uniform(.7, 1.3)), chalk,
              yaw=rnd.uniform(0, 90))
    m.finish(grime=.08, grime_h=.03, spread=.05)
    m.save()


KINDS = {f.__name__: f for f in (glassware, hotplates, fume_hood, tray_rack, reactor, drums, canisters_pure, mask_stand,
                                  cook_flask, cook_flask_done, paste_tray, paste_tray_dry)}
want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(KINDS)
for k in want:
    KINDS[k]()
print("AMPH DONE")
