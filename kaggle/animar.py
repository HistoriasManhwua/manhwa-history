#!/usr/bin/env python3
"""Animación imagen a vídeo con Wan 2.2 TI2V-5B (Apache 2.0) en la GPU de Kaggle (T4 de 16 GB).

Para que quepa en una T4:
  1. "textos": el codificador de texto (umt5-xxl) codifica todas las descripciones de movimiento
     una sola vez, se guardan en disco y se libera la memoria.
  2. "clips": cada GPU carga solo el transformador y el VAE (fp16) y anima su parte de las escenas.

Uso (dentro de Kaggle):
  python animar.py textos <tdir>
  CUDA_VISIBLE_DEVICES=0 python animar.py clips <tdir> --parte 0 --partes 2
"""
import argparse, gc, json, os, time
import torch

MODELO = os.environ.get("MODELO_VIDEO", "Wan-AI/Wan2.2-TI2V-5B-Diffusers")
ALTO, ANCHO = int(os.environ.get("WAN_ALTO", "480")), int(os.environ.get("WAN_ANCHO", "832"))
FRAMES = int(os.environ.get("WAN_FRAMES", "73"))       # 73 fotogramas a 24 fps = 3 s
PASOS = int(os.environ.get("WAN_PASOS", "30"))
MAX_FRAMES = int(os.environ.get("WAN_MAX_FRAMES", "81"))  # 3,4 s: ninguna toma pasa de 3,5 s
NEG = ("static, still image, frozen, blurry, distorted face, deformed hands, extra fingers, text, watermark, "
       "subtitles, low quality, jpeg artifacts, flicker, morphing, overexposed, fast motion, action, fighting, "
       "camera shake, sudden movement")
ESTILO = ("romantic korean webtoon animation, same characters and art style as the first frame, subtle emotional acting: "
          "expressive eyes and gaze, slow blinking, gentle breathing, small hand movements, hair and clothes softly "
          "moving in a light breeze, slow gentle camera movement, ")


def elegidas(escenas, criterio):
    if criterio == "todas":
        return escenas
    minimo = {"importantes": 2, "clave": 3}.get(criterio, 2)
    return [e for e in escenas if int(e.get("importancia", 1)) >= minimo]


def textos(tdir, criterio):
    from transformers import AutoTokenizer, UMT5EncoderModel
    esc = elegidas(json.load(open(f"{tdir}/escenas.json"))["escenas"], criterio)
    tok = AutoTokenizer.from_pretrained(MODELO, subfolder="tokenizer")
    enc = UMT5EncoderModel.from_pretrained(MODELO, subfolder="text_encoder", torch_dtype=torch.bfloat16).to("cuda")
    os.makedirs(f"{tdir}/medios/emb", exist_ok=True)

    def codifica(t):
        x = tok([t], padding="max_length", max_length=512, truncation=True, return_tensors="pt").to("cuda")
        with torch.inference_mode():
            h = enc(x.input_ids, x.attention_mask).last_hidden_state
        n = int(x.attention_mask.sum())
        h = h[:, :n]
        return torch.cat([h, h.new_zeros(1, 512 - n, h.shape[-1])], 1).float().cpu()

    torch.save(codifica(NEG), f"{tdir}/medios/emb/_neg.pt")
    for e in esc:
        torch.save(codifica(ESTILO + e.get("movimiento", "") + ", " + e.get("visual", "")),
                   f"{tdir}/medios/emb/{e['id']}.pt")
    del enc
    gc.collect()
    torch.cuda.empty_cache()
    print(f"{len(esc)} descripciones codificadas")


def clips(tdir, parte, partes, criterio):
    from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
    from diffusers.utils import export_to_video
    from PIL import Image
    esc = elegidas(json.load(open(f"{tdir}/escenas.json"))["escenas"], criterio)
    # primero las escenas clave; si se acaba el tiempo, las demás quedan con movimiento 2.5D en el montaje
    esc = sorted(esc, key=lambda e: -int(e.get("importancia", 1)))
    mias = [e for i, e in enumerate(esc) if i % partes == parte]
    fin = float(os.environ.get("FIN_TS", "0"))
    vae = AutoencoderKLWan.from_pretrained(MODELO, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(MODELO, vae=vae, text_encoder=None, tokenizer=None,
                                                   torch_dtype=torch.float16)
    pipe.to("cuda")
    pipe.vae.enable_tiling()
    pipe.set_progress_bar_config(disable=True)
    neg = torch.load(f"{tdir}/medios/emb/_neg.pt").to("cuda", torch.float16)
    os.makedirs(f"{tdir}/medios/clips", exist_ok=True)
    tiempos = {}
    for e in mias:
        dst = f"{tdir}/medios/clips/{e['id']}.mp4"
        img_p = f"{tdir}/medios/imagenes/{e['id']}.png"
        if os.path.exists(dst) or not os.path.exists(img_p):
            continue
        if fin and time.time() > fin - 600:
            print("tiempo de animación agotado: el resto queda sin animar", flush=True)
            break
        img = Image.open(img_p).convert("RGB").resize((ANCHO, ALTO), Image.LANCZOS)
        emb = torch.load(f"{tdir}/medios/emb/{e['id']}.pt").to("cuda", torch.float16)
        # fotogramas según lo que dura la escena (24 fps; el montaje puede estirar hasta 1,35x)
        nf = FRAMES
        if e.get("dur"):
            nf = int(min(MAX_FRAMES, max(FRAMES, e["dur"] * 24 / 1.3)))
            nf = (nf - 1) // 4 * 4 + 1
        t0 = time.time()
        with torch.inference_mode():
            fr = pipe(image=img, prompt_embeds=emb, negative_prompt_embeds=neg, height=ALTO, width=ANCHO,
                      num_frames=nf, num_inference_steps=PASOS, guidance_scale=5.0,
                      generator=torch.Generator("cpu").manual_seed(abs(hash(e["id"])) % 2**31)).frames[0]
        import numpy as np
        arr = np.asarray(fr)
        if not np.isfinite(arr).all() or arr.mean() < 0.02:
            print(f"clip {e['id']}: salida vacía o NaN (fp16), se descarta", flush=True)
            tiempos[e["id"] + "_fallo"] = round(time.time() - t0, 1)
            continue
        export_to_video(fr, dst, fps=24)
        tiempos[e["id"]] = round(time.time() - t0, 1)
        print(f"clip {e['id']}: {tiempos[e['id']]:.0f}s", flush=True)
    json.dump({"parte": parte, "segundos": tiempos, "res": f"{ANCHO}x{ALTO}", "frames": FRAMES, "pasos": PASOS},
              open(f"{tdir}/medios/tiempos_clips_{parte}.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["textos", "clips"])
    ap.add_argument("tdir")
    ap.add_argument("--parte", type=int, default=0)
    ap.add_argument("--partes", type=int, default=1)
    ap.add_argument("--animar", default=os.environ.get("ANIMAR", "importantes"))
    a = ap.parse_args()
    if a.modo == "textos":
        textos(a.tdir, a.animar)
    else:
        clips(a.tdir, a.parte, a.partes, a.animar)
