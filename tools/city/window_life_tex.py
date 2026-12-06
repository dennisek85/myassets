"""Road step 30 (B6): pane ids for the living windows on the city's baked blocks.

    python art_src/city/window_life_tex.py

Reads art_src/city/window_rects.json (road step 10, window_masks.py: every painted pane's rect in UV) and writes:
    assets/models/city/<model>_<material>_life.png   256 px, one channel: the pane's number (1..) under every texel it
                                                     touches, plus one texel round it; 0 = wall. Lossless, no mipmaps.
    data/city_v1/window_life.json                    per surface, the panes' rects [x, y, w, h] (UV, from the top left)
                                                     in that order: number n is entry n - 1
The shader (shaders/city_window_life.gdshader, a next pass on the block's own material) reads the number at the
pixel, then tests the exact rect from the table, so the edges stay sharp at a small texture. A texture bit used twice
on a model is simply the same window twice. Plain Python 3 + Pillow, deterministic.
"""
import json, math, os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, "assets", "models", "city")
RECTS = os.path.join(HERE, "window_rects.json")
TABLE = os.path.join(ROOT, "data", "city_v1", "window_life.json")
SIZE = 256
MOST = 96  # the shader's table size (window_masks.py finds at most 71 on one surface)

IMPORT = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=0
compress/high_quality=false
compress/lossy_quality=0.7
mipmaps/generate=false
mipmaps/limit=-1
process/fix_alpha_border=false
detect_3d/compress_to=0
"""


def main():
    data = json.load(open(RECTS, encoding="utf8"))
    table = {"_about": "art_src/city/window_life_tex.py: per model surface, pane n's rect [x, y, w, h] in UV is entry n - 1; do not edit by hand"}
    for key in sorted(k for k in data if not k.startswith("_")):
        panes = data[key].get("panes", [])[:MOST]
        img = Image.new("L", (SIZE, SIZE), 0)
        px = img.load()
        rects = []
        for p in panes:
            x, y, w, h = (float(v) for v in p["uv"])
            rects.append([round(x, 5), round(y, 5), round(w, 5), round(h, 5)])
        # first every pane with its one-texel border, then each pane's own texels again, so a neighbour's border never
        # takes a pane's edge (review: 109 pairs touched)
        for grow in (1, 0):
            for i, (x, y, w, h) in enumerate(rects):
                x0 = max(0, int(math.floor(x * SIZE)) - grow)
                y0 = max(0, int(math.floor(y * SIZE)) - grow)
                x1 = min(SIZE - 1, int(math.ceil((x + w) * SIZE)) - 1 + grow)
                y1 = min(SIZE - 1, int(math.ceil((y + h) * SIZE)) - 1 + grow)
                for yy in range(y0, y1 + 1):
                    for xx in range(x0, x1 + 1):
                        px[xx, yy] = i + 1
        table[key] = rects
        model = key.rsplit("_", 1)[0]
        out = os.path.join(MODELS, "%s_%s_life.png" % (model, key))
        img.save(out, optimize=True)
        if not os.path.exists(out + ".import"):
            with open(out + ".import", "w", encoding="utf8", newline="\n") as f:
                f.write(IMPORT)
        print("WINDOW_LIFE %s: %d panes" % (key, len(rects)))
    with open(TABLE, "w", encoding="utf8", newline="\n") as f:
        f.write("{\n" + ",\n".join(' "%s": %s' % (k, json.dumps(v)) for k, v in table.items()) + "\n}\n")
    print("WINDOW_LIFE wrote %d surfaces" % (len(table) - 1))


if __name__ == "__main__":
    main()
