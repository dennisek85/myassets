"""Measure the baked city models (assets/models/city/*.glb) for the converter.

    python art_src/city/glb_facts.py            # writes art_src/city/model_facts.json

Per model: the bounding box (Godot axes: x along the street, y up, z with the street front at -z) and
`front_wall_z`: the z of the ground-storey street wall (the area-weighted, front-most big -Z-facing plane between
0.6 and 4.0 m up). Snow aprons, steps and canopies stand in front of it. Shopfronts are placed on it.
Plain Python 3 + numpy; reads uncompressed .glb files only.
"""
import json, os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, "assets", "models", "city")
OUT = os.path.join(HERE, "model_facts.json")
CTYPE = {5126: ("f", 4), 5125: ("I", 4), 5123: ("H", 2), 5121: ("B", 1)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read_glb(path):
    data = open(path, "rb").read()
    jl = struct.unpack("<I", data[12:16])[0]
    js = json.loads(data[20:20 + jl])
    bin_off = 20 + jl + 8
    binb = data[bin_off:]

    def acc(i):
        a = js["accessors"][i]
        bv = js["bufferViews"][a["bufferView"]]
        fmt, size = CTYPE[a["componentType"]]
        n = NCOMP[a["type"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride", size * n)
        raw = np.frombuffer(binb, dtype=np.uint8, count=stride * (a["count"] - 1) + size * n, offset=off)
        dt = np.dtype("<" + fmt)
        if stride == size * n:
            return np.frombuffer(raw.tobytes(), dtype=dt).reshape(a["count"], n)
        rows = [np.frombuffer(raw[k * stride:k * stride + size * n].tobytes(), dtype=dt) for k in range(a["count"])]
        return np.array(rows)

    tris = []
    for node in js["nodes"]:
        if "mesh" not in node:
            continue
        assert "matrix" not in node and "rotation" not in node, path
        t = np.array(node.get("translation", [0, 0, 0]), float)
        s = np.array(node.get("scale", [1, 1, 1]), float)
        for prim in js["meshes"][node["mesh"]]["primitives"]:
            P = acc(prim["attributes"]["POSITION"]).astype(float) * s + t
            I = acc(prim["indices"]).reshape(-1).astype(int) if "indices" in prim else np.arange(len(P))
            tris.append(P[I.reshape(-1, 3)])
    return np.concatenate(tris)


def ray_z(T, x, y, z0):
    """First z where the ray (x, y, z0) -> +z hits a triangle (2D point-in-triangle in the x-y plane)."""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    def side(p, q):
        return (q[:, 0] - p[:, 0]) * (y - p[:, 1]) - (q[:, 1] - p[:, 1]) * (x - p[:, 0])
    s1, s2, s3 = side(a, b), side(b, c), side(c, a)
    inside = ((s1 >= 0) & (s2 >= 0) & (s3 >= 0)) | ((s1 <= 0) & (s2 <= 0) & (s3 <= 0))
    den = s1 + s2 + s3
    ok = inside & (np.abs(den) > 1e-12)
    if not ok.any():
        return None
    # barycentric weights: s2 -> a, s3 -> b, s1 -> c
    z = (s2[ok] * a[ok, 2] + s3[ok] * b[ok, 2] + s1[ok] * c[ok, 2]) / den[ok]
    z = z[z > z0]
    return float(z.min()) if len(z) else None


def facts(path):
    T = read_glb(path)
    P = T.reshape(-1, 3)
    lo, hi = P.min(0), P.max(0)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = np.linalg.norm(n, axis=1) * 0.5
    nz = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    cy = T[:, :, 1].mean(1)
    cz = T[:, :, 2].mean(1)
    # Facing the street (-z), between knee and first-floor height, in the front half.
    m = (nz < -0.85) & (cy > 0.6) & (cy < 4.0) & (cz < (lo[2] + hi[2]) * 0.5)
    wall = None
    if m.any():
        bins = np.round(cz[m] / 0.1) * 0.1
        tot = {}
        for b, a in zip(bins, area[m]):
            tot[b] = tot.get(b, 0.0) + a
        total = sum(tot.values())
        # Front-most z plane holding at least 15 % of that area (bins merged over 0.3 m).
        zs = sorted(tot)
        for z in zs:
            near = sum(a for b, a in tot.items() if abs(b - z) <= 0.3)
            if near >= 0.15 * total:
                wall = round(float(np.average([b for b in tot if abs(b - z) <= 0.3],
                                              weights=[tot[b] for b in tot if abs(b - z) <= 0.3])), 2)
                break
    # Rays along +z at knee to first-floor height across the middle 70 % of the front: the first hit is what stands
    # at the street. front_hit_z = their median; front_hit_min_z = the front-most (pillars, steps).
    hits = []
    for x in np.linspace(lo[0] + (hi[0] - lo[0]) * 0.15, hi[0] - (hi[0] - lo[0]) * 0.15, 15):
        for y in (1.2, 2.0, 2.8):
            z = ray_z(T, x, y, lo[2] - 1.0)
            if z is not None:
                hits.append(z)
    hz = np.array(hits) if hits else np.array([lo[2]])
    return {"front_hit_z": round(float(np.median(hz)), 2), "front_hit_min_z": round(float(hz.min()), 2),
            "front_hit_p25_z": round(float(np.percentile(hz, 25)), 2), "min": [round(float(v), 3) for v in lo], "max": [round(float(v), 3) for v in hi],
            "size": [round(float(v), 2) for v in hi - lo], "front_wall_z": wall, "triangles": int(len(T))}


def main():
    out = {}
    for f in sorted(os.listdir(MODELS)):
        if f.endswith(".glb"):
            out[f[:-4]] = facts(os.path.join(MODELS, f))
    json.dump(out, open(OUT, "w", encoding="utf8"), indent=1)
    for k, v in out.items():
        print("%-16s size %5.1f x %5.1f x %5.1f  z %6.2f..%6.2f  wall %s  hit med %s p25 %s min %s" % (k, v["size"][0], v["size"][2], v["size"][1], v["min"][2], v["max"][2], v["front_wall_z"], v["front_hit_z"], v["front_hit_p25_z"], v["front_hit_min_z"]))


if __name__ == "__main__":
    main()
