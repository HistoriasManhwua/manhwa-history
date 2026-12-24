#!/usr/bin/env python3
"""Descarga una pista melancólica con licencia comercial clara (Kevin MacLeod, incompetech.com, CC BY 4.0).

Uso: python herramientas/musica.py  -> imprime la ruta de la pista (o nada si no hay ninguna)
Exige atribución en la descripción del vídeo; el texto de crédito queda en musica/CREDITO.txt.
"""
import os, sys, urllib.request
CANDIDATAS = ["Heartbreaking", "Sad Trio", "Lost Frontier", "Despair and Triumph", "Dark Times", "Long Note Three"]
os.makedirs("musica", exist_ok=True)
for t in CANDIDATAS:
    url = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.request.quote(t) + ".mp3"
    dst = f"musica/{t.replace(' ', '_')}.mp3"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=60).read()
        if len(data) < 200000:
            continue
        open(dst, "wb").write(data)
        open("musica/CREDITO.txt", "w", encoding="utf-8").write(
            f'"{t}" Kevin MacLeod (incompetech.com)\n'
            "Licensed under Creative Commons: By Attribution 4.0 License\n"
            "http://creativecommons.org/licenses/by/4.0/\n")
        print(dst)
        sys.exit(0)
    except Exception as e:
        print(f"{t}: {e!r}"[:200], file=sys.stderr)
