#!/usr/bin/env python3
"""Compone las imágenes del canal a partir de las bases generadas (pasos/imagenes.py canal).

- Fotos de perfil 800x800 PNG: avatar_1..3 (la 3 lleva el emblema «MH»).
- Banners 2048x1152 PNG con «Manhwa History» y una línea corta dentro de la zona segura central 1235x338.
Uso: python pasos/canal_imagenes.py <carpeta_con_bases> <carpeta_salida>
"""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ent = sys.argv[1]
sal = sys.argv[2] if len(sys.argv) > 2 else f"{ent}/salida"
os.makedirs(sal, exist_ok=True)
FUENTE = "fuentes/LuckiestGuy-Regular.ttf"


def base(n):
    c = glob.glob(f"{ent}/**/{n}_base.png", recursive=True)
    return Image.open(c[0]).convert("RGB") if c else None


def cubrir(im, W, H):
    r = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def texto_centrado(d, txt, tam, y, borde, ancho_max):
    f = ImageFont.truetype(FUENTE, tam)
    while d.textlength(txt, font=f) > ancho_max:
        tam -= 4
        f = ImageFont.truetype(FUENTE, tam)
    w = d.textlength(txt, font=f)
    W = d.im.size[0]
    d.text(((W - w) / 2, y), txt, font=f, fill="white", stroke_width=borde, stroke_fill="black")
    return tam


hechos = []
for i in (1, 2, 3):
    im = base(f"avatar_{i}")
    if im is None:
        continue
    im = cubrir(im, 800, 800)
    if i == 3:  # emblema MH sobre el libro
        capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
        dc = ImageDraw.Draw(capa)
        dc.ellipse((90, 90, 710, 710), fill=(10, 16, 40, 120), outline=(255, 214, 140, 255), width=10)
        im = Image.alpha_composite(im.convert("RGBA"), capa).convert("RGB")
        d = ImageDraw.Draw(im)
        f = ImageFont.truetype(FUENTE, 330)
        w = d.textlength("MH", font=f)
        d.text(((800 - w) / 2, 215), "MH", font=f, fill="white", stroke_width=14, stroke_fill="black")
    p = f"{sal}/perfil_{i}_800x800.png"
    im.save(p)
    hechos.append(p)

W, H = 2048, 1152
SW, SH = 1235, 338
for i in (1, 2):
    im = base(f"banner_{i}")
    if im is None:
        continue
    im = cubrir(im, W, H)
    # oscurece un poco la franja central para que el texto se lea en cualquier fondo
    x0, y0 = (W - SW) // 2, (H - SH) // 2
    # sombreado suave (degradado) detrás del texto para que se lea en cualquier fondo
    mascara = Image.new("L", (W, H), 0)
    dm = ImageDraw.Draw(mascara)
    for yy in range(H):
        dist = abs(yy - H / 2) / (SH / 2 + 120)
        dm.line([(0, yy), (W, yy)], fill=int(110 * max(0.0, 1 - dist ** 2)))
    im = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, mascara)
    d = ImageDraw.Draw(im)
    texto_centrado(d, "MANHWA HISTORY", 150, y0 + 50, 11, SW - 60)
    texto_centrado(d, "HISTORIAS ORIGINALES ESTILO MANHWA", 52, y0 + 230, 6, SW - 120)
    p = f"{sal}/banner_{i}_2048x1152.png"
    im.save(p)
    hechos.append(p)
print("\n".join(hechos))
