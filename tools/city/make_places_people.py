"""Writes data/city_v1/places_people.json: the people who use City v1's places (road step 21, L5). PeopleRules reads it
beside people.json (make_walkers.py), so either script can be run again without the other.

- queues: 4 people per kebab and grocery counter (EconomyPlaces.counters), a "queue" doing beside the counter, 08:00-22:00
- shop visits: people walking to a shop door, going in for a while ("inside" wait: out of sight), and on
- smokers: one or two outside each pizzeria and kebab in short breaks, 20:00-02:00
- bus stops: people walking to a stop and waiting there with their phone (by day) or cold (evening)
- the pitch: six players on a small turf pitch north-west of the youth club, 16:00-21:00 ("play" doing)
Every number is PROPOSED. Run:  python art_src/city/make_places_people.py   (then the quick tests check every point)
"""
import collections
import glob
import json
import math
import os
import random

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CITY = os.path.join(ROOT, "data", "city_v1")
rng = random.Random(2106)
COUNTER_OUT = 1.5  # EconomyPlaces.OUT
PITCH = [55.0, -119.0, 18.0, 13.0]  # centre x, z, width (x), depth (z): free ground north-west of the youth club
QUEUE = {"m": 4, "period": 5.0, "gap": 0.9, "first": 1.3, "from": 480, "to": 1320}
VISIT_PLACES = {"cafe": (10, 25), "tobacco": (3, 6), "hairdresser": (20, 35), "grocery": (4, 10), "kebab": (6, 12),
                "pizzeria": (10, 20), "laundromat": (15, 30), "phone_shop": (5, 12), "pawn_shop": (5, 10)}
VISITORS = 30
SMOKE_PLACES = ("pizzeria", "kebab")

walk = json.load(open(os.path.join(CITY, "walk.json"), encoding="utf8"))
X0, Z0 = walk["x"], walk["z"]
rows = [v for k, v in walk.items() if isinstance(v, list)][0]
H, W = len(rows), len(rows[0])


def letter(i, j):
    return rows[j][i] if 0 <= j < H and 0 <= i < W else "#"


def cell_of(x, z):
    return int(math.floor(x - X0)), int(math.floor(z - Z0))


def free(x, z):
    return letter(*cell_of(x, z)) == "."


def middle(i, j):
    return [round(X0 + i + 0.5, 2), round(Z0 + j + 0.5, 2)]


def nearest_free(x, z, rad_max=6):
    ci, cj = cell_of(x, z)
    for rad in range(0, rad_max + 1):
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


district = json.load(open(os.path.join(CITY, "district.json"), encoding="utf8"))
spawn = district["player_spawns"][0]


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


reach = reach_from(nearest_free(spawn[0], spawn[2]))
pave = [(i, j) for j in range(H) for i in range(W) if (i, j) in reach and rows[j][i] == "."
        and any(letter(i + di, j + dj) == "r" for di in (-2, 0, 2) for dj in (-2, 0, 2))]

buildings = []
props = []
for f in sorted(glob.glob(os.path.join(CITY, "chunks", "*.json"))):
    c = json.load(open(f, encoding="utf8"))
    buildings += c.get("buildings", [])
    props += c.get("props", [])


def place_of(b):
    return (b.get("ground_floor") or {}).get("place", "")


def front(b, out):
    """The point `out` metres in front of the middle of the block's street wall (its -Z), and the street direction."""
    yaw = math.radians(float(b.get("yaw", 0.0)))
    fwd = (-math.sin(yaw), -math.cos(yaw))
    d = float(b.get("depth", 10.0)) * 0.5 + out
    return (b["pos"][0] + fwd[0] * d, b["pos"][2] + fwd[1] * d), fwd


def pave_near(x, z, lo, hi, n):
    near = [c for c in pave if lo * lo < (middle(*c)[0] - x) ** 2 + (middle(*c)[1] - z) ** 2 < hi * hi]
    return rng.sample(near, min(n, len(near)))


people = {}
ids = collections.Counter()


def add(kind, who):
    people["s_%s_%02d" % (kind, ids[kind])] = who
    ids[kind] += 1


# --- queues beside the food counters
for b in buildings:
    if place_of(b) not in ("kebab", "grocery"):
        continue
    (cx, cz), fwd = front(b, COUNTER_OUT)
    side = None
    for s in (1.0, -1.0):  # along the pavement, the way whose slots are all free
        d = (-fwd[1] * s, fwd[0] * s)
        along = [QUEUE["first"] + QUEUE["gap"] * k for k in range(QUEUE["m"])] + [QUEUE["first"] + QUEUE["gap"] * (QUEUE["m"] - 2) + 3.0]  # the slots and a newcomer's walk-up point (PeopleRules.QUEUE_ARRIVE)
        if all(free(cx + d[0] * r, cz + d[1] * r) for r in along):
            side = d
            break
    if side is None:
        print("no room for a queue at", b["id"])
        continue
    for k in range(QUEUE["m"]):
        q = {"kind": "queue", "at": [round(cx, 2), round(cz, 2)], "dir": [round(side[0], 3), round(side[1], 3)], "first": QUEUE["first"],
             "gap": QUEUE["gap"], "period": QUEUE["period"], "m": QUEUE["m"], "k": k, "anim": rng.choice(["idle", "idle", "wait_phone", "arms_crossed"])}
        add("queue", {"seed": rng.randint(1, 99999), "schedule": [[0, {"kind": "out"}], [QUEUE["from"], q], [QUEUE["to"], {"kind": "out"}]]})

# --- shop visits: in at the door, a while inside (out of sight), out and on
shops = [b for b in buildings if place_of(b) in VISIT_PLACES]
for k in range(VISITORS):
    b = rng.choice(shops)
    (dx, dz), fwd = front(b, 0.8)
    door = nearest_free(dx, dz, 3)
    if door is None or door not in reach:
        continue
    away = pave_near(*middle(*door), 20, 70, 2)
    if len(away) < 2:
        continue
    lo, hi = VISIT_PLACES[place_of(b)]
    pts = [middle(*door)] + [middle(*c) for c in away]
    start = rng.randint(480, 900)
    route = {"kind": "route", "points": pts, "speed": round(rng.uniform(0.95, 1.2), 2), "waits": {"0": {"min": rng.randint(lo, hi), "inside": True}}}
    add("visit", {"seed": rng.randint(1, 99999), "schedule": [[0, {"kind": "out"}], [start, route], [rng.randint(1140, 1320), {"kind": "out"}]]})

# --- smokers outside pizzerias and kebabs at night: short breaks
for b in buildings:
    if place_of(b) not in SMOKE_PLACES:
        continue
    (dx, dz), fwd = front(b, 1.0)
    for n in range(rng.choice([1, 1, 2])):
        s = 1.0 if n == 0 else -1.0
        side = (-fwd[1] * s, fwd[0] * s)
        x, z = dx + side[0] * 3.2, dz + side[1] * 3.2
        if not free(x, z):
            continue
        yaw = math.degrees(math.atan2(fwd[0], fwd[1]))  # facing the street (a person model faces +Z)
        sched = [[0, {"kind": "out"}]]
        t = 1200 + rng.randint(0, 40)
        while t < 1540:
            sched.append([t, {"kind": "stand", "at": [round(x, 2), round(z, 2)], "yaw": round(yaw, 1), "anim": "smoke"}])
            sched.append([t + rng.randint(9, 14), {"kind": "out"}])
            t += rng.randint(45, 80)
        add("smoke", {"seed": rng.randint(1, 99999), "schedule": sched})

# --- bus stops: walk there, wait, walk on
for p in props:
    if p["kind"] not in ("bus_stop", "bus_shelter"):
        continue
    stop = nearest_free(p["pos"][0], p["pos"][2], 4)
    if stop is None or stop not in reach:
        continue
    for k in range(4):
        away = pave_near(*middle(*stop), 25, 70, 2)
        if len(away) < 2:
            continue
        evening = k >= 2
        route = {"kind": "route", "points": [middle(*stop)] + [middle(*c) for c in away], "speed": round(rng.uniform(0.95, 1.2), 2),
                 "waits": {"0": {"min": rng.randint(6, 12), "anim": "idle_cold" if evening else "wait_phone"}}}
        start, end = (rng.randint(1020, 1140), rng.randint(1440, 1560)) if evening else (rng.randint(430, 520), rng.randint(1020, 1140))
        add("bus", {"seed": rng.randint(1, 99999), "schedule": [[0, {"kind": "out"}], [start, route], [end, {"kind": "out"}]]})

# --- the pitch: three against three, after school until 21:00
for k in range(6):
    add("play", {"seed": rng.randint(1, 99999), "schedule": [[0, {"kind": "out"}], [960, {"kind": "play", "rect": PITCH, "slot": k}], [1260, {"kind": "out"}]]})

out = {"_about": "Made by art_src/city/make_places_people.py (road step 21), do not edit. People who use the places: queues at food counters, shop visits (an \"inside\" wait is out of sight), smokers at night, bus stop waits, the pitch. Read by PeopleRules beside people.json. All numbers PROPOSED.",
       "pitch": PITCH, "people": people}
with open(os.path.join(CITY, "places_people.json"), "w", encoding="utf8", newline="\n") as f:
    json.dump(out, f, indent=1)
print({k: v for k, v in ids.items()}, "total", len(people))
