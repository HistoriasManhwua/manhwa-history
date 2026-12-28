#!/usr/bin/env python3
"""Resume tiempos y datos del trabajo en trabajos/<id>/informe.md (sirve también de notas de la release)."""
import glob, json, os, sys

t, run = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
L = []
esc = json.load(open(f"{t}/escenas.json", encoding="utf-8"))
L.append(f"# {esc.get('titulo') or esc['pedido']}\n")
L.append(f"Pedido: `{esc['pedido']}` · Historia: `{esc['historia']}` · Escenas: {len(esc['escenas'])}\n")
m = f"{t}/salida/montaje.json"
if os.path.exists(m):
    d = json.load(open(m))
    L.append(f"- Duración: {d['duracion_s']/60:.2f} min ({d['duracion_s']:.1f} s)")
    L.append(f"- Movimiento: {d['movimiento'].get('clip',0)} escenas animadas con IA, "
             f"{d['movimiento'].get('2.5d',0)} con movimiento 2.5D (profundidad + paralaje + zoom)")
    L.append(f"- Cortos verticales: {d['cortos']}")
tm = json.load(open(f"{t}/tiempos.json", encoding="utf-8"))
r = tm.get("registro", {})
L.append(f"- Voz: {r.get('voz')} (proceso {r.get('segundos_proceso')} s"
         + (f", alineación media {r['alineacion_media']:.0%}" if "alineacion_media" in r else "") + ")")
g = f"{t}/registro_gemini.json"
if os.path.exists(g):
    d = json.load(open(g))
    L.append(f"- Gemini (guion): {d['llamadas']} llamadas, {d['errores_cupo_429']} errores de cupo, "
             f"modelos {d['modelos_usados']}")
segs, disp, pasos = {"fichas": [], "escenas": [], "canal": []}, set(), set()
for f in glob.glob(f"{t}/medios/tiempos_*.json"):
    d = json.load(open(f))
    if d.get("modo") not in segs:
        continue  # p. ej. tiempos_clips_*.json, que se resumen más abajo
    segs[d["modo"]] += list(d["segundos"].values())
    disp.add(d["dispositivo"]); pasos.add(d["pasos"])
for k, v in segs.items():
    if v:
        L.append(f"- Imagen {k}: {len(v)} imágenes, media {sum(v)/len(v):.0f} s por imagen "
                 f"({', '.join(sorted(disp))}, {', '.join(map(str, sorted(pasos)))} pasos)")
k = glob.glob(f"{t}/medios/kaggle_tiempos.json")
if k:
    d = json.load(open(k[0]))
    L.append(f"- Kaggle: {json.dumps(d, ensure_ascii=False)}")
if os.path.exists("musica/CREDITO.txt"):
    L.append("\nMúsica (copiar en la descripción del vídeo):\n\n" + open("musica/CREDITO.txt", encoding="utf-8").read())
# 28/12/2026: bloque listo para pegar en la descripción de YouTube, con el libro de la historia si ya está en Amazon
_hist = esc.get("historia") or ""
try:
    _lib = json.load(open("canal/libro.json", encoding="utf-8")).get(_hist)
except Exception:
    _lib = None
if _lib:
    L.append("\nDescripción para YouTube (copiar y pegar):\n")
    L.append(f"📖 Esta historia también es un libro: «{_lib['titulo']}», de {_lib['autor']}.\n"
             f"Kindle: https://www.amazon.com/dp/{_lib['kindle']}\n"
             f"Tapa blanda: https://www.amazon.com/dp/{_lib['tapa_blanda']}\n"
             f"España: https://www.amazon.es/dp/{_lib['kindle']}\n\n"
             "Las imágenes, la animación y la voz se crean con herramientas de inteligencia artificial a partir de un guion original.")
if run:
    L.append(f"\nEjecución: https://github.com/{os.environ.get('GITHUB_REPOSITORY','')}/actions/runs/{run}")
ped = {}
for f in os.listdir("pedidos"):
    if f.endswith(".json"):
        try:
            d = json.load(open(f"pedidos/{f}"))
            if d.get("id") == esc["pedido"]:
                ped = d
        except Exception:
            pass
modelo = ped.get("modelo_imagen") or "cagliostrolab/animagine-xl-4.0"
L.append(f"\nModelo de imagen: {modelo} (CreativeML Open RAIL++-M), IP-Adapter Plus Face SDXL (Apache 2.0), "
         "Depth Anything V2 Small (Apache 2.0)"
         + (", Wan 2.2 TI2V-5B (Apache 2.0)" if ped.get("motor_imagen") == "kaggle" else "")
         + ". Detalle de licencias en el README.")
for f in sorted(glob.glob(f"{t}/medios/tiempos_clips_*.json")):
    d = json.load(open(f))
    v = [x for k, x in d["segundos"].items() if not k.endswith("_fallo")]
    if v:
        L.append(f"- Animación Wan (GPU {d['parte']}): {len(v)} clips, media {sum(v)/len(v):.0f} s por clip "
                 f"({d['res']}, {d['pasos']} pasos)")
open(f"{t}/informe.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
