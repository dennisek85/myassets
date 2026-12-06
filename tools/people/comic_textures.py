"""Helpers for textures inside .glb files: reading, spreading colour past the pieces, flattening areas. Used by hero_apply.py.
The old make() that wrote assets/textures/comic (a folder nothing loads) is gone (audit E2-07)."""
import io, json, os, struct
import numpy as np
from PIL import Image, ImageDraw



class Glb:
    def __init__(self, path):
        self.b = open(path, "rb").read()
        n = struct.unpack("<I", self.b[12:16])[0]
        self.j = json.loads(self.b[20:20 + n])
        self.base = 28 + n

    def view(self, i):
        v = self.j["bufferViews"][i]
        a = self.base + v.get("byteOffset", 0)
        return self.b[a:a + v["byteLength"]]

    def image(self, tex):
        im = self.j["images"][self.j["textures"][tex]["source"]]
        return Image.open(io.BytesIO(self.view(im["bufferView"])))

    def acc(self, i):
        a = self.j["accessors"][i]
        t = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
        w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        v = self.j["bufferViews"][a["bufferView"]]
        size = np.dtype(t).itemsize * w
        raw, off, st = self.view(a["bufferView"]), a.get("byteOffset", 0), v.get("byteStride", size)
        rows = [raw[off + k * st:off + k * st + size] for k in range(a["count"])] if st != size else None
        d = np.frombuffer(b"".join(rows) if rows else raw[off:off + a["count"] * size], t).reshape(a["count"], w)
        return d.astype(np.float64)

    def mask(self, mat, size, above=None):
        im = Image.new("L", size, 0)
        dr = ImageDraw.Draw(im)
        for m in self.j["meshes"]:
            for p in m["primitives"]:
                if p["material"] == mat:
                    uv = self.acc(p["attributes"]["TEXCOORD_0"]) % 1.0000001 * np.array(size)
                    pos = self.acc(p["attributes"]["POSITION"])
                    for t in self.acc(p["indices"]).astype(int).reshape(-1, 3):
                        if above is not None and pos[t, 1].mean() < above:
                            continue
                        q = uv[t]
                        if np.ptp(q, 0).max() < size[0] * .6:
                            dr.polygon([tuple(x) for x in q], fill=255, outline=255)
        return np.asarray(im) > 0


def spread(a, m, steps=48):
    a, m = a.copy(), m.copy()
    for _ in range(steps):
        tot, cnt = np.zeros_like(a), np.zeros(m.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            r = np.roll(m, (dy, dx), (0, 1))
            tot += np.roll(a, (dy, dx), (0, 1)) * r[..., None]
            cnt += r
        new = ~m & (cnt > 0)
        a[new] = tot[new] / cnt[new][:, None]
        m |= new
    a[~m] = a[m].mean(0)
    return a


def box(a, r):
    for ax in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[ax] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, "edge"), ax)
        k = 2 * r + 1
        n = a.shape[ax]
        a = (np.take(c, range(k, k + n), ax) - np.take(c, range(0, n), ax)) / k
    return a


def kuwahara(a, r):
    """Flattens areas but keeps their borders."""
    lum = a.mean(2)
    best, out = np.full(lum.shape, 9e9), a.copy()
    s = r // 2
    m, v = box(a, s), None
    v = box(lum ** 2, s) - box(lum, s) ** 2
    for dy in (-s, s):
        for dx in (-s, s):
            vv, mm = np.roll(v, (dy, dx), (0, 1)), np.roll(m, (dy, dx), (0, 1))
            pick = vv < best
            best[pick], out[pick] = vv[pick], mm[pick]
    return out
