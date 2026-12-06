"""Version 1 city layout -> game data (a new district next to today's).

    python art_src/city/to_chunks.py

Reads art_src/city/layout_v1.json and today's data/rosengard/ (district.json + chunks), writes
data/city_v1/district.json and data/city_v1/chunks/chunk_X_Z.json (48 m chunks, X/Z with n for minus),
then prints its own checks: building overlaps, props on roads, every station reachable on foot from the spawn.
The format is today's, extended (art_src/city/README.md, "Game data"). Plain Python 3 + numpy, deterministic.
"""
import json, math, os, random, sys, zlib
from collections import deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LAYOUT = os.path.join(HERE, "layout_v1.json")
TODAY_DIR = os.path.join(ROOT, "data", "rosengard")
OUT_DIR = os.path.join(ROOT, "data", "city_v1")
RES = "res://data/city_v1/chunks/"
CITY_MODELS = "res://assets/models/city/%s.glb"
CHUNK = 48.0                     # ChunkStreamer.CHUNK_SIZE
TODAY_CHUNKS = {(-1, -1), (0, -1), (-1, 0), (0, 0)}
TODAY_BOX = (-47.5, -47.5, 47.5, 47.5)
STOREY_H = 2.8
ROAD_STEP = 1.4                  # RoadMeshBuilder.ROAD_STEP

# The police station keeps today's building and its rooms; only the place changes (the layout's "police" plot, door to the boulevard).
POLICE_OLD = (13.0, 33.0)
POLICE_NEW = (129.5, -91.0)

# Muted façade tints per block type (art bible: night palette, no neon), used by the placeholder boxes.
TINTS = ["#8B8A84", "#7E7466", "#6F7478", "#8A7F70", "#7A6E66", "#686E70", "#857A6A", "#73706B", "#8D8578", "#6C6862",
         "#7F7B74", "#756A5E", "#6A7378", "#837767", "#78726A", "#6E665F", "#88827A", "#71695F", "#7C756B", "#666B6E"]
SPECIAL_TINT = "#5E6670"
ESTATE_TINT = "#8F8C84"

LAMP_SPACING = 22.0              # polish A1 (3 Dec): was 32; pools with a little overlap, still dark between (bible 3)
TREE_SPACING = 32.0
LAMP_INSET = 0.9                 # past the asphalt edge
TREE_INSET = 2.0
STATION_CLEAR = 3.0             # metres a lamp keeps from a drug-ladder station spot (slides along the kerb)
KEEP_CLEAR_OF_ENDS = 8.0         # no lamps in junction mouths (was 13: the junctions were the darkest places)
DIAG_END = (250.0, 299.71)       # on h6a, halfway between its junctions; see make_roads
DIAG_BEND = (245.0, 320.0)       # so the avenue meets it at about 64 degrees
AVENUE_WIDTH = 11.0              # the layout's 14 m avenue meets the grid at sharp angles; 11 m keeps its junctions clean
SHRINK = 0.2                     # plots that touch in the layout get a 10 cm gap each side: no shared walls, no slivers
FACTS = os.path.join(HERE, "model_facts.json")   # art_src/city/glb_facts.py: sizes and street walls of the baked models

# Special places -> their baked model (source_art/city_v1/BAKE_LOG.md). "fit": scaled to the footprint in X and Z (they
# were baked at it); "place": kept at `scale` (all three axes), its street front on the footprint's front, centred.
SPECIAL_MODELS = {
    "coke_l_baths": ("baths", "fit", 1.0), "weed_l": ("weed_large", "fit", 1.0), "kvist_yard": ("kvist_yard", "place", 1.0),
    "bus_terminal": ("bus_terminal", "fit", 1.0), "supermarket": ("supermarket", "fit", 1.0), "petrol": ("petrol", "fit", 1.0),
    "coke_m": ("coca_medium", "fit", 1.0), "coke_s": ("coca_small", "fit", 1.0), "youth_club": ("youth_club", "fit", 1.0),
    "weed_m": ("weed_medium", "place", 1.0), "tram_1": ("tram_lockup", "place", 1.0),
    "night_warehouse_wc": ("warehouse_wc", "fit", 1.0), "chop_shop": ("warehouse_wc", "place", 0.8),
    "car_wash": ("carwash", "place", 1.0), "chem_foreman": ("chem_supplier", "fit", 1.0),
    "amph_s": ("lab_small", "fit", 1.0), "amph_m": ("lab_medium", "fit", 1.0), "amph_l": ("lab_large", "place", 1.0),
}
# Ground-floor places and fronts: a shopfront module on the block's street wall (shop_*.glb, origin on its back plane).
# The gym's plot (16 x 13) fits its own baked building, so it stands there instead of a block. The clinic's plot
# (33 m) and tramadol store 2's (27 m) are far wider than their models (22 m, 7.5 m): they stay ground-floor units
# with the shopfront that reads closest (an office front with notices; a grilled front).
SHOPFRONTS = {"barber": "shop_barber", "solarium": "shop_solarium", "cafe_shisha": "shop_cafe", "phone_shop": "shop_phone",
              "pawn_shop": "shop_pawn", "hardware": "shop_hardware", "grow_shop": "shop_growshop",
              "estate_office": "shop_realestate", "clinic": "shop_realestate", "tram_2": "shop_pawn"}
STANDALONE_ON_PLOT = {"gym_boxing": "gym"}
SHOP_LIFT = 0.03                 # the module's back stands 3 cm in front of the wall: no faces in the same place
# The quay: its deck is 5.25 m above the model's base. It stands in the water against the quay wall with its fender
# edge (front) to the open water, the deck 6 cm above the paving, below the wall's kerb; it is looked at, not walked
# on (no collider; the water's edge stops people). The water runs on to the edge of the last chunk (WATER_TO_CHUNK_EDGE)
# so no paving shows beyond it.
QUAY_DECK = 5.25
QUAY_LIFT = 0.06

# Road step 10: shop signs (art bible 02_STYLE_GUIDE: lightboxes, not neon; Swedish text; at most two accent colours in a
# picture besides sodium; at most one neon per block). Ground-floor place -> (text, box colour, text colour, neon). "%s"
# takes the next name from the list, so no two pizzerias or cafés share one. Not here, so no sign: empty units, tram_2 (a
# hidden store), the gym (its own building).
SIGN_WHITE, SIGN_INK, SIGN_LIGHT_INK = "#F2EEE4", "#1F2630", "#FAF6EE"
VESUVIO_RED, KIOSK_BLUE, SOLARIUM_PINK, NEON_BOX = "#E2382A", "#1E5BD8", "#FF5BAE", "#18161C"
SIGN_NAMES = {"pizzeria": ["NAPOLI", "ROMA", "BELLA", "MILANO", "CAPRI", "VENEZIA", "GUSTO"],
              "cafe": ["SOLROS", "HAMNEN", "LINDEN", "ORIENT", "CENTRAL", "DAMASKUS", "AMIR", "TORGET", "MÅSEN"]}
SIGNS = {
    "tobacco": ("TOBAK · LOTTO · SPEL", KIOSK_BLUE, SIGN_LIGHT_INK, False),
    "pizzeria": ("PIZZERIA %s", VESUVIO_RED, SIGN_LIGHT_INK, False),
    "solarium": ("SOL & NAGLAR", NEON_BOX, SOLARIUM_PINK, True),
    "hairdresser": ("FRISÖR", SIGN_WHITE, SIGN_INK, False),
    "barber": ("BARBERARE", SIGN_WHITE, SIGN_INK, False),
    "kebab": ("KEBAB & GRILL", SIGN_WHITE, SIGN_INK, False),
    "laundromat": ("TVÄTTOMAT", SIGN_WHITE, SIGN_INK, False),
    "grocery": ("LIVS", SIGN_WHITE, SIGN_INK, False),
    "cafe": ("CAFÉ %s", SIGN_WHITE, SIGN_INK, False),
    "cafe_shisha": ("SHISHA & CAFÉ", SIGN_WHITE, SIGN_INK, False),
    "pawn_shop": ("PANTBANK", SIGN_WHITE, SIGN_INK, False),
    "phone_shop": ("MOBIL & REPARATION", SIGN_WHITE, SIGN_INK, False),
    "grow_shop": ("BYGG & ODLA", SIGN_WHITE, SIGN_INK, False),
    "hardware": ("JÄRNHANDEL", SIGN_WHITE, SIGN_INK, False),
    "estate_office": ("BOSTADSBOLAGET", SIGN_WHITE, SIGN_INK, False),
    "clinic": ("PRIVATKLINIK", SIGN_WHITE, SIGN_INK, False),
}
ACCENTS = {VESUVIO_RED, KIOSK_BLUE, SOLARIUM_PINK}
SIGN_Y, SIGN_H = 3.05, 0.55     # centre height (the ground storey is 2.8 m) and box height
ACCENT_FRAME = 40.0             # metres: about one picture at the game's zoom
# Road step 10: harbour floodlights (x, z, yaw, what). The quay apron's masts face the water (+X: yaw -90), the yards' face
# west towards their buildings. Each is tried at the nudges below; one that finds no free ground fails the run.
FLOODLIGHTS = [(571.0, 115.0, -90.0, "quay"), (571.0, 150.0, -90.0, "quay"), (571.0, 185.0, -90.0, "quay"),
               (571.0, 220.0, -90.0, "quay"), (571.0, 255.0, -90.0, "quay"),
               (546.0, 122.0, 90.0, "warehouse yard"), (546.0, 189.5, 90.0, "chop shop yard"), (531.0, 148.0, 90.0, "car wash")]
FLOOD_NUDGE = [(0.0, 0.0), (1.5, 0.0), (-1.5, 0.0), (0.0, 3.0), (0.0, -3.0), (3.0, 0.0), (9.5, 0.0)]


def key(cx, cz):
    return "%s_%s" % (("n%d" % -cx) if cx < 0 else str(cx), ("n%d" % -cz) if cz < 0 else str(cz))


def chunk_of(x, z):
    return int(math.floor(x / CHUNK)), int(math.floor(z / CHUNK))


def r2(v):
    return round(float(v), 2)


# --- Geometry -------------------------------------------------------------------------------------------------

def water_to_edge(poly, map_x1):
    """The harbour water stretched east from the map's edge to the end of its last chunk."""
    edge = math.ceil(map_x1 / CHUNK) * CHUNK
    return [[edge if x >= map_x1 - 0.01 else x, z] for x, z in poly]


def local_to_world(p, lx, lz):
    """A point in a plot's own frame (x along the street, z with the street at -z) to the ground plane [x, z]."""
    a = math.radians(p["yaw"])
    cx, cz = p["center"]
    return [r2(cx + lx * math.cos(a) + lz * math.sin(a)), r2(cz - lx * math.sin(a) + lz * math.cos(a))]


def front_spot(p, wall_z, mf, out):
    """`out` metres in front of a model's street wall, the model fitted to the plot in depth."""
    sz = (p["depth"] - SHRINK) / mf["size"][2]
    return local_to_world(p, 0.0, (wall_z - (mf["min"][2] + mf["max"][2]) * 0.5) * sz - out)


def shop_lights(p, mf):
    """Polish A2 (3 Dec): a shop on the ground floor spills light onto the pavement at night, as in the key art. Two lights
    per 20 m of frontage just outside the street wall (plot frame: street at -z), 60 % warm, 20 % cold LED, 20 % closed,
    picked from the plot id so every PC builds the same; an empty unit stays dark. Values of the estate's lit shopfront."""
    gf = p.get("ground_floor") or {}
    if gf.get("place") in (None, "empty unit"):
        return []
    sz = (p["depth"] - SHRINK) / mf["size"][2]
    wall = (mf["front_hit_p25_z"] - (mf["min"][2] + mf["max"][2]) * 0.5) * min(max(sz, 0.8), 1.25)
    width = p["frontage"] - SHRINK
    n = max(1, int(round(width / 20.0 * 2.0)))
    out = []
    for k in range(n):
        h = zlib.crc32(("%s/%d" % (p["id"], k)).encode()) % 100
        if h >= 80:
            continue
        x = (k + 0.5) / n * width - width * 0.5
        out.append({"pos": [r2(x), 1.6, r2(wall - 0.8)], "color": "#FFD9A0" if h < 60 else "#D8ECFF",
                    "energy": 1.6, "range": 5.5, "fog": 1.2})
    return out


_sign_turn = {}


def shop_sign(p, mf, on_front):
    """Road step 10: the lightbox over a ground-floor shop, centred on the frontage. On a plain wall it carries the model's
    street wall (`wall_z`, model space; BuildingAssembler puts it there after fitting); on a shopfront module the builder
    puts it on top of the module's face instead."""
    place = (p.get("ground_floor") or {}).get("place")
    if place not in SIGNS:
        return None
    text, box_col, ink, neon = SIGNS[place]
    if "%s" in text:
        n = _sign_turn.get(place, 0)
        _sign_turn[place] = n + 1
        names = SIGN_NAMES[place]
        text = text % names[n % len(names)]
    w = min(max(0.135 * len(text) + 0.7, 1.6), 4.6, p["frontage"] - SHRINK - 1.0)
    sign = {"text": text, "color": box_col, "text_color": ink, "neon": neon, "x": 0.0, "y": SIGN_Y, "h": SIGN_H, "w": r2(w)}
    if not on_front:
        sign["wall_z"] = mf["front_hit_p25_z"]
    return sign


def accent_of(s):
    return s["text_color"] if s["neon"] else (s["color"] if s["color"] in ACCENTS else None)


def accent_check(signs):
    """At most two accent colours within ACCENT_FRAME of a sign, and one neon per block: a sign that would break either
    becomes a plain white lightbox (printed, so a change in the layout shows). The estate's own arcade signs are not
    counted (they are part of its model)."""
    kept = []
    for p, spec in signs:
        s = spec["sign"]
        acc = accent_of(s)
        if acc:
            near = {accent_of(k["sign"]) for q, k in kept if math.dist(q["center"], p["center"]) < ACCENT_FRAME} - {None}
            neon_twice = s["neon"] and any(k["sign"]["neon"] and q.get("block") == p.get("block") for q, k in kept)
            if (acc not in near and len(near) >= 2) or neon_twice:
                print("CITY sign %s %s made plain (accent %s)" % (p["id"], s["text"], acc))
                s.update(color=SIGN_WHITE, text_color=SIGN_INK, neon=False)
        kept.append((p, spec))
    print("CITY signs=%d" % len(signs))


def chaikin(pts):
    """RoadMeshBuilder._smooth_polyline: two Chaikin passes, then subdivision every 1.4 m."""
    cur = [tuple(p) for p in pts]
    if len(cur) > 2:
        for _ in range(2):
            nxt = [cur[0]]
            for a, b in zip(cur, cur[1:]):
                nxt.append((a[0] + (b[0] - a[0]) * .25, a[1] + (b[1] - a[1]) * .25))
                nxt.append((a[0] + (b[0] - a[0]) * .75, a[1] + (b[1] - a[1]) * .75))
            nxt.append(cur[-1])
            cur = nxt
    out = []
    for a, b in zip(cur, cur[1:]):
        n = max(1, int(math.ceil(math.dist(a, b) / ROAD_STEP)))
        for k in range(n):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    out.append(cur[-1])
    return np.array(out)


def seg_dist(P, A, B):
    """Distance from points P (n, 2) to segments A-B (m, 2) each: (n, m)."""
    AB = B - A
    L = np.maximum((AB ** 2).sum(1), 1e-12)
    t = np.clip(((P[:, None, :] - A[None]) * AB[None]).sum(2) / L[None], 0, 1)
    Q = A[None] + t[..., None] * AB[None]
    return np.linalg.norm(P[:, None, :] - Q, axis=2)


def poly_dist(P, poly):
    poly = np.asarray(poly, float)
    return seg_dist(np.atleast_2d(P), poly[:-1], poly[1:]).min(1)


def in_poly(P, poly):
    P = np.atleast_2d(np.asarray(P, float))
    poly = np.asarray(poly, float)
    x, y = P[:, 0][:, None], P[:, 1][:, None]
    x0, y0 = poly[:, 0][None], poly[:, 1][None]
    x1, y1 = np.roll(poly[:, 0], -1)[None], np.roll(poly[:, 1], -1)[None]
    cross = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / np.where(y1 == y0, 1e-12, y1 - y0) + x0)
    return cross.sum(1) % 2 == 1


def box(cx, cz, yaw, w, d, grow=0.0):
    """Corners of a building footprint, like check_layout._box (Vector2(x, z) turns by -yaw)."""
    a = -math.radians(yaw)
    c, s = math.cos(a), math.sin(a)
    out = []
    for lx, lz in ((-w / 2 - grow, -d / 2 - grow), (w / 2 + grow, -d / 2 - grow), (w / 2 + grow, d / 2 + grow), (-w / 2 - grow, d / 2 + grow)):
        out.append((cx + lx * c - lz * s, cz + lx * s + lz * c))
    return out


def seg_intersect(a, b, c, d):
    r = (b[0] - a[0], b[1] - a[1])
    q = (d[0] - c[0], d[1] - c[1])
    den = r[0] * q[1] - r[1] * q[0]
    if abs(den) < 1e-9:
        return None
    t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if 1e-6 < t < 1 - 1e-6 and 1e-6 < u < 1 - 1e-6:
        return t, u
    return None


# --- Roads ----------------------------------------------------------------------------------------------------

def make_roads(layout, today):
    today_roads = {r["id"]: r for r in today["roads"]}
    lines = []
    for s in layout["streets"]:
        if s.get("today"):
            continue
        lines.append({"id": s["id"], "role": s["role"], "pts": [tuple(p) for p in s["points"]], "s": s})

    # An estate lane that joins a street close to where another street ends on it joins at that point instead
    # (two junctions this close would overlap); its last points are dropped so it comes in at an angle.
    end_pts = [q for _, pts in [(ln["id"], ln["pts"]) for ln in lines] + [(rid, [tuple(p) for p in r["points"]]) for rid, r in today_roads.items()] for q in (pts[0], pts[-1])]
    for ln in lines:
        if "lane" not in ln["role"]:
            continue
        for end in (0, -1):
            e = ln["pts"][end]
            if sum(1 for o in end_pts if math.dist(o, e) < 0.6) >= 2:
                continue
            near = [c for c in end_pts if 0.6 < math.dist(c, e) < 20.0 and c not in (ln["pts"][0], ln["pts"][-1])]
            if near:
                c = min(near, key=lambda c: math.dist(c, e))
                pts = ln["pts"] if end == -1 else ln["pts"][::-1]
                while len(pts) > 2 and math.dist(pts[-2], c) < 25.0:
                    pts.pop()
                pts[-1] = c
                ln["pts"] = pts if end == -1 else pts[::-1]
                print("CITY join %s at the corner %s (was %.1f m away)" % (ln["id"], c, math.dist(c, e)))

    # The avenue met the square's corner at 31 degrees to the main street, too sharp for one junction (its kerbs
    # overlapped). It now ends on that street 26 m short of the corner, bent to meet it at about 64 degrees
    # (taste call, README).
    for ln in lines:
        if ln["id"] == "diag" and math.dist(ln["pts"][-1], (275.82, 294.37)) < 0.1:
            ln["pts"][-1] = DIAG_END
            ln["pts"].insert(len(ln["pts"]) - 1, DIAG_BEND)


    # A crossing in the middle of two streets: both are cut there, so the road builder sees road ends and makes a junction.
    changed = True
    while changed:
        changed = False
        for i, a in enumerate(lines):
            for b in lines[i + 1:]:
                for ia in range(len(a["pts"]) - 1):
                    for ib in range(len(b["pts"]) - 1):
                        hit = seg_intersect(a["pts"][ia], a["pts"][ia + 1], b["pts"][ib], b["pts"][ib + 1])
                        if hit is None:
                            continue
                        t = hit[0]
                        p = (r2(a["pts"][ia][0] + (a["pts"][ia + 1][0] - a["pts"][ia][0]) * t), r2(a["pts"][ia][1] + (a["pts"][ia + 1][1] - a["pts"][ia][1]) * t))
                        for ln, k in ((a, ia), (b, ib)):
                            head, tail = ln["pts"][:k + 1] + [p], [p] + ln["pts"][k + 1:]
                            ln["pts"] = head
                            lines.append({"id": ln["id"] + "_x%d" % sum(1 for q in lines if q["id"].startswith(ln["id"])), "role": ln["role"], "pts": tail, "s": ln["s"]})
                        changed = True
                        break
                    if changed:
                        break
                if changed:
                    break
            if changed:
                break

    # Two streets that cross at a shared bend point (no proper crossing above): cut both there too.
    def piece_id(ln):
        return ln["id"] + "_x%d" % sum(1 for q in lines if q["id"].startswith(ln["id"]))
    changed = True
    while changed:
        changed = False
        for a in lines:
            for b in lines:
                if a is b:
                    continue
                for k in range(1, len(a["pts"]) - 1):
                    v = a["pts"][k]
                    if min(math.dist(v, b["pts"][0]), math.dist(v, b["pts"][-1])) < 0.5:
                        continue
                    dd = seg_dist(np.array([v], float), np.array(b["pts"][:-1], float), np.array(b["pts"][1:], float))[0]
                    kb = int(np.argmin(dd))
                    if dd[kb] > 0.05:
                        continue
                    tail_a = a["pts"][k:]
                    a["pts"] = a["pts"][:k + 1]
                    lines.append({"id": piece_id(a), "role": a["role"], "pts": tail_a, "s": a["s"]})
                    if math.dist(v, b["pts"][kb + 1]) < 0.05:
                        kb += 1
                        head_b, tail_b = b["pts"][:kb + 1], b["pts"][kb:]
                    elif math.dist(v, b["pts"][kb]) < 0.05:
                        head_b, tail_b = b["pts"][:kb + 1], b["pts"][kb:]
                    else:
                        head_b, tail_b = b["pts"][:kb + 1] + [v], [v] + b["pts"][kb + 1:]
                    b["pts"] = head_b
                    lines.append({"id": piece_id(b), "role": b["role"], "pts": tail_b, "s": b["s"]})
                    changed = True
                    break
                if changed:
                    break
            if changed:
                break

    # A crossing right at a street's end leaves a piece of no length: the neighbours meet without it.
    lines = [ln for ln in lines if sum(math.dist(p, q) for p, q in zip(ln["pts"], ln["pts"][1:])) >= 1.0]
    all_pts = [(ln["id"], ln["pts"]) for ln in lines] + [(rid, [tuple(p) for p in r["points"]]) for rid, r in today_roads.items()]

    def nearest_other(p, own):
        best = (1e9, None)
        for rid, pts in all_pts:
            if rid == own:
                continue
            d = float(poly_dist(np.array([p]), pts)[0])
            if d < best[0]:
                best = (d, rid, pts)
        return best

    # Loose ends (the avenue runs off the map edge): drop the points beyond the street it meets.
    for ln in lines:
        for end in (0, -1):
            for _ in range(3):
                d = nearest_other(ln["pts"][end], ln["id"])
                if d[0] <= 0.6 or len(ln["pts"]) < 3:
                    break
                nxt = ln["pts"][1] if end == 0 else ln["pts"][-2]
                if nearest_other(nxt, ln["id"])[0] < 1.0:
                    ln["pts"].pop(end)
                else:
                    break

    # An end that meets another street away from its ends lies on that street's raw points; the game rounds bends
    # (chaikin), so the end is moved onto the rounded centre line, where the road builder finds the junction.
    for ln in lines:
        for end in (0, -1):
            e = ln["pts"][end]
            if any(math.dist(e, q) < 0.6 for rid, pts in all_pts if rid != ln["id"] for q in (pts[0], pts[-1])):
                continue
            best = (1e9, None)
            for rid, pts in all_pts:
                if rid == ln["id"]:
                    continue
                sm = chaikin(pts)
                dd = seg_dist(np.array([e], float), sm[:-1], sm[1:])[0]
                k = int(np.argmin(dd))
                if dd[k] < best[0]:
                    a_, b_ = sm[k], sm[k + 1]
                    ab = b_ - a_
                    t = float(np.clip(np.dot(np.array(e) - a_, ab) / max(np.dot(ab, ab), 1e-12), 0, 1))
                    best = (dd[k], tuple(a_ + ab * t))
            if 0.05 < best[0] < 15.0:
                ln["pts"][end] = (r2(best[1][0]), r2(best[1][1]))
    lines = [ln for ln in lines if sum(math.dist(p, q) for p, q in zip(ln["pts"], ln["pts"][1:])) >= 1.0]

    roads = []
    for rid, r in today_roads.items():
        roads.append(dict(r))
    for ln in lines:
        s = ln["s"]
        lane = "lane" in ln["role"] or "quay" in ln["role"]
        roads.append({
            "id": ln["id"], "name": ln["role"], "width": AVENUE_WIDTH if ln["role"] == "diagonal avenue" else s["width"], "center_dash": not lane,
            "kerbs": bool(s.get("kerbs", True)), "slush": True, "crosswalks": [],
            "points": [[r2(x), r2(z)] for x, z in ln["pts"]],
            "sidewalk": s["sidewalk"] + (s["width"] - AVENUE_WIDTH) / 2 if ln["role"] == "diagonal avenue" else s["sidewalk"], "parking": s["parking"], "median": s["median"], "trees": s["trees"], "role": ln["role"],
        })
    return roads


# --- Main -----------------------------------------------------------------------------------------------------

def main():
    layout = json.load(open(LAYOUT, encoding="utf8"))
    today = json.load(open(os.path.join(TODAY_DIR, "district.json"), encoding="utf8"))
    x0, z0, x1, z1 = layout["meta"]["map_bounds"]
    rng = random.Random(20261202)

    chunks = {}
    for cx in range(chunk_of(x0, 0)[0], chunk_of(x1 - 0.01, 0)[0] + 1):
        for cz in range(chunk_of(0, z0)[1], chunk_of(0, z1 - 0.01)[1] + 1):
            chunks[(cx, cz)] = {"ground_cutouts": [], "grass_patches": [], "buildings": [], "props": [], "footpaths": [], "parking": []}
    # Today's four chunks, unchanged apart from the police station.
    police_spec = None
    for c in today["chunks"]:
        d = json.load(open(os.path.join(ROOT, c["file"].replace("res://", "")), encoding="utf8"))
        ch = chunks[(c["cx"], c["cz"])]
        for k in ("ground_cutouts", "grass_patches", "buildings", "props"):
            for e in d.get(k, []):
                if k == "buildings" and e.get("kind") == "police_station":
                    police_spec = json.loads(json.dumps(e))
                    continue
                ch[k].append(e)

    buildings = []   # (spec, outer polygon) for the checks below
    facts = json.load(open(FACTS, encoding="utf8"))
    ground_specials = {s["plot"]: s for s in layout["specials"] if s["kind"] == "ground_floor"}
    station_spots = {}   # ground-floor place -> the spot in front of its shopfront (printed for data/economy.json)

    def add_building(spec):
        cx, cz = chunk_of(spec["pos"][0], spec["pos"][2])
        chunks[(cx, cz)]["buildings"].append(spec)

    # The police station on its boulevard plot; same id, same rooms, same station.
    police_spec["pos"] = [POLICE_NEW[0], 0.0, POLICE_NEW[1]]
    add_building(police_spec)
    signs = []   # (plot, spec) of every shop sign, for accent_check

    for p in layout["plots"]:
        t = int(p["type"])
        gs = ground_specials.get(p["id"])
        if gs and gs["id"] in STANDALONE_ON_PLOT:
            m = STANDALONE_ON_PLOT[gs["id"]]
            add_building({
                "id": p["id"], "kind": "city_special", "model": CITY_MODELS % m, "label": gs["label"], "category": gs["category"],
                "place": gs["id"], "fit": "fit", "pos": [r2(p["center"][0]), 0.0, r2(p["center"][1])], "yaw": r2(p["yaw"]),
                "width": r2(p["frontage"] - SHRINK), "depth": r2(p["depth"] - SHRINK), "floors": 2, "balconies": False,
                "tint": SPECIAL_TINT, "syndicate_id": "",
            })
            station_spots[gs["id"]] = front_spot(p, facts[m]["front_hit_p25_z"], facts[m], 1.5)
            continue
        module = None
        if gs and gs["id"] in SHOPFRONTS:
            mf = facts["block_t%02d" % t]
            module = {"model": CITY_MODELS % SHOPFRONTS[gs["id"]], "place": gs["id"], "wall_z": mf["front_hit_p25_z"],
                      "lift": SHOP_LIFT}
            sz = (p["depth"] - SHRINK) / mf["size"][2]
            wall_local = (mf["front_hit_p25_z"] - (mf["min"][2] + mf["max"][2]) * 0.5) * min(max(sz, 0.8), 1.25)
            station_spots[gs["id"]] = local_to_world(p, 0.0, wall_local - SHOP_LIFT - 1.0 - 1.2)
        spec = {
            "id": p["id"], "kind": "city_block", "model": CITY_MODELS % ("block_t%02d" % t), "type": t,
            "pos": [r2(p["center"][0]), 0.0, r2(p["center"][1])], "yaw": r2(p["yaw"]),
            "width": r2(p["frontage"] - SHRINK), "depth": r2(p["depth"] - SHRINK), "floors": int(p["storeys"]), "balconies": False,
            "frontage": r2(p["frontage"]), "tint": TINTS[(t - 1) % len(TINTS)], "tower": bool(p.get("tower", False)), "corner": bool(p.get("corner", False)),
            "ground_floor": p.get("ground_floor"), "block": p.get("block"), "syndicate_id": "",
        }
        if module:
            spec["front_module"] = module
        lights = shop_lights(p, facts["block_t%02d" % t])
        if lights:
            spec["lights"] = lights
        sign = shop_sign(p, facts["block_t%02d" % t], module is not None)
        if sign:
            spec["sign"] = sign
            signs.append((p, spec))
        add_building(spec)
    accent_check(signs)
    for s in layout["estate"]["slabs"]:
        add_building({
            # The estate's own code-built slab (BuildingAssembler._build_slab_or_tower, estate concrete), not a placeholder box
            "id": s["id"], "kind": "slab", "pos": [r2(s["center"][0]), 0.0, r2(s["center"][1])], "yaw": r2(s["yaw"]),
            "width": r2(s["width"]), "depth": r2(s["depth"]), "floors": int(s["storeys"]), "balconies": False,
            "tint": ESTATE_TINT, "look": "estate", "lane": s.get("lane"), "syndicate_id": "",
        })
    for s in layout["specials"]:
        if s["kind"] not in ("standalone", "harbour", "estate") or s["id"] == "police" or int(s.get("storeys", 1)) < 1:
            continue
        m, fit, scale = SPECIAL_MODELS.get(s["id"], (s["id"], "fit", 1.0))
        add_building({
            "id": s["id"], "kind": "city_special", "model": CITY_MODELS % m, "label": s["label"], "category": s["category"],
            "fit": fit, "model_scale": scale,
            "pos": [r2(s["center"][0]), 0.0, r2(s["center"][1])], "yaw": r2(s.get("yaw", 0.0)),
            "width": r2(s["width"] - SHRINK), "depth": r2(s["depth"] - SHRINK), "floors": int(s["storeys"]), "balconies": False,
            "tint": SPECIAL_TINT, "syndicate_id": "",
        })
    # The quay model in the water, its back on the apron, its fender edge (local -Z) facing the water (+X).
    hb = layout["harbour"]
    qa = next(a for a in layout["areas"] if a["kind"] == "quay")
    wa = next(a for a in layout["areas"] if a["kind"] == "water")
    qf = facts["quay"]
    q_depth = qf["size"][2]
    q_front_x = min(x for x, _ in wa["polygon"]) + 0.1 + q_depth   # its back 10 cm off the quay wall, all of it in the water
    qz = (min(z for _, z in qa["polygon"]) + max(z for _, z in qa["polygon"])) * 0.5
    add_building({
        "id": "quay", "kind": "city_special", "model": CITY_MODELS % "quay", "label": "Quay", "category": "quay",
        "fit": "place", "model_scale": 1.0, "collide": False, "lift": r2(QUAY_LIFT - QUAY_DECK),
        "pos": [r2(q_front_x - q_depth * 0.5), 0.0, r2(qz)], "yaw": -90.0,
        "width": r2(qf["size"][0]), "depth": r2(q_depth), "floors": 1, "balconies": False, "tint": SPECIAL_TINT, "syndicate_id": "",
    })

    roads = make_roads(layout, today)
    smooth = [(r["id"], chaikin(r["points"]), float(r["width"]) / 2.0) for r in roads]
    ends = np.array([pt for r in roads for pt in (r["points"][0], r["points"][-1])], float)

    def road_gap(P):
        """Distance past the nearest asphalt edge (negative on the road)."""
        P = np.atleast_2d(np.asarray(P, float))
        best = np.full(len(P), 1e9)
        for _, pts, half in smooth:
            lo, hi = pts.min(0) - 40, pts.max(0) + 40
            near = np.all((P > lo) & (P < hi), axis=1)
            if near.any():
                best[near] = np.minimum(best[near], seg_dist(P[near], pts[:-1], pts[1:]).min(1) - half)
        return best

    all_b = [b for ch in chunks.values() for b in ch["buildings"]]

    def footprint(b, grow=0.0):
        w = float(b.get("width", b.get("length", 0.0)))
        return box(b["pos"][0], b["pos"][2], float(b.get("yaw", 0.0)), w, float(b.get("depth", 0.0)), grow)

    b_polys = [footprint(b, 0.3) for b in all_b]
    b_centres = np.array([[b["pos"][0], b["pos"][2]] for b in all_b])

    def in_building(P, grow_r=0.0):
        P = np.atleast_2d(np.asarray(P, float))
        hit = np.zeros(len(P), bool)
        for poly, c in zip(b_polys, b_centres):
            near = np.linalg.norm(P - c, axis=1) < 60
            if near.any():
                hit[near] |= in_poly(P[near], poly) | (poly_dist(P[near], poly + [poly[0]]) < grow_r)
        return hit

    # --- Props: lamps along the new streets, trees where the street has them ---------------------------------
    taken = [np.array(p["pos"])[[0, 2]] for ch in chunks.values() for p in ch["props"]]
    # The drug ladder's stations (data/economy.json) keep their ground clear: a lamp that would stand on one slides
    # along the kerb (4 Dec: a lamp stood on the Kvist gate's spot and blocked it on foot).
    econ = json.load(open(os.path.join(ROOT, "data", "economy.json"), encoding="utf8"))
    stations_at = [np.array([float(s["pos_city_v1"][0]), float(s["pos_city_v1"][2])]) for s in econ.get("stations", []) if "pos_city_v1" in s]
    n_lamp = n_tree = 0
    for r, (_, pts, half) in zip(roads, smooth):
        if r.get("role", "").startswith("estate road"):
            continue
        both = r.get("role") in ("boulevard", "main street", "diagonal avenue")
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        total = arc[-1]
        # Lamps and trees each on their own spacing. On roads lit from both sides the second side is staggered by half
        # a spacing, so the pools alternate instead of facing each other.
        # (kind, inset, spacing, first one at): trees stay where they were (32 m apart, the first at 32 m).
        # Trees first, so the denser lamps step aside for them rather than the other way round.
        kinds = ([("tree", TREE_INSET, TREE_SPACING, TREE_SPACING)] if r.get("trees") else []) + [("lamp", LAMP_INSET, LAMP_SPACING, LAMP_SPACING * 0.5)]
        for what, inset, spacing, first in kinds:
            side = 1.0
            s = first
            while s < total:
                for sd in ((1.0, -1.0) if both else (side,)):
                    off = s + spacing * 0.5 if (both and what == "lamp" and sd < 0) else s
                    if off >= total:
                        continue
                    j = min(int(np.searchsorted(arc, off)), len(pts) - 1)
                    # trees keep the old rule: the road's direction half a spacing back (their places stay put)
                    ti = min(int(np.searchsorted(arc, off - spacing * 0.5)), len(pts) - 1) if what == "tree" else j
                    a, b = pts[max(ti - 1, 0)], pts[min(ti + 1, len(pts) - 1)]
                    tang = (b - a) / max(np.linalg.norm(b - a), 1e-6)
                    right = np.array([-tang[1], tang[0]])
                    pos = pts[j] + right * sd * (half + inset)
                    if not (x0 + 2 < pos[0] < x1 - 2 and z0 + 2 < pos[1] < z1 - 2):
                        continue
                    if TODAY_BOX[0] - 4 < pos[0] < TODAY_BOX[2] + 4 and TODAY_BOX[1] - 4 < pos[1] < TODAY_BOX[3] + 4:
                        continue
                    if np.linalg.norm(ends - pos, axis=1).min() < KEEP_CLEAR_OF_ENDS:
                        continue
                    if what == "lamp" and stations_at and np.linalg.norm(np.array(stations_at) - pos, axis=1).min() < STATION_CLEAR:
                        pos = pos + tang * STATION_CLEAR
                        if np.linalg.norm(np.array(stations_at) - pos, axis=1).min() < STATION_CLEAR:
                            continue
                    if road_gap(pos)[0] < inset - 0.2 or in_building(pos, 1.6)[0]:
                        continue
                    if taken and np.linalg.norm(np.array(taken) - pos, axis=1).min() < 2.0:
                        continue
                    if what == "lamp":
                        yaw = math.degrees(math.atan2(right[0] * sd, right[1] * sd))  # forward (-Z) towards the road
                        prop = {"kind": "sodium_lamp", "pos": [r2(pos[0]), 0.0, r2(pos[1])], "yaw": r2(yaw), "energy": 12.5, "range": 19.0, "angle": 74.0}
                        n_lamp += 1
                    else:
                        prop = {"kind": "bare_tree", "pos": [r2(pos[0]), 0.0, r2(pos[1])], "yaw": rng.randint(-180, 180), "scale": round(rng.uniform(0.92, 1.12), 2)}
                        n_tree += 1
                    taken.append(pos)
                    chunks[chunk_of(pos[0], pos[1])]["props"].append(prop)
                side = -side
                s += spacing

    # --- Harbour floodlights (road step 10): on free paving, off roads and buildings, 2.5 m from other props ---------
    flood_fails = []
    n_flood = 0
    for fx, fz, fyaw, what in FLOODLIGHTS:
        for ddx, ddz in FLOOD_NUDGE:
            pos = np.array([fx + ddx, fz + ddz])
            if road_gap(pos)[0] < 0.6 or in_building(pos, 1.0)[0]:
                continue
            if taken and np.linalg.norm(np.array(taken) - pos, axis=1).min() < 2.5:
                continue
            break
        else:
            flood_fails.append("no free ground for the %s floodlight near (%.0f, %.0f)" % (what, fx, fz))
            continue
        taken.append(pos)
        n_flood += 1
        chunks[chunk_of(pos[0], pos[1])]["props"].append({"kind": "floodlight", "id": "flood_%d" % n_flood, "pos": [r2(pos[0]), 0.0, r2(pos[1])],
                                                          "yaw": fyaw, "energy": 26.0, "range": 30.0, "angle": 50.0})
    print("CITY floodlights=%d" % n_flood)

    # --- Footpaths and parking, cut per chunk ---------------------------------------------------------------
    for f in layout["footpaths"]:
        pts = [tuple(p) for p in f["points"]]
        dense = []
        for a, b in zip(pts, pts[1:]):
            n = max(1, int(math.ceil(math.dist(a, b) / 1.0)))
            dense += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
        dense.append(pts[-1])
        piece, cur = [], None
        for p in dense:
            c = chunk_of(*p)
            if cur is not None and c != cur:
                if len(piece) >= 2:
                    chunks[cur]["footpaths"].append({"id": f["id"], "kind": f["kind"], "width": f["width"], "points": [[r2(x), r2(z)] for x, z in piece]})
                piece = [piece[-1]] if piece else []
            cur = c
            piece.append(p)
        if len(piece) >= 2 and cur in chunks:
            chunks[cur]["footpaths"].append({"id": f["id"], "kind": f["kind"], "width": f["width"], "points": [[r2(x), r2(z)] for x, z in piece]})
    for a in layout["areas"]:
        if a["kind"] == "parking":
            c = np.mean(np.array(a["polygon"]), axis=0)
            chunks[chunk_of(*c)]["parking"].append({"id": a["id"], "stalls": a.get("stalls", 0), "access": a.get("access", ""), "polygon": [[r2(x), r2(z)] for x, z in a["polygon"]]})

    # --- Grass: parks, allotments and the pitch, minus paths, roads and buildings; 2 m cells merged in rows ------
    greens = [a["polygon"] for a in layout["areas"] if a["kind"] in ("park", "allotments")]
    for s in layout["specials"]:
        if s["id"] == "football":
            greens.append(box(s["center"][0], s["center"][1], s["yaw"], s["width"], s["depth"]))
    paths = [(np.array(f["points"], float), f["width"] / 2.0) for f in layout["footpaths"]]
    CELL = 2.0
    n_grass = 0
    for poly in greens:
        P = np.array(poly, float)
        gx = np.arange(math.floor(P[:, 0].min() / CELL) * CELL, P[:, 0].max(), CELL)
        gz = np.arange(math.floor(P[:, 1].min() / CELL) * CELL, P[:, 1].max(), CELL)
        X, Z = np.meshgrid(gx + CELL / 2, gz + CELL / 2)
        C = np.stack([X.ravel(), Z.ravel()], 1)
        ok = in_poly(C, poly) & (road_gap(C) > 1.75) & ~in_building(C, 1.6)
        for pts, half in paths:
            if len(pts) >= 2:
                ok &= seg_dist(C, pts[:-1], pts[1:]).min(1) > half + 1.5
        ok = ok.reshape(X.shape)
        for iz in range(ok.shape[0]):
            ix = 0
            while ix < ok.shape[1]:
                if not ok[iz, ix]:
                    ix += 1
                    continue
                start = ix
                c0 = chunk_of(gx[ix], gz[iz])
                while ix < ok.shape[1] and ok[iz, ix] and chunk_of(gx[ix], gz[iz]) == c0:
                    ix += 1
                chunks[c0]["grass_patches"].append({"rect": [r2(gx[start]), r2(gz[iz]), r2((ix - start) * CELL), CELL]})
                n_grass += 1

    # --- District ------------------------------------------------------------------------------------------
    dx, dz = POLICE_NEW[0] - POLICE_OLD[0], POLICE_NEW[1] - POLICE_OLD[1]
    police = json.load(open(os.path.join(ROOT, "data", "police.json"), encoding="utf8"))["station"]
    station = {"pos": [POLICE_NEW[0], 0.0, POLICE_NEW[1]]}
    for k in ("cell", "desk", "out"):
        station[k] = [r2(police[k][0] + dx), r2(police[k][-1] + dz)]

    district = {k: today[k] for k in ("player_spawns", "reflection_probes", "extra_slush", "outdoor_stations", "vehicles", "hud_texts", "benchmark_stops")}
    district.update({
        "district_id": "city_v1", "district_name": "Sundhamn (version 1 city)", "camera_yaw_offset": today.get("camera_yaw_offset", 0.0),
        "world_bounds": [x0, z0, x1 - x0, z1 - z0], "stream_roads": True, "police_station": station,
        "warm_chunks": [list(chunk_of(*POLICE_NEW))],
        "source": "art_src/city/to_chunks.py from art_src/city/layout_v1.json (seed %s); do not edit by hand" % layout["meta"]["seed"],
        "roads": roads,
        "areas": [{"id": a["id"], "kind": a["kind"], "polygon": water_to_edge(a["polygon"], x1) if a["kind"] == "water" else a["polygon"]}
                  for a in layout["areas"] if a["kind"] in ("square", "quay", "water")],
        "chunks": [{"cx": cx, "cz": cz, "file": RES + "chunk_%s.json" % key(cx, cz)} for (cx, cz) in sorted(chunks)],
    })
    mm = dict(today["minimap"])
    mm["roads"] = [r["points"] for r in roads]
    mm["blocks"] = [{"center": [b["pos"][0], b["pos"][2]], "size": [float(b.get("width", b.get("length", 0.0))), float(b.get("depth", 0.0))], "yaw": float(b.get("yaw", 0.0))}
                    for b in all_b if b.get("kind") != "boiler_house"]
    district["minimap"] = mm

    # --- Checks ----------------------------------------------------------------------------------------------
    fails = list(flood_fails)
    for (cx, cz), ch in chunks.items():
        for b in ch["buildings"]:
            if chunk_of(b["pos"][0], b["pos"][2]) != (cx, cz):
                fails.append("%s lies in another chunk" % b["id"])
    ids = {}
    for b in all_b:
        if b["id"] in ids:
            fails.append("id %s twice" % b["id"])
        ids[b["id"]] = True
    walls = [footprint(b) for b in all_b]
    overlaps = 0
    for i in range(len(all_b)):
        for j in range(i + 1, len(all_b)):
            if np.linalg.norm(b_centres[i] - b_centres[j]) > 90:
                continue
            A, B = np.array(walls[i]), np.array(walls[j])
            if in_poly(A.mean(0), walls[j])[0] or in_poly(B.mean(0), walls[i])[0] or (in_poly(A, walls[j]).any() and _strict(A, walls[j])) or (in_poly(B, walls[i]).any() and _strict(B, walls[i])):
                overlaps += 1
                fails.append("%s overlaps %s" % (all_b[i]["id"], all_b[j]["id"]))
    for b, wall in zip(all_b, walls):
        if b.get("collide", True):
            gap = road_gap(np.array(wall + [list(np.mean(wall, 0))])).min()
            if gap < 0.8 and not (TODAY_BOX[0] < b["pos"][0] < TODAY_BOX[2] and TODAY_BOX[1] < b["pos"][2] < TODAY_BOX[3]):
                fails.append("%s is %.2f m from a road" % (b["id"], gap))
    reach = reachability(district, [b for b in all_b if b.get("collide", True)], footprint, layout, (x0, z0, x1, z1))
    fails += reach["fails"]

    os.makedirs(os.path.join(OUT_DIR, "chunks"), exist_ok=True)
    for name in os.listdir(os.path.join(OUT_DIR, "chunks")):
        if name.endswith(".json"):
            os.remove(os.path.join(OUT_DIR, "chunks", name))
    for (cx, cz), ch in chunks.items():
        with open(os.path.join(OUT_DIR, "chunks", "chunk_%s.json" % key(cx, cz)), "w", encoding="utf8") as f:
            json.dump(ch, f, ensure_ascii=False, separators=(",", ":"))
    # road step 25: keep the street detail slots (hand-placed ones too); run make_dressing.py again after a layout change
    old_path = os.path.join(OUT_DIR, "district.json")
    if os.path.exists(old_path):
        old = json.load(open(old_path, encoding="utf8"))
        if isinstance(old.get("dressing"), list):
            district["dressing"] = old["dressing"]
    with open(os.path.join(OUT_DIR, "district.json"), "w", encoding="utf8") as f:
        json.dump(district, f, ensure_ascii=False, indent=1)
    # road step 27: the landmarks replace blocks and clear their footprints (art_src/city/landmarks.py)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import landmarks
    landmarks.apply()

    for k in sorted(station_spots):
        print("CITY station spot %-14s %s" % (k, station_spots[k]))
    per = [len(ch["buildings"]) for ch in chunks.values()]
    print("CITY chunks=%d with_buildings=%d buildings=%d (max %d per chunk) roads=%d lamps=%d trees=%d grass=%d footpath_pieces=%d"
          % (len(chunks), sum(1 for n in per if n), len(all_b), max(per), len(roads), n_lamp, n_tree, n_grass, sum(len(c["footpaths"]) for c in chunks.values())))
    print("CITY stations reachable %d/%d, buildings reachable %d/%d" % (reach["stations_ok"], reach["stations"], reach["buildings_ok"], len(all_b)))
    for f_ in fails[:30]:
        print("CITY FAIL:", f_)
    print("CITY_SUMMARY failures=%d" % len(fails))
    return 1 if fails else 0


def _strict(P, poly):
    """A corner deeper than 5 cm inside: touching walls are fine."""
    inside = in_poly(P, poly)
    if not inside.any():
        return False
    return (poly_dist(P[inside], list(poly) + [poly[0]]) > 0.05).any()


def reachability(district, all_b, footprint, layout, bounds):
    """Walk grid (1 m) from the first spawn: buildings and water block. A station counts as reachable when its spot,
    or for a station inside a building the ground right outside that building's walls, can be walked to."""
    x0, z0, x1, z1 = bounds
    CELL = 1.0
    nx, nz = int((x1 - x0) / CELL), int((z1 - z0) / CELL)
    xs = x0 + (np.arange(nx) + .5) * CELL
    zs = z0 + (np.arange(nz) + .5) * CELL
    blocked = np.zeros((nz, nx), bool)

    def mark(poly):
        P = np.array(poly, float)
        i0, i1 = max(0, int((P[:, 0].min() - x0) / CELL)), min(nx, int((P[:, 0].max() - x0) / CELL) + 1)
        j0, j1 = max(0, int((P[:, 1].min() - z0) / CELL)), min(nz, int((P[:, 1].max() - z0) / CELL) + 1)
        if i1 <= i0 or j1 <= j0:
            return
        X, Z = np.meshgrid(xs[i0:i1], zs[j0:j1])
        blocked[j0:j1, i0:i1] |= in_poly(np.stack([X.ravel(), Z.ravel()], 1), poly).reshape(X.shape)

    for b in all_b:
        mark(footprint(b))
    for a in layout["areas"]:
        if a["kind"] == "water":
            mark(a["polygon"])
    sp = district["player_spawns"][0]
    start = (int((sp[2] - z0) / CELL), int((sp[0] - x0) / CELL))
    seen = np.zeros_like(blocked)
    # The spawn is inside the boiler house: start from the free ground nearest to it.
    free = np.argwhere(~blocked)
    start = tuple(free[np.argmin(((free - np.array(start)) ** 2).sum(1))])
    q = deque([start])
    seen[start] = True
    while q:
        j, i = q.popleft()
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = j + dj, i + di
            if 0 <= a < nz and 0 <= b < nx and not blocked[a, b] and not seen[a, b]:
                seen[a, b] = True
                q.append((a, b))

    def near_ok(x, z, r):
        j, i = int((z - z0) / CELL), int((x - x0) / CELL)
        r = int(math.ceil(r / CELL))
        return bool(seen[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1].any())

    out = {"fails": [], "stations": 0, "stations_ok": 0, "buildings_ok": 0}
    b_ok = {}
    for b in all_b:
        wall = footprint(b, 1.2)
        ok = any(near_ok(x, z, 0.6) for x, z in wall) or any(
            near_ok(wall[k][0] + (wall[(k + 1) % 4][0] - wall[k][0]) * t, wall[k][1] + (wall[(k + 1) % 4][1] - wall[k][1]) * t, 0.6)
            for k in range(4) for t in (.25, .5, .75))
        b_ok[b["id"]] = ok
        out["buildings_ok"] += ok
        if not ok:
            out["fails"].append("building %s cannot be walked to" % b["id"])
    for st in district["outdoor_stations"]:
        out["stations"] += 1
        if near_ok(st["pos"][0], st["pos"][2], float(st.get("radius", 1.5))):
            out["stations_ok"] += 1
        else:
            out["fails"].append("station %s cannot be walked to" % st["id"])
    for b in all_b:
        for st in b.get("stations", []) + [s["station"] for s in b.get("shops", []) if "station" in s]:
            out["stations"] += 1
            if b_ok[b["id"]]:
                out["stations_ok"] += 1
            else:
                out["fails"].append("station %s (in %s) cannot be walked to" % (st.get("id", "?"), b["id"]))
    ps = district["police_station"]
    for k in ("out",):
        out["stations"] += 1
        if near_ok(ps[k][0], ps[k][1], 0.6):
            out["stations_ok"] += 1
        else:
            out["fails"].append("police '%s' spot cannot be walked to" % k)
    return out


if __name__ == "__main__":
    code = main()
    if not code:
        # road step 26: the chunks were written anew, so give the baked blocks their facades again (deterministic)
        import subprocess
        code = subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_facades.py")])
    sys.exit(code)
