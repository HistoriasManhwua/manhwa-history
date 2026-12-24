# Kernel de Kaggle: compara modelos de imagen para el estilo webtoon coreano.
# Para cada modelo: fichas de Alei y Karin + 3 escenas iguales. Deja un mosaico comparativo.
# La variable DATOS la añade herramientas/kaggle_run.py.
import json, os, subprocess, time

BASE = "/kaggle/working"
os.chdir(BASE)


def sh(c, env=None):
    print("$", c, flush=True)
    return subprocess.run(c, shell=True, env={**os.environ, **(env or {})}).returncode


sh("pip install -q -U diffusers transformers accelerate safetensors bitsandbytes sentencepiece protobuf "
   "'huggingface_hub[hf_xet]'")
for ruta, contenido in DATOS["archivos"].items():
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    open(ruta, "w", encoding="utf-8").write(contenido)

MODELOS = DATOS["modelos"]  # [{"id": "animagine", "repo": "...", "tipo": "sdxl"|"flux"}]
tiempos = {}


def preparar(mid):
    td = f"cmp_{mid}"
    os.makedirs(td, exist_ok=True)
    open(f"{td}/escenas.json", "w", encoding="utf-8").write(DATOS["archivos"]["trabajo/escenas.json"])
    return td


# 1. modelos SDXL en paralelo, uno por GPU
sdxl = [m for m in MODELOS if m["tipo"] == "sdxl"]
for tanda in range(0, len(sdxl), 2):
    ps = []
    for g, m in enumerate(sdxl[tanda:tanda + 2]):
        td = preparar(m["id"])
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(g), "MODELO_IMAGEN": m["repo"], "FICHAS_TODAS": "1"}
        cmd = f"python pasos/imagenes.py fichas {td} && python pasos/imagenes.py escenas {td}"
        ps.append((m["id"], time.time(), subprocess.Popen(cmd, shell=True, env=env)))
    for mid, t0, p in ps:
        p.wait()
        tiempos[mid] = {"total_s": round(time.time() - t0), "rc": p.returncode}
    print(tiempos, flush=True)

# 2. FLUX.1-schnell (Apache 2.0) cuantizado a 4 bits para caber en una T4
for m in [m for m in MODELOS if m["tipo"] == "flux"]:
    t0 = time.time()
    try:
        import torch
        from diffusers import FluxPipeline, FluxTransformer2DModel, BitsAndBytesConfig as DBnb
        from transformers import T5EncoderModel, BitsAndBytesConfig as TBnb
        sys_path = "pasos"
        import sys
        sys.path.insert(0, sys_path)
        import imagenes as im
        td = preparar(m["id"])
        dt = torch.float16
        tr = FluxTransformer2DModel.from_pretrained(
            m["repo"], subfolder="transformer", torch_dtype=dt,
            quantization_config=DBnb(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dt))
        t5 = T5EncoderModel.from_pretrained(m["repo"], subfolder="text_encoder_2", torch_dtype=dt,
                                            quantization_config=TBnb(load_in_8bit=True))
        pipe = FluxPipeline.from_pretrained(m["repo"], transformer=tr, text_encoder_2=t5, torch_dtype=dt)
        pipe.enable_model_cpu_offload()
        esc = json.load(open(f"{td}/escenas.json"))
        biblia = json.load(open(f"historias/{esc['historia']}/biblia.json"))
        pers = im.personajes_de(biblia)
        lug = {l["id"]: l for l in biblia.get("lugares", [])}
        os.makedirs(f"{td}/medios/fichas", exist_ok=True)
        os.makedirs(f"{td}/medios/imagenes", exist_ok=True)
        est = im.ESTILO.replace("masterpiece, ", "")
        trabajos = []
        for k in ["alei@joven", "karin@joven"]:
            trabajos.append((f"{td}/medios/fichas/{k.replace('@', '_')}.png", 1024, 1024,
                             f"Portrait of {pers[k]['tags']}, upper body, looking at viewer, neutral expression, "
                             f"soft grey gradient background. {est}"))
        for e in esc["escenas"]:
            ps_ = ", ".join(pers[im.resolver(k, pers)]["tags"] for k in e.get("personajes", []) if im.resolver(k, pers))
            trabajos.append((f"{td}/medios/imagenes/{e['id']}.png", 1344, 768,
                             f"{ps_}. {e.get('visual', '')}. {lug.get(e.get('lugar'), {}).get('tags', '')}. {est}"))
        for dst, w, h, p in trabajos:
            img = pipe(p, width=w, height=h, num_inference_steps=4, guidance_scale=0.0, max_sequence_length=256,
                       generator=torch.Generator("cpu").manual_seed(im.semilla(os.path.basename(dst)))).images[0]
            img.save(dst)
            print("flux", dst, flush=True)
        tiempos[m["id"]] = {"total_s": round(time.time() - t0), "rc": 0}
        del pipe, tr, t5
        torch.cuda.empty_cache()
    except Exception as ex:
        tiempos[m["id"]] = {"total_s": round(time.time() - t0), "rc": 1, "error": repr(ex)[:500]}
        print("FLUX falló:", repr(ex)[:1000], flush=True)

# 3. mosaico comparativo
from PIL import Image, ImageDraw, ImageFont
esc = json.load(open("trabajo/escenas.json"))
cols = [("fichas", "alei_joven"), ("fichas", "karin_joven")] + [("imagenes", e["id"]) for e in esc["escenas"]]
CW, CH, LAB = 480, 270, 260
mos = Image.new("RGB", (LAB + CW * len(cols), CH * len(MODELOS)), (20, 20, 24))
d = ImageDraw.Draw(mos)
try:
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
except Exception:
    f = ImageFont.load_default()
for r, m in enumerate(MODELOS):
    d.multiline_text((12, r * CH + 20), m["etiqueta"].replace(" | ", "\n"), font=f, fill="white")
    for c, (sub, n) in enumerate(cols):
        p = f"cmp_{m['id']}/medios/{sub}/{n}.png"
        if os.path.exists(p):
            im_ = Image.open(p).convert("RGB")
            im_.thumbnail((CW, CH))
            mos.paste(im_, (LAB + c * CW + (CW - im_.width) // 2, r * CH + (CH - im_.height) // 2))
mos.save("comparativa.jpg", quality=88)

# hoja de personajes por modelo (todas las fichas, con nombre y etapa)
biblia = json.load(open(f"historias/{esc['historia']}/biblia.json"))
claves = [(p_["id"], p_["nombre"], k) for p_ in biblia["personajes"] for k in p_.get("aspectos", {})]
for m in MODELOS:
    fs = [(n, k, f"cmp_{m['id']}/medios/fichas/{i}_{k}.png") for i, n, k in claves]
    fs = [x for x in fs if os.path.exists(x[2])]
    if not fs:
        continue
    T = 360
    ncol = 5
    hoja = Image.new("RGB", (T * ncol, (T + 44) * (-(-len(fs) // ncol)) + 60), (24, 24, 30))
    dh = ImageDraw.Draw(hoja)
    dh.text((14, 14), m["etiqueta"].replace(" | ", "  ·  "), font=f, fill="white")
    for i, (n, k, p_) in enumerate(fs):
        x, y = (i % ncol) * T, 60 + (i // ncol) * (T + 44)
        hoja.paste(Image.open(p_).convert("RGB").resize((T, T)), (x, y))
        dh.text((x + 10, y + T + 8), f"{n} ({k})", font=f, fill="white")
    hoja.save(f"personajes_{m['id']}.jpg", quality=88)
json.dump(tiempos, open("comparativa_tiempos.json", "w"), indent=1)
sh("mkdir -p comparativa && for d in cmp_*; do mkdir -p comparativa/$d && cp -r $d/medios/fichas $d/medios/imagenes comparativa/$d/ 2>/dev/null; done")
sh("tar czf comparativa.tar.gz comparativa comparativa.jpg personajes_*.jpg comparativa_tiempos.json && rm -rf cmp_* pasos historias trabajo comparativa")
print(tiempos)
