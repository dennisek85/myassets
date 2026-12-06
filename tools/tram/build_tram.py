"""The tramadol store back rooms (T6): the room upgrades and props as real models.
    blender -b --factory-startup -P art_src/tram/build_tram.py                         (all)
    blender -b --factory-startup -P art_src/tram/build_tram.py -- cutting_jig parcels   (some)
Writes assets/models/tram/<kind>.glb: one merged mesh per kind, vertex colours only (no textures: under the 512 px prop
cap), slot PRP_painted (RoomView / SurfaceLibrary.dress_props give it the props' vertex-colour material).
cutting_jig and heat_sealer stand on a work table (the room slot puts them at the table top, data/rooms.json); the
shelving and the parcels stand on the floor.
Look (art bible): a worn back room of a Swedish corner shop: grey steel shelving, brown parcel tape, a cheap office
guillotine, an impulse bag sealer. Godot space (kit.py): x right, y up, z towards the viewer; feet on y = 0, centred."""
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
from kit import MODELS, Model  # noqa: E402

P = "PRP_painted"
OUT = os.path.join(MODELS, "tram")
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
    def finish(self, grime=0.3, grime_h=0.3, spread=0.07, seed=3):
        """Worn: each face a little lighter or darker, and dirt rising from the floor (as art_src/grow/build_grow.py)."""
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
        print("TRAM %-14s tris=%5d size x %.2f z %.2f h %.2f" % (self.name, len(me.loop_triangles), max(xs) - min(xs), max(ys) - min(ys), max(zs)))
        bpy.data.objects.remove(ob, do_unlink=True)


def blister(m, c, length, col_foil, col_pill, yaw=0.0, n=5):
    """A strip of blister foil with its row of pills (c: the strip's centre on its lower face)."""
    a = math.radians(yaw)
    m.box(P, (c[0], c[1] + .002, c[2]), (length, .004, .045), col_foil, yaw=yaw)
    for i in range(n):
        d = -length / 2 + length * (i + .5) / n
        m.box(P, (c[0] + math.cos(a) * d, c[1] + .007, c[2] - math.sin(a) * d), (.022, .007, .016), col_pill, yaw=yaw)


# ------------------------------------------------------------------ cutting jig: an office guillotine with a fence for strips
def cutting_jig():
    m = Kit("cutting_jig")
    board = lin("#D5D2C4")
    steel = lin("#7C8084")
    m.box(P, (0, .012, 0), (.46, .024, .34), board, bevel=.004)                     # the cutting board
    for k in range(6):                                                              # printed grid lines
        m.box(P, (-.18 + .072 * k, .0245, 0), (.003, .001, .3), lin("#8E8C80"))
    m.box(P, (.215, .03, 0), (.018, .016, .34), steel)                              # the blade bar along the edge
    m.box(P, (0, .03, -.155), (.42, .016, .018), lin("#3E4448"))                    # the back fence (strip width)
    m.box(P, (.215, .05, -.15), (.03, .05, .04), lin("#2A2C2E"))                    # the hinge block
    m.tube(P, [(.215, .07, -.15), (.22, .15, .05), (.215, .17, .2)], .009, steel, 6)  # the raised arm
    m.cyl(P, (.215, .17, .22), .022, .07, lin("#B0281E"), n=10, axis='z')            # the red handle
    blister(m, (-.06, .025, .02), .2, lin("#C9CED3"), lin("#F2F0E8"))                # a sheet half cut
    blister(m, (-.06, .025, .075), .2, lin("#C9CED3"), lin("#F2F0E8"))
    m.box(P, (.07, .026, .07), (.1, .003, .1), lin("#B9BEC3"), yaw=12)              # an offcut of foil
    m.finish(grime=.12, grime_h=.05, spread=.05)
    m.save()


# ------------------------------------------------------------------ heat sealer: a 40 cm impulse bar sealer and a roll of sleeves
def heat_sealer():
    m = Kit("heat_sealer")
    body = lin("#E1DED6")
    m.box(P, (0, .04, 0), (.44, .08, .14), body, bevel=.012)                       # the base
    m.box(P, (0, .083, .02), (.4, .006, .03), lin("#3A3A3A"))                       # the heating strip (teflon tape)
    m.box(P, (0, .1, -.02), (.42, .02, .09), body, bevel=.006, pitch=-14)           # the lid arm, a little raised
    m.box(P, (0, .087, -.003), (.38, .006, .02), lin("#8A2A20"), pitch=-14)          # the lid's red rubber pad
    m.cyl(P, (.15, .06, .072), .012, .006, lin("#5A6E2E"), n=8, axis='z')            # the green power light
    m.cyl(P, (-.12, .055, .074), .02, .012, lin("#2A2C2E"), n=10, axis='z')          # the timer knob
    m.tube(P, [(-.22, .02, -.04), (-.3, .015, -.02), (-.32, .006, .08)], .005, lin("#202022"), 5)  # the mains lead
    m.cyl(P, (.31, .06, 0), .055, .1, lin("#D9E3E8"), n=14, axis='x')               # a roll of clear sleeves
    m.cyl(P, (.31, .06, 0), .02, .102, lin("#9C8A68"), n=10, axis='x')              # its card core
    m.finish(grime=.15, grime_h=.06, spread=.05)
    m.save()


# ------------------------------------------------------------------ steel shelving: a grey boltless rack, boxes and parcels on it
def steel_shelf():
    m = Kit("steel_shelf")
    steel = lin("#7A7E82")
    rnd = random.Random(7)
    W, D, H = .5, .2, 1.8
    for sx in (-W, W):
        for sz in (-D, D):
            m.box(P, (sx, H / 2, sz), (.03, H, .03), steel)                         # angle uprights
            m.box(P, (sx, .008, sz), (.05, .016, .05), lin("#2A2A2A"))               # plastic feet
    for y in (.12, .62, 1.12, 1.62):
        m.box(P, (0, y, 0), (2 * W + .02, .02, 2 * D + .02), mix(steel, lin("#B9BBB6"), .35))  # chipboard shelf
        for sz in (-D, D):
            m.box(P, (0, y - .025, sz), (2 * W, .03, .02), steel)                    # beams
    tan, card = lin("#A8865A"), lin("#C2A276")
    for y in (.13, .63, 1.13):                                                       # boxes and parcels on three shelves
        x = -W + .04
        while x < W - .2:
            w = rnd.uniform(.18, .32)
            h = rnd.uniform(.15, .32)
            d = rnd.uniform(.22, .36)
            m.box(P, (x + w / 2, y + .01 + h / 2, rnd.uniform(-.03, .03)), (w, h, d), mix(tan, card, rnd.random()), yaw=rnd.uniform(-4, 4))
            m.box(P, (x + w / 2, y + .011 + h, 0), (.05, .003, d * .98), lin("#C9A15A"))   # parcel tape on top
            x += w + .03
    for k in range(3):                                                               # pharmacy boxes on the top shelf
        m.box(P, (-.3 + .13 * k, 1.63 + .06, .05), (.1, .12, .07), lin("#EDEEEA"))
        m.box(P, (-.3 + .13 * k, 1.63 + .08, .05), (.102, .025, .072), lin("#2E5F9E"))
    m.finish(grime=.3, grime_h=.4, spread=.08)
    m.save()


# ------------------------------------------------------------------ parcels: Dino's taped parcels in a low stack
def parcels():
    m = Kit("parcels")
    rnd = random.Random(11)
    tan, card = lin("#A08055"), lin("#C4A57A")
    y = 0.0
    for k, (w, h, d) in enumerate(((.55, .3, .4), (.48, .25, .36), (.4, .22, .3))):
        yaw = rnd.uniform(-9, 9)
        m.box(P, (rnd.uniform(-.03, .03), y + h / 2, rnd.uniform(-.03, .03)), (w, h, d), mix(tan, card, rnd.random()), yaw=yaw, bevel=.008)
        m.box(P, (0, y + h + .001, 0), (w * 1.0, .004, .06), lin("#B8954E"), yaw=yaw)      # tape along the top
        m.box(P, (w * .22, y + h + .002, d * .2), (.09, .003, .06), lin("#E6E4DC"), yaw=yaw)  # a white label
        y += h
    m.finish(grime=.2, grime_h=.25, spread=.07)
    m.save()


# ------------------------------------------------------------------ strip press (T7): a batch of cut strips pressed flat in a crate
def _press(m, open_):
    wood, dark = lin("#8A6A44"), lin("#5C4430")
    W, D, H = .2, .15, .26
    for sx in (-W, W):                                                               # crate sides (slats)
        for y in (.05, .14, .23):
            m.box(P, (sx, y, 0), (.018, .07, 2 * D), mix(wood, dark, (y * 7) % 1 * .4))
    for sz in (-D, D):
        for y in (.05, .14, .23):
            m.box(P, (0, y, sz), (2 * W - .02, .07, .018), mix(wood, dark, (y * 5) % 1 * .4))
    m.box(P, (0, .012, 0), (2 * W, .024, 2 * D), dark)                               # floor
    top = H - .02
    rnd = random.Random(5)
    for k in range(4 if open_ else 2):                                               # strips on the pile
        blister(m, (rnd.uniform(-.04, .04), top + k * .012, rnd.uniform(-.05, .05)), .22, lin("#C9CED3"), lin("#F2F0E8"), yaw=rnd.uniform(-20, 20))
    if not open_:
        m.box(P, (0, top + .04, 0), (2 * W - .04, .022, 2 * D - .04), lin("#B79A6C"))   # the press board
        m.box(P, (.02, top + .1, 0), (.2, .1, .12), lin("#5E6164"), bevel=.01)          # a cast-iron weight
        for sx in (-.1, .1):                                                         # a strap over it all
            m.box(P, (sx, top - .05, 0), (.03, .2, 2 * D + .01), lin("#2E3A55"))
            m.box(P, (sx, top + .052, 0), (.03, .006, 2 * D - .04), lin("#2E3A55"))


def strip_press():
    m = Kit("strip_press")
    _press(m, False)
    m.finish(grime=.25, grime_h=.2)
    m.save()


def strip_press_open():
    m = Kit("strip_press_open")
    _press(m, True)
    m.finish(grime=.25, grime_h=.2)
    m.save()


KINDS = {f.__name__: f for f in (cutting_jig, heat_sealer, steel_shelf, parcels, strip_press, strip_press_open)}
want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(KINDS)
for k in want:
    KINDS[k]()
print("TRAM DONE")
