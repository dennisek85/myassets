"""Small modelling kit shared by the build scripts. Coordinates are Godot local space
(x right, y up, z towards the viewer/street); to_b() converts to Blender."""
import bpy, bmesh, math, os, random
from mathutils import Matrix, Vector

MODELS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models")


def to_b(p):
    return Vector((p[0], -p[2], p[1]))


class Model:
    """Collects geometry per material slot, then exports one merged mesh."""

    def __init__(self, name):
        self.name, self.bms, self.flat = name, {}, set()

    def bm(self, mat):
        if mat not in self.bms:
            b = bmesh.new()
            b.loops.layers.float_color.new("Col")
            self.bms[mat] = b
        return self.bms[mat]

    def paint(self, bm, faces, col):
        lay = bm.loops.layers.float_color["Col"]
        for f in faces:
            for lp in f.loops:
                lp[lay] = (col[0], col[1], col[2], 1.0)

    def box(self, mat, c, s, col, bevel=0.0, yaw=0.0, pitch=0.0, roll=0.0, seg=1):
        bm = self.bm(mat)
        rot = Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Rotation(math.radians(roll), 4, 'Y')
        r = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(to_b(c)) @ rot @ Matrix.Diagonal((s[0], s[2], s[1], 1.0)))
        verts = r["verts"]
        faces = {f for v in verts for f in v.link_faces}
        if bevel > 0:
            rb = bmesh.ops.bevel(bm, geom=list({e for v in verts for e in v.link_edges}) + list(verts), offset=min(bevel, min(s) * 0.3), segments=seg, profile=0.6, affect='EDGES')
            faces = {f for v in rb["verts"] for f in v.link_faces} | {f for f in faces if f.is_valid}
        self.paint(bm, faces, col)

    def cyl(self, mat, c, r, h, col, n=10, axis='y', r2=None):
        bm = self.bm(mat)
        rot = {'y': Matrix.Identity(4), 'x': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'z': Matrix.Rotation(math.pi / 2, 4, 'X')}[axis]
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=Matrix.Translation(to_b(c)) @ rot)
        self.paint(bm, {f for v in res["verts"] for f in v.link_faces}, col)

    def quad(self, mat, pts, col):
        bm = self.bm(mat)
        self.paint(bm, [bm.faces.new([bm.verts.new(to_b(p)) for p in pts])], col)

    def tube(self, mat, pts, radii, col, n=6, closed=False, cap=True):
        """Sweep an n-gon along points; radii is one number or one per point."""
        bm = self.bm(mat)
        P = [to_b(p) for p in pts]
        R = radii if isinstance(radii, (list, tuple)) else [radii] * len(P)
        rings, ref = [], None
        for i, p in enumerate(P):
            a = P[(i - 1) % len(P)] if closed else P[max(0, i - 1)]
            b = P[(i + 1) % len(P)] if closed else P[min(len(P) - 1, i + 1)]
            t = (b - a).normalized()
            if ref is None:
                ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = (ref - t * ref.dot(t)).normalized()
            ref, v = u, t.cross(u)
            rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * R[i]) for k in range(n)])
        fs = []
        for i in range(len(rings) if closed else len(rings) - 1):
            A, B = rings[i], rings[(i + 1) % len(rings)]
            for k in range(n):
                fs.append(bm.faces.new([A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]]))
        if cap and not closed:
            fs += [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
        self.paint(bm, fs, col)

    def ring(self, mat, c, r, tube_r, col, seg=14, n=3, axis='z'):
        pts = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            x, y = math.cos(a) * r, math.sin(a) * r
            pts.append((c[0] + x, c[1] + y, c[2]) if axis == 'z' else (c[0], c[1] + y, c[2] + x))
        self.tube(mat, pts, tube_r, col, n, closed=True)

    def text(self, mat, body, c, height, col, yaw=0.0, extrude=0.008):
        fc = bpy.data.curves.new("t", 'FONT')
        fc.body, fc.align_x, fc.align_y, fc.extrude, fc.resolution_u, fc.offset = body, 'CENTER', 'CENTER', extrude, 2, 0.012
        fo = bpy.data.objects.new("t", fc)
        bpy.context.scene.collection.objects.link(fo)
        bpy.context.view_layer.update()
        tm = bpy.data.meshes.new_from_object(fo.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        xs, ys = [v.co.x for v in tm.vertices], [v.co.y for v in tm.vertices]
        k = height / (max(ys) - min(ys))
        tm.transform(Matrix.Translation(to_b(c)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Scale(k, 4)
                     @ Matrix.Translation((-(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2, 0)))
        bm = self.bm(mat)
        old = set(bm.faces)
        bm.from_mesh(tm)
        self.paint(bm, [f for f in bm.faces if f not in old], col)
        bpy.data.objects.remove(fo, do_unlink=True)

    def export(self, flat=(), open_faces=()):
        me = bpy.data.meshes.new(self.name)
        final = bmesh.new()
        final.loops.layers.float_color.new("Col")  # must exist before from_mesh, or colours are dropped
        for i, (m, bm) in enumerate(self.bms.items()):
            if m not in open_faces:
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            for f in bm.faces:
                f.material_index, f.smooth = i, m not in flat
            t = bpy.data.meshes.new("tmp")
            bm.to_mesh(t)
            bm.free()
            final.from_mesh(t)
            me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        final.to_mesh(me)
        final.free()
        me.set_sharp_from_angle(angle=math.radians(40))
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = me.color_attributes.find("Col")
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
        me.calc_loop_triangles()
        for o in bpy.context.scene.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, self.name + ".glb"), export_format='GLB', use_selection=True, export_yup=True,
                                  export_apply=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=False)
        zs = [v.co.z for v in me.vertices]
        print("KIT %s tris=%d surfaces=%d height=%.2f min=%.3f" % (self.name, len(me.loop_triangles), len(me.materials), max(zs), min(zs)))
        bpy.data.objects.remove(ob, do_unlink=True)
