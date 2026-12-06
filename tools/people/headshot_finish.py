"""Second half of hero_headshots.py: puts each raw render on the backdrop, downscales it to 256 x 256 and writes the
contact sheet. python art_src/people/headshot_finish.py [ids]   (no ids: every raw render there is)

Backdrop: the art bible's Slush Grey-Blue (#7E8A96) darkened to a muted vertical gradient with a soft vignette,
the same for every person so the phone card reads as one set."""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "source_art", "heroes", "headshots_raw")
OUT = os.path.join(ROOT, "assets", "ui", "headshots")
SHEET = os.path.join(ROOT, "docs", "concept_art", "headshots.png")
SIZE = 256
TOP, BOTTOM = (0x5E, 0x67, 0x71), (0x2C, 0x31, 0x38)   # Slush Grey-Blue, muted and darkened downwards


def backdrop(n):
    g = Image.new("RGB", (n, n))
    px = g.load()
    for y in range(n):
        t = y / (n - 1)
        row = tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3))
        for x in range(n):
            px[x, y] = row
    # soft vignette and a faint light behind the head
    v = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(v)
    d.ellipse((n * 0.12, n * 0.02, n * 0.88, n * 0.78), fill=60)
    v = v.filter(ImageFilter.GaussianBlur(n * 0.12))
    g = Image.composite(Image.new("RGB", (n, n), (0x8A, 0x94, 0x9E)), g, v)
    edge = Image.new("L", (n, n), 0)
    ImageDraw.Draw(edge).rectangle((0, 0, n, n), outline=110, width=int(n * 0.06))
    edge = edge.filter(ImageFilter.GaussianBlur(n * 0.08))
    return Image.composite(Image.new("RGB", (n, n), (0x16, 0x19, 0x1D)), g, edge)


def finish(pid):
    raw = Image.open(os.path.join(RAW, pid + ".png")).convert("RGBA")
    bg = backdrop(raw.width).convert("RGBA")
    bg.alpha_composite(raw)
    out = bg.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True)
    out.save(os.path.join(OUT, pid + ".png"))
    return out


def sheet():
    ids = sorted(f[:-4] for f in os.listdir(OUT) if f.endswith(".png"))
    cols = 6
    rows = (len(ids) + cols - 1) // cols
    cell = SIZE + 8
    img = Image.new("RGB", (cols * cell + 8, rows * (cell + 22) + 8), (0x15, 0x18, 0x1C))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    for i, pid in enumerate(ids):
        x, y = 8 + (i % cols) * cell, 8 + (i // cols) * (cell + 22)
        img.paste(Image.open(os.path.join(OUT, pid + ".png")), (x, y))
        d.text((x + 2, y + SIZE + 3), pid, fill=(0xFF, 0x9A, 0x2E), font=font)
    img.save(SHEET)
    print("SHEET", SHEET, len(ids))


if __name__ == "__main__":
    ids = sys.argv[1:] or [f[:-4] for f in os.listdir(RAW) if f.endswith(".png")]
    for pid in ids:
        finish(pid)
        print("HEADSHOT", pid)
    sheet()
