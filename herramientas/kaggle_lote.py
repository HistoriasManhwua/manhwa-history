#!/usr/bin/env python3
"""Prepara la entrada del kernel de Kaggle para un trabajo (o un lote de sus escenas) y lo lanza.

Uso: python herramientas/kaggle_lote.py trabajos/<id> [--lote i --lotes n]
Deja el resultado en trabajos/<id>/medios (imagenes/, fichas/, clips/, kaggle_tiempos.json).
"""
import argparse, json, os, subprocess, sys, tarfile

ap = argparse.ArgumentParser()
ap.add_argument("tdir")
ap.add_argument("--lote", type=int, default=0)
ap.add_argument("--lotes", type=int, default=1)
a = ap.parse_args()
esc = json.load(open(f"{a.tdir}/escenas.json", encoding="utf-8"))
pid = esc["pedido"]
pedido = next((json.load(open(f"pedidos/{f}")) for f in os.listdir("pedidos")
               if f.endswith(".json") and json.load(open(f"pedidos/{f}")).get("id") == pid), {})
n = len(esc["escenas"])
tam = -(-n // a.lotes)
# duración prevista de cada escena (de una narración ya hecha, si existe) para ajustar la animación
for cand in [f"{a.tdir}/tiempos.json"] + ([f"trabajos/{pedido['reutilizar']}/tiempos.json"] if pedido.get("reutilizar") else []):
    if os.path.exists(cand):
        tm = json.load(open(cand, encoding="utf-8"))["escenas"]
        for e in esc["escenas"]:
            if e["id"] in tm:
                e["dur"] = round(tm[e["id"]]["t1"] - tm[e["id"]]["t0"], 2)
        break
sub = dict(esc, escenas=esc["escenas"][a.lote * tam:(a.lote + 1) * tam])
biblia_p = f"historias/{esc['historia']}/biblia.json"
datos = {
    "archivos": {
        "trabajo/escenas.json": json.dumps(sub, ensure_ascii=False),
        biblia_p: open(biblia_p, encoding="utf-8").read(),
        "pasos/imagenes.py": open("pasos/imagenes.py", encoding="utf-8").read(),
        "kaggle/animar.py": open("kaggle/animar.py", encoding="utf-8").read(),
    },
    "config": {"animar": pedido.get("animar", "importantes"), "wan": pedido.get("wan", {}),
               "modelo_imagen": pedido.get("modelo_imagen", "")},
}
os.makedirs("/tmp/kg", exist_ok=True)
json.dump(datos, open("/tmp/kg/datos.json", "w"), ensure_ascii=False)
slug = f"mh-{pid}-l{a.lote}"[:50]
r = subprocess.run([sys.executable, "herramientas/kaggle_run.py", "--script", "kaggle/generar.py", "--slug", slug,
                    "--datos", "/tmp/kg/datos.json", "--salida", "/tmp/kg/salida", "--horas", "5.6",
                    "--estado", f"{a.tdir}/kaggle_estado_l{a.lote}.json"])
logs = [f for f in os.listdir("/tmp/kg/salida") if f.endswith(".log")] if os.path.exists("/tmp/kg/salida") else []
if logs:
    os.makedirs(f"{a.tdir}/medios", exist_ok=True)
    txt = open(f"/tmp/kg/salida/{logs[0]}", errors="ignore").read()
    open(f"{a.tdir}/medios/kaggle_log_l{a.lote}.txt", "w").write(txt[-60000:])
tgz = "/tmp/kg/salida/medios.tar.gz"
if os.path.exists(tgz):
    with tarfile.open(tgz) as t:
        t.extractall(a.tdir, filter="data")
    print("medios descargados")
else:
    sys.exit("Kaggle no devolvió medios.tar.gz (¿cuenta sin verificar por teléfono? mira el informe)")
