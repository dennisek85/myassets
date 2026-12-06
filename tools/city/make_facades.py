"""Road step 26 (B2): gives each baked city block a "facade" in data/<district>/chunks/*.json by data/facade_rules.json.

{"tint", "accent", "balc", "roof", "ac", "dish", "pipes", "seed"} (FacadeRules.clean says what each means). Deterministic:
rolled from the building's id; a building is rolled again (a new salt) until it differs from every neighbour already
done in at least "differ_at_least" of model, tint, balc, roof, accent (FacadeRules.TRAITS). Models without measured
places (data/<district>/facade_sockets.json, art_src/city/facade_sockets.gd) still get a tint.
Run:  python art_src/city/make_facades.py [city_v1]   (to_chunks.py runs it after writing the chunks)
"""
import glob
import json
import math
import os
import random
import sys
import zlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DISTRICT = sys.argv[1] if len(sys.argv) > 1 else "city_v1"
DIR = os.path.join(ROOT, "data", DISTRICT)
R = json.load(open(os.path.join(ROOT, "data", "facade_rules.json"), encoding="utf8"))
TRAITS = ("model", "tint", "balc", "roof", "accent")
NEED = R["differ_at_least"]
GAP = R["neighbour_gap"]

files = sorted(glob.glob(os.path.join(DIR, "chunks", "*.json")))
chunks = {f: json.load(open(f, encoding="utf8")) for f in files}
blocks = [b for c in chunks.values() for b in c.get("buildings", []) if b.get("kind") == "city_block" and b.get("model")]
blocks.sort(key=lambda b: str(b["id"]))


def near(a, b):
    ra = max(a["width"], a["depth"]) / 2.0
    rb = max(b["width"], b["depth"]) / 2.0
    return math.hypot(a["pos"][0] - b["pos"][0], a["pos"][2] - b["pos"][2]) < ra + rb + GAP


def differ(a, b):
    n = 0
    for t in TRAITS:
        va = a.get("model") if t == "model" else a["facade"][t]
        vb = b.get("model") if t == "model" else b["facade"][t]
        n += va != vb
    return n


def roll(b, salt):
    rng = random.Random(zlib.crc32(("%s/%d" % (b["id"], salt)).encode()))
    return {
        "tint": rng.randrange(len(R["tints"])),
        "accent": rng.randrange(len(R["accents"])),
        "balc": rng.randrange(len(R["balcony_share"])),
        "roof": rng.randint(0, R["roof_boxes_max"]),
        "ac": rng.randint(0, R["aircon_max"]),
        "dish": rng.randint(0, R["dishes_max"]),
        "pipes": rng.random() < 0.85,
        "seed": rng.randrange(0x7FFFFFFF),
    }


done = []
rerolls = 0
for b in blocks:
    others = [o for o in done if near(b, o)]
    for salt in range(200):
        b["facade"] = roll(b, salt)
        if all(differ(b, o) >= NEED for o in others):
            break
        rerolls += 1
    done.append(b)

for f, c in chunks.items():
    with open(f, "w", encoding="utf8") as fh:
        json.dump(c, fh, ensure_ascii=False, separators=(",", ":"))
alike = sum(1 for i, a in enumerate(done) for b in done[i + 1:] if near(a, b) and differ(a, b) < NEED)
print("FACADES %s: %d blocks, %d rolled again, %d neighbour pairs too alike" % (DISTRICT, len(done), rerolls, alike))
