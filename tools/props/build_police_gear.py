"""Police gear held in the hand (road step 7): telescopic baton and taser.
Run: blender -b --factory-startup -P art_src/props/build_police_gear.py
(or exec it in a fresh scene of a live Blender: it only touches its own objects).

Convention, the same as weapon_pistol.glb / weapon_bandy.glb (see SyndicatePlayer.grip_transform):
origin = centre of the grip, business end along Blender +Y (= Godot -Z), top along Blender +Z (= Godot +Y).
One mesh, one material "police_gear" shared by both models: a 64x64 colour palette (albedo) plus a 64x64
roughness/metal map in the same 8x8 swatch layout; every face samples the centre of its swatch."""
import os, sys, math
import bpy, bmesh
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "models", "props")
sys.path.insert(0, os.path.join(ROOT, "art_src", "estate"))

# --- palette: swatch index -> (sRGB colour, roughness, metallic) -----------------------------------
def hexc(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))

SW = {
    "grip":    ((0.030, 0.030, 0.032), 0.88, 0.0),   # black foam/rubber grip
    "steel_d": ((0.16, 0.165, 0.175), 0.38, 1.0),    # black-oxide steel tubes
    "steel":   ((0.55, 0.56, 0.58), 0.30, 1.0),      # worn steel collars and tip
    "yellow":  (hexc("#FFC629"), 0.48, 0.0),         # Glans/road-sign yellow, the Swedish police taser body
    "black":   ((0.035, 0.035, 0.038), 0.62, 0.0),   # black plastic
    "cart":    ((0.12, 0.125, 0.13), 0.55, 0.0),     # cartridge face, a shade lighter than the body black
    "lens":    ((0.55, 0.06, 0.05), 0.15, 0.0),      # laser / LED window
    "label":   ((0.85, 0.86, 0.88), 0.6, 0.0),       # small light patch (cartridge door marking)
}
ORDER = list(SW)
N, CELL = 64, 8


def uv_of(sw):
    i = ORDER.index(sw)
    return ((i % 8 + 0.5) * CELL / N, 1.0 - (i // 8 + 0.5) * CELL / N)


def make_material():
    old = bpy.data.materials.get("police_gear")
    if old:
        bpy.data.materials.remove(old)
    imgs = {}
    for kind in ("albedo", "rm"):
        nm = "police_gear_" + kind
        if bpy.data.images.get(nm):
            bpy.data.images.remove(bpy.data.images[nm])
        img = bpy.data.images.new(nm, N, N, alpha=False, is_data=(kind == "rm"))
        if kind == "rm":
            img.colorspace_settings.name = "Non-Color"   # before the pixels: changing it later reloads a blank buffer
        px = [0.0] * (N * N * 4)
        for y in range(N):
            for x in range(N):
                i = (N - 1 - y) // CELL * 8 + x // CELL   # Blender image rows start at the bottom
                col, rough, metal = SW[ORDER[i]] if i < len(ORDER) else ((0.5, 0.5, 0.5), 0.5, 0.0)
                v = (*col, 1.0) if kind == "albedo" else (0.0, rough, metal, 1.0)
                px[(y * N + x) * 4:(y * N + x) * 4 + 4] = v
        img.pixels = px
        img.file_format = 'PNG'
        img.pack()
        imgs[kind] = img
    m = bpy.data.materials.new("police_gear")
    m.use_nodes = True
    m.use_backface_culling = True   # closed meshes: export single-sided
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = imgs["albedo"]; ta.interpolation = 'Closest'
    tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = imgs["rm"]; tr.interpolation = 'Closest'
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tr.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    return m


class Part:
    """Collects faces in one bmesh, each face tagged with a swatch (UVs set at the end)."""

    def __init__(self):
        self.bm = bmesh.new()
        self.tag = {}

    def _paint(self, faces, sw):
        for f in faces:
            self.tag[f] = sw

    def lathe(self, prof, n=8, rot=0.0):
        """Round body along +Y. prof: [(y, r, swatch of the band from this ring to the next)]. Ends capped."""
        bm = self.bm
        rings = []
        for (y, r, _) in prof:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / n + rot), y, r * math.sin(2 * math.pi * k / n + rot))) for k in range(n)])
        for i in range(len(rings) - 1):
            A, B = rings[i], rings[i + 1]
            self._paint([bm.faces.new([A[k], B[k], B[(k + 1) % n], A[(k + 1) % n]]) for k in range(n)], prof[i][2])
        self._paint([bm.faces.new(rings[0])], prof[0][2])
        self._paint([bm.faces.new(rings[-1][::-1])], prof[-2][2])

    def box(self, c, s, sw, pitch=0.0, sides=None):
        """Box centred at c with size s (Blender axes), tilted pitch degrees about X. sides: {(axis, sign): swatch}."""
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Diagonal((*s, 1.0)))
        faces = {f for v in r["verts"] for f in v.link_faces}
        self.bm.normal_update()
        rot = Matrix.Rotation(math.radians(pitch), 3, 'X')
        for f in faces:
            self.tag[f] = sw
            for (ax, sg), s2 in (sides or {}).items():
                d = Vector((0, 0, 0)); d[ax] = sg
                if f.normal.dot(rot @ d) > 0.9:
                    self.tag[f] = s2

    def finish(self, name, mat):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        uvl = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            u = uv_of(self.tag.get(f, "black"))
            f.smooth = False
            for lp in f.loops:
                lp[uvl].uv = u
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def baton():
    """Extended telescopic baton, 53 cm: black foam grip, three black steel tubes, steel collars and a ball tip.
    Grip centre at the origin, butt at -0.095."""
    p = Part()
    prof = [
        (-0.095, 0.0110, "steel"),   # butt cap face
        (-0.092, 0.0150, "steel"),
        (-0.084, 0.0150, "grip"),
        (-0.080, 0.0158, "grip"),
        (0.088, 0.0158, "grip"),
        (0.096, 0.0145, "steel"),    # grip collar
        (0.112, 0.0135, "steel"),
        (0.112, 0.0105, "steel_d"),  # first tube
        (0.250, 0.0105, "steel"),
        (0.256, 0.0098, "steel"),    # joint ring
        (0.256, 0.0082, "steel_d"),  # second tube
        (0.362, 0.0082, "steel"),
        (0.367, 0.0076, "steel"),
        (0.367, 0.0062, "steel_d"),  # third tube
        (0.418, 0.0062, "steel"),
        (0.424, 0.0105, "steel"),    # ball tip
        (0.433, 0.0118, "steel"),
        (0.435, 0.0060, "steel"),
        (0.4355, 0.0059, "steel"),
    ]
    p.lathe(prof, n=8, rot=math.pi / 8)
    return p


def taser():
    """Swedish police style taser (about 20 cm): yellow body, black grip and cartridge, laser window.
    Grip centre at the origin like the pistol; the barrel line sits above it."""
    p = Part()
    # upper body, yellow, from behind the grip to the cartridge bay
    p.box(Vector((0, 0.045, 0.048)), Vector((0.032, 0.150, 0.040)), "yellow")
    # top rail strip, black, a little narrower and proud of the top face
    p.box(Vector((0, 0.040, 0.0705)), Vector((0.016, 0.110, 0.006)), "black")
    # rear cap, black
    p.box(Vector((0, -0.0335, 0.048)), Vector((0.028, 0.010, 0.034)), "black")
    # cartridge at the front: black block, slightly taller and wider than the body, grey face with the door marking
    p.box(Vector((0, 0.1345, 0.046)), Vector((0.036, 0.034, 0.046)), "black", sides={(1, 1): "cart"})
    p.box(Vector((0, 0.1522, 0.054)), Vector((0.020, 0.0024, 0.010)), "label")
    # laser / LED window under the barrel line, front of the body
    p.box(Vector((0, 0.1105, 0.0245)), Vector((0.014, 0.010, 0.010)), "lens", sides={(1, -1): "yellow"})
    # grip, black, raked back like a pistol grip
    p.box(Vector((0, -0.004, -0.008)), Vector((0.029, 0.040, 0.086)), "black", pitch=-16.0, )
    # trigger guard: bottom bar and front post
    p.box(Vector((0, 0.044, -0.0055)), Vector((0.010, 0.050, 0.006)), "black")
    p.box(Vector((0, 0.067, 0.0125)), Vector((0.010, 0.006, 0.035)), "black")
    # trigger
    p.box(Vector((0, 0.036, 0.012)), Vector((0.006, 0.006, 0.018)), "black", pitch=-12.0)
    # yellow ridge on top behind the rail (arc switch housing)
    p.box(Vector((0, 0.010, 0.072)), Vector((0.024, 0.016, 0.006)), "yellow")
    return p


def export(ob):
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    path = os.path.join(OUT, ob.name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                              export_image_format='AUTO', export_texcoords=True, export_normals=True,
                              use_active_scene=True)
    me = ob.data
    me.calc_loop_triangles()
    ws = [ob.matrix_world @ v.co for v in me.vertices]
    lo = [min(w[i] for w in ws) for i in range(3)]
    hi = [max(w[i] for w in ws) for i in range(3)]
    print("POLICE_GEAR %s tris=%d size(x,y,z)=%.3f x %.3f x %.3f min=%s max=%s -> %s" % (
        ob.name, len(me.loop_triangles), hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2],
        [round(v, 3) for v in lo], [round(v, 3) for v in hi], path))


def build():
    for nm in ("weapon_baton", "weapon_taser"):
        o = bpy.data.objects.get(nm)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
        if bpy.data.meshes.get(nm):
            bpy.data.meshes.remove(bpy.data.meshes[nm])
    mat = make_material()
    obs = [baton().finish("weapon_baton", mat), taser().finish("weapon_taser", mat)]
    # No unfight.clean() here: its 3-8 mm lift is building-sized and pushed the 16 mm baton grip faces out
    # (seen 2026-12-05). These parts are built without shared planes; tests/layout/check_overlaps.py checks the .glb files.
    for ob in obs:
        export(ob)
    return obs


if __name__ == "__main__" or True:
    OBJS = build()
