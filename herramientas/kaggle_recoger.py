#!/usr/bin/env python3
"""Recoge el resultado de un kernel de Kaggle que ya se lanzó (27/12/2026): cuando la cola de GPU de Kaggle tarda
horas, la ejecución de GitHub se queda sin tiempo aunque el kernel siga trabajando. Esto espera a que el kernel
termine (como mucho --horas), descarga medios.tar.gz y lo descomprime en el trabajo.
Uso: python herramientas/kaggle_recoger.py <slug> trabajos/<id> [--horas 5]"""
import argparse, os, subprocess, sys, tarfile, time
ap = argparse.ArgumentParser(); ap.add_argument("slug"); ap.add_argument("tdir"); ap.add_argument("--horas", type=float, default=5.0)
a = ap.parse_args()
u = os.environ.get("KAGGLE_USERNAME") or open(os.path.expanduser("~/.kaggle/kaggle.json")).read().split('"username": "')[1].split('"')[0]
ref = f"{u}/{a.slug}"; t0 = time.time(); ultimo = ""
while True:
    s = subprocess.run(["kaggle", "kernels", "status", ref], capture_output=True, text=True).stdout.strip()
    if s != ultimo: print(f"[{(time.time()-t0)/60:5.1f} min] {s}", flush=True); ultimo = s
    if any(x in s.lower() for x in ("complete", "error", "cancel")) or time.time() - t0 > a.horas * 3600: break
    time.sleep(60)
os.makedirs("/tmp/kg/salida", exist_ok=True)
print(subprocess.run(["kaggle", "kernels", "output", ref, "-p", "/tmp/kg/salida", "-o"], capture_output=True, text=True).stdout[-1500:])
tgz = "/tmp/kg/salida/medios.tar.gz"
if not os.path.exists(tgz): sys.exit(f"El kernel {ref} no dejó medios.tar.gz (estado: {ultimo})")
with tarfile.open(tgz) as t: t.extractall(a.tdir, filter="data")
print("medios descargados")
