#!/usr/bin/env python3
"""Paso 2a: imágenes estilo anime con Animagine XL 4.0 (CreativeML Open RAIL++-M, permite uso comercial).

Coherencia de personajes:
  1. "fichas": un retrato de referencia por personaje y etapa (semilla fija y etiquetas fijas de la biblia).
  2. "escenas": cada escena repite las etiquetas fijas de sus personajes y usa IP-Adapter Plus Face
     (h94/IP-Adapter, Apache 2.0) con la ficha del personaje principal como referencia de cara.

Funciona en CPU (GitHub Actions, en paralelo con una matriz de trabajos) y en GPU (Kaggle).

Uso:
  python pasos/imagenes.py fichas  trabajos/<id> [--parte i --partes n]
  python pasos/imagenes.py escenas trabajos/<id> [--parte i --partes n]
  python pasos/imagenes.py canal   trabajos/<id>          (avatar y banner del canal)
"""
import argparse, gc, hashlib, json, os, time

MODELO = os.environ.get("MODELO_IMAGEN", "cagliostrolab/animagine-xl-4.0")
CALIDAD = "masterpiece, high score, great score, absurdres"
ESTILO = ("anime screencap, modern manhwa style, clean lineart, soft cel shading, soft natural lighting, "
          "detailed background, cinematic composition")
NEGATIVO = ("lowres, bad anatomy, bad hands, extra fingers, missing fingers, fewer digits, extra digits, "
            "text, speech bubble, letters, logo, signature, watermark, username, error, cropped, jpeg artifacts, "
            "worst quality, low quality, low score, bad score, average score, blurry, deformed face, "
            "multiple views, comic panels, split screen, nsfw, chibi")
PLANOS = {
    "primer_plano": "close-up, face focus, upper body",
    "plano_medio": "medium shot, cowboy shot",
    "plano_general": "wide shot, full body, scenery",
    "detalle": "close-up of object, hands focus, depth of field",
    "sobre_hombro": "over the shoulder shot, from behind, depth of field",
}
PASOS = int(os.environ.get("PASOS_IMAGEN", "28"))
CFG = float(os.environ.get("CFG_IMAGEN", "5.0"))
ANCHO, ALTO = 1344, 768


def semilla(txt):
    return int(hashlib.sha256(txt.encode()).hexdigest()[:8], 16)


def personajes_de(biblia):
    m = {}
    for p in biblia["personajes"]:
        for etapa, a in p.get("aspectos", {}).items():
            m[f"{p['id']}@{etapa}"] = {"nombre": p["nombre"], "tags": a["tags"], "edad": a.get("edad")}
    return m


def resolver(clave, pers):
    if clave in pers:
        return clave
    base = clave.split("@")[0]
    for k in pers:
        if k.split("@")[0] == base:
            return k
    return None


class Generador:
    def __init__(self):
        import torch
        self.torch = torch
        self.cuda = torch.cuda.is_available()
        self.dtype = torch.float16 if self.cuda else torch.float32
        self.dev = "cuda" if self.cuda else "cpu"
        if not self.cuda:
            torch.set_num_threads(os.cpu_count() or 4)
        self.pipe = None
        self.ip = False

    def cargar(self, con_ip):
        from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler, AutoencoderKL
        kw = {"torch_dtype": self.dtype, "use_safetensors": True}
        if self.cuda:
            kw["vae"] = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=self.dtype)
        if con_ip:
            from transformers import CLIPVisionModelWithProjection
            kw["image_encoder"] = CLIPVisionModelWithProjection.from_pretrained(
                "h94/IP-Adapter", subfolder="models/image_encoder", torch_dtype=self.dtype)
        pipe = StableDiffusionXLPipeline.from_pretrained(MODELO, **kw)
        pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
        if con_ip:
            pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                                 weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors",
                                 image_encoder_folder=None)
        pipe.to(self.dev)
        if not self.cuda:
            pipe.vae.enable_tiling()
        pipe.set_progress_bar_config(disable=True)
        self.pipe, self.ip = pipe, con_ip

    def generar(self, prompt, seed, ref=None, escala=0.5, ancho=ANCHO, alto=ALTO, pasos=PASOS):
        g = self.torch.Generator("cpu").manual_seed(seed)
        kw = {}
        if self.ip:
            from PIL import Image
            if ref is not None:
                self.pipe.set_ip_adapter_scale(escala)
                kw["ip_adapter_image"] = ref
            else:
                self.pipe.set_ip_adapter_scale(0.0)
                kw["ip_adapter_image"] = Image.new("RGB", (224, 224), (128, 128, 128))
        t0 = time.time()
        with self.torch.inference_mode():
            img = self.pipe(prompt=prompt, negative_prompt=NEGATIVO, width=ancho, height=alto,
                            num_inference_steps=pasos, guidance_scale=CFG, generator=g, **kw).images[0]
        return img, time.time() - t0


def profundidad(rutas):
    """Mapa de profundidad (Depth Anything V2 Small, Apache 2.0) para el movimiento 2.5D del montaje."""
    if not rutas:
        return
    from transformers import pipeline
    from PIL import Image
    import numpy as np
    dp = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf")
    for r in rutas:
        d = dp(Image.open(r).convert("RGB"))["predicted_depth"]
        d = d.squeeze().float().cpu().numpy()
        d = (d - d.min()) / max(1e-6, d.max() - d.min())
        Image.fromarray((d * 255).astype(np.uint8)).save(r.replace(".png", "_prof.png"))


def reparto(items, parte, partes):
    return [x for i, x in enumerate(items) if i % partes == parte]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["fichas", "escenas", "canal"])
    ap.add_argument("tdir")
    ap.add_argument("--parte", type=int, default=0)
    ap.add_argument("--partes", type=int, default=1)
    a = ap.parse_args()

    esc = json.load(open(f"{a.tdir}/escenas.json", encoding="utf-8"))
    biblia = json.load(open(f"historias/{esc['historia']}/biblia.json", encoding="utf-8"))
    pers = personajes_de(biblia)
    lugares = {l["id"]: l for l in biblia.get("lugares", [])}
    out = f"{a.tdir}/medios/imagenes"
    fdir = f"{a.tdir}/medios/fichas"
    os.makedirs(out, exist_ok=True)
    os.makedirs(fdir, exist_ok=True)
    tiempos = {}
    gen = Generador()

    if a.modo == "fichas":
        usadas = sorted({resolver(k, pers) for e in esc["escenas"] for k in e.get("personajes", [])} - {None})
        gen.cargar(con_ip=False)
        for k in reparto(usadas, a.parte, a.partes):
            p = (f"{pers[k]['tags']}, solo, safe, portrait, upper body, looking at viewer, front view, neutral expression, "
                 f"simple background, white background, {ESTILO}, {CALIDAD}")
            img, t = gen.generar(p, semilla(k), ancho=1024, alto=1024)
            img.save(f"{fdir}/{k.replace('@', '_')}.png")
            tiempos[k] = round(t, 1)
            print(f"ficha {k}: {t:.0f}s", flush=True)

    elif a.modo == "escenas":
        gen.cargar(con_ip=True)
        from PIL import Image
        for e in reparto(esc["escenas"], a.parte, a.partes):
            dst = f"{out}/{e['id']}.png"
            if os.path.exists(dst):
                continue
            claves = [resolver(k, pers) for k in e.get("personajes", [])]
            claves = [k for k in claves if k][:3]
            n = len(claves)
            cuenta = ""
            if n:
                chicos = sum(1 for k in claves if "1boy" in pers[k]["tags"])
                chicas = n - chicos
                cuenta = ", ".join(x for x in [f"{chicos}boy{'s' if chicos > 1 else ''}" if chicos else "",
                                                f"{chicas}girl{'s' if chicas > 1 else ''}" if chicas else ""] if x)
                cuenta = cuenta.replace("1boys", "1boy")
            desc_pers = " BREAK ".join(pers[k]["tags"].replace("1boy, ", "").replace("1girl, ", "") for k in claves)
            lugar = lugares.get(e.get("lugar"), {}).get("tags", "")
            prompt = ", ".join(x for x in [cuenta, "solo" if n == 1 else "", "safe", desc_pers, e.get("visual", ""),
                                            PLANOS.get(e.get("plano"), ""), lugar, ESTILO, CALIDAD] if x)
            if n == 0:
                prompt = "no humans, " + prompt
            ref = None
            if n == 1 and e.get("plano") != "detalle":
                fp = f"{fdir}/{claves[0].replace('@', '_')}.png"
                if os.path.exists(fp):
                    ref = Image.open(fp).convert("RGB")
            img, t = gen.generar(prompt, semilla(e["id"] + e["texto"]), ref=ref,
                                 escala=0.55 if e.get("plano") == "primer_plano" else 0.45)
            img.save(dst)
            json.dump({"prompt": prompt, "ref": bool(ref)}, open(dst.replace(".png", ".json"), "w"))
            tiempos[e["id"]] = round(t, 1)
            print(f"escena {e['id']}: {t:.0f}s", flush=True)

    else:  # canal
        gen.cargar(con_ip=False)
        prot = pers.get(resolver(biblia.get("narrador", "") + "@joven", pers) or "", {}).get("tags", "1boy, black hair")
        trabajos = [
            ("avatar", 1024, 1024, f"{prot}, solo, portrait, looking at viewer, gentle melancholic smile, "
                                   f"cherry blossom petals, warm sunset light, bokeh, {ESTILO}, {CALIDAD}"),
            ("banner", 1344, 768, "no humans, scenery, small mountain village at dusk, warm window lights, "
                                  f"stone streets, distant city skyline glowing on the horizon, starry sky, {ESTILO}, {CALIDAD}"),
        ]
        cdir = f"{a.tdir}/medios/canal"
        os.makedirs(cdir, exist_ok=True)
        for nombre, w, h, p in reparto(trabajos, a.parte, a.partes):
            img, t = gen.generar(p, semilla(nombre), ancho=w, alto=h)
            img.save(f"{cdir}/{nombre}_base.png")
            tiempos[nombre] = round(t, 1)

    if a.modo == "escenas":
        gen.pipe = None
        gc.collect()
        mios = [f"{out}/{e['id']}.png" for e in reparto(esc["escenas"], a.parte, a.partes)]
        profundidad([m for m in mios if os.path.exists(m)])

    json.dump({"modo": a.modo, "parte": a.parte, "dispositivo": gen.dev, "pasos": PASOS, "segundos": tiempos},
              open(f"{a.tdir}/medios/tiempos_{a.modo}_{a.parte}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
