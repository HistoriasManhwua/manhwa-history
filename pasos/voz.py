#!/usr/bin/env python3
"""Paso 3: narración y tiempos de subtítulos.

Motores (variable VOZ_MOTOR):
  gemini  (por defecto, la más natural): Gemini TTS del plan gratuito, voz masculina narradora.
          Se lee el texto por bloques largos (mejor entonación) y luego se alinea palabra a palabra
          con faster-whisper (MIT) para sincronizar escenas y subtítulos.
  kokoro  (abierto, Apache 2.0): Kokoro-82M, voz em_alex. Se sintetiza frase a frase, así los tiempos
          son exactos sin alineación. Se usa también como respaldo automático si Gemini falla.

Uso: python pasos/voz.py trabajos/<id>
Salida: trabajos/<id>/medios/audio/narracion.wav y trabajos/<id>/tiempos.json
"""
import base64, difflib, json, os, re, sys, time, unicodedata, urllib.request, urllib.error
import numpy as np
import soundfile as sf

SR = 24000
MAX_CHARS = 34
MOTOR = os.environ.get("VOZ_MOTOR", "gemini")
GEMINI_VOZ = os.environ.get("GEMINI_VOZ", "Charon")
GEMINI_TTS = [m for m in os.environ.get("GEMINI_TTS_MODELOS",
              "gemini-3.1-flash-tts-preview,gemini-3.8-flash-tts,gemini-2.5-flash-preview-tts").split(",") if m]
ESTILO = os.environ.get("VOZ_ESTILO",
    "")  # vacío: el modelo tendía a leer en voz alta las instrucciones de estilo
KOKORO_VOZ = os.environ.get("KOKORO_VOZ", "em_alex")
KOKORO_VEL = float(os.environ.get("KOKORO_VELOCIDAD", "0.92"))


def trozos_subtitulo(texto):
    partes = re.findall(r"[^,.;:!?…]+[,.;:!?…]*", texto)
    partes = [p.strip() for p in partes if p.strip()]
    res = []
    for p in partes:
        if len(p) <= MAX_CHARS:
            res.append(p)
            continue
        n = -(-len(p) // MAX_CHARS)
        obj = len(p) / n
        linea = ""
        for w in p.split():
            if linea and len(linea) + 1 + len(w) > obj + 6:
                res.append(linea)
                linea = w
            else:
                linea = f"{linea} {w}".strip()
        if linea:
            res.append(linea)
    out = []
    for r in res:
        if out and (len(r) < 8 or len(r.split()) == 1) and len(out[-1]) + len(r) < MAX_CHARS + 8:
            out[-1] += " " + r
        else:
            out.append(r)
    return out


def norm(w):
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9ñ]", "", w)


# ---------------------------------------------------------------- Gemini TTS
def gemini_tts(texto, registro):
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": [{"text": f"{ESTILO}\n\n{texto}" if ESTILO else texto}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEMINI_VOZ}}}}}
    for intento in range(8):
        m = GEMINI_TTS[min(intento // 3, len(GEMINI_TTS) - 1)]
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
            json.dumps(body).encode(), {"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            d = json.load(urllib.request.urlopen(req, timeout=600))
            p = d["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = np.frombuffer(base64.b64decode(p["data"]), dtype="<i2").astype(np.float32) / 32768
            registro["tts_llamadas"] = registro.get("tts_llamadas", 0) + 1
            registro["tts_modelo"] = m
            return pcm
        except urllib.error.HTTPError as e:
            registro["tts_errores_" + str(e.code)] = registro.get("tts_errores_" + str(e.code), 0) + 1
            print(f"TTS {m}: HTTP {e.code}", flush=True)
            time.sleep(40 * (intento + 1) if e.code == 429 else 10)
        except Exception as e:
            print(f"TTS {m}: {e!r}"[:200], flush=True)
            time.sleep(10)
    raise RuntimeError("Gemini TTS no disponible")


def chasquidos(pcm, sr=SR):
    """28/12/2026 (Adrian: «suena como rayado, como una radio vieja»): Gemini a veces mete tramos con crujidos.
    Se detectan como impulsos en la banda alta (curtosis > 55 en ventanas de 0,1 s, 3 o más en 1 s). Devuelve sus segundos."""
    from scipy.signal import butter, sosfilt
    h = sosfilt(butter(6, 3000, "hp", fs=sr, output="sos"), pcm)
    n = int(sr * 0.1); fr = len(h) // n
    if fr < 3: return []
    H = h[:fr * n].reshape(fr, n)
    k = ((H - H.mean(1, keepdims=True)) ** 4).mean(1) / (H.var(1) ** 2 + 1e-12)
    mal, res, i = k > 55, [], 0
    while i < fr:
        if mal[i] and mal[i:i + 10].sum() >= 3: res.append(round(i / 10, 1)); i += 10
        else: i += 1
    return res


def bloques(escenas, max_chars=2400):
    """Agrupa escenas consecutivas del mismo capítulo en bloques de lectura."""
    res, cur, n = [], [], 0
    for e in escenas:
        if cur and (n + len(e["texto"]) > max_chars or e.get("capitulo") != cur[-1].get("capitulo")):
            res.append(cur)
            cur, n = [], 0
        cur.append(e)
        n += len(e["texto"]) + 1
    if cur:
        res.append(cur)
    return res


def alinear(audio_path, palabras):
    """Devuelve (inicio, fin) de cada palabra conocida usando faster-whisper."""
    from faster_whisper import WhisperModel
    modelo = WhisperModel(os.environ.get("WHISPER_MODELO", "medium"), device="cpu", compute_type="int8")
    segs, _ = modelo.transcribe(audio_path, language="es", word_timestamps=True, beam_size=5,
                                vad_filter=False, condition_on_previous_text=False)
    segs = list(segs)
    global TRANSCRIPCION
    TRANSCRIPCION = " ".join(s_.text.strip() for s_ in segs)
    global OIDAS_N
    oidas = [(w.start, w.end, norm(w.word)) for s in segs for w in s.words]
    oidas = [o for o in oidas if o[2]]
    a = [norm(p) for p in palabras]
    b = [o[2] for o in oidas]
    OIDAS_N = len(b)
    t = [None] * len(a)
    global PRIMERA_CASADA
    PRIMERA_CASADA = None
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            t[blk.a + k] = (oidas[blk.b + k][0], oidas[blk.b + k][1])
        if blk.size >= 3 and PRIMERA_CASADA is None:
            PRIMERA_CASADA = (blk.a, oidas[blk.b][0])
    # interpola huecos
    dur = sf.info(audio_path).duration
    i = 0
    while i < len(t):
        if t[i] is None:
            j = i
            while j < len(t) and t[j] is None:
                j += 1
            ini = t[i - 1][1] if i > 0 else 0.0
            fin = t[j][0] if j < len(t) else dur
            paso = (fin - ini) / (j - i + 1)
            for k in range(i, j):
                t[k] = (ini + paso * (k - i + 0.5) - paso / 2, ini + paso * (k - i + 1))
            i = j
        i += 1
    acierto = sum(1 for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
                  for _ in range(blk.size)) / max(1, len(a))
    return t, acierto


def via_gemini(escenas, adir, registro):
    piezas, offset = [], 0.0
    pal, pal_ref = [], []  # palabras y (escena, trozo)
    trozos = {}
    for e in escenas:
        trozos[e["id"]] = trozos_subtitulo(e["texto"])
        for ti, tx in enumerate(trozos[e["id"]]):
            for w in tx.split():
                pal.append(w)
                pal_ref.append((e["id"], ti))
    tiempos_pal = []
    aciertos = []
    for bi, bl in enumerate(bloques(escenas)):
        for intento_bloque in range(5):
            texto = " ".join(e["texto"] for e in bl)
            pcm = gemini_tts(texto, registro)
            idx = np.where(np.abs(pcm) > 0.01)[0]
            if len(idx):
                pcm = pcm[max(0, idx[0] - 1200): idx[-1] + 4800]
            bp = f"{adir}/bloque_{bi:03d}.wav"
            sf.write(bp, pcm, SR)
            mis = [w for e in bl for tx in trozos[e["id"]] for w in tx.split()]
            t, ac = alinear(bp, mis)
            # Si el modelo leyó en voz alta algo antes del texto (por ejemplo las instrucciones de estilo),
            # se recorta: el audio empieza justo antes de la primera palabra del guion.
            k0, tk = PRIMERA_CASADA if PRIMERA_CASADA else (0, t[0][0])
            registro.setdefault("transcripciones", []).append(TRANSCRIPCION[:400])
            inicio = max(0.0, tk - 0.25 - 0.38 * k0) if k0 <= 3 else 0.0
            if inicio > 0.8:
                print(f"bloque {bi}: recorto {inicio:.1f}s iniciales que no son del guion", flush=True)
                registro["recortes_inicio_s"] = registro.get("recortes_inicio_s", 0) + round(inicio, 1)
                pcm = pcm[int(inicio * SR):]
                sf.write(bp, pcm, SR)
                t, ac = alinear(bp, mis)  # se vuelve a alinear sobre el audio ya recortado
            fin = t[-1][1] + 0.6
            if len(pcm) / SR - fin > 1.0:
                pcm = pcm[:int(fin * SR)]
            ch = chasquidos(pcm)
            # 29/12/2026 (revisión de los 5 vídeos: en todos faltaba la primera frase y sobraba una frase rara hacia 0:29):
            # el bloque se acepta solo si se oyen sus primeras palabras y no sobran palabras que no están en el guion.
            k_ini = PRIMERA_CASADA[0] if PRIMERA_CASADA else len(mis)
            sobran = OIDAS_N - len(mis)
            if ac >= 0.85 and not ch and k_ini > 2 and intento_bloque < 4:
                print(f"bloque {bi}: faltan las primeras {k_ini} palabras, pido otra lectura", flush=True)
                registro["principio_cortado"] = registro.get("principio_cortado", 0) + 1
                continue
            if ac >= 0.85 and not ch and sobran > max(6, 0.05 * len(mis)) and intento_bloque < 4:
                print(f"bloque {bi}: se oyen {sobran} palabras de más, pido otra lectura", flush=True)
                registro["palabras_de_mas"] = registro.get("palabras_de_mas", 0) + 1
                continue
            if ac >= 0.85 and not ch:
                break
            if ch and ac >= 0.85:
                print(f"bloque {bi}: crujidos en {ch} s, pido otra lectura", flush=True)
                registro["crujidos"] = registro.get("crujidos", 0) + 1
                continue
            print(f"bloque {bi}: alineación baja ({ac:.0%}), pido otra lectura", flush=True)
            registro["relecturas"] = registro.get("relecturas", 0) + 1
        if ac < 0.7:
            raise RuntimeError(f"alineación insuficiente en el bloque {bi}: {ac:.0%}")
        aciertos.append(ac)
        nf_ = min(len(pcm) // 4, int(0.015 * SR))
        if nf_ > 0:
            pcm = pcm.copy(); r_ = np.linspace(0, 1, nf_, dtype=np.float32)
            pcm[:nf_] *= r_; pcm[-nf_:] *= r_[::-1]
        tiempos_pal += [(s + offset, f + offset) for s, f in t]
        pausa = np.zeros(int(0.6 * SR), np.float32)
        piezas += [pcm, pausa]
        offset += len(pcm) / SR + 0.6
        print(f"bloque {bi}: {len(pcm)/SR:.1f}s, alineación {ac:.0%}", flush=True)
    audio = np.concatenate(piezas)
    registro["alineacion_media"] = round(float(np.mean(aciertos)), 3)
    # subtítulos y escenas
    subs, esc_t = [], {}
    k = 0
    for e in escenas:
        for ti, tx in enumerate(trozos[e["id"]]):
            n = len(tx.split())
            t0, t1 = tiempos_pal[k][0], tiempos_pal[k + n - 1][1]
            subs.append({"t0": round(t0, 3), "t1": round(t1, 3), "texto": tx, "escena": e["id"]})
            esc_t.setdefault(e["id"], [t0, t1])[1] = t1
            k += n
    return audio, subs, esc_t


# ---------------------------------------------------------------- Kokoro
def via_kokoro(escenas):
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    piezas, subs, esc_t, t = [], [], {}, 0.0
    for e in escenas:
        for tx in trozos_subtitulo(e["texto"]):
            aud = [np.asarray(r.audio if hasattr(r, "audio") else r[2], dtype=np.float32)
                   for r in pipe(tx, voice=KOKORO_VOZ, speed=KOKORO_VEL)]
            a = np.concatenate(aud) if aud else np.zeros(int(0.3 * SR), np.float32)
            idx = np.where(np.abs(a) > 0.01)[0]
            if len(idx):
                a = a[max(0, idx[0] - 240): idx[-1] + 480]
            d = len(a) / SR
            subs.append({"t0": round(t, 3), "t1": round(t + d, 3), "texto": tx, "escena": e["id"]})
            esc_t.setdefault(e["id"], [t, t + d])[1] = t + d
            p = 0.4 if tx.rstrip()[-1:] in ".!?…" else (0.16 if tx.rstrip()[-1:] in ",;:" else 0.06)
            piezas += [a, np.zeros(int(p * SR), np.float32)]
            t += d + p
    return np.concatenate(piezas), subs, esc_t


def pausar(audio, subs, esc_t, escenas, adir, registro):
    """Voz más pausada: silencio tras los momentos duros (importancia 3) y tempo algo más lento."""
    import subprocess
    sil = float(os.environ.get("SILENCIO_MOMENTOS_DUROS", "0.8"))
    cortes = sorted(esc_t[e["id"]][1] + 0.05 for e in escenas
                    if int(e.get("importancia", 1)) >= 3 and e["id"] in esc_t)
    if cortes and sil > 0:
        piezas, prev = [], 0
        def callado(c):
            # busca el tramo de 20 ms más silencioso entre -0,25 s y +0,35 s para no cortar una palabra
            a0, a1 = max(0, int((c - 0.25) * SR)), min(len(audio), int((c + 0.35) * SR))
            v = int(0.02 * SR); mejor, kb = None, int(c * SR)
            for j in range(a0, max(a0 + 1, a1 - v), v // 2):
                e_ = float(np.mean(audio[j:j + v] ** 2))
                if mejor is None or e_ < mejor:
                    mejor, kb = e_, j + v // 2
            return kb
        nfd = int(0.01 * SR); rampa = np.linspace(1, 0, nfd, dtype=np.float32)
        cortes = [callado(c) / SR for c in cortes]
        for c in cortes:
            k = min(len(audio), int(c * SR))
            a_ = audio[prev:k].copy(); b_ = audio[k:k + nfd]
            if len(a_) > nfd: a_[-nfd:] *= rampa
            piezas += [a_, np.zeros(int(sil * SR), np.float32)]
            if len(b_) == nfd: audio[k:k + nfd] = b_ * rampa[::-1]
            prev = k
        piezas.append(audio[prev:])
        audio = np.concatenate(piezas)

        def mover(t):
            return t + sil * sum(1 for c in cortes if c <= t)
        subs = [dict(x, t0=round(mover(x["t0"]), 3), t1=round(mover(x["t1"]), 3)) for x in subs]
        esc_t = {k: [mover(v[0]), mover(v[1])] for k, v in esc_t.items()}
        registro["silencios_añadidos"] = len(cortes)
    tempo = float(os.environ.get("VOZ_TEMPO", "0.94"))
    if tempo != 1.0:
        a, b = f"{adir}/_t_in.wav", f"{adir}/_t_out.wav"
        sf.write(a, audio, SR)
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", a, "-filter:a", f"atempo={tempo}", b])
        if r.returncode == 0:
            audio = sf.read(b, dtype="float32")[0]
            f = 1 / tempo
            subs = [dict(x, t0=round(x["t0"] * f, 3), t1=round(x["t1"] * f, 3)) for x in subs]
            esc_t = {k: [v[0] * f, v[1] * f] for k, v in esc_t.items()}
            registro["tempo"] = tempo
        for x in (a, b):
            if os.path.exists(x):
                os.remove(x)
    return audio, subs, esc_t


def main():
    tdir = sys.argv[1]
    escenas = json.load(open(f"{tdir}/escenas.json", encoding="utf-8"))["escenas"]
    adir = f"{tdir}/medios/audio"
    os.makedirs(adir, exist_ok=True)
    registro = {"motor_pedido": MOTOR}
    t0 = time.time()
    motor = MOTOR
    if motor == "gemini":
        try:
            audio, subs, esc_t = via_gemini(escenas, adir, registro)
            registro["voz"] = f"Gemini TTS, voz {GEMINI_VOZ}"
        except Exception as e:
            print("Gemini TTS falló, uso Kokoro:", repr(e)[:200])
            registro["fallo_gemini"] = repr(e)[:200]
            motor = "kokoro"
    if motor == "kokoro":
        audio, subs, esc_t = via_kokoro(escenas)
        registro["voz"] = f"Kokoro-82M, voz {KOKORO_VOZ}"
    registro["motor_usado"] = motor
    audio, subs, esc_t = pausar(audio, subs, esc_t, escenas, adir, registro)
    dur = len(audio) / SR
    sf.write(f"{adir}/narracion.wav", audio, SR)
    # cada escena dura desde su inicio hasta el inicio de la siguiente
    ids = [e["id"] for e in escenas]
    escenas_t = {}
    for i, eid in enumerate(ids):
        ini = 0.0 if i == 0 else escenas_t[ids[i - 1]]["t1"]
        fin = esc_t[ids[i + 1]][0] - 0.05 if i + 1 < len(ids) else dur
        fin = max(fin, ini + 1.2)
        escenas_t[eid] = {"t0": round(ini, 3), "t1": round(fin, 3)}
    registro["segundos_proceso"] = round(time.time() - t0, 1)
    registro["duracion_audio"] = round(dur, 2)
    json.dump({"audio": "medios/audio/narracion.wav", "duracion": round(dur, 3), "escenas": escenas_t,
               "subs": subs, "registro": registro},
              open(f"{tdir}/tiempos.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps(registro, ensure_ascii=False))


if __name__ == "__main__":
    main()
