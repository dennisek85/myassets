"""After build_icons.py: an ink line round each 256 px render, a little more light, 128 px. python art_src/ui/finish_icons.py"""
import glob, os
from PIL import Image, ImageFilter, ImageEnhance

for f in glob.glob(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "ui", "icons", "*_256.png")):
    im = Image.open(f).convert("RGBA")
    a = im.getchannel("A")
    ring = a.filter(ImageFilter.MaxFilter(9))
    ink = Image.new("RGBA", im.size, (14, 14, 16, 255))
    ink.putalpha(ring)
    rgb = ImageEnhance.Brightness(im).enhance(1.25)
    rgb = ImageEnhance.Color(rgb).enhance(1.15)
    ink.alpha_composite(rgb)
    ink.resize((128, 128), Image.LANCZOS).save(f.replace("_256.png", ".png"))
    os.remove(f)
