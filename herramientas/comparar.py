#!/usr/bin/env python3
"""Prepara y lanza en Kaggle la comparativa de modelos de imagen (kaggle/comparar.py)."""
import json, os, subprocess, sys, tarfile, shutil
cfg = json.load(open("pedidos/comparar.json", encoding="utf-8"))
t = f"trabajos/{cfg['trabajo']}"
esc = json.load(open(f"{t}/escenas.json", encoding="utf-8"))
sub = dict(esc, escenas=[e for e in esc["escenas"] if e["id"] in cfg["escenas"]])
bp = f"historias/{esc['historia']}/biblia.json"
datos = {"modelos": cfg["modelos"], "archivos": {
    "trabajo/escenas.json": json.dumps(sub, ensure_ascii=False),
    bp: open(bp, encoding="utf-8").read(),
    "pasos/imagenes.py": open("pasos/imagenes.py", encoding="utf-8").read()}}
os.makedirs("/tmp/cmp", exist_ok=True)
json.dump(datos, open("/tmp/cmp/datos.json", "w"), ensure_ascii=False)
r = subprocess.run([sys.executable, "herramientas/kaggle_run.py", "--script", "kaggle/comparar.py",
                    "--slug", cfg.get("slug", "mh-comparativa"), "--datos", "/tmp/cmp/datos.json", "--salida", "/tmp/cmp/salida",
                    "--horas", "5.5", "--estado", f"{t}/control/comparativa_estado.json"])
tgz = "/tmp/cmp/salida/comparativa.tar.gz"
os.makedirs(f"{t}/control", exist_ok=True)
if os.path.exists(tgz):
    with tarfile.open(tgz) as f:
        f.extractall("/tmp/cmp/x", filter="data")
    shutil.copy("/tmp/cmp/x/comparativa.jpg", f"{t}/control/comparativa.jpg")
    shutil.copy("/tmp/cmp/x/comparativa_tiempos.json", f"{t}/control/comparativa_tiempos.json")
    import glob
    for h in glob.glob("/tmp/cmp/x/personajes_*.jpg"):
        shutil.copy(h, f"{t}/control/{os.path.basename(h)}")
log = [p for p in os.listdir("/tmp/cmp/salida") if p.endswith(".log")] if os.path.exists("/tmp/cmp/salida") else []
if log:
    txt = open(f"/tmp/cmp/salida/{log[0]}", errors="ignore").read()
    open(f"{t}/control/comparativa_log.txt", "w").write(txt[-20000:])
