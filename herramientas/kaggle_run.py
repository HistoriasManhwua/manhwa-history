#!/usr/bin/env python3
"""Lanza un script como kernel de Kaggle (GPU), espera a que termine y descarga su salida.

Uso:
  python herramientas/kaggle_run.py --script kaggle/imagenes/generar.py --slug mh-imagenes \
      --datos trabajos/X/kaggle_entrada.json --salida trabajos/X/kaggle_salida --horas 9

Los datos de entrada se incrustan en el propio script (base64), así no hace falta
subir un dataset aparte. El script los lee de la variable DATOS.
"""
import argparse, base64, json, os, shutil, subprocess, sys, tempfile, time

def kaggle(*args, check=True):
    p = subprocess.run(["kaggle", *args], capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    if check and p.returncode != 0:
        raise RuntimeError(f"kaggle {' '.join(args[:2])} falló: {out[-1500:]}")
    return out

def usuario():
    u = os.environ.get("KAGGLE_USERNAME", "").strip()
    if u:
        return u
    raise SystemExit("Falta KAGGLE_USERNAME")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--datos")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--horas", type=float, default=9.0, help="espera máxima")
    ap.add_argument("--sin-gpu", action="store_true")
    ap.add_argument("--acelerador", default="NvidiaTeslaT4")
    ap.add_argument("--estado", help="archivo json donde dejar el estado final")
    a = ap.parse_args()

    ref = f"{usuario()}/{a.slug}"
    tmp = tempfile.mkdtemp()
    cuerpo = open(a.script, encoding="utf-8").read()
    datos = "{}"
    if a.datos:
        datos = open(a.datos, encoding="utf-8").read()
    b64 = base64.b64encode(datos.encode()).decode()
    cabecera = ("import base64 as _b64, json as _json\n"
                f"DATOS = _json.loads(_b64.b64decode('{b64}').decode())\n")
    nombre = os.path.basename(a.script)
    open(os.path.join(tmp, nombre), "w", encoding="utf-8").write(cabecera + cuerpo)
    meta = {
        "id": ref, "title": a.slug, "code_file": nombre, "language": "python",
        "kernel_type": "script", "is_private": True,
        "enable_gpu": not a.sin_gpu, "enable_internet": True,
        "dataset_sources": [], "competition_sources": [], "kernel_sources": [],
        "model_sources": [],
    }
    if not a.sin_gpu:
        meta["machine_shape"] = a.acelerador
    json.dump(meta, open(os.path.join(tmp, "kernel-metadata.json"), "w"))

    estado = {"kernel": a.slug, "inicio": time.time()}
    t0 = time.time()
    extra = [] if a.sin_gpu else ["--accelerator", a.acelerador]
    print(kaggle("kernels", "push", "-p", tmp, *extra, check=False)[-2000:])
    ultimo = ""
    while True:
        time.sleep(60)
        s = kaggle("kernels", "status", ref, check=False).strip()
        if s != ultimo:
            print(f"[{(time.time()-t0)/60:5.1f} min] {s}", flush=True)
            ultimo = s
        low = s.lower()
        if any(k in low for k in ("complete", "error", "cancel")):
            break
        if time.time() - t0 > a.horas * 3600:
            estado["resultado"] = "tiempo_agotado"
            break
    estado["estado_kaggle"] = ultimo
    estado["minutos"] = round((time.time() - t0) / 60, 1)
    os.makedirs(a.salida, exist_ok=True)
    print(kaggle("kernels", "output", ref, "-p", a.salida, "-o", check=False)[-1500:])
    estado.setdefault("resultado", "ok" if "complete" in ultimo.lower() else "fallo")
    if a.estado:
        json.dump(estado, open(a.estado, "w"), indent=1)
    print(json.dumps(estado, indent=1))
    sys.exit(0 if estado["resultado"] == "ok" else 1)

if __name__ == "__main__":
    main()
