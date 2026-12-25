#!/usr/bin/env python3
"""Versión libro: amplía cada capítulo del guion a prosa de novela (unas 2.800 palabras por capítulo).
Guarda historias/<historia>/libro/NN.md y libro.md (completo). Reanuda: no rehace capítulos ya escritos.
Uso: python pasos/libro.py <historia> [palabras_por_capitulo]
"""
import json, os, sys, glob, re
sys.path.insert(0, os.path.dirname(__file__))
from gemini import Gemini

SISTEMA = """Eres novelista. Escribes novela romántica y dramática en primera persona, en español neutro, natural y cuidado,
comprensible en España y Latinoamérica. Nada de modismos ni vulgarismos de un país concreto (tío, hostia, vale, guay, coger,
piso, móvil, ordenador...) y nunca "vosotros"/"os". Nunca uses rayas largas (—): los diálogos van entre comillas «».
Emoción contenida y honesta, sin melodrama; recuerdos sensoriales concretos; diálogos creíbles; sin clichés huecos."""

PROMPT = """BIBLIA DE LA HISTORIA:
{biblia}

RESUMEN DE LO YA CONTADO:
{anteriores}

CAPÍTULO {n}: «{titulo}». Texto del guion (versión corta para vídeo):
<<<
{texto}
>>>

Escribe la VERSIÓN NOVELA de este capítulo, de unas {palabras} palabras (nunca menos de {minimo}: si te quedas corto, desarrolla más escenas y diálogos). Respeta todos los hechos, el orden, los nombres
y las frases clave del guion, pero amplía: más escenas intermedias, diálogos completos, pensamientos de Alei, detalles de
los lugares y del paso del tiempo. No inventes hechos que contradigan la biblia ni personajes importantes nuevos.
Divide el texto en párrafos con líneas en blanco entre ellos.
Devuelve JSON: {{"texto": "..."}}"""

def main():
    hist = sys.argv[1]; pal = int(sys.argv[2]) if len(sys.argv) > 2 else 2800
    hdir = f"historias/{hist}"; ldir = f"{hdir}/libro"; os.makedirs(ldir, exist_ok=True)
    biblia = json.load(open(f"{hdir}/biblia.json", encoding="utf-8"))
    btxt = json.dumps({k: biblia[k] for k in ("titulo", "tema", "narrador", "personajes", "lugares", "capitulos")}, ensure_ascii=False)
    g = Gemini(registro_path=f"{ldir}/registro_gemini.json")
    caps = sorted(glob.glob(f"{hdir}/capitulos/[0-9][0-9].json"))
    prev = []
    for f in caps:
        c = json.load(open(f, encoding="utf-8")); n = c["n"]; out = f"{ldir}/{n:02d}.md"
        if not os.path.exists(out):
            r = g.json(PROMPT.format(biblia=btxt, anteriores="\n".join(prev) or "(es el primero)", n=n, titulo=c["titulo"],
                                     texto=c["texto"], palabras=pal, minimo=pal - 600), sistema=SISTEMA, temperatura=0.85)
            if isinstance(r, list): r = r[0]
            t = r["texto"].replace("—", ",").strip()
            open(out, "w", encoding="utf-8").write(f"## Capítulo {n}. {c['titulo']}\n\n{t}\n")
            print(f"Capítulo {n}: {len(t.split())} palabras")
        prev.append(f"Cap {n}: {c.get('resumen_para_siguiente', '')}")
    partes = [f"# {biblia['titulo']}\n"] + [open(p, encoding="utf-8").read() for p in sorted(glob.glob(f"{ldir}/[0-9][0-9].md"))]
    open(f"{ldir}/libro.md", "w", encoding="utf-8").write("\n".join(partes))
    print("Total:", sum(len(p.split()) for p in partes), "palabras")

if __name__ == "__main__":
    main()
