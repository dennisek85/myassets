"""Puts the new texture layout and the finished paintings into the named people's models. Skeleton and animations stay byte for byte.
1. blender -b --factory-startup -P art_src/people/hero_layout.py -- kim        (and zoran)
2. python art_src/people/hero_apply.py kim zoran --preview     (only pictures of the result and the hair mask, in source_art/heroes/layout/<name>)
3. python art_src/people/hero_apply.py kim zoran               (no names = everyone)
New layout, original painting without gaps between the pieces, hair as large locks without strands."""
import io, json, os, struct, sys
import numpy as np
from PIL import Image
from comic_textures import Glb, box, kuwahara, spread

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.path.join(ROOT, "source_art", "heroes", "layout")
PEOPLE = os.path.join(ROOT, "assets", "models", "people")


# Hair: which texels are hair ("dark" brown or black, "white" grey or white, None = leave it alone), and how coarse the locks
# become, in texels of the 2048 bake. Other colours need a new line in HAIR. "above" (metres) keeps the search to the head.
PERSON = {"kim": {"hair": "dark", "locks": 20}, "zoran": {"hair": "white", "locks": 6, "above": 1.36},
          "gunvor": {"hair": "white", "locks": 8, "above": 1.30}, "officer": {"hair": None, "locks": 10}, "ek": {"hair": None, "locks": 10}, "petrol_clerk": {"hair": None, "locks": 10}, "pawnbroker": {"hair": None, "locks": 10}, "foreman": {"hair": None, "locks": 10}, "supermarket": {"hair": None, "locks": 10}, "chop_owner": {"hair": None, "locks": 10}, "kvist": {"hair": None, "locks": 10}, "hardware_clerk": {"hair": None, "locks": 10}, "jessan": {"hair": None, "locks": 10}, "estate_agent": {"hair": None, "locks": 10}, "grow_owner": {"hair": None, "locks": 10}, "coach": {"hair": None, "locks": 10}, "kvist_tommy": {"hair": None, "locks": 10}, "phone_clerk": {"hair": None, "locks": 10}, "kenta": {"hair": None, "locks": 10}, "nadia": {"hair": None, "locks": 10}, "barber": {"hair": None, "locks": 10}, "dino": {"hair": None, "locks": 10}, "gittan": {"hair": "white", "locks": 8, "above": 1.4}}
# kind: test on colour and brightness, width a patch must have (share of "locks"), part of it that must be hair
HAIR = {
    "dark": (lambda a, lum: (lum < .30) & (a[..., 0] - a[..., 2] > .012), 1.0, .55),
    "white": (lambda a, lum: (lum > .42) & (a[..., 0] - a[..., 1] < .115) & (a[..., 0] - a[..., 2] < .18), 1.0, .45),   # skin is redder
}


def smooth_hair(kind, a, where, r):
    """Large soft locks instead of strands. Only wide areas count, so brows and stubble stay as painted."""
    if kind is None:
        return a, np.zeros(a.shape[:2] + (1,))
    test, width, part = HAIR[kind]
    hair = test(a, a @ np.array([.3, .59, .11]))
    wide = np.clip((box((hair & where).astype(float), int(r * width)) - part) / .2, 0, 1) * where
    wide = np.clip(box(wide, 3) * 1.3, 0, 1)[..., None]
    base = box(a, r * 2)
    soft = a
    for _ in range(3):
        soft = kuwahara(soft, r)
    soft = base + (box(soft, r // 2) - base) * .6      # keeps the parting and the big light and dark areas
    return a * (1 - wide) + soft * wide, wide


def load(name, f):
    return np.asarray(Image.open(os.path.join(WORK, name, f)).convert("RGB")).astype(np.float64) / 255


def half(x, w):
    """Half size, averaging only what lies inside the pieces."""
    s = x.shape[0] // 2
    q = lambda v: v.reshape(s, 2, s, 2, -1).sum((1, 3))
    wc = q(w[..., None])
    return q(x * w[..., None]) / np.maximum(wc, 1e-6), wc[..., 0] / 4


def png(a):
    f = io.BytesIO()
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f, "PNG", optimize=True)
    return f.getvalue()


def lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def srgb(x):
    return np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)


def images(name, preview=False):
    c = PERSON[name]
    cov = load(name, "labels.png")[..., 0] > 0
    alb = load(name, "albedo.png")
    head = Glb(os.path.join(WORK, name, "layout.glb")).mask(0, cov.shape[::-1], c["above"]) if "above" in c else True
    a, hair = smooth_hair(c["hair"], spread(alb, cov & (alb.max(2) > .012), 60), cov & head, c["locks"])
    print(name, "missed %.2f%%, hair %.1f%%" % ((cov & (alb.max(2) <= .012)).sum() / cov.sum() * 100, hair.mean() * 100))
    if preview:
        show = np.concatenate([alb, a, alb * .25 + hair * np.array([1., .1, .6]) * .75], 1)
        f = os.path.join(WORK, name, "preview.png")
        Image.fromarray((np.clip(show, 0, 1) * 255).astype(np.uint8)).resize((2400, 800), Image.LANCZOS).save(f)
        print("painting, result, hair mask:", f)
        return {}
    n = spread(load(name, "normal.png"), cov, 60)
    flat = np.array([.5, .5, 1.])
    n = n * (1 - hair) + (flat + (box(n, 24) - flat) * .5) * hair
    out = {}
    for k, v in (("albedo", lin(a)), ("normal", n), ("rough", spread(load(name, "rough.png"), cov, 60))):
        x, w = half(v, cov.astype(float))
        out["hero_%s_%s" % (name, k)] = png(spread(srgb(x) if k == "albedo" else x, w > .02, 64))
    return out


def write(path, images, mesh_from=None):
    g = Glb(path); j = g.j
    data = [bytes(g.view(i)) for i in range(len(j["bufferViews"]))]
    for im in j["images"]:
        if im["name"] in images:
            data[im["bufferView"]] = images[im["name"]]
    if mesh_from:
        s = Glb(mesh_from)
        names = lambda q: [q.j["nodes"][n]["name"] for n in q.j["skins"][0]["joints"]]
        assert names(g) == names(s), "the skeletons differ"
        big = lambda q: max((p for m in q.j["meshes"] for p in m["primitives"]), key=lambda p: q.j["accessors"][p["indices"]]["count"])
        to, fr = big(g), big(s)
        pairs = [(to["indices"], fr["indices"])] + [(to["attributes"][k], fr["attributes"][k]) for k in to["attributes"]]
        for a, b in pairs:
            src = s.j["accessors"][b]; view = s.j["bufferViews"][src["bufferView"]]
            assert "byteStride" not in view and not src.get("byteOffset")
            dst = j["accessors"][a]
            assert sum(x.get("bufferView") == dst["bufferView"] for x in j["accessors"]) == 1
            data[dst["bufferView"]] = bytes(s.view(src["bufferView"]))
            for k in ("count", "componentType", "type", "min", "max", "normalized"):
                dst.pop(k, None)
                if k in src:
                    dst[k] = src[k]
    bin_ = bytearray()
    for v, d in zip(j["bufferViews"], data):
        while len(bin_) % 4:
            bin_.append(0)
        v["byteOffset"], v["byteLength"] = len(bin_), len(d)
        bin_ += d
    while len(bin_) % 4:
        bin_.append(0)
    j["buffers"][0]["byteLength"] = len(bin_)
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + len(bin_)) + struct.pack("<I4s", len(t), b"JSON") + t
                + struct.pack("<I4s", len(bin_), b"BIN\0") + bytes(bin_))
    print(os.path.basename(path), os.path.getsize(path))


if __name__ == "__main__":
    preview = "--preview" in sys.argv
    for who in [x for x in sys.argv[1:] if not x.startswith("-")] or list(PERSON):
        out = images(who, preview)
        if not preview:
            write(os.path.join(PEOPLE, "hero_%s.glb" % who), out, os.path.join(WORK, who, "layout.glb"))
