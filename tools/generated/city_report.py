"""Contact sheets (game distance) and the bake log for the version 1 city models.
python art_src/generated/city_report.py RESULTS.jsonl
Reads the RESULT lines bake_city.py printed (one JSON per line) and the renders of render_city.py in
source_art/city_v1/renders/, writes source_art/city_v1/BAKE_LOG.md and source_art/city_v1/sheets/<category>_<28|48>.png."""
import json, os, sys
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "source_art", "city_v1")
TABLE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "city_models.json"), encoding="utf-8"))
res = {}
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if line.startswith("RESULT "):
        line = line[7:]
    if line:
        r = json.loads(line); res[r["name"]] = r          # the last bake of a name wins


def category(n):
    return "blocks" if n.startswith("block") else "shopfronts" if n.startswith("shop") else "weapons" if n.startswith("weapon") else "places"


os.makedirs(os.path.join(SRC, "sheets"), exist_ok=True)
for cat in ("blocks", "places", "shopfronts", "weapons"):
    names = [n for n in TABLE if category(n) == cat and n in res]
    if not names:
        continue
    for tag in ("28", "48", "whole") if cat != "weapons" else ("4", "whole"):
        ims = []
        for n in names:
            out = os.path.splitext(os.path.basename(res[n]["out"]))[0]
            p = os.path.join(SRC, "renders", "%s_%s.png" % (out, tag))
            if os.path.exists(p):
                ims.append((n, Image.open(p).convert("RGB").resize((480, 320))))
        if not ims:
            continue
        cols = 5 if len(ims) > 8 else 4
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 480, rows * 320), (30, 30, 30))
        d = ImageDraw.Draw(sheet)
        for i, (n, im) in enumerate(ims):
            x, y = i % cols * 480, i // cols * 320
            sheet.paste(im, (x, y)); d.rectangle((x, y, x + 200, y + 16), fill=(0, 0, 0)); d.text((x + 4, y + 3), n, fill=(255, 230, 0))
        sheet.save(os.path.join(SRC, "sheets", "%s_%s.png" % (cat, tag)))

L = ["# Version 1 city bake log", "",
     "Written by `art_src/generated/city_report.py` from the `RESULT` lines of `art_src/generated/bake_city.py` "
     "(settings per model in `art_src/generated/city_models.json`). Sizes are metres in the exported file: "
     "frontage along X, depth along Godot Z, height. The street front looks along Godot -Z (local forward), as `yaw` in "
     "`art_src/city/layout_v1.json`; origin at the footprint centre, lowest point 0. Textures: one set of 1K maps "
     "(albedo, roughness, normal) per surface; buildings have two surfaces (street front and the rest).", "",
     "| Model | File | Triangles | Surfaces | Texture | MB | Size (m) | Depth stretch | Missed texels % | Turn | Notes |",
     "|---|---|---|---|---|---|---|---|---|---|---|"]
tot = {}
for n in TABLE:
    if n not in res:
        L.append("| %s | not baked | | | | | | | | | %s |" % (n, TABLE[n].get("note", ""))); continue
    r = res[n]; c = category(n)
    t = tot.setdefault(c, [0, 0, 0]); t[0] += 1; t[1] += r["tris"]; t[2] += r["bytes"]
    L.append("| %s | `%s` | %d | %d | %d px | %.2f | %s | %.2f | %s | %s | %s |" % (
        n, r["out"], r["tris"], r["surfaces"], r["tex"], r["bytes"] / 1e6, " x ".join("%.1f" % v for v in r["size"]),
        r["stretch_depth"], "/".join(str(m) for m in r["missed"]), TABLE[n].get("turn", 0), TABLE[n].get("note", "")))
L += ["", "| Category | Models | Triangles | MB on disk |", "|---|---|---|---|"]
for c, (k, tr, by) in tot.items():
    L.append("| %s | %d | %d | %.1f |" % (c, k, tr, by / 1e6))
open(os.path.join(SRC, "BAKE_LOG.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L[-6:]))
