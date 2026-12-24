#!/usr/bin/env python3
"""Avatar (800x800) y banner de YouTube (2560x1440, zona segura central 1546x423) del canal."""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
t = sys.argv[1]
sal = f"{t}/salida"
os.makedirs(sal, exist_ok=True)
def buscar(n):
    c = glob.glob(f"{t}/medios/**/{n}_base.png", recursive=True)
    return c[0] if c else None
a = buscar("avatar")
if a:
    Image.open(a).convert("RGB").resize((800, 800), Image.LANCZOS).save(f"{sal}/canal_avatar_800.png")
b = buscar("banner")
if b:
    im = Image.open(b).convert("RGB")
    W, H = 2560, 1440
    r = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("fuentes/LuckiestGuy-Regular.ttf", 150)
    txt = "MANHWA HISTORY"
    w = d.textlength(txt, font=f)
    x, y = (W - w) / 2, H / 2 - 95
    d.text((x, y), txt, font=f, fill="white", stroke_width=12, stroke_fill="black")
    f2 = ImageFont.truetype("fuentes/LuckiestGuy-Regular.ttf", 58)
    s = "HISTORIAS QUE SE QUEDAN CONTIGO"
    w2 = d.textlength(s, font=f2)
    d.text(((W - w2) / 2, H / 2 + 70), s, font=f2, fill="white", stroke_width=6, stroke_fill="black")
    im.save(f"{sal}/canal_banner_2560x1440.png")
print("canal listo")
