"""Draws the layout idea for the whole of Rosengard: python art_src/layout/draw_estate_map.py
Writes docs/concept_art/tripo_2026-12-01/estate_map.png. Metres; x to the right, z down, as in the game seen from above.
The middle (today's block, 95 x 95 m) is read from data/rosengard/district.json; the rest is a proposal."""
import json, math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "docs", "concept_art", "tripo_2026-12-01", "estate_map.png")
X0, X1, Z0, Z1 = -230, 220, -205, 195          # 450 x 400 m
K = 5                                          # pixels per metre
SIDE = 720                                     # legend
W, H = (X1 - X0) * K, (Z1 - Z0) * K
INK, PAPER = (28, 26, 30), (206, 202, 190)
GRASS, PAVE, ROAD, DASH = (126, 132, 92), (178, 174, 166), (74, 76, 84), (214, 206, 180)
SLAB, TOWER, LOW, SPEC, NOW = (134, 128, 122), (104, 100, 102), (164, 128, 100), (206, 96, 56), (88, 108, 136)


def font(s, bold=False):
    for n in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(n, s)
        except OSError:
            pass
    return ImageFont.load_default()


def P(x, z):
    return ((x - X0) * K, (z - Z0) * K)


im = Image.new("RGB", (W + SIDE, H), PAPER)
d = ImageDraw.Draw(im)
d.rectangle([0, 0, W, H], fill=GRASS)


def smooth(pts, n=14):
    out = []
    q = [pts[0]] + list(pts) + [pts[-1]]
    for a, b, c, e in zip(q, q[1:], q[2:], q[3:]):
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - e[i]) * t * t + (3 * b[i] - a[i] - 3 * c[i] + e[i]) * t ** 3) for i in (0, 1)))
    return out + [pts[-1]]


def line(pts, width, col, curve=True):
    p = [P(*q) for q in (smooth(pts) if curve else pts)]
    d.line(p, fill=col, width=int(width * K), joint="curve")
    r = width * K / 2
    for x, y in p:
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def corners(x, z, w, h, yaw):
    a = math.radians(yaw)
    return [(x + u * math.cos(a) + v * math.sin(a), z - u * math.sin(a) + v * math.cos(a)) for u, v in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


ALL = []


def house(x, z, w, h, yaw, col, floors, label=""):
    ALL.append((x, z, w, h, yaw))
    c = corners(x, z, w, h, yaw)
    s = 0.5 + floors * 0.45                      # a short shadow tells the height
    d.polygon([P(a + s, b + s) for a, b in c], fill=tuple(int(v * .55) for v in GRASS))
    d.polygon([P(*q) for q in c], fill=col, outline=INK, width=3)
    if label:
        text(x, z, label, 24, (250, 246, 236))


def text(x, z, s, size, col=INK, bold=True, box=False):
    f = font(size, bold)
    px, py = P(x, z)
    l, t, r, b = d.textbbox((px, py), s, font=f, anchor="mm")
    if box:
        d.rectangle([l - 7, t - 5, r + 7, b + 5], fill=(238, 234, 222), outline=INK, width=2)
    d.text((px, py), s, font=f, fill=col, anchor="mm")


def area(x0, z0, x1, z1, col):
    a, b = P(x0, z0), P(x1, z1)
    d.rounded_rectangle([*a, *b], radius=24, fill=col)


D = json.load(open(os.path.join(ROOT, "data", "rosengard", "district.json"), encoding="utf8"))
# ground
area(-60, -62, 70, 55, PAVE)
area(-215, -190, -80, -105, (140, 140, 112)); area(-212, 60, -88, 182, (150, 146, 130))
area(92, -190, 205, -70, PAVE); area(96, 72, 208, 182, (150, 146, 130))
area(-70, 78, 72, 182, (112, 124, 84)); area(-212, -80, -84, 30, (140, 142, 112))
# roads: the ring goes out to the edges, four ways in
NEW = [([(-228, -98), (-160, -92), (-96, -94), (-40, -39)], 7), ([(-228, 50), (-150, 46), (-90, 38), (-43.6, 12)], 7), ([(41.5, -12), (90, -38), (150, -56), (218, -58)], 9),
       ([(34, -7.5), (78, 22), (128, 54), (218, 62)], 7), ([(-14, 35), (-22, 70), (-18, 120), (-28, 193)], 9), ([(-2, -43), (6, -90), (0, -140), (10, -203)], 9),
       ([(-160, -92), (-150, -20), (-150, 46), (-140, 110), (-96, 150), (-18, 130)], 6.5), ([(150, -56), (150, 0), (128, 54), (110, 110), (60, 150), (-18, 130)], 6.5), ([(6, -90), (60, -118), (110, -120), (150, -56)], 6.5), ([(6, -90), (-50, -130), (-110, -150), (-160, -92)], 6.5)]
OLD = [(r["points"], r["width"]) for r in D["roads"]]
for p, w in NEW + OLD:
    line(p, w + 4.4, (196, 192, 184), p in [q for q, _ in NEW])
for p, w in NEW + OLD:
    line(p, w, ROAD, p in [q for q, _ in NEW])
for p, w in NEW:
    q = smooth(p, 30)
    for a in range(0, len(q) - 2, 6):
        d.line([P(*q[a]), P(*q[a + 2])], fill=DASH, width=3)
# footpaths, the shortcuts that cars cannot take
for p in ([(-24, -78), (5, -74), (40, -62)], [(-60, 78), (-36, 110), (-60, 170)], [(72, 84), (40, 110), (20, 170)], [(-84, -10), (-60, -24), (-27, -24)], [(-120, 60), (-92, 80), (-60, 90)], [(70, -70), (40, -62), (23, -40)], [(100, 100), (86, 84), (60, 50)], [(-100, -110), (-70, -82), (-40, -60)]):
    line(p, 2.6, (200, 188, 160))
# today's block
for b in D["minimap"]["blocks"]:
    house(*b["center"], *b["size"], b["yaw"], NOW, 5)
s = D["minimap"]["safehouse"]
house(*s["center"], *s["size"], s["yaw"], SPEC, 2)
# slabs: long, 5 to 8 storeys, always with a gap to walk or look through
for x, z, w, h, yaw, f in [(-195, -150, 12, 62, 0, 8), (-128, -172, 58, 12, 0, 6), (-190, -50, 12, 54, 0, 8), (-112, -58, 44, 12, 8, 5), (-186, 16, 48, 12, 0, 6), (-112, 0, 12, 46, 0, 8),
                           (-196, 100, 12, 64, 0, 8), (-160, 172, 54, 12, 0, 6), (-110, 82, 40, 12, -24, 5), (186, 96, 12, 56, 0, 8), (166, 168, 64, 12, 0, 6), (136, 92, 12, 40, 0, 5), (66, 62, 44, 11, 26, 6),
                           (102, 11, 12, 28, 0, 8), (125, 16, 22, 12, 0, 5), (60, -80, 46, 12, 14, 6), (-30, -92, 30, 12, 0, 6), (-76, 60, 12, 36, 20, 6)]:
    house(x, z, w, h, yaw, SLAB, f, str(f))
for x, z in ((-206, -20), (186, -20), (190, 20), (-60, -176)):
    house(x, z, 17, 17, 0, TOWER, 14, "14")
for x, z, w, h, yaw in ((-92, -18, 18, 9, 0), (-200, 168, 14, 10, 0), (98, 84, 14, 9, 0), (-84, 118, 18, 9, -24)):
    house(x, z, w, h, yaw, LOW, 1)
# special places
PLACES = [(-15, 12.5, "1", "Panncentralen (built)", "safehouse; the chimney is the landmark"), (-14, -14, "2", "Vesuvio and Centrum (built)", "first front, kiosk, solarium, bank"),
          (164, -150, "3", "Simhallen, the closed baths", "big grow site in the empty pool"), (102, -86, "4", "Parking deck", "car stash, meets, way over the roofs"),
          (-160, -146, "5", "Svartverkstaden, car workshop", "plate swap, repaint, garage rows"), (-48, 102, "6", "Elefantparken", "the elephant slide; dead drops, chases on foot"),
          (-172, -4, "7", "Föreningen, the club hall", "weddings, rumours, men who play cards"), (60, 108, "8", "Fritidsgården, the youth club", "runners to hire, Mopedgänget outside"),
          (-171, 92, "9", "The eastern bazaar", "stalls under tarps, Sunday market"), (150, 130, "10", "The Kvist yard", "rivals' turf, scrap and dogs"),
          (5, -74, "11", "Underpass and bus stop", "way in from the north; ambush place"), (112, -156, "12", "Skolan, the closed school", "gym hall, long corridors, late game lab"),
          (-168, 130, "13", "Tvättstugan", "booking board, neighbours, police laundry"), (-103, 162, "14", "Allotments and sheds", "small outdoor stash spots"),
          (53, 27, "15", "Vårdcentralen, the clinic", "patch up after a fight, sick notes")]
B = {"3": (46, 30, 0), "4": (28, 22, 0), "5": (40, 12, 0), "7": (24, 16, 0), "8": (22, 16, -10), "9": (30, 20, 0), "10": (34, 26, 0), "12": (30, 40, 0), "13": (12, 9, 0), "15": (18, 11, -20)}
for x, z, n, *_ in PLACES:
    if n in B:
        w, h, y = B[n]
        house(x, z, w, h, y, SPEC, 2)
d.ellipse([*P(-68, 88), *P(-28, 116)], fill=(196, 178, 132), outline=INK, width=3)
for k in range(8):
    house(-112 + 6 * (k % 4), 172 + 7 * (k // 4), 4, 3, 0, LOW, 1)
for x in range(-184, -150, 8):                  # garage row by the workshop
    house(x, -124, 7, 6, 0, LOW, 1)
# sight lines to the chimney
for a in ((218, -58), (-228, 50), (-28, 193)):
    q = [(a[0] + (-15 - a[0]) * t / 60, a[1] + (12.5 - a[1]) * t / 60) for t in range(61)]
    for i in range(0, 60, 3):
        d.line([P(*q[i]), P(*q[i + 1])], fill=(246, 214, 120), width=3)
# building stages
for r, t, c in (((-50, -50, 47, 47), "NOW 95 x 95", (250, 250, 240)), ((-105, -105, 105, 105), "STAGE 1: 210 x 210", (250, 220, 120)), ((X0 + 3, Z0 + 3, X1 - 3, Z1 - 3), "STAGE 2: 450 x 400", (240, 150, 90))):
    a, b = P(r[0], r[1]), P(r[2], r[3])
    d.rectangle([*a, *b], outline=c, width=6)
    d.rectangle([a[0], a[1], a[0] + 17 * len(t), a[1] + 38], fill=c)
    d.text((a[0] + 10, a[1] + 5), t, font=font(26, True), fill=INK)
for x, z, n, *_ in PLACES:
    px, py = P(x, z)
    d.ellipse([px - 27, py - 27, px + 27, py + 27], fill=(250, 238, 200), outline=INK, width=4)
    d.text((px, py), n, font=font(28, True), fill=INK, anchor="mm")
for x, z, s in ((190, -66, "to Kvarntorget"), (-198, 42, "to Frihamnen"), (40, -196, "to the motorway"), (14, 186, "to the hospital")):
    text(x, z, s, 22, box=True)
# nothing new may stand on a road or in another house
for i, a in enumerate(ALL):
    if a[4:] and max(abs(a[0]), abs(a[1])) < 47:
        continue
    def inside(q, b, m=0):
        t = math.radians(b[4]); dx, dz = q[0] - b[0], q[1] - b[1]
        return abs(dx * math.cos(t) - dz * math.sin(t)) < b[2] / 2 + m and abs(dx * math.sin(t) + dz * math.cos(t)) < b[3] / 2 + m
    for p, w in NEW + OLD:
        if any(inside(q, a, w / 2 + 1) for q in smooth(p, 40)):
            print("on a road:", a)
    for b in ALL[:i]:
        if any(inside(q, b) for q in corners(*a)) or any(inside(q, a) for q in corners(*b)):
            print("overlap:", a, b)
# legend
x, y = W + 36, 40
d.text((x, y), "ROSENGÅRD", font=font(58, True), fill=INK); y += 72
d.text((x, y), "layout idea, 1 December 2026 (a proposal)", font=font(25), fill=INK); y += 62
for x_, z_, n, t, s in PLACES:
    d.ellipse([x, y, x + 46, y + 46], fill=(250, 238, 200), outline=INK, width=3)
    d.text((x + 23, y + 23), n, font=font(24, True), fill=INK, anchor="mm")
    d.text((x + 62, y - 3), t, font=font(27, True), fill=INK)
    d.text((x + 62, y + 28), s, font=font(22), fill=(70, 64, 62)); y += 76
y += 20
for c, t in ((NOW, "built today"), (SPEC, "special building"), (SLAB, "slab block, number = storeys"), (TOWER, "tower, 14 storeys"), (LOW, "garages, sheds, small shops"), (ROAD, "road"), (PAVE, "paving and squares"), (GRASS, "grass and trees"), ((200, 188, 160), "footpath: no cars, good for chases"), ((246, 214, 120), "sight line to the chimney (dashed)")):
    d.rectangle([x, y, x + 46, y + 30], fill=c, outline=INK, width=2)
    d.text((x + 62, y), t, font=font(24), fill=INK); y += 42
y += 26
d.line([x, y, x + 50 * K, y], fill=INK, width=6); d.text((x + 50 * K + 16, y - 14), "50 m", font=font(24, True), fill=INK)
im = im.resize((im.width * 3 // 4, im.height * 3 // 4), Image.LANCZOS)
im.save(OUT, optimize=True)
print("saved", OUT, im.size)
