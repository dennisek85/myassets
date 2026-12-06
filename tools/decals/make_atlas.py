"""Draws the decal and litter atlases (no fonts or downloads: letters are our own strokes).
Run: python art_src/decals/make_atlas.py   Needs Pillow."""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "textures", "estate")
random.seed(41)

from stroke_font import F  # noqa: E402  (the stroke alphabet, shared with make_walls.py)


def write(d, text, box, width, col, wobble=0.0, slant=0.0, gap=0.35):
    x0, y0, x1, y1 = box
    n = len(text)
    cw = (x1 - x0) / (n + gap * (n - 1))
    pts_all = []
    for i, ch in enumerate(text):
        ox = x0 + i * cw * (1 + gap)
        for line in F.get(ch, []):
            pts = []
            for (px, py) in line:
                yy = y0 + py * (y1 - y0) + random.uniform(-1, 1) * wobble
                pts.append((ox + px * cw + (0.5 - py) * slant * cw + random.uniform(-1, 1) * wobble, yy))
            d.line(pts, fill=col, width=width, joint="curve")
            for p in pts:
                r = width / 2
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)
            pts_all += pts
    return pts_all


def cell(x, y, w=1, h=1):
    return Image.new("RGBA", (256 * w, 256 * h), (0, 0, 0, 0)), (x * 256, y * 256)


def paste(atlas, im, at):
    atlas.paste(im, at)


def eat(im, amount, scale=24):
    """Wear holes in the paint so it sits in the wall instead of on it."""
    w, h = im.size
    noise = Image.effect_noise((w // scale * 4, h // scale * 4), 90).resize((w, h), Image.BICUBIC)
    a = im.getchannel("A")
    fine = Image.effect_noise((w, h), 70)
    px_a, px_n, px_f = a.load(), noise.load(), fine.load()
    for yy in range(h):
        for xx in range(w):
            if px_a[xx, yy]:
                k = (px_n[xx, yy] * 0.7 + px_f[xx, yy] * 0.3) / 255.0
                px_a[xx, yy] = int(px_a[xx, yy] * max(0.0, min(1.0, (k - amount) * 6 + 0.5)))
    im.putalpha(a)
    return im


def graffiti(lines, w, fill, outline, width, tag=False):
    im = Image.new("RGBA", (256 * w, 256), (0, 0, 0, 0))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    W, H = im.size
    n = len(lines)
    spots = []
    for k, t in enumerate(lines):
        y0, y1 = H * (0.16 + k * 0.78 / n), H * (0.16 + (k + 0.74) * 0.78 / n)
        state = random.getstate()
        if outline:
            write(ImageDraw.Draw(im), t, (34, y0, W - 34, y1), width + 12, outline, 3, 0.18)
            random.setstate(state)
        write(ImageDraw.Draw(glow), t, (34, y0, W - 34, y1), width + 8, fill[:3] + (70,), 3, 0.18)
        random.setstate(state)
        spots += write(ImageDraw.Draw(im), t, (34, y0, W - 34, y1), width, fill, 3, 0.18)
    out = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)), im)
    d = ImageDraw.Draw(out)
    for p in random.sample(spots, min(len(spots), 7)):          # drips
        ln = random.uniform(12, 60)
        d.line([p, (p[0] + random.uniform(-1, 1), p[1] + ln)], fill=(outline or fill), width=3)
    if tag:
        d.line([(30, H * 0.9), (W - 60, H * 0.84)], fill=fill, width=5)
    return eat(out.filter(ImageFilter.GaussianBlur(0.8)), 0.30)


def poster(title, sub, paper, ink, pic=None):
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    edge = [(44 + random.uniform(-3, 3), 12)] + [(x, 12 + random.uniform(-2, 3)) for x in range(64, 212, 24)] + [(212, 14), (213, 120), (210, 238), (150, 243), (110, 238), (46, 242), (43, 120)]
    d.polygon(edge, fill=paper)
    y = 34
    for t in title:
        write(d, t, (60, y, 196, y + 24), 6, ink)
        y += 40
    if pic == "cat":
        d.ellipse([92, y, 164, y + 62], fill=(60, 52, 46, 255))
        d.polygon([(98, y + 14), (102, y - 14), (120, y + 4)], fill=(60, 52, 46, 255))
        d.polygon([(158, y + 14), (154, y - 14), (136, y + 4)], fill=(60, 52, 46, 255))
        for ex in (114, 142):
            d.ellipse([ex - 5, y + 22, ex + 5, y + 32], fill=(190, 180, 60, 255))
        y += 74
    elif pic == "block":
        d.rectangle([60, y, 196, y + 56], fill=ink)
        y += 70
    for k in range(sub):
        d.line([(62, y + k * 13), (random.randint(150, 194), y + k * 13)], fill=ink[:3] + (150,), width=4)
    if pic == "tear":
        for k in range(8):
            if random.random() < 0.65:
                d.rectangle([48 + k * 20, 206, 64 + k * 20, 246], fill=(0, 0, 0, 0))
    # damp and dirt
    st = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(st)
    for _ in range(9):
        x, yy, r = random.uniform(30, 220), random.uniform(10, 240), random.uniform(10, 46)
        ds.ellipse([x - r, yy - r, x + r, yy + r * 1.6], fill=(40, 34, 24, 34))
    st = st.filter(ImageFilter.GaussianBlur(10))
    a = im.getchannel("A")
    im = Image.alpha_composite(im, st)
    im.putalpha(a)
    return eat(im, 0.20)


atlas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
paste(atlas, graffiti(["SLASK"], 2, (176, 60, 40, 255), (16, 16, 18, 255), 26), (0, 0))
paste(atlas, graffiti(["ROSENGÅRD", "4EVER"], 2, (196, 192, 180, 255), None, 13, True), (512, 0))
paste(atlas, graffiti(["KVIST BRÖDERNA", "ÄR FEGA"], 2, (30, 34, 42, 255), None, 11), (0, 256))
paste(atlas, graffiti(["ZORAN"], 1, (52, 84, 128, 255), None, 10, True), (512, 256))
paste(atlas, graffiti(["Q3"], 1, (150, 138, 40, 255), (20, 20, 20, 255), 18), (768, 256))
paste(atlas, poster(["LOPPIS", "LÖRDAG"], 4, (206, 190, 96, 255), (40, 30, 24, 255), "block"), (0, 512))
paste(atlas, poster(["KATT", "BORTA"], 3, (214, 210, 200, 255), (46, 40, 38, 255), "cat"), (256, 512))
paste(atlas, poster(["DANS", "FOLKETS", "HUS"], 3, (160, 70, 52, 255), (232, 220, 190, 255)), (512, 512))
paste(atlas, poster(["RUM ATT", "HYRA"], 4, (208, 214, 206, 255), (44, 54, 66, 255), "tear"), (768, 512))
# leak, rust, torn remains, stickers
for k, col in enumerate(((14, 14, 13), (96, 44, 16))):
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(26):
        x = random.gauss(128, 34 if k == 0 else 22)
        ln, w = random.uniform(50, 235), random.uniform(2, 13)
        d.polygon([(x - w, 4), (x + w, 4), (x + w * 0.3, ln), (x - w * 0.3, ln)], fill=col + (random.randint(26, 74),))
    d.ellipse([96, -14, 160, 26], fill=col + (150,))
    im = im.filter(ImageFilter.GaussianBlur(3))
    g = Image.linear_gradient("L").rotate(180).resize((256, 256))
    im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", (256, 256), 0), g.point(lambda v: min(255, int(v * 1.3)))))
    paste(atlas, im, (k * 256, 768))
im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
for _ in range(16):
    x, y, w, h = random.uniform(20, 180), random.uniform(20, 190), random.uniform(20, 70), random.uniform(16, 60)
    c = random.choice(((188, 184, 172), (150, 146, 134), (120, 60, 50), (84, 96, 112)))
    d.polygon([(x + random.uniform(-8, 8), y), (x + w, y + random.uniform(-8, 8)), (x + w + random.uniform(-9, 9), y + h), (x, y + h + random.uniform(-9, 9))], fill=c + (235,))
paste(atlas, eat(im, 0.36, 14), (512, 768))
im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
for _ in range(9):
    x, y, r = random.uniform(40, 216), random.uniform(40, 216), random.uniform(12, 24)
    c = random.choice(((220, 216, 204), (180, 50, 40), (40, 70, 120), (200, 170, 50), (36, 36, 38)))
    (d.ellipse if random.random() < 0.6 else d.rectangle)([x - r, y - r, x + r, y + r], fill=c + (240,))
    d.line([(x - r * .5, y), (x + r * .5, y)], fill=(20, 20, 20, 200), width=3)
paste(atlas, eat(im, 0.24), (768, 768))
# Colour under transparent pixels, so mipmaps do not darken the edges
bg = atlas.filter(ImageFilter.GaussianBlur(12))
solid = Image.composite(atlas.convert("RGB"), bg.convert("RGB"), atlas.getchannel("A").point(lambda v: 255 if v > 8 else 0))
solid.putalpha(atlas.getchannel("A"))
solid.save(os.path.join(OUT, "wall_decals.png"))

# --- Litter: 4 x 2 cells of 128
lit = Image.new("RGBA", (512, 256), (0, 0, 0, 0))


def leaf(col, vein):
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(64 + math.sin(a) * (20 + 14 * abs(math.sin(a * 2.5))) * (1 if a < math.pi else 1), 64 - math.cos(a) * 52) for a in [i * math.pi / 18 for i in range(36)]]
    d.polygon([(x + random.uniform(-3, 3), y + random.uniform(-3, 3)) for x, y in pts], fill=col)
    d.line([(64, 14), (64, 122)], fill=vein, width=4)
    for k in (-1, 1):
        for y in (40, 60, 80):
            d.line([(64, y + 10), (64 + k * 22, y - 6)], fill=vein, width=2)
    return im


for i, (c, v) in enumerate((((120, 62, 22, 255), (70, 34, 12, 255)), ((150, 104, 34, 255), (92, 60, 20, 255)), ((78, 50, 28, 255), (46, 28, 16, 255)))):
    lit.paste(leaf(c, v), (i * 128, 0))
im = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(im)          # newspaper page
d.polygon([(14, 20), (70, 12), (116, 26), (110, 108), (58, 116), (16, 104)], fill=(186, 180, 166, 255))
for y in range(34, 100, 9):
    d.line([(26, y), (60, y - 2)], fill=(90, 88, 84, 255), width=3); d.line([(68, y - 2), (104, y + 1)], fill=(96, 94, 90, 255), width=3)
d.rectangle([70, 64, 104, 90], fill=(104, 102, 100, 255)); lit.paste(im, (384, 0))
im = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(im)          # queue ticket / receipt
d.polygon([(48, 8), (80, 12), (84, 116), (46, 120)], fill=(206, 202, 192, 255)); write(d, "47", (54, 26, 76, 52), 5, (40, 40, 40, 255))
for y in range(66, 108, 9):
    d.line([(54, y), (76, y)], fill=(120, 118, 112, 255), width=3)
lit.paste(im, (0, 128))
im = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(im)          # crushed pizza box
d.polygon([(8, 16), (116, 8), (122, 110), (14, 120)], fill=(168, 132, 88, 255)); d.ellipse([36, 34, 92, 92], outline=(150, 44, 30, 255), width=7)
d.ellipse([60, 70, 84, 88], fill=(120, 84, 44, 255)); lit.paste(im, (128, 128))
im = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(im)          # flat can
d.rounded_rectangle([40, 16, 88, 112], 12, fill=(96, 110, 124, 255)); d.rectangle([40, 44, 88, 78], fill=(150, 40, 34, 255)); d.line([(46, 60), (84, 66)], fill=(60, 66, 74, 255), width=5)
lit.paste(im, (256, 128))
im = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(im)          # plastic bag
d.polygon([(22, 40), (44, 14), (62, 36), (88, 12), (110, 44), (104, 106), (66, 118), (26, 102)], fill=(170, 176, 182, 225)); d.line([(40, 50), (60, 96)], fill=(120, 126, 134, 225), width=4); d.line([(84, 44), (78, 100)], fill=(130, 136, 142, 225), width=4)
lit.paste(im, (384, 128))
bg = lit.filter(ImageFilter.GaussianBlur(8)).convert("RGB")
s2 = Image.composite(lit.convert("RGB"), bg, lit.getchannel("A").point(lambda v: 255 if v > 8 else 0)); s2.putalpha(lit.getchannel("A"))
s2.save(os.path.join(OUT, "litter.png"))
print("atlases written")
