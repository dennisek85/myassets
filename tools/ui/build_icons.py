"""Icons for items and the HUD, in the game's comic look: small models with an ink outline and flat light, seen from
above at an angle, on a transparent background (the HUD puts the soft plate behind).
blender -b --factory-startup -P art_src/ui/build_icons.py            (all)    ... -- bag jar   (some)
Writes assets/ui/icons/<id>.png, 128 px."""
import math, os, sys
import bpy
from mathutils import Vector, Euler

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "ui", "icons")
os.makedirs(OUT, exist_ok=True)
INK = (0.03, 0.03, 0.035)


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def mat(rgb, name=None):
    key = name or "m_%02x%02x%02x" % tuple(int(c * 255) for c in rgb[:3])
    m = bpy.data.materials.get(key)
    if m is None:
        m = bpy.data.materials.new(key)
        m.diffuse_color = (*rgb[:3], 1.0)
    return m


def add(prim, rgb, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), **kw):
    getattr(bpy.ops.mesh, "primitive_%s_add" % prim)(location=loc, rotation=Euler([math.radians(r) for r in rot]), **kw)
    o = bpy.context.active_object
    o.scale = scale
    o.data.materials.append(mat(rgb))
    bpy.ops.object.shade_flat()
    return o


def H(h):
    h = h.lstrip("#")
    return tuple(((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4))


# --- the models: each fits about a unit cube around the origin
def bag(fill="#4F8A3A", n=None):
    add("cube", H("#D9E2E4"), (0, 0, 0), (0.55, 0.08, 0.75))
    add("cube", H("#B0303A"), (0, 0, 0.62), (0.56, 0.085, 0.05))
    add("uv_sphere", H(fill), (0, -0.07, -0.15), (0.36, 0.05, 0.38), segments=10, ring_count=6)


def jar():
    add("cylinder", H("#CBDCD6"), (0, 0, -0.1), (0.42, 0.42, 0.55), vertices=16)
    add("cylinder", H("#B33A2E"), (0, 0, 0.5), (0.45, 0.45, 0.1), vertices=16)
    add("cube", H("#5E9A42"), (0, -0.4, -0.15), (0.3, 0.04, 0.22), rot=(0, 0, -20))


def bud(rgb="#6F8F3A"):
    for x, z, s in ((0, 0, .45), (-.3, -.2, .32), (.3, -.15, .34), (0, .35, .3), (.15, -.4, .25)):
        add("ico_sphere", H(rgb), (x, 0, z), (s, s, s), subdivisions=1)
    add("cylinder", H("#7A6A3A"), (0, 0, -.65), (.05, .05, .25), vertices=6)


def wet():
    bud("#3F8A34")
    for a in (-40, 40):
        add("cube", H("#2F7A2A"), (0.0, -0.05, 0.1), (0.5, 0.02, 0.08), rot=(0, a, 0))


def seeds():
    add("cube", H("#C8A46A"), (0, 0, 0.05), (0.55, 0.12, 0.7))
    add("cube", H("#3A7A3A"), (0, -0.13, 0.25), (0.35, 0.02, 0.2))
    for x, z in ((-.3, -.75), (0, -.8), (.28, -.72)):
        add("uv_sphere", H("#7A5A32"), (x, -0.2, z), (.12, .1, .09), segments=8, ring_count=5)


def soil():
    add("cube", H("#3B5E2A"), (0, 0, 0), (0.6, 0.3, 0.75))
    add("cube", H("#C9B07A"), (0, -0.31, 0.15), (0.4, 0.01, 0.3))
    add("cube", H("#2A1E14"), (0, 0, 0.78), (0.58, 0.28, 0.05))


def baggies():
    for i, x in enumerate((-.25, 0, .25)):
        add("cube", H("#E4EBEC"), (x, i * .05, 0), (0.42, 0.04, 0.6), rot=(0, (i - 1) * 12, 0))
    add("cube", H("#B0303A"), (0.25, 0.1, 0.55), (0.42, 0.045, 0.04), rot=(0, 12, 0))


def pistol():
    add("cube", H("#2A2C30"), (0, 0, .2), (.8, .14, .18))
    add("cube", H("#2A2C30"), (-.45, 0, -.25), (.18, .13, .4), rot=(0, -12, 0))
    add("cube", H("#4A4D52"), (.1, 0, .38), (.75, .1, .05))


def keys():
    add("torus", H("#B8BCC0"), (-.35, 0, .3), (1, 1, 1), major_radius=.28, minor_radius=.05, rot=(90, 0, 0))
    add("cube", H("#C9A23A"), (.2, 0, -.05), (.5, .05, .1), rot=(0, -35, 0))
    add("cube", H("#C9A23A"), (.48, 0, -.35), (.1, .05, .1), rot=(0, -35, 0))


def cash():
    for i in range(3):
        add("cube", H("#5E8A5A"), (0, 0, -.25 + i * .14), (.8, .45, .06), rot=(0, 0, i * 6))
    add("cube", H("#D8C66A"), (0, 0, .05), (.16, .47, .2))


def card():
    add("cube", H("#2C5BA8"), (0, 0, 0), (.85, .55, .04), rot=(60, 0, 0))
    add("cube", H("#D8B54A"), (-.45, -.03, .12), (.15, .1, .05), rot=(60, 0, 0))


def phone():
    add("cube", H("#1C1E22"), (0, 0, 0), (.45, .06, .85))
    add("cube", H("#3A6FA8"), (0, -.065, .05), (.38, .01, .7))


def duffel():
    add("cylinder", H("#2E3440"), (0, 0, 0), (.42, .42, .8), rot=(0, 90, 0), vertices=14)
    add("torus", H("#1B1F26"), (0, 0, .45), (1, 1, 1), major_radius=.35, minor_radius=.05, rot=(90, 0, 0))


def eye():
    add("uv_sphere", H("#E8E4DA"), (0, 0, 0), (.85, .3, .45), segments=16, ring_count=8)
    add("uv_sphere", H("#3A6FA8"), (0, -.2, 0), (.26, .12, .26), segments=12, ring_count=6)
    add("uv_sphere", H("#101214"), (0, -.29, 0), (.12, .06, .12), segments=10, ring_count=5)


def star():
    bpy.ops.mesh.primitive_circle_add(vertices=10, radius=.9, fill_type='TRIFAN', rotation=(math.radians(90), 0, 0))
    o = bpy.context.active_object
    for i, v in enumerate(o.data.vertices[:-1] if len(o.data.vertices) > 10 else o.data.vertices):
        if i % 2:
            v.co *= .45
    o.data.materials.append(mat(H("#E03A30")))
    bpy.ops.object.modifier_add(type='SOLIDIFY')
    o.modifiers[-1].thickness = .2


def heart():
    for x in (-.25, .25):
        add("uv_sphere", H("#D8343A"), (x, 0, .2), (.32, .2, .32), segments=12, ring_count=6)
    add("cone", H("#D8343A"), (0, 0, -.25), (.58, .2, .55), rot=(180, 0, 0), vertices=4)


def clock():
    add("cylinder", H("#E8E4DA"), (0, 0, 0), (.8, .8, .1), rot=(90, 0, 0), vertices=24)
    add("cube", H("#1A1C20"), (0, -.12, .25), (.04, .02, .32))
    add("cube", H("#1A1C20"), (.18, -.12, 0), (.25, .02, .04))


def pot():
    add("cone", H("#6A4530"), (0, 0, -.2), (.55, .55, .5), vertices=14, radius1=1, radius2=.75)
    add("uv_sphere", H("#4F8A3A"), (0, 0, .45), (.5, .5, .45), segments=10, ring_count=6)


def lamp():
    add("cone", H("#C08A2E"), (0, 0, .2), (.65, .65, .45), vertices=16, radius1=1, radius2=.3)
    add("uv_sphere", H("#FFF1B8"), (0, 0, -.2), (.3, .3, .2), segments=10, ring_count=6)
    add("cylinder", H("#2A2C30"), (0, 0, .75), (.04, .04, .3), vertices=6)


def can():
    add("cylinder", H("#4F7F5A"), (0, 0, -.1), (.45, .45, .5), vertices=14)
    add("cylinder", H("#4F7F5A"), (.55, 0, .15), (.06, .06, .45), rot=(0, 55, 0), vertices=6)
    add("torus", H("#3A6046"), (-.1, 0, .5), (1, 1, 1), major_radius=.3, minor_radius=.04, rot=(90, 0, 0))


def rack():
    for x in (-.6, .6):
        add("cube", H("#6B6E70"), (x, 0, 0), (.04, .04, .7))
    add("cube", H("#6B6E70"), (0, 0, .68), (.65, .04, .04))
    for x in (-.35, 0, .35):
        add("cone", H("#7A8A3A"), (x, 0, .2), (.15, .15, .4), rot=(180, 0, 0), vertices=6)


def scale():
    add("cube", H("#C9C2B0"), (0, 0, -.2), (.7, .5, .12))
    add("cube", H("#E4E7E9"), (0, 0, -.02), (.55, .45, .04))
    add("cube", H("#7CE0FF"), (0, -.51, -.2), (.3, .01, .07))


def chest():
    add("cube", H("#5B4128"), (0, 0, -.15), (.75, .45, .42))
    add("cube", H("#6E5233"), (0, 0, .32), (.78, .48, .08))
    add("cube", H("#B08D3E"), (0, -.47, .05), (.1, .02, .1))


def ticket():
    add("cube", H("#F2EDE2"), (0, 0, 0), (.55, .03, .8))
    add("cube", H("#D8343A"), (0, -.035, .55), (.5, .01, .15))
    add("cube", H("#202226"), (0, -.035, -.05), (.3, .01, .22))


def station():
    add("cube", H("#4C8040"), (0, 0, -.35), (.6, .4, .1))
    add("cylinder", H("#6A4530"), (0, 0, -.1), (.3, .3, .25), vertices=12)
    add("uv_sphere", H("#4F8A3A"), (0, 0, .35), (.4, .4, .35), segments=10, ring_count=6)


def bandy():
    add("cylinder", H("#C9A36A"), (0, 0, .25), (.05, .05, .75), rot=(0, 25, 0), vertices=8)
    add("cube", H("#C9A36A"), (-.42, 0, -.48), (.28, .06, .09), rot=(0, -20, 0))
    add("cylinder", H("#202226"), (.28, 0, .82), (.06, .06, .18), rot=(0, 25, 0), vertices=8)


def brick():
    """kush_20g: a 20 g pressed brick in clear cling film, a strip of tape round it."""
    add("cube", H("#5E7A34"), (0, 0, 0), (.62, .4, .2))
    for x, y, s in ((-.42, -.18, .13), (.12, .2, .15), (.4, -.12, .12), (.05, -.22, .1), (-.4, .2, .1)):      # buds pressed flat on top
        add("ico_sphere", H("#86A048"), (x, y, .19), (s * 1.4, s, s * .4), subdivisions=1)
    film = mat(H("#DCE8EC"), "film")
    film.diffuse_color = (*H("#DCE8EC"), .3)
    add("cube", H("#DCE8EC"), (0, 0, .01), (.66, .44, .25)).data.materials[0] = film
    add("cube", H("#C9A15A"), (-.2, 0, .01), (.1, .455, .265))                                                    # packing tape


def strip_sheet(z=0.0, rot=0.0):
    """One repacked tramadol strip: a foil blister strip of five, white pills under the bubbles."""
    add("cube", H("#C8CDD2"), (0, 0, z), (.62, .2, .025), rot=(0, 0, rot))
    for i in range(5):
        a = math.radians(rot)
        x = (-.48 + i * .24)
        add("uv_sphere", H("#F2F0E8"), (x * math.cos(a), x * math.sin(a), z + .03), (.085, .085, .045), segments=10, ring_count=5)


def sheets():
    """tram_pills: loose blister sheets from Dino's parcels, two by five, fanned."""
    for k, (dx, r) in enumerate(((-.12, -8), (.1, 7))):
        z = k * .06
        add("cube", H("#C8CDD2"), (dx, 0, z), (.5, .36, .02), rot=(0, 0, r))
        a = math.radians(r)
        for i in range(4):
            for j in (-.16, .16):
                x, y = -.36 + i * .24, j
                add("uv_sphere", H("#F2F0E8"), (dx + x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z + .03), (.08, .08, .04), segments=10, ring_count=5)


def bundle():
    """tram_bundle: five strips stacked crosswise, a red rubber band round them."""
    for i, r in enumerate((0, 6, -5, 4, -3)):
        strip_sheet(i * .07, r)
    add("cube", H("#B8323A"), (.05, 0, .14), (.06, .23, .2))


def box():
    """tram_box: a small white pharmacy box, a blue band and a sealed flap."""
    add("cube", H("#EDEEEA"), (0, 0, 0), (.55, .32, .38))
    add("cube", H("#2E5F9E"), (0, 0, .08), (.56, .325, .09))
    add("cube", H("#C9A15A"), (0, 0, .37), (.2, .33, .02))


def paste():
    """amph_wet: a steel baking tray of wet, off-white paste in lumps."""
    add("cube", H("#8E9497"), (0, 0, -0.2), (0.7, 0.5, 0.06), rot=(-55, 0, 0))
    for x, y, s in ((-.3, -.05, .2), (0, -.1, .24), (.3, -.02, .19), (-.12, .2, .18), (.2, .22, .17)):
        add("ico_sphere", H("#E6E1CF"), (x, y - .12, -0.05 + y * .6), (s, s * .55, s), subdivisions=1)

def pouch():
    """amph_5g: a silver foil pouch with a clear window of white powder and a red zip strip."""
    add("cube", H("#B9BEC2"), (0, 0, 0), (0.5, 0.08, 0.72))
    add("cube", H("#EDEBE4"), (0, -0.085, -0.12), (0.32, 0.01, 0.36))
    add("cube", H("#B0303A"), (0, 0, 0.6), (0.51, 0.09, 0.04))


def block():
    """amph_20g: a block pressed in cling film and wrapped in brown tape, a white corner showing."""
    add("cube", H("#8A6A3E"), (0, 0, 0), (0.6, 0.3, 0.42))
    add("cube", H("#A88450"), (0, 0, 0.0), (0.61, 0.31, 0.08), rot=(0, 25, 0))
    add("cube", H("#EDEBE4"), (0.48, -0.2, 0.3), (0.13, 0.11, 0.13))

def wrap():
    """coke_5g: a small ball of white powder knotted in cling film, the twisted tail up."""
    add("uv_sphere", H("#F2F1EC"), (0, 0, -0.1), (0.36, 0.3, 0.32), segments=16, ring_count=10)
    add("cone", H("#D8DCDF"), (0, 0, 0.32), (0.1, 0.1, 0.22), vertices=8)
    add("cube", H("#3A7BC8"), (0, 0, 0.2), (0.12, 0.12, 0.03))


def slab():
    """coke_20g: a flat pressed slab in clear film with a stamped mark, a chipped white edge."""
    add("cube", H("#E9E7E0"), (0, 0, 0), (0.62, 0.16, 0.44))
    add("cube", H("#C9CDD0"), (0, -0.17, 0), (0.5, 0.01, 0.34))
    add("cylinder", H("#B0303A"), (0, -0.18, 0), (0.12, 0.012, 0.12), rot=(90, 0, 0), vertices=12)
    add("cube", H("#FFFFFF"), (0.52, -0.1, 0.32), (0.1, 0.08, 0.1))

def leaves(rgb="#4E8A3A", vein="#7FB060", curl=0):
    """coca_leaf / coca_dried: a small pile of oval coca leaves (fresh green, or dried olive and curled)."""
    for x, z, r, s in ((-.25, -.1, 30, 1.0), (.2, -.2, -25, .9), (0, .15, 80, 1.0), (.3, .2, -60, .8), (-.3, .3, 10, .85)):
        add("uv_sphere", H(rgb), (x, -0.02, z), (.2 * s, .03 + curl, .34 * s), rot=(0, r, 0), segments=10, ring_count=6)
        add("cube", H(vein), (x, -0.06 - curl, z), (.012, .01, .3 * s), rot=(0, r, 0))

ICONS = {
    "tram_pills": sheets, "tram_strip": lambda: strip_sheet(), "tram_bundle": bundle, "tram_box": box, "amph_wet": paste, "amph_5g": pouch, "amph_20g": block, "coca_leaf": lambda: leaves(), "coca_dried": lambda: leaves("#7A7440", "#9A9058", .03), "coke_5g": wrap, "coke_20g": slab,
    "kush_1g": lambda: bag(), "kush_5g": jar, "kush_20g": brick, "kush_dried": lambda: bud(), "kush_wet": wet, "seed_kush": seeds, "baggies": baggies,
    "pistol_9mm": pistol, "bandy": bandy, "clean_keys": keys, "soil": soil,
    "hud_cash": cash, "hud_bank": card, "hud_phone": phone, "hud_duffel": duffel, "hud_suspicion": eye, "hud_wanted": star,
    "hud_health": heart, "hud_clock": clock, "hud_ticket": ticket,
    "up_pot": pot, "up_lamp": lamp, "up_water": can, "up_dry": rack, "up_pack": scale, "up_store": chest, "up_stations": station,
}


def frame_and_render(name):
    objs = [o for o in bpy.data.objects if o.type == 'MESH']
    lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
    bpy.context.view_layer.update()
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    mid = (lo + hi) / 2
    size = max((hi - lo).length * 0.62, 0.5)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size * 2.0
    d = Vector((0.55, -1.0, 0.55)).normalized()
    cam.location = mid + d * 10
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_object_outline = True
    sh.object_outline_color = INK
    sh.show_cavity = True
    sh.cavity_type = 'WORLD'
    sh.show_specular_highlight = False
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = 256
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.filepath = os.path.join(OUT, name + "_256.png")
    bpy.ops.render.render(write_still=True)


want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(ICONS)
for name in want:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear()
    ICONS[name]()
    frame_and_render(name)
    print("ICON", name)
