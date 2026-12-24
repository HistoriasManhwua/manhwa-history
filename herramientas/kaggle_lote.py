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
sub = dict(esc, escenas=esc["escenas"][a.lote * tam:(a.lote + 1) * tam])
biblia_p = f"historias/{esc['historia']}/biblia.json"
datos = {
    "archivos": {
        "trabajo/escenas.json": json.dumps(sub, ensure_ascii=False),
        biblia_p: open(biblia_p, encoding="utf-8").read(),
        "pasos/imagenes.py": open("pasos/imagenes.py", encoding="utf-8").read(),
        "kaggle/animar.py": open("kaggle/animar.py", encoding="utf-8").read(),
    },
    "config": {"animar": pedido.get("animar", "importantes"), "wan": pedido.get("wan", {})},
}
os.makedirs("/tmp/kg", exist_ok=True)
json.dump(datos, open("/tmp/kg/datos.json", "w"), ensure_ascii=False)
slug = f"mh-{pid}-l{a.lote}"[:50]
r = subprocess.run([sys.executable, "herramientas/kaggle_run.py", "--script", "kaggle/generar.py", "--slug", slug,
                    "--datos", "/tmp/kg/datos.json", "--salida", "/tmp/kg/salida", "--horas", "5.6",
                    "--estado", f"{a.tdir}/kaggle_estado_l{a.lote}.json"])
tgz = "/tmp/kg/salida/medios.tar.gz"
if os.path.exists(tgz):
    with tarfile.open(tgz) as t:
        t.extractall(a.tdir, filter="data")
    print("medios descargados")
else:
    sys.exit("Kaggle no devolvió medios.tar.gz (¿cuenta sin verificar por teléfono? mira el informe)")
