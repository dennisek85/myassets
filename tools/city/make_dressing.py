"""Road step 25 (B1): scatters street detail slots into data/<district>/district.json "dressing" by data/dressing_rules.json.

A slot is {"kind", "pos": [x, 0, z], "turn": degrees (the front, +Z, faces the street), "seed"}; wall slots (posters, tags,
wall lamps, intercoms) also have "wall": true and "h" (height on the wall). Slots a person placed by hand carry
"by": "hand" and are kept as they are. Everything is deterministic: the same files give the same slots.

Rules, per street role, every so many metres along each side of the street:
- kerb things stand 0.7 m in from the kerb (deep ones their half depth + 0.3 m), only where the walk map (data/<district>/walk.json, 1 m cells) is free
  pavement under their whole footprint and a clear walkway (1.4 m) stays behind them; never on a crossing, never within
  "junction_clear" of a street's end, never within "gap" of another slot or 1.2 m of a lamp, tree or other prop;
- wall things go on the face of a building footprint (to_chunks.box), with free pavement 0.6 m in front;
- bollard pairs at each kerb end of a crossing on main streets and boulevards;
- at most "cap_per_chunk" slots in a 48 m chunk (first come, first kept: kinds earlier in a role's list win).
Run:  python art_src/city/make_dressing.py [city_v1]   then the quick tests check every slot (DressRules.check).
"""
import json
import math
import os
import sys
import zlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DISTRICT = sys.argv[1] if len(sys.argv) > 1 else "city_v1"
DIR = os.path.join(ROOT, "data", DISTRICT)
RULES = json.load(open(os.path.join(ROOT, "data", "dressing_rules.json"), encoding="utf8"))
KINDS = RULES["kinds"]
CHUNK = 48.0
KERB_IN = 0.7
WALKWAY = 1.4
PROP_CLEAR = 1.2

walk = json.load(open(os.path.join(DIR, "walk.json"), encoding="utf8"))
X0, Z0 = walk["x"], walk["z"]
ROWS = walk["rows"]
H, W = len(ROWS), len(ROWS[0])
district_path = os.path.join(DIR, "district.json")
district = json.load(open(district_path, encoding="utf8"))


# road step 28: walk.json is baked with the furniture in place, so cells blocked only by this script's own earlier
# blocking slots count as free again (else every run would reject the slots it made before; review)
OWN = set()
for s0 in district.get("dressing", []):
    blk = KINDS.get(s0.get("kind"), {}).get("block")
    if s0.get("by") == "hand" or not blk:
        continue
    r = math.hypot(blk[0], blk[2]) / 2.0 + 0.42 + 0.71  # the box corner, the bake's capsule, a cell's half diagonal
    for di in range(-3, 4):
        for dj in range(-3, 4):
            cx, cz = math.floor(s0["pos"][0] - X0) + di, math.floor(s0["pos"][2] - Z0) + dj
            if math.hypot(cx + 0.5 + X0 - s0["pos"][0], cz + 0.5 + Z0 - s0["pos"][2]) <= r:
                OWN.add((cx, cz))


def cell(x, z):
    i, j = int(math.floor(x - X0)), int(math.floor(z - Z0))
    if not (0 <= j < H and 0 <= i < W):
        return "o"  # off the walk grid: not a wall (review)
    c = ROWS[j][i]
    return "." if c == "#" and (i, j) in OWN else c


def seed_of(*parts):
    return zlib.crc32("/".join(str(p) for p in parts).encode()) & 0x7FFFFFFF


props = []  # [x, z] of every prop in the chunks: lamps, trees, sheds, people...
feet = []  # building footprints (x, z, cos, sin, half w, half d): '#' on the walk map is any collider, not only a wall
for ch in district.get("chunks", []):
    path = os.path.join(ROOT, ch["file"].replace("res://", ""))
    if os.path.exists(path):
        cj = json.load(open(path, encoding="utf8"))
        for p in cj.get("props", []):
            if p.get("kind") not in ("person", "steam") and isinstance(p.get("pos"), list):
                props.append((float(p["pos"][0]), float(p["pos"][2])))
        for b in cj.get("buildings", []):
            if isinstance(b.get("pos"), list) and "width" in b and "depth" in b:
                a = math.radians(float(b.get("yaw", 0.0)))
                feet.append((float(b["pos"][0]), float(b["pos"][2]), math.cos(a), math.sin(a), float(b["width"]) / 2.0, float(b["depth"]) / 2.0))


def in_building(x, z):
    """Inside a building footprint (as to_chunks.box: local x, z turned by the yaw)."""
    for bx, bz, c, s_, hw, hd in feet:
        dx, dz = x - bx, z - bz
        lx, lz = dx * c - dz * s_, dx * s_ + dz * c
        if abs(lx) <= hw and abs(lz) <= hd:
            return True
    return False

# where people on foot stop or turn (passer-by routes, queues, visits): blocking furniture keeps clear (road step 28)
stops = []


def _pairs(v):
    if isinstance(v, list) and len(v) == 2 and all(isinstance(n, (int, float)) for n in v):
        stops.append((float(v[0]), float(v[1])))
    elif isinstance(v, list):
        for e in v:
            _pairs(e)
    elif isinstance(v, dict):
        for e in v.values():
            _pairs(e)


for f in ("people.json", "places_people.json"):
    path = os.path.join(DIR, f)
    if os.path.exists(path):
        _pairs(json.load(open(path, encoding="utf8")).get("people", {}))
STOP_CLEAR = 1.0

slots = [s for s in district.get("dressing", []) if s.get("by") == "hand"]
per_chunk = {}
for s in slots:
    k = (math.floor(s["pos"][0] / CHUNK), math.floor(s["pos"][2] / CHUNK))
    per_chunk[k] = per_chunk.get(k, 0) + 1


def footprint(x, z, fx, fz, size):
    """Points under a slot of this size: its front (fx, fz) along local +Z, width along local X."""
    hw, hd = size[0] / 2.0, size[2] / 2.0
    rx, rz = fz, -fx  # local +X in the world (perpendicular to the front)
    pts = []
    for a in (-hw, 0.0, hw):
        for b in (-hd, 0.0, hd):
            pts.append((x + rx * a + fx * b, z + rz * a + fz * b))
    return pts


def clear_of_slots(x, z, size):
    r = max(size[0], size[2]) / 2.0
    for s in slots:
        so = KINDS[s["kind"]]["size"]
        if math.hypot(s["pos"][0] - x, s["pos"][2] - z) < r + max(so[0], so[2]) / 2.0 + RULES["gap"]:
            return False
    return True


def try_add(kind, x, z, fx, fz, seed, wall_h=None):
    key = (math.floor(x / CHUNK), math.floor(z / CHUNK))
    if per_chunk.get(key, 0) >= RULES["cap_per_chunk"]:
        return False
    size = KINDS[kind]["size"]
    if wall_h is None:
        if not all(cell(px, pz) == "." for px, pz in footprint(x, z, fx, fz, size)):
            return False
        # a clear walkway behind it (on the side away from the street)
        bx, bz = x - fx * (size[2] / 2.0 + WALKWAY), z - fz * (size[2] / 2.0 + WALKWAY)
        if cell(bx, bz) != ".":  # a walkway, not a wall or the road (review)
            return False
        if any(math.hypot(px - x, pz - z) < PROP_CLEAR + max(size[0], size[2]) / 2.0 for px, pz in props):
            return False
        if KINDS[kind].get("block") and any(math.hypot(px - x, pz - z) < STOP_CLEAR + max(size[0], size[2]) / 2.0 for px, pz in stops):
            return False
    else:
        # people stand on free pavement in front of it; the face itself is blocked on the walk map
        if cell(x + fx * 0.6, z + fz * 0.6) != "." or not in_building(x - fx * 0.1, z - fz * 0.1):
            return False
    if not clear_of_slots(x, z, size):
        return False
    turn = round(math.degrees(math.atan2(fx, fz)), 1)
    s = {"kind": kind, "pos": [round(x, 2), 0.0, round(z, 2)], "turn": turn, "seed": seed}
    if wall_h is not None:
        s["wall"] = True
        s["h"] = wall_h
    slots.append(s)
    per_chunk[key] = per_chunk.get(key, 0) + 1
    return True


def walk_road(road):
    """[(distance, x, z, tx, tz)] every 0.5 m along the street's middle line, with its direction."""
    pts = road["points"]
    out = []
    dist = 0.0
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        seg = math.hypot(bx - ax, bz - az)
        if seg < 1e-6:
            continue
        tx, tz = (bx - ax) / seg, (bz - az) / seg
        t = 0.0
        while t < seg:
            out.append((dist + t, ax + tx * t, az + tz * t, tx, tz))
            t += 0.5
        dist += seg
    return out, dist


def on_crossing(road, d, margin=2.0):
    return any(a - margin <= d <= b + margin for a, b in road.get("crosswalks", []))


made = {}
for road in district.get("roads", []):
    role = road.get("role")
    rules = RULES["roles"].get(role, [])
    if not rules and not (RULES.get("crossing_bollards") and role in ("main street", "boulevard")):
        continue
    line, length = walk_road(road)
    if not line:
        continue
    half, side_w = road["width"] / 2.0, road.get("sidewalk", 2.0)
    clear = RULES["junction_clear"]
    for kind, every in rules:
        wall = bool(KINDS[kind].get("wall", False))
        for side in (1.0, -1.0):
            phase = seed_of(road["id"], kind, side) % int(every)
            d = clear + phase
            while d <= length - clear:
                idx = min(int(d * 2.0), len(line) - 1)
                _, x, z, tx, tz = line[idx]
                nx, nz = -tz * side, tx * side  # outwards, away from the middle of the street
                if not on_crossing(road, d):
                    if wall:
                        # the first building face out from the kerb, within 6 m of the building line (estates stand
                        # back): the slot sits on the footprint's edge (review: the walk map's cells stood it off the wall)
                        ok = False
                        off = half + 0.5
                        while off < half + side_w + 6.0:
                            if in_building(x + nx * (off + 0.05), z + nz * (off + 0.05)):
                                ok = try_add(kind, x + nx * off, z + nz * off, -nx, -nz, seed_of(road["id"], kind, side, round(d)), KINDS[kind]["h"])
                                break
                            off += 0.05
                    else:
                        # deep things (a bike rack's bikes) stand further in, so nothing hangs over the kerb
                        off = half + max(KERB_IN, 0.3 + KINDS[kind]["size"][2] / 2.0)
                        ok = try_add(kind, x + nx * off, z + nz * off, -nx, -nz, seed_of(road["id"], kind, side, round(d)))
                    if ok:
                        made[kind] = made.get(kind, 0) + 1
                        d += every
                        continue
                d += 2.0  # not here: look a little further on
    if RULES.get("crossing_bollards") and role in ("main street", "boulevard"):
        for a, b in road.get("crosswalks", []):
            for d in (a - 0.6, b + 0.6):
                if d < 0.0 or d > length:
                    continue
                _, x, z, tx, tz = line[min(int(d * 2.0), len(line) - 1)]
                for side in (1.0, -1.0):
                    nx, nz = -tz * side, tx * side
                    off = half + 0.4
                    if try_add("bollard", x + nx * off, z + nz * off, -nx, -nz, seed_of(road["id"], "crossing", side, round(d, 1))):
                        made["bollard"] = made.get("bollard", 0) + 1

slots.sort(key=lambda s: (math.floor(s["pos"][0] / CHUNK), math.floor(s["pos"][2] / CHUNK), s["pos"][0], s["pos"][2]))
# as to_chunks.py writes it (indent 1), one line per slot so the list stays small (to_chunks.py keeps the old list)
rest = {k: v for k, v in district.items() if k != "dressing"}
text = json.dumps(rest, ensure_ascii=False, indent=1)
lines = ",\n".join("  " + json.dumps(sl, ensure_ascii=False, separators=(",", ":")) for sl in slots)
text = text[:text.rfind("}")].rstrip() + ',\n "dressing": [\n' + lines + "\n ]\n}"
open(district_path, "w", encoding="utf8", newline="\n").write(text + "\n")
print("DRESSING %s: %d slots %s; fullest chunk %d" % (DISTRICT, len(slots), dict(sorted(made.items())), max(per_chunk.values()) if per_chunk else 0))
