"""Stops z-fighting (flicker) in script-made buildings, called just before export: clean(mesh objects).
1. A face that exists twice, in whichever direction, is kept once (the estate materials show both sides).
2. Where two faces on the same plane look the same way and overlap, the smaller one is lifted a little.
tests/layout/check_overlaps.py checks the exported models for the same thing."""
import math
import bpy, bmesh
from mathutils import Vector

GAP, STEP, MIN_AREA = 0.003, 0.008, 0.0004
BOTH_SIDES = ("painted", "concrete", "interior")     # materials drawn from both sides


def _clip_area(a, b):
    """Overlap of two convex 2D polygons."""
    def ccw(p):
        s = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]))
        return p if s > 0 else p[::-1]
    out, b = ccw(a), ccw(b)
    for (ax, ay), (bx, by) in zip(b, b[1:] + b[:1]):
        side = lambda c: (bx - ax) * (c[1] - ay) - (by - ay) * (c[0] - ax)
        new = []
        for e, f in zip(out, out[1:] + out[:1]):
            se, sf = side(e), side(f)
            if se >= 0:
                new.append(e)
            if se * sf < 0:
                t = se / (se - sf)
                new.append((e[0] + t * (f[0] - e[0]), e[1] + t * (f[1] - e[1])))
        out = new
        if len(out) < 3:
            return 0.0
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(out, out[1:] + out[:1]))) / 2


def _faces(bms):
    for k, bm in enumerate(bms):
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            yield k, f


def _pairs(bms):
    """Overlapping faces that look the same way, on planes closer than GAP."""
    groups = {}
    for k, f in _faces(bms):
        n = f.normal
        if n.length < .5 or f.calc_area() < MIN_AREA:
            continue
        # nearly equal directions may round differently, so look up both neighbours
        key = tuple(int(round(v * 50)) for v in n)
        groups.setdefault(key, []).append((k, f))
    for ids in groups.values():
        n = ids[0][1].normal.copy()
        u = n.orthogonal().normalized(); v = n.cross(u)
        data = []
        for k, f in ids:
            q = [(p.co.dot(u), p.co.dot(v)) for p in f.verts]
            xs, ys = [c[0] for c in q], [c[1] for c in q]
            data.append((sum(p.co.dot(n) for p in f.verts) / len(q), q, min(xs), max(xs), min(ys), max(ys), f))
        data.sort(key=lambda d: d[0])
        for i, a in enumerate(data):
            for b in data[i + 1:]:
                if b[0] - a[0] > GAP:
                    break
                if b[2] >= a[3] - .002 or b[3] <= a[2] + .002 or b[4] >= a[5] - .002 or b[5] <= a[4] + .002:
                    continue
                if any(abs((p.co - a[6].verts[0].co).dot(a[6].normal)) > GAP * 2 for p in b[6].verts):
                    continue            # crosses it instead of lying on it
                if _clip_area(a[1], b[1]) > MIN_AREA:
                    yield a[6], b[6]


def clean(objects):
    bms = []
    for o in objects:
        bm = bmesh.new(); bm.from_mesh(o.data); bms.append(bm)
    seen, drop = {}, [[] for _ in bms]
    for k, f in _faces(bms):
        key = frozenset(tuple(round(c, 4) for c in v.co) for v in f.verts)
        f.normal_update()
        old = seen.get(key)
        if old is None:
            seen[key] = (k, f, f.normal.copy())
            continue
        name = lambda kk, ff: (objects[kk].data.materials[ff.material_index].name.lower() if objects[kk].data.materials else "")
        if old[2].dot(f.normal) < 0 and not all(any(m in name(kk, ff) for m in BOTH_SIDES) for kk, ff in ((k, f), old[:2])):
            continue                    # one-sided materials may need both
        if f.normal.z > .05 and old[2].z < -.05:     # the one that looks up stays
            drop[old[0]].append(old[1]); seen[key] = (k, f, f.normal.copy())
        else:
            drop[k].append(f)
    for bm, d in zip(bms, drop):
        bmesh.ops.delete(bm, geom=list(set(d)), context='FACES')
    lifted = set()
    for _ in range(12):
        move = {}
        for a, b in _pairs(bms):
            s = a if a.calc_area() < b.calc_area() - 1e-6 else b
            move[s] = s.normal.copy()
        if not move:
            break
        for f, n in move.items():
            lifted.add(f)
            for v in f.verts:
                v.co += n * STEP
    left = sum(1 for _ in _pairs(bms))
    for o, bm in zip(objects, bms):
        bm.to_mesh(o.data); bm.free(); o.data.update()
    print("UNFIGHT removed %d double faces, lifted %d, left %d" % (sum(len(set(d)) for d in drop), len(lifted), left))
