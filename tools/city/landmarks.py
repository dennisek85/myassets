"""Road step 27 (B3): the city's landmarks, placed into data/city_v1 (chunks and district.json).

Each landmark is a Tripo model (assets/models/landmarks/, cleaned by art_src/tripo/clean_tripo.py) kept at its own size
("fit": "place"). Its footprint is the model's own width x depth; whatever stood there goes: the city blocks named in
"replaces", and any tree, parking lot, passage, grass patch, minimap block or street-detail slot inside the footprint
(plus CLEAR metres). The entrance is the model's +Z side, so "yaw" 0 faces south (+Z), 180 north, -90 west, 90 east.

Run:  python art_src/city/landmarks.py            (idempotent: an existing landmark is replaced, nothing else moves)
Then: tests/tools/bake_walk.tscn -- --world=city_v1, python art_src/city/make_dressing.py, bake_walk again,
python art_src/city/make_walkers.py, bake_walk --check, and the quick tests. to_chunks.py calls apply() at its end, so
a fresh conversion keeps them.
Spots chosen 6 Dec 2026 (user: "fit them where you think it will look best, we can replace buildings"):
- water tower on the estate's open ground east of Elefantparken, seen from the start and from the main road;
- the school inside the estate between the slabs, its entrance on the estate footpath (west), where the children live;
- the church on the main street (h3a) opposite the park, front to the street, in place of three blocks;
- the shopping centre (centrum) on h5a by the main street, in place of four blocks and the block's car park.
"""
import json, math, os, glob

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DIR = os.path.join(ROOT, "data", "city_v1")
CHUNK = 48.0
CLEAR = 1.5  # metres around a footprint kept free of trees, slots and lots

# id, model, label, centre x/z, yaw, width (model X), depth (model Z), replaced blocks
LANDMARKS = [
    {"id": "landmark_water_tower", "model": "water_tower", "label": "Water tower", "pos": [75.0, 50.0], "yaw": 0.0,
     "w": 12.53, "d": 12.45, "replaces": []},
    {"id": "landmark_school", "model": "school", "label": "School", "pos": [16.0, -70.0], "yaw": -90.0,
     "w": 22.96, "d": 20.51, "replaces": []},
    {"id": "landmark_church", "model": "church", "label": "Church", "pos": [222.0, 124.0], "yaw": 180.0,
     "w": 27.85, "d": 32.76, "replaces": ["p096", "p098", "p099"]},
    {"id": "landmark_shopping_centre", "model": "shopping_centre", "label": "Shopping centre", "pos": [62.0, 252.0],
     "yaw": 180.0, "w": 56.68, "d": 28.97, "replaces": ["p038", "p039", "p040", "p043"]},
]
MODEL = "res://assets/models/landmarks/%s.glb"


def corners(cx, cz, w, d, yaw, grow=0.0):
    y = math.radians(yaw)
    c, s = math.cos(y), math.sin(y)
    hw, hd = w * 0.5 + grow, d * 0.5 + grow
    return [(cx + c * x + s * z, cz - s * x + c * z) for x, z in [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]]


def inside(p, poly):
    x, z = p
    n, hit = len(poly), False
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            hit = not hit
    return hit


def touches(points, poly):
    """Any of the points inside poly, or any corner of poly inside the polygon made by the points."""
    return any(inside(p, poly) for p in points) or (len(points) > 2 and any(inside(c, points) for c in poly))


def chunk_file(x, z):
    cx, cz = int(math.floor(x / CHUNK)), int(math.floor(z / CHUNK))
    k = "%s_%s" % (("n%d" % -cx) if cx < 0 else str(cx), ("n%d" % -cz) if cz < 0 else str(cz))
    return os.path.join(DIR, "chunks", "chunk_%s.json" % k)


def apply(district=None, chunks=None, log=print):
    """Places the landmarks. With no arguments it reads and writes data/city_v1 itself."""
    own = district is None
    if own:
        district = json.load(open(os.path.join(DIR, "district.json"), encoding="utf8"))
        chunks = {f: json.load(open(f, encoding="utf8")) for f in glob.glob(os.path.join(DIR, "chunks", "*.json"))}
    before = {f: json.dumps(ch, sort_keys=True) for f, ch in (chunks or {}).items()}
    ids = {lm["id"] for lm in LANDMARKS}
    gone = set()
    for lm in LANDMARKS:
        gone.update(lm["replaces"])
    feet = [corners(lm["pos"][0], lm["pos"][1], lm["w"], lm["d"], lm["yaw"]) for lm in LANDMARKS]
    clear = [corners(lm["pos"][0], lm["pos"][1], lm["w"], lm["d"], lm["yaw"], CLEAR) for lm in LANDMARKS]
    removed = {"buildings": [], "props": 0, "parking": [], "footpaths": [], "grass": 0, "dressing": 0, "minimap": 0}
    gone_pos = []
    for f, ch in chunks.items():
        keep = []
        for b in ch.get("buildings", []):
            if b.get("id") in ids:
                continue
            if b.get("id") in gone:
                removed["buildings"].append(b["id"])
                gone_pos.append((b["pos"][0], b["pos"][2]))
                continue
            keep.append(b)
        ch["buildings"] = keep
        n = len(ch.get("props", []))
        ch["props"] = [p for p in ch.get("props", []) if not any(inside((p["pos"][0], p["pos"][2]), c) for c in clear)]
        removed["props"] += n - len(ch["props"])
        lots = [p for p in ch.get("parking", []) if any(touches(p["polygon"], c) for c in feet)]
        removed["parking"] += [p["id"] for p in lots]
        ch["parking"] = [p for p in ch.get("parking", []) if p not in lots]
        access = {p.get("access") for p in lots}
        paths = [p for p in ch.get("footpaths", []) if p.get("id") in access or any(touches(p["points"], c) for c in feet)]
        removed["footpaths"] += [p["id"] for p in paths]
        ch["footpaths"] = [p for p in ch.get("footpaths", []) if p not in paths]
        n = len(ch.get("grass_patches", []))
        ch["grass_patches"] = [g for g in ch.get("grass_patches", []) if not any(
            touches([(g[0], g[1]), (g[0] + g[2], g[1]), (g[0] + g[2], g[1] + g[3]), (g[0], g[1] + g[3])], c) for c in feet)] \
            if n and isinstance(ch["grass_patches"][0], list) else ch.get("grass_patches", [])
        removed["grass"] += n - len(ch.get("grass_patches", []))
    for lm in LANDMARKS:
        f = chunk_file(lm["pos"][0], lm["pos"][1])
        chunks[f]["buildings"].append({
            "id": lm["id"], "kind": "city_special", "model": MODEL % lm["model"], "label": lm["label"],
            "category": "landmark", "fit": "place", "model_scale": 1.0,
            "pos": [lm["pos"][0], 0.0, lm["pos"][1]], "yaw": lm["yaw"], "width": lm["w"], "depth": lm["d"],
            "floors": 1, "balconies": False, "syndicate_id": "",
        })
    n = len(district.get("dressing", []))
    district["dressing"] = [s for s in district.get("dressing", [])
                            if not any(inside((s["pos"][0], s["pos"][2]), c) for c in clear)]
    removed["dressing"] = n - len(district["dressing"])
    mm = district.get("minimap", {})
    if "blocks" in mm:
        n = len(mm["blocks"])
        mm["blocks"] = [b for b in mm["blocks"] if not any(
            abs(b["center"][0] - x) < 0.6 and abs(b["center"][1] - z) < 0.6 for x, z in gone_pos)
            and not b.get("landmark")]
        removed["minimap"] = n - len(mm["blocks"])
        for lm in LANDMARKS:
            mm["blocks"].append({"center": lm["pos"], "size": [lm["w"], lm["d"]], "yaw": lm["yaw"], "landmark": True})
    log("LANDMARKS placed %d; removed %s" % (len(LANDMARKS), json.dumps(removed)))
    if own:
        for f, ch in chunks.items():  # the converter's own format; only files that changed
            if json.dumps(ch, sort_keys=True) != before[f]:
                with open(f, "w", encoding="utf8", newline="\n") as fh:
                    json.dump(ch, fh, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(DIR, "district.json"), "w", encoding="utf8", newline="\n") as fh:
            json.dump(district, fh, ensure_ascii=False, indent=1)  # make_dressing.py writes it again in its own layout
    return removed


if __name__ == "__main__":
    apply()
