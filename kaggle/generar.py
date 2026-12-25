# Kernel de Kaggle: fichas, imágenes de escena, profundidad y animación Wan, repartido en 2 GPU T4.
# La variable DATOS la añade herramientas/kaggle_run.py (archivos del trabajo y configuración).
import json, os, subprocess, sys, time

T0 = time.time()
BASE = "/kaggle/working"
os.chdir(BASE)
def sh(c, env=None):
    print("$", c, flush=True)
    return subprocess.run(c, shell=True, env={**os.environ, **(env or {})}).returncode

sh("pip install -q -U diffusers transformers accelerate safetensors 'huggingface_hub[hf_xet]' imageio imageio-ffmpeg ftfy")
for ruta, contenido in DATOS["archivos"].items():
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    open(ruta, "w", encoding="utf-8").write(contenido)
cfg = DATOS.get("config", {})
td = "trabajo"
ngpu = int(subprocess.run("nvidia-smi -L | wc -l", shell=True, capture_output=True, text=True).stdout.strip() or 1)
marcas = {"gpus": ngpu}

if cfg.get("modelo_imagen"):
    os.environ["MODELO_IMAGEN"] = cfg["modelo_imagen"]
t = time.time()
sh(f"python pasos/imagenes.py fichas {td}")
marcas["fichas_min"] = round((time.time() - t) / 60, 1)

t = time.time()
ps = [subprocess.Popen(f"python pasos/imagenes.py escenas {td} --parte {i} --partes {ngpu}", shell=True,
                       env={**os.environ, "CUDA_VISIBLE_DEVICES": str(i)}) for i in range(ngpu)]
[p.wait() for p in ps]
marcas["escenas_min"] = round((time.time() - t) / 60, 1)

if cfg.get("animar", "importantes") != "ninguna":
    t = time.time()
    env = {"FIN_TS": str(T0 + float(cfg.get("horas_kaggle", 5.0)) * 3600), "ANIMAR": cfg.get("animar", "importantes"), **{k: str(v) for k, v in cfg.get("wan", {}).items()}}
    sh(f"python kaggle/animar.py textos {td}", env={**env, "CUDA_VISIBLE_DEVICES": "0"})
    ps = [subprocess.Popen(f"python kaggle/animar.py clips {td} --parte {i} --partes {ngpu}", shell=True,
                           env={**os.environ, **env, "CUDA_VISIBLE_DEVICES": str(i)}) for i in range(ngpu)]
    [p.wait() for p in ps]
    marcas["animacion_min"] = round((time.time() - t) / 60, 1)
    sh(f"rm -rf {td}/medios/emb")

marcas["total_min"] = round((time.time() - T0) / 60, 1)
json.dump(marcas, open(f"{td}/medios/kaggle_tiempos.json", "w"), indent=1)
sh(f"cd {td} && tar czf {BASE}/medios.tar.gz medios && cd {BASE} && rm -rf {td} pasos kaggle historias")
print(marcas)
