"""Writes data/city_v1/people.json: the people walking City v1's pavements (N1, docs/plans/2026-12-04-n1-people-brain.md).

Each walker loops through 3-4 points: a place people go (a drug-ladder station from data/economy.json, a bus stop or a
kiosk from the chunks, the player's start) and pavement next to a road within reach of it. Every point is a free cell of
the walk map ("." beside an "r"), reachable from the first one on the grid. Schedules follow the clock ("by the hour",
docs/decisions/2026-12-03-plan-to-1.0.md): most walk by day, some in the evening, a few at night.
Run after the walk map changes:  python art_src/city/make_walkers.py   then  bake_walk --check (it checks the routes).
"""
import collections
import glob
import json
import os
import random

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CITY = os.path.join(ROOT, "data", "city_v1")
COUNT = {"day": 70, "evening": 28, "night": 12}  # road step 17 (P10): about 110, from 46
NEAR_SPAWN = 10      # of the day walkers, this many loop near the player's start
REACH = 80.0         # metres: pavement points are picked within this of the walker's place
rng = random.Random(1204)
# Shops people go in and out of (a block's ground_floor place); each counts SHOP_WEIGHT times as an anchor, so the
# square, the boulevard and the main street with their shopfronts are the busiest (road step 17)
SHOP_PLACES = {"cafe", "pizzeria", "tobacco", "hairdresser", "kebab", "laundromat", "grocery", "solarium", "cafe_shisha",
               "phone_shop", "pawn_shop", "barber", "hardware", "grow_shop"}
SHOP_WEIGHT = 2
# Tempers by area (road step 17): [timid, proud, tough] shares; elsewhere the seed decides (CombatRules.TEMPERS 60/30/10)
AREA_TEMPERS = {"harbour": [45, 35, 20], "square": [70, 25, 5]}

walk = json.load(open(os.path.join(CITY, "walk.json"), encoding="utf8"))
X0, Z0 = walk["x"], walk["z"]
rows = [v for k, v in walk.items() if isinstance(v, list)][0]
H, W = len(rows), len(rows[0])


def letter(i, j):
    return rows[j][i] if 0 <= j < H and 0 <= i < W else "#"


def cell_of(x, z):
    return int(x - X0), int(z - Z0)


def middle(i, j):
    return [round(X0 + i + 0.5, 2), round(Z0 + j + 0.5, 2)]


# Pavement: free cells with a road cell within 2 m (people keep to the street, not courtyards)
pavement = []
for j in range(H):
    r = rows[j]
    for i in range(W):
        if r[i] == "." and any(letter(i + di, j + dj) == "r" for di in (-2, 0, 2) for dj in (-2, 0, 2)):
            pavement.append((i, j))
print("pavement cells", len(pavement))


def nearest_free(x, z):
    ci, cj = cell_of(x, z)
    for rad in range(0, 9):
        best = None
        for di in range(-rad, rad + 1):
            for dj in range(-rad, rad + 1):
                if max(abs(di), abs(dj)) == rad and letter(ci + di, cj + dj) == ".":
                    d = di * di + dj * dj
                    if best is None or d < best[0]:
                        best = (d, ci + di, cj + dj)
        if best:
            return best[1], best[2]
    return None


# Places people go
places = []
econ = json.load(open(os.path.join(ROOT, "data", "economy.json"), encoding="utf8"))
for s in econ.get("stations", []):
    if "pos_city_v1" in s:
        places.append((s["pos_city_v1"][0], s["pos_city_v1"][2]))
for f in sorted(glob.glob(os.path.join(CITY, "chunks", "*.json"))):
    for p in json.load(open(f, encoding="utf8")).get("props", []):
        if p["kind"] in ("bus_stop", "bus_shelter", "kiosk", "market_stall", "a_board"):
            places.append((p["pos"][0], p["pos"][2]))
for f in sorted(glob.glob(os.path.join(CITY, "chunks", "*.json"))):
    for b in json.load(open(f, encoding="utf8")).get("buildings", []):
        if (b.get("ground_floor") or {}).get("place") in SHOP_PLACES:
            places.extend([(b["pos"][0], b["pos"][2])] * SHOP_WEIGHT)
district = json.load(open(os.path.join(CITY, "district.json"), encoding="utf8"))
SQUARE = next((a["polygon"] for a in district.get("areas", []) if a.get("id") == "square"), [])


def inside(poly, x, z):
    hit = False
    for k in range(len(poly)):
        (x1, z1), (x2, z2) = poly[k], poly[k - 1]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            hit = not hit
    return hit


def area_of(x, z):
    if x > 490.0:
        return "harbour"
    if SQUARE and inside(SQUARE, x, z):
        return "square"
    return ""


def temper_in(area):
    mix = AREA_TEMPERS.get(area)
    if not mix:
        return ""
    roll = rng.randint(0, 99)
    for name, share in zip(("timid", "proud", "tough"), mix):
        roll -= share
        if roll < 0:
            return name
    return "timid"
spawn = district["player_spawns"][0]
places = [c for c in (nearest_free(x, z) for x, z in places) if c]
spawn_cell = nearest_free(spawn[0], spawn[2])

# Which cells the first point can reach (roads walkable, as WalkMap allows them at a cost)
def reach_from(start):
    seen = {start}
    q = collections.deque([start])
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (i + di, j + dj)
            if n not in seen and letter(*n) in ".r":
                seen.add(n)
                q.append(n)
    return seen

reach = reach_from(spawn_cell)
places = [c for c in places if c in reach]
pave = [c for c in pavement if c in reach]
print("places", len(places), "reachable pavement", len(pave))


def route_near(anchor):
    ax, az = anchor
    near = [c for c in pave if (c[0] - ax) ** 2 + (c[1] - az) ** 2 < REACH * REACH and (c[0] - ax) ** 2 + (c[1] - az) ** 2 > 15 * 15]
    pts = [anchor] + rng.sample(near, min(len(near), rng.randint(2, 3)))
    # walk them in angle order around the anchor's centre, so the loop does not cross itself much
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    import math
    pts.sort(key=lambda p: math.atan2(p[1] - cz, p[0] - cx))
    return pts


people = {}
n = 0
for kind, count in COUNT.items():
    for k in range(count):
        anchor = spawn_cell if (kind == "day" and k < NEAR_SPAWN) else rng.choice(places)
        pts = route_near(anchor)
        if len(pts) < 3:
            continue
        waits = {}
        for idx, p in enumerate(pts):
            if p == anchor and anchor != spawn_cell:
                waits[str(idx)] = rng.choice([2, 3, 4, 6])  # at the shop, the stop: a few game minutes
        if kind == "day":
            start, end = rng.randint(430, 560), rng.randint(1080, 1320)
        elif kind == "evening":
            start, end = rng.randint(960, 1100), rng.randint(1440, 1620)
        else:
            start, end = rng.randint(1320, 1440), 1680
        route = {"kind": "route", "points": [middle(*p) for p in pts], "speed": round(rng.uniform(0.95, 1.25), 2)}
        if waits:
            route["waits"] = waits
        who = {"seed": rng.randint(1, 99999), "schedule": [[0, {"kind": "out"}], [start, route], [end, {"kind": "out"}]]}
        t = temper_in(area_of(*middle(*anchor)))
        if t:
            who["temper"] = t
        people["w_%03d" % n] = who
        n += 1

out = {"_about": "Made by art_src/city/make_walkers.py, do not edit. People walking the pavements (N1, PeopleRules): a schedule of [from_minute, doing] per person; minutes 420 = 07:00 to 1680 = 04:00. temper: from the area's mix (road step 17), else the seed decides.", "people": people}
with open(os.path.join(CITY, "people.json"), "w", encoding="utf8", newline="\n") as f:
    json.dump(out, f, indent=1)
print("walkers", len(people))
