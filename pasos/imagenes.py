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
# Etiquetas de calidad recomendadas por cada modelo
CALIDAD = ("masterpiece, best quality, very aesthetic, absurdres" if "3.1" in MODELO
           else "masterpiece, high score, great score, absurdres")
# 24/12/2026: Adrian quiere estilo coreano (webtoon/manhwa coreano), no anime japonés
# 24/12/2026 (referencia estilo-2): anime de TV de romance adulto de alta calidad, personajes coreanos
# atractivos y elegantes, escenarios reales de Corea, luz cálida dorada y bokeh de ciudad nocturna.
ESTILO = ("high quality anime screencap, adult romance anime, beautiful detailed eyes, glossy hair with defined strands, "
          "clean sharp lineart, clean cel shading, attractive elegant characters, korean characters, "
          "cinematic warm golden lighting, soft bokeh, cinematic composition, real places in south korea")
NEGATIVO = ("lowres, bad anatomy, bad hands, extra fingers, missing fingers, fewer digits, extra digits, "
            "text, speech bubble, letters, logo, signature, watermark, username, error, cropped, jpeg artifacts, "
            "worst quality, low quality, low score, bad score, average score, blurry, deformed face, "
            "multiple views, comic panels, split screen, panel border, collage, inset picture, picture frame, frame border, mirror reflection, cut off head, out of frame, cropped face, nsfw, chibi, androgynous, washed out face, overexposed, "
            "clone, duplicate person, twins, character sheet, reference sheet, "
            "action scene, fighting, power effects, energy aura, glowing eyes, explosion, weapon, "
            "torii, japanese shrine, japanese temple, kimono, japanese architecture, "
            "3d, photorealistic, realistic skin texture, painterly, sketch, rough lineart, "
            "sexualized, revealing clothes, cleavage, large breasts, ugly, plain face, displeasing, oldest, early, "
            "chromatic aberration, unfinished")
PLANOS = {
    "primer_plano": "close-up, face focus, upper body",
    "plano_medio": "medium shot, cowboy shot",
    "plano_general": "wide shot, full body, scenery",
    "detalle": "close-up of object, hands focus, depth of field",
    "sobre_hombro": "over the shoulder shot, from behind, depth of field",
}
PASOS = int(os.environ.get("PASOS_IMAGEN", "28"))
CFG = float(os.environ.get("CFG_IMAGEN", "7.0" if "3.1" in MODELO else "5.0"))
ANCHO, ALTO = 1344, 768


def semilla(txt):
    return int(hashlib.sha256(txt.encode()).hexdigest()[:8], 16)


def personajes_de(biblia):
    m = {}
    for p in biblia["personajes"]:
        for etapa, a in p.get("aspectos", {}).items():
            tags = a["tags"].replace("1man", "1boy, mature male").replace("1woman", "1girl, mature female")
            m[f"{p['id']}@{etapa}"] = {"nombre": p["nombre"], "tags": tags, "edad": a.get("edad"),
                                       "ropa": a.get("ropa", {})}
    return m


def ropa_de(pj, ambiente):
    """Vestuario según el ambiente de la escena (pueblo, ciudad, elegante)."""
    r = pj.get("ropa") or {}
    return r.get(ambiente) or r.get("pueblo") or next(iter(r.values()), "")


def resolver(clave, pers):
    if clave in pers:
        return clave
    base = clave.split("@")[0]
    for k in pers:
        if k.split("@")[0] == base:
            return k
    return None


class Generador:
    """Carga Animagine XL. En CPU ahorra memoria: primero codifica todos los textos del trabajo,
    libera los codificadores de texto y después carga solo UNet + VAE (+ codificador de imagen)."""

    def __init__(self):
        import torch
        self.torch = torch
        self.cuda = torch.cuda.is_available()
        self.dtype = torch.float16 if self.cuda else torch.float32
        self.dev = "cuda" if self.cuda else "cpu"
        if not self.cuda:
            torch.set_num_threads(os.cpu_count() or 4)
            try:
                os.nice(10)  # deja aire al agente del runner para que no pierda la conexión
            except Exception:
                pass
        self.pipe = None
        self.ip = False
        self.emb = {}

    def codificar(self, prompts):
        from diffusers import StableDiffusionXLPipeline
        te = StableDiffusionXLPipeline.from_pretrained(MODELO, unet=None, vae=None, torch_dtype=self.dtype,
                                                       use_safetensors=True).to(self.dev)
        torch = self.torch

        def trozos(texto):
            """Codifica un texto largo por trozos de 75 tokens (sin cortar el prompt a 77 tokens)."""
            ids1 = te.tokenizer(texto, add_special_tokens=False).input_ids
            ids2 = te.tokenizer_2(texto, add_special_tokens=False).input_ids
            n = max(1, -(-max(len(ids1), len(ids2)) // 75))
            return ids1, ids2, n

        def codifica(texto, n):
            ids1, ids2, _ = trozos(texto)
            embs, pooled = [], None
            for c in range(n):
                partes = []
                for tok, enc, ids in ((te.tokenizer, te.text_encoder, ids1), (te.tokenizer_2, te.text_encoder_2, ids2)):
                    trozo = ids[c * 75:(c + 1) * 75]
                    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
                    x = [tok.bos_token_id] + trozo + [tok.eos_token_id]
                    x = x + [pad] * (77 - len(x))
                    out = enc(torch.tensor([x], device=self.dev), output_hidden_states=True)
                    partes.append(out.hidden_states[-2])
                    if enc is te.text_encoder_2 and c == 0:
                        pooled = out[0]
                embs.append(torch.cat(partes, dim=-1))
            return torch.cat(embs, dim=1), pooled

        with torch.inference_mode():
            for p in prompts:
                if p not in self.emb:
                    n = max(trozos(p)[2], trozos(NEGATIVO)[2])
                    pe, ppe = codifica(p, n)
                    npe, nppe = codifica(NEGATIVO, n)
                    self.emb[p] = (pe, npe, ppe, nppe)
                    print(f"prompt en {n} trozos de 75 tokens", flush=True)
        del te
        gc.collect()

    def cargar(self, con_ip):
        from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler, AutoencoderKL
        kw = {"torch_dtype": self.dtype, "use_safetensors": True,
              "text_encoder": None, "text_encoder_2": None, "tokenizer": None, "tokenizer_2": None}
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
        pe, npe, ppe, nppe = self.emb[prompt]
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
            img = self.pipe(prompt_embeds=pe, negative_prompt_embeds=npe, pooled_prompt_embeds=ppe,
                            negative_pooled_prompt_embeds=nppe, width=ancho, height=alto,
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

    if a.modo == "canal":
        trabajos = json.load(open("canal/prompts.json", encoding="utf-8"))
        cdir = f"{a.tdir}/medios/canal"
        os.makedirs(cdir, exist_ok=True)
        gen = Generador()
        mios = reparto(trabajos, a.parte, a.partes)
        gen.codificar([f"{t['prompt']}, {ESTILO}, {CALIDAD}" for t in mios])
        gen.cargar(con_ip=False)
        tiempos = {}
        for t in mios:
            img, s_ = gen.generar(f"{t['prompt']}, {ESTILO}, {CALIDAD}", semilla(t["nombre"]),
                                  ancho=t["ancho"], alto=t["alto"])
            img.save(f"{cdir}/{t['nombre']}_base.png")
            tiempos[t["nombre"]] = round(s_, 1)
            print(t["nombre"], f"{s_:.0f}s", flush=True)
        json.dump({"modo": "canal", "parte": a.parte, "dispositivo": gen.dev, "pasos": PASOS, "segundos": tiempos},
                  open(f"{cdir}/tiempos_canal_{a.parte}.json", "w"), indent=1)
        return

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
        usadas = sorted({resolver(e["personajes"][0], pers) for e in esc["escenas"]
                     if len(e.get("personajes", [])) == 1 and e.get("plano") != "detalle"} - {None})
        if os.environ.get("FICHAS_TODAS") == "1":
            usadas = sorted(pers)
        mias = reparto(usadas, a.parte, a.partes)
        ptxt = {k: (f"{pers[k]['tags']}, {ropa_de(pers[k], 'ciudad' if 'joven' in k or 'adulto' in k else 'pueblo')}, "
                    f"solo, safe, portrait, upper body, looking at viewer, front view, "
                    f"neutral expression, simple background, soft grey gradient background, {ESTILO}, {CALIDAD}") for k in mias}
        gen.codificar(list(ptxt.values()))
        gen.cargar(con_ip=False)
        for k in mias:
            p = ptxt[k]
            img, t = gen.generar(p, semilla(k), ancho=1024, alto=1024)
            img.save(f"{fdir}/{k.replace('@', '_')}.png")
            tiempos[k] = round(t, 1)
            print(f"ficha {k}: {t:.0f}s", flush=True)

    elif a.modo == "escenas":
        from PIL import Image
        tareas = []
        solo = [x for x in os.environ.get("SOLO_ESCENAS", "").split(",") if x]
        lista = [e for e in esc["escenas"] if not solo or e["id"] in solo]
        for e in reparto(lista, a.parte, a.partes):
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
            amb = e.get("vestuario") or lugares.get(e.get("lugar"), {}).get("ambiente") or "pueblo"
            desc_pers = " BREAK ".join(
                (pers[k]["tags"] + ", " + ropa_de(pers[k], amb)).replace("1boy, ", "").replace("1girl, ", "")
                for k in claves)
            if n >= 2:
                # resumen del aspecto de cada uno al principio, para que no se mezclen colores de pelo entre personajes
                def pelo(k):
                    t = [x.strip() for x in pers[k]["tags"].split(",")]
                    return " ".join(x for x in t if ("hair" in x or "ribbon" in x or "bob" in x) and len(x) < 22)
                desc_pers = " and ".join(("a boy with " if "1boy" in pers[k]["tags"] else "a girl with ") + pelo(k)
                                         for k in claves) + " BREAK " + desc_pers
            lugar = lugares.get(e.get("lugar"), {}).get("tags", "")
            prompt = ", ".join(x for x in [cuenta, "solo" if n == 1 else "", "safe", desc_pers, e.get("visual", ""),
                                            PLANOS.get(e.get("plano"), ""), lugar, ESTILO, CALIDAD] if x)
            if n == 0:
                prompt = "no humans, " + prompt
            ref = None
            if n == 1 and e.get("plano") != "detalle":
                fp = f"{fdir}/{claves[0].replace('@', '_')}.png"
                if os.path.exists(fp):
                    ref = fp
            tareas.append((e, dst, prompt, ref))
        if tareas:
            gen.codificar([t[2] for t in tareas])
            gen.cargar(con_ip=True)
        for e, dst, prompt, ref in tareas:
            img, t = gen.generar(prompt, semilla(e["id"] + e["texto"]),
                                 ref=Image.open(ref).convert("RGB") if ref else None,
                                 escala=0.55 if e.get("plano") == "primer_plano" else 0.45)
            img.save(dst)
            json.dump({"prompt": prompt, "ref": bool(ref)}, open(dst.replace(".png", ".json"), "w"))
            tiempos[e["id"]] = round(t, 1)
            print(f"escena {e['id']}: {t:.0f}s", flush=True)

    if a.modo == "escenas":
        gen.pipe = None
        gc.collect()
        mios = [f"{out}/{e['id']}.png" for e in reparto(lista, a.parte, a.partes)]
        profundidad([m for m in mios if os.path.exists(m)])

    json.dump({"modo": a.modo, "parte": a.parte, "dispositivo": gen.dev, "pasos": PASOS, "segundos": tiempos},
              open(f"{a.tdir}/medios/tiempos_{a.modo}_{a.parte}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
