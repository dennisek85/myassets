"""Road step 10: window glow masks for the city's baked blocks (block_t01..t20).

    python art_src/city/window_masks.py              # all 20 block types
    python art_src/city/window_masks.py block_t07    # one type (after editing its overrides)

For every model and surface (`<model>_front`, `<model>_body`) it finds the window panes painted into the albedo and
writes, beside the albedo:
    assets/models/city/<model>_<material>_emit.png   512 px RGB: lit panes in lamp colours, everything else black
    assets/models/city/<model>_<material>_emit.png.import   (first time only) VRAM compressed with mipmaps, like the albedo
and for checking and for later steps:
    docs/lookdev/window_masks/<model>_<material>.png  the albedo with every pane outlined (green lit, grey dark) + the mask
    art_src/city/window_rects.json                    every pane: rect in UV (0..1), lit, colour, strength (road step 30
                                                      reads these for living windows; no id channel in the texture)
BuildingAssembler._light_windows puts the mask on the model's own material; CityAtmosphere dims it by the clock.

How a pane is found (the textures are Tripo paintings, no window ids): luminance against its local background (a 25 px
box mean at 512 px). Panes are lighter than the wall on brick (t01) and darker on concrete (t07), so both polarities are
tried and the one that gives more window-shaped pieces wins. A piece is a window when its box is 3..40 px a side,
upright-ish (height / width 0.3..3.5) and at least 55 % filled (45 % when its roughness is lower than around it: glass).
Flat atlas filler has no contrast and gives nothing. This is a guess per texture: look at every contact sheet and fix a
type in art_src/city/window_masks_overrides.json ("polarity", "drop", "add", "skip", "min_contrast"), then run it again.

Lit or dark per pane from crc32(model/material/index): 60 % lit; of those 80 % warm #FFD9A0, 20 % cold #D8ECFF; strength
0.75..1.0. Same on every PC (it is a texture). Plain Python 3 + numpy + Pillow, deterministic. Exit 1 if a type has no
window at all on either surface (WARN when a front surface has fewer than MIN_FRONT panes).
"""
import json, os, sys, zlib
from collections import deque

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, "assets", "models", "city")
SHEETS = os.path.join(ROOT, "docs", "lookdev", "window_masks")
RECTS = os.path.join(HERE, "window_rects.json")
OVERRIDES = os.path.join(HERE, "window_masks_overrides.json")

SIZE = 512                 # mask size (AGENTS.md section 1: hero assets 1K max; a mask needs no more)
BG_R = 12                  # background box radius in px at SIZE (a 25 px window of wall)
MIN_CONTRAST = 0.055       # luminance step a pane must stand out by (0..1)
BOX_MIN, BOX_MAX = 4, 40   # pane box side in px at SIZE (under 5 a lit pane is a 1-3 px speck that glitters on the wall)
ROW_MATES = 2              # a pane needs this many of its size in the same row or column (windows come in grids)
ASPECT = (0.3, 3.5)        # height / width
FILL, FILL_GLASS = 0.55, 0.45
GLASS_ROUGH_STEP = 0.05    # pane roughness this much below its ring counts as glass
LIT_SHARE, WARM_SHARE = 60, 80
WARM, COLD = (0xFF, 0xD9, 0xA0), (0xD8, 0xEC, 0xFF)
MIN_FRONT = 12
SURFACES = ("front", "body")

IMPORT = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality=false
compress/lossy_quality=0.7
mipmaps/generate=true
mipmaps/limit=-1
detect_3d/compress_to=0
"""


def lum(img):
    a = np.asarray(img.convert("RGB").resize((SIZE, SIZE), Image.BOX), np.float32) / 255.0
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def box_mean(a, r):
    """Mean over a (2r+1)^2 box, edges clamped, by an integral image."""
    p = np.pad(a, r + 1, mode="edge")
    c = p.cumsum(0).cumsum(1)
    k = 2 * r + 1
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s[:a.shape[0], :a.shape[1]] / float(k * k)


def pieces(mask):
    """4-connected pieces of a bool mask: lists of (y, x)."""
    seen = np.zeros_like(mask, bool)
    out = []
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        q = deque([(y0, x0)])
        seen[y0, x0] = True
        px = []
        while q:
            y, x = q.popleft()
            px.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < SIZE and 0 <= nx < SIZE and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        out.append(px)
    return out


def windows(L, R, polarity, min_c):
    d = L - box_mean(L, BG_R)
    mask = d > min_c if polarity == "light" else d < -min_c
    rough_bg = box_mean(R, BG_R) if R is not None else None
    found = []
    for px in pieces(mask):
        ys = [p[0] for p in px]
        xs = [p[1] for p in px]
        x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
        w, h = x1 - x0, y1 - y0
        if not (BOX_MIN <= w <= BOX_MAX and BOX_MIN <= h <= BOX_MAX):
            continue
        if not (ASPECT[0] <= h / w <= ASPECT[1]):
            continue
        if x0 == 0 or y0 == 0 or x1 == SIZE or y1 == SIZE:
            continue
        fill = len(px) / float(w * h)
        glass = False
        if R is not None:
            inside = R[y0:y1, x0:x1].mean()
            glass = rough_bg[y0:y1, x0:x1].mean() - inside > GLASS_ROUGH_STEP
        if fill < (FILL_GLASS if glass else FILL):
            continue
        found.append([x0, y0, w, h])
    return regular(found)


def regular(found):
    """Only panes in a row or column of panes of about their size: painted windows come in grids, stains and bricks do not."""
    def alike(a, b):
        return abs(a[2] - b[2]) <= max(2, 0.5 * a[2]) and abs(a[3] - b[3]) <= max(2, 0.5 * a[3])
    keep = []
    for a in found:
        cy, cx = a[1] + a[3] / 2.0, a[0] + a[2] / 2.0
        row = sum(1 for b in found if b is not a and alike(a, b) and abs(b[1] + b[3] / 2.0 - cy) <= 4.0)
        col = sum(1 for b in found if b is not a and alike(a, b) and abs(b[0] + b[2] / 2.0 - cx) <= 4.0)
        if max(row, col) >= ROW_MATES:
            keep.append(a)
    return keep


def overlaps(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def one_surface(model, surf, ov):
    name = "%s_%s" % (model, surf)
    albedo = os.path.join(MODELS, "%s_%s_albedo.png" % (model, name))
    if not os.path.exists(albedo):
        return None
    src = Image.open(albedo).convert("RGB")
    L = lum(src)
    rough_p = os.path.join(MODELS, "%s_%s_rough.png" % (model, name))
    # glTF metallic-roughness: roughness in green
    R = np.asarray(Image.open(rough_p).convert("RGB").resize((SIZE, SIZE), Image.BOX), np.float32)[..., 1] / 255.0 if os.path.exists(rough_p) else None
    o = ov.get(name, {})
    if o.get("skip"):
        rects, pol = [], "skip"
    else:
        min_c = float(o.get("min_contrast", MIN_CONTRAST))
        tries = {p: windows(L, R, p, min_c) for p in ("light", "dark")}
        pol = o.get("polarity") or max(tries, key=lambda p: len(tries[p]))
        rects = tries[pol]
    # [x, y, w, h, forced look or None]; an added pane may force "warm", "cold" or "dark"
    rects = [r + [None] for r in rects if not any(overlaps(r, d) for d in o.get("drop", []))]
    for a in o.get("add", []):
        rects.append(list(a[:4]) + [a[4] if len(a) > 4 else None])
    rects.sort(key=lambda r: (r[1], r[0]))  # top to bottom, then left to right: indices stable when nothing changes
    mask = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    dm = ImageDraw.Draw(mask)
    sheet = src.resize((SIZE, SIZE), Image.BOX)
    ds = ImageDraw.Draw(sheet)
    out = []
    lit_n = 0
    for i, (x, y, w, h, kind) in enumerate(rects):
        hsh = zlib.crc32(("%s/%d" % (name, i)).encode())
        lit = (hsh % 100) < LIT_SHARE if kind is None else kind != "dark"
        warm = ((hsh // 100) % 100) < WARM_SHARE if kind is None else kind == "warm"
        k = 0.75 + 0.25 * ((hsh // 10000) % 100) / 99.0
        col = WARM if warm else COLD
        if lit:
            lit_n += 1
            # the pane itself, 1 px in from the frame so mips do not light the wall
            dm.rectangle([x + 1, y + 1, x + w - 2, y + h - 2], fill=tuple(int(c * k) for c in col))
        ds.rectangle([x, y, x + w - 1, y + h - 1], outline=(40, 230, 90) if lit else (150, 150, 150))
        out.append({"uv": [round(x / SIZE, 4), round(y / SIZE, 4), round(w / SIZE, 4), round(h / SIZE, 4)], "lit": lit,
                    "color": "#%02X%02X%02X" % col, "k": round(k, 2)})
    emit = os.path.join(MODELS, "%s_%s_emit.png" % (model, name))
    mask.save(emit, optimize=True)
    if not os.path.exists(emit + ".import"):
        with open(emit + ".import", "w", encoding="utf8") as f:
            f.write(IMPORT)
    os.makedirs(SHEETS, exist_ok=True)
    both = Image.new("RGB", (SIZE * 2, SIZE))
    both.paste(sheet, (0, 0))
    both.paste(mask, (SIZE, 0))
    both.save(os.path.join(SHEETS, "%s.png" % name))
    print("WINDOWS %-18s polarity %-5s panes %3d lit %3d" % (name, pol, len(rects), lit_n))
    return {"polarity": pol, "panes": out}


def main(argv):
    ov = json.load(open(OVERRIDES, encoding="utf8")) if os.path.exists(OVERRIDES) else {}
    ov = {k: v for k, v in ov.items() if not k.startswith("_")}
    models = argv or ["block_t%02d" % t for t in range(1, 21)]
    data = json.load(open(RECTS, encoding="utf8")) if os.path.exists(RECTS) else {}
    data["_about"] = "art_src/city/window_masks.py: window panes per model and surface (uv x, y, w, h in 0..1 from the top left); do not edit by hand"
    fails = 0
    for m in models:
        got = {s: one_surface(m, s, ov) for s in SURFACES}
        if all(g is None for g in got.values()):
            print("WINDOWS FAIL %s: no albedo found" % m)
            fails += 1
            continue
        for s, g in got.items():
            if g is not None:
                data["%s_%s" % (m, s)] = g
        n = sum(len(g["panes"]) for g in got.values() if g)
        if n == 0:
            print("WINDOWS FAIL %s: no window found on any surface (look at its sheets, set overrides)" % m)
            fails += 1
        elif got.get("front") and len(got["front"]["panes"]) < MIN_FRONT:
            print("WINDOWS WARN %s: only %d panes on the front" % (m, len(got["front"]["panes"])))
    with open(RECTS, "w", encoding="utf8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    print("WINDOWS_SUMMARY models=%d failures=%d (sheets in docs/lookdev/window_masks/)" % (len(models), fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
