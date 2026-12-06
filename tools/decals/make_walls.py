"""Adds the big wall art to the decal atlas: throw-ups, a pigeon king, poster walls, soot, damp, rust and peeling paint.
python art_src/decals/make_walls.py [out.png]     (run make_atlas.py first; its 1024 px sheet becomes the upper left quarter)
Cells are 256 px; WallDecals.REGIONS counts in them (2048 px = 8 cells)."""
import math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(os.path.dirname(HERE)), "assets", "textures", "estate", "wall_decals.png")
OUT = sys.argv[1] if len(sys.argv) > 1 else TEX
sys.path.insert(0, HERE)
from stroke_font import F  # noqa: E402
R = random.Random(9)
S = 2                                   # drawn at twice the size
C = 256 * S
old = Image.open(TEX).convert("RGBA")
if old.size != (1024, 1024):
    old = old.crop((0, 0, 1024, 1024))
sheet = Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
sheet.paste(old, (0, 0))


def noise(w, h, cell, seed):
    r = np.random.RandomState(seed)
    a = Image.fromarray((r.rand(max(2, h // cell), max(2, w // cell)) * 255).astype(np.uint8))
    return np.asarray(a.resize((w, h), Image.BICUBIC)).astype(float) / 255


def put(im, x, y, worn=0.35, seed=1):
    """Weathers a drawing and puts it at cell x, y."""
    w, h = im.size
    a = np.asarray(im).astype(float)
    n = noise(w, h, 14, seed) * .55 + noise(w, h, 44, seed + 1) * .45
    gone = np.clip((n - (1 - worn * .75)) / .06, 0, 1)
    fine = np.clip((noise(w, h, 5, seed + 2) - .86) / .05, 0, 1) * .8
    a[..., 3] *= (1 - gone) * (1 - fine)
    a[..., :3] *= (.86 + .22 * noise(w, h, 60, seed + 3))[..., None]
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").resize((w // S, h // S), Image.LANCZOS)
    sheet.paste(out, (x * 256, y * 256))


def strokes(text, w, h, pad, jitter):
    n = len(text)
    cw = (w - 2 * pad) / n
    out = []
    for i, ch in enumerate(text):
        k, dy = R.uniform(.92, 1.12), R.uniform(-jitter, jitter) * h
        sl = R.uniform(-.06, .06)
        for line in F.get(ch, []):
            out.append([(pad + cw * (i + .12 + .76 * (px + sl * (1 - py))), h / 2 + dy + (py - .5) * (h - 2 * pad) * k) for px, py in line])
    return out


def paint(d, lines, width, col, off=(0, 0)):
    for l in lines:
        p = [(x + off[0], y + off[1]) for x, y in l]
        d.line(p, fill=col, width=int(width), joint="curve")
        for x, y in p:
            d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=col)


def throwup(text, cells, fill, fill2, line, halo, width=.30, seed=1):
    """Fat bubble letters: halo, black line, two-tone fill, highlights, drips."""
    w, h = cells[0] * C, cells[1] * C
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = int(h * .22)
    L = strokes(text, w, h, pad, .04)
    b = h * width * .62
    paint(d, L, b + h * .17, halo + (235,))
    paint(d, L, b + h * .085, line + (255,), (h * .012, h * .02))
    paint(d, L, b, fill + (255,))
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = ImageDraw.Draw(grad)
    paint(g, L, b * .98, fill2 + (255,))
    m = Image.fromarray((np.clip((np.arange(h)[:, None] / h - .42) * 4 + noise(w, h, 40, seed) * .6, 0, 1) * 255).astype(np.uint8) * np.ones((1, w), np.uint8))
    im.paste(grad, (0, 0), Image.fromarray(np.minimum(np.asarray(m), np.asarray(grad)[..., 3])))
    d = ImageDraw.Draw(im)
    paint(d, L, b * .16, (255, 250, 235, 210), (-b * .2, -b * .2))
    paint(d, [l for l in L if R.random() < .5], b * .05, line + (255,), (b * .12, b * .16))
    for _ in range(int(5 * cells[0])):
        x, y = R.choice(R.choice(L))
        l = R.uniform(.08, .26) * h
        d.line([(x, y), (x + R.uniform(-3, 3), min(h - 4, y + l))], fill=R.choice((fill, line)) + (230,), width=int(R.uniform(3, 8)))
    return im


put(throwup("SVEA", (4, 2), (236, 120, 160), (150, 50, 120), (20, 16, 24), (240, 232, 214), .34, 3), 4, 0, .30, 11)
put(throwup("NOLL KR", (4, 2), (90, 190, 200), (30, 80, 150), (14, 16, 26), (236, 214, 120), .28, 4), 4, 2, .34, 12)
put(throwup("VI BOR HÄR", (4, 1), (238, 226, 190), (196, 150, 90), (30, 20, 18), (150, 30, 26), .26, 5), 0, 4, .38, 13)
put(throwup("KUNG", (2, 1), (120, 200, 90), (30, 110, 60), (14, 20, 14), (240, 236, 220), .34, 6), 4, 4, .36, 14)
put(throwup("ALLA", (2, 1), (250, 190, 40), (220, 90, 30), (24, 14, 10), (60, 60, 70), .36, 7), 6, 4, .36, 15)


def pigeon():
    """The king of the block."""
    w, h = 2 * C, 3 * C
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    K = (18, 18, 24, 255)
    e = lambda x0, y0, x1, y1, f, o=0: d.ellipse([x0 * w, y0 * h, x1 * w, y1 * h], fill=f, outline=K if o else None, width=int(.03 * w))
    e(.10, .36, .92, .90, (118, 128, 150, 255), 1)
    d.polygon([(.12 * w, .66 * h), (.0 * w + 8, .95 * h), (.34 * w, .86 * h)], fill=(84, 92, 116, 255), outline=K, width=int(.025 * w))
    e(.30, .46, .86, .84, (92, 102, 130, 255), 1)
    for k in range(3):
        d.arc([.34 * w, (.52 + .07 * k) * h, .84 * w, (.74 + .05 * k) * h], 20, 160, fill=K, width=int(.02 * w))
    e(.40, .18, .88, .50, (70, 130, 110, 255), 1)
    e(.44, .34, .84, .52, (140, 80, 150, 255))
    e(.60, .25, .78, .35, (246, 240, 220, 255), 1); e(.66, .28, .73, .325, K)
    d.line([(.58 * w, .255 * h), (.80 * w, .275 * h)], fill=K, width=int(.04 * w))
    d.polygon([(.85 * w, .31 * h), (.99 * w, .36 * h), (.85 * w, .385 * h)], fill=(240, 170, 50, 255), outline=K, width=int(.02 * w))
    d.polygon([(.42 * w, .20 * h), (.40 * w, .05 * h), (.53 * w, .13 * h), (.63 * w, .03 * h), (.72 * w, .13 * h), (.86 * w, .06 * h), (.84 * w, .20 * h)], fill=(250, 200, 50, 255), outline=K, width=int(.03 * w))
    for x in (.46, .62, .78):
        e(x - .03, .155, x + .03, .185, (210, 40, 40, 255))
    for x in (.42, .62):
        d.line([(x * w, .88 * h), (x * w, .97 * h)], fill=(220, 120, 60, 255), width=int(.04 * w))
        d.line([((x - .08) * w, .975 * h), ((x + .1) * w, .975 * h)], fill=(220, 120, 60, 255), width=int(.035 * w))
    return im


put(pigeon(), 0, 5, .26, 21)


def posters():
    """A wall of posters on top of each other, torn and wet."""
    w, h = 3 * C, 2 * C
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cols = [(196, 60, 50), (222, 196, 90), (60, 96, 140), (226, 220, 204), (70, 120, 90), (40, 40, 48), (210, 130, 60), (180, 190, 186)]
    words = ["LOPPIS", "DANS", "REA", "TAXI", "BINGO", "HYRA", "SÖKES", "NATT", "JOBB", "FEST"]
    for k in range(26):
        pw, ph = R.uniform(.16, .26) * w, R.uniform(.34, .52) * h
        p = Image.new("RGBA", (int(pw), int(ph)), R.choice(cols) + (255,))
        d = ImageDraw.Draw(p)
        ink = (26, 22, 22, 255) if sum(p.getpixel((2, 2))[:3]) > 330 else (236, 226, 200, 255)
        t = R.choice(words)
        for i, ch in enumerate(t):
            cw = pw * .84 / len(t)
            for l in F.get(ch, []):
                d.line([(pw * .08 + cw * (i + .1 + .8 * x), ph * .10 + y * ph * .22) for x, y in l], fill=ink, width=int(ph * .03), joint="curve")
        for j in range(R.randrange(2, 5)):
            y = ph * (.48 + .1 * j)
            d.line([(pw * .1, y), (pw * R.uniform(.5, .9), y)], fill=ink, width=max(2, int(ph * .02)))
        if R.random() < .4:
            d.ellipse([pw * .25, ph * .42, pw * .75, ph * .42 + pw * .5], fill=ink)
        if R.random() < .6:         # torn corner
            d.polygon([(pw, 0), (pw, ph * R.uniform(.2, .6)), (pw * R.uniform(.3, .8), 0)], fill=(0, 0, 0, 0))
        p = p.rotate(R.uniform(-7, 7), expand=True, resample=Image.BICUBIC)
        im.alpha_composite(p, (int(R.uniform(0, w - p.width)), int(R.uniform(0, h - p.height))))
    return im


put(posters(), 2, 5, .42, 31)


def grey(w, h, col, alpha):
    im = np.zeros((h, w, 4))
    im[..., :3] = col
    im[..., 3] = np.clip(alpha, 0, 1) * 255
    return Image.fromarray(im.astype(np.uint8), "RGBA")


w, h = 3 * C, 2 * C                    # soot above a window
Y, X = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
n = noise(w, h, 60, 51) * .6 + noise(w, h, 18, 52) * .4
put(grey(w, h, (12, 10, 9), (1 - np.abs(X - .5) * 2 / (.35 + .6 * (1 - Y))) * Y ** .7 * 1.7 * (.55 + .7 * n)), 5, 5, .0, 41)
Y, X = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
edge = np.clip(1.15 - 2.3 * np.maximum(np.abs(X - .5), np.abs(Y - .5)), 0, 1)
put(grey(w, 1 * C, (44, 50, 34), (edge * (.2 + n) ** 1.6)[:C] * 1.1), 2, 7, .0, 42)          # moss and damp
run = np.clip(noise(w, 8, 10, 53).repeat(C // 8 + 1, 0)[:C] - .35, 0, 1) * 1.8
put(grey(w, C, (104, 48, 20), run * np.clip(1.1 - np.mgrid[0:C, 0:w][0] / C, 0, 1) * (.5 + .7 * n[:C])), 5, 7, .0, 43)   # rust curtain



sheet.save(OUT)
print("saved", OUT, sheet.size)
