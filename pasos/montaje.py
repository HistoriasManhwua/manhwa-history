#!/usr/bin/env python3
"""Paso 4: montaje final con ffmpeg.

- Cada escena dura lo que dura su narración.
- Si la escena tiene clip animado (medios/clips/<id>.mp4, hecho con Wan en Kaggle) se usa ese clip.
- Si no, se anima la imagen con movimiento 2.5D: mapa de profundidad + paralaje + zoom suave de cámara.
- Subtítulos en MAYÚSCULAS, blancos con borde negro grueso, abajo, frase a frase.
- Música opcional (musica/<archivo> con licencia apuntada en musica/LICENCIAS.md), muy baja bajo la voz.
- Además del vídeo horizontal 16:9 genera cortos verticales 9:16 (máx. 59 s) a partir del mismo material.

Uso: python pasos/montaje.py trabajos/<id> [--musica musica/archivo.mp3]
"""
import argparse, json, math, os, subprocess, sys
import numpy as np
import cv2

W, H, FPS = 1920, 1080, 24
FUENTE = os.environ.get("FUENTE_SUBS", "Luckiest Guy")


def cargar_img(p, w, h):
    im = cv2.cvtColor(cv2.imread(p, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    return cv2.resize(im, (w, h), interpolation=cv2.INTER_LANCZOS4)


def movimiento(idx, plano):
    """Elige un movimiento de cámara variado según el plano."""
    tipos = {"primer_plano": ["acercar", "acercar_lado"], "detalle": ["acercar", "alejar"],
             "plano_general": ["paneo_der", "paneo_izq", "alejar"], "plano_medio": ["acercar_lado", "paneo_der", "acercar"],
             "sobre_hombro": ["paneo_izq", "acercar"]}
    op = tipos.get(plano, ["acercar", "paneo_der", "alejar", "paneo_izq"])
    return op[idx % len(op)]


def frames_25d(img_p, prof_p, n, tipo):
    """Genera n fotogramas uint8 con paralaje por profundidad."""
    M = 1.12  # margen para poder mover la cámara
    bw, bh = int(W * M), int(H * M)
    src = cargar_img(img_p, bw, bh)
    if prof_p and os.path.exists(prof_p):
        d = cv2.imread(prof_p, cv2.IMREAD_GRAYSCALE)
        d = cv2.resize(d, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        d = cv2.GaussianBlur(d, (0, 0), 9)
        d = cv2.resize(d, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0 - 0.5
    else:
        d = np.zeros((H, W), np.float32)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    xs -= cx
    ys -= cy
    for i in range(n):
        u = i / max(1, n - 1)
        u = 0.5 - 0.5 * math.cos(math.pi * u)  # suavizado
        z, ox, oy, par = 1.0, 0.0, 0.0, 0.0
        if tipo == "acercar":
            z, par = 1.0 + 0.07 * u, 10 * u
        elif tipo == "acercar_lado":
            z, ox, par = 1.0 + 0.05 * u, 30 * u - 15, 14 * (u - 0.5)
        elif tipo == "alejar":
            z, par = 1.07 - 0.07 * u, 10 * (1 - u)
        elif tipo == "paneo_der":
            z, ox, par = 1.02, -60 + 120 * u, 22 * (u - 0.5)
        elif tipo == "paneo_izq":
            z, ox, par = 1.02, 60 - 120 * u, -22 * (u - 0.5)
        elif tipo == "cerca":  # plano más cerrado (caras en el tercio superior) con acercamiento lento
            z, oy, par = 1.14 + 0.05 * u, -0.05 * H, 10 * u
        elif tipo == "cerca_lado":
            z, ox, oy, par = 1.15, -40 + 80 * u, -0.04 * H, 16 * (u - 0.5)
        par *= 0.4
        mx = (xs / z + bw / 2 + ox + par * d).astype(np.float32)
        my = (ys / z + bh / 2 + oy + 0.35 * abs(par) * d * (1 if tipo.startswith("acercar") else -1)).astype(np.float32)
        yield cv2.remap(src, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def temblor_clip(fr):
    """Temblor medio (px a 480 de ancho): diferencia de segundo orden del desplazamiento entre fotogramas."""
    g = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (480, 270)).astype(np.float32) for f in fr]
    d = np.array([cv2.phaseCorrelate(g[i], g[i + 1])[0] for i in range(len(g) - 1)])
    return d, (float(np.abs(np.diff(d, axis=0)).mean()) if len(d) > 2 else 0.0)


def estabilizar(fr):
    """Quita el temblor de los clips animados: suaviza la trayectoria de la cámara y compensa la diferencia."""
    if len(fr) < 5:
        return fr
    d, _ = temblor_clip(fr)
    tray = np.vstack([[0, 0], np.cumsum(d, axis=0)]) * (W / 480)
    k = 9; pad = np.pad(tray, ((k // 2, k // 2), (0, 0)), mode="edge")
    suave = np.stack([np.convolve(pad[:, c], np.ones(k) / k, mode="valid") for c in range(2)], 1)
    corr = suave - tray
    out = []
    for f, (cx, cy) in zip(fr, corr):
        M = np.float32([[1.03, 0, cx - 0.015 * W], [0, 1.03, cy - 0.015 * H]])  # 3 % de margen para no ver bordes
        out.append(cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT))
    # mezcla temporal suave contra el parpadeo
    res = [out[0]] + [cv2.addWeighted(out[i], 0.7, cv2.addWeighted(out[i - 1], 0.5, out[i + 1], 0.5, 0), 0.3, 0)
                      for i in range(1, len(out) - 1)] + [out[-1]]
    return np.stack(res)


def clip_util(clip_p):
    """Descarta clips que siguen temblando mucho incluso estabilizados (se usará la imagen con movimiento 2.5D)."""
    try:
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", clip_p, "-vf", "scale=480:270,fps=24", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
        fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, 270, 480, 3)
        return temblor_clip(fr)[1] < float(os.environ.get("TEMBLOR_MAX", "0.35"))
    except Exception:
        return False


def frames_clip(clip_p, n):
    """Lee un clip animado, lo reescala y lo ajusta a n fotogramas (ralentiza un poco y congela al final)."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", clip_p, "-vf",
                        f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=True)
    fr = estabilizar(np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3))
    m = len(fr)
    estira = min(max(n / m, 1.0), 1.35)
    for i in range(n):
        x = min(i / estira, m - 1)
        j = int(x); f_ = x - j
        if f_ < 0.05 or j + 1 >= m:
            yield fr[j]
        else:
            yield cv2.addWeighted(fr[j], 1 - f_, fr[j + 1], f_, 0)


MAX_TOMA = int(3.5 * FPS)


def frames_reflexion(fondo, texto, n):
    """Tarjeta final: el último fotograma desenfocado y oscurecido con la reflexión escrita."""
    from PIL import Image, ImageDraw, ImageFont
    peq = cv2.resize(fondo, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    peq = cv2.GaussianBlur(peq, (0, 0), 6)
    base = (cv2.resize(peq, (W, H), interpolation=cv2.INTER_LINEAR) * 0.42).astype(np.uint8)
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    f = ImageFont.truetype(os.path.join(os.environ.get("DIR_FUENTES", "fuentes"), "Lora-Italic.ttf"), 54)
    lineas = []
    for par in texto.split("\n"):
        lin = ""
        for w in par.split():
            if d.textlength(f"{lin} {w}".strip(), font=f) > W * 0.7:
                lineas.append(lin); lin = w
            else:
                lin = f"{lin} {w}".strip()
        if lin:
            lineas.append(lin)
        lineas.append("")
    lineas = lineas[:-1]
    alto = 78 * len(lineas)
    y = (H - alto) // 2
    for l in lineas:
        w = d.textlength(l, font=f)
        d.text(((W - w) / 2, y), l, font=f, fill=(255, 255, 255, 255))
        y += 78
    txt = np.asarray(capa)
    alfa = txt[..., 3:4].astype(np.float32) / 255.0
    for i in range(n):
        a = min(1.0, i / FPS) * min(1.0, (n - i) / (0.8 * FPS))  # aparece y se funde al final
        fr = base.astype(np.float32) * min(1.0, (n - i) / (0.8 * FPS)) * (1 - alfa * a) + txt[..., :3] * alfa * a
        yield fr.astype(np.uint8)


def ass_tiempo(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def escribir_ass(subs, ruta, w, h, tam, margen):
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{FUENTE},{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,{max(5, tam // 9)},1,2,60,60,{margen},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lineas = []
    subs = sorted(subs, key=lambda x: x["t0"])
    for i, s in enumerate(subs):
        fin = s["t1"] + 0.08
        if i + 1 < len(subs):
            fin = min(fin, subs[i + 1]["t0"] - 0.02)  # nunca dos subtítulos a la vez
        s = dict(s, t1=max(fin, s["t0"] + 0.3) - 0.08)
        t = s["texto"].upper().replace("\n", " ")
        lineas.append(f"Dialogue: 0,{ass_tiempo(s['t0'])},{ass_tiempo(s['t1'] + 0.08)},Sub,,0,0,0,,{t}")
    open(ruta, "w", encoding="utf-8").write(cab + "\n".join(lineas) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tdir")
    ap.add_argument("--musica")
    ap.add_argument("--salida", default=None)
    a = ap.parse_args()
    tdir = a.tdir
    esc = json.load(open(f"{tdir}/escenas.json", encoding="utf-8"))
    tm = json.load(open(f"{tdir}/tiempos.json", encoding="utf-8"))
    med = f"{tdir}/medios"
    sal = a.salida or f"{tdir}/salida"
    os.makedirs(sal, exist_ok=True)

    # 1. vídeo sin subtítulos (imagen en movimiento), fotograma a fotograma por tubería
    base = f"{sal}/base.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                           "-pix_fmt", "yuv420p", base], stdin=subprocess.PIPE)
    total_frames, usados = 0, {"clip": 0, "2.5d": 0, "sin_imagen": 0}
    ultimo = np.zeros((H, W, 3), np.uint8)
    for i, e in enumerate(esc["escenas"]):
        t = tm["escenas"][e["id"]]
        fin_frame = round(t["t1"] * FPS)
        n = max(1, fin_frame - total_frames)
        clip = f"{med}/clips/{e['id']}.mp4"
        img = f"{med}/imagenes/{e['id']}.png"
        if not os.path.exists(img) and not os.path.exists(clip) and i > 0:
            # si falta una imagen, se reutiliza la de la escena anterior con otro movimiento
            prev = esc["escenas"][i - 1]["id"]
            if os.path.exists(f"{med}/imagenes/{prev}.png"):
                img = f"{med}/imagenes/{prev}.png"
                e = dict(e, _prof=f"{med}/imagenes/{prev}_prof.png")
        # Ningún plano quieto más de 3,5 s: la escena se parte en tomas de como mucho 3,5 s
        nseg = max(1, -(-n // MAX_TOMA))
        largos = [n // nseg + (1 if k < n % nseg else 0) for k in range(nseg)]
        prof = e.get("_prof", f"{med}/imagenes/{e['id']}_prof.png")
        for k, m in enumerate(largos):
            if k == 0 and os.path.exists(clip) and clip_util(clip):
                gen = frames_clip(clip, m); usados["clip"] += 1
            elif os.path.exists(img):
                tipo = movimiento(i, e.get("plano")) if k == 0 else ["cerca", "cerca_lado", "paneo_der"][(i + k) % 3]
                gen = frames_25d(img, prof, m, tipo)
                usados["2.5d"] += 1
            else:
                gen = (np.zeros((H, W, 3), np.uint8) for _ in range(m)); usados["sin_imagen"] += 1
            for f in gen:
                ff.stdin.write(np.ascontiguousarray(f).tobytes())
                ultimo = f
        total_frames += n
        print(f"{e['id']} {n} fotogramas", flush=True)
    # Reflexión final escrita (toque personal de Adrian), editable en historias/<h>/reflexion.md
    refl = f"historias/{esc['historia']}/reflexion.md"
    if os.path.exists(refl) and os.environ.get("SIN_REFLEXION") != "1":
        texto = "\n".join(l for l in open(refl, encoding="utf-8").read().split("-->")[-1].strip().splitlines())
        if texto.strip():
            nref = int(float(os.environ.get("SEGUNDOS_REFLEXION", "8")) * FPS)
            for f in frames_reflexion(ultimo, texto, nref):
                ff.stdin.write(np.ascontiguousarray(f).tobytes())
            total_frames += nref
    ff.stdin.close()
    ff.wait()

    # 2. audio: narración + música opcional (muy baja y con fundidos)
    audio = f"{tdir}/{tm['audio']}"
    mezcla = f"{sal}/audio.m4a"
    dur = total_frames / FPS
    if a.musica and os.path.exists(a.musica):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", audio, "-stream_loop", "-1", "-i", a.musica,
                        "-filter_complex",
                        f"[0:a]aresample=48000,adeclick=w=40:o=50:t=2,apad,atrim=0:{dur:.3f},asplit=2[v][sc];"
                        f"[1:a]aresample=48000,volume=0.16,afade=t=in:d=3,afade=t=out:st={max(0, dur-4):.2f}:d=4[m0];"
                        f"[m0][sc]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=600[m];"
                        f"[v][m]amix=inputs=2:duration=first:normalize=0,atrim=0:{dur:.3f},"
                        f"loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,aformat=channel_layouts=stereo[o]",
                        "-map", "[o]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", mezcla], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", audio, "-af",
                        f"adeclick=w=40:o=50:t=2,apad,atrim=0:{dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,aformat=channel_layouts=stereo",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", mezcla], check=True)

    # 3. vídeo final horizontal con subtítulos
    escribir_ass(tm["subs"], f"{sal}/subs.ass", W, H, 66, 62)
    final = f"{sal}/video.mp4"
    fdir = os.environ.get("DIR_FUENTES", "fuentes")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", base, "-i", mezcla, "-vf",
                    f"ass={sal}/subs.ass:fontsdir={fdir}", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", "-shortest", final], check=True)

    # 4. cortos verticales 9:16: fondo desenfocado + imagen 16:9 en el centro + subtítulos
    cortos = []
    escenas_ids = [e["id"] for e in esc["escenas"]]
    ini_idx = 0
    while ini_idx < len(escenas_ids) and len(cortos) < int(os.environ.get("MAX_CORTOS", "6")):
        t0 = tm["escenas"][escenas_ids[ini_idx]]["t0"]
        fin_idx = ini_idx
        while fin_idx + 1 < len(escenas_ids) and tm["escenas"][escenas_ids[fin_idx + 1]]["t1"] - t0 <= 58:
            fin_idx += 1
        t1 = tm["escenas"][escenas_ids[fin_idx]]["t1"]
        if t1 - t0 >= 20:
            cortos.append((t0, t1))
        ini_idx = fin_idx + 1
    for k, (t0, t1) in enumerate(cortos):
        subs = [dict(s, t0=s["t0"] - t0, t1=s["t1"] - t0) for s in tm["subs"] if t0 <= s["t0"] < t1]
        assv = f"{sal}/subs_corto{k+1}.ass"
        escribir_ass(subs, assv, 1080, 1920, 74, 560)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", base,
                        "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", mezcla, "-filter_complex",
                        "[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                        "boxblur=30:2,eq=brightness=-0.12[f];[b]scale=1080:-2[c];[f][c]overlay=0:(H-h)/2-80,"
                        f"ass={assv}:fontsdir={fdir}[v]",
                        "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                        f"{sal}/corto_{k+1}.mp4"], check=True)
    os.remove(base)
    info = {"duracion_s": round(dur, 2), "escenas": len(escenas_ids), "movimiento": usados, "cortos": len(cortos)}
    json.dump(info, open(f"{sal}/montaje.json", "w"), indent=1)
    print(json.dumps(info))


if __name__ == "__main__":
    main()
