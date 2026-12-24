#!/usr/bin/env python3
"""Prueba qué modelos de Gemini responden en el plan gratuito (texto, imagen, voz). No imprime la clave."""
import base64, json, os, sys, urllib.request, urllib.error
K = os.environ["GEMINI_API_KEY"]
B = "https://generativelanguage.googleapis.com/v1beta/models"
def call(m, body):
    r = urllib.request.Request(f"{B}/{m}:generateContent", json.dumps(body).encode(),
                               {"x-goog-api-key": K, "Content-Type": "application/json"})
    try:
        return 200, json.load(urllib.request.urlopen(r, timeout=180))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]
os.makedirs("informes/sonda", exist_ok=True)
for m in sys.argv[1].split(","):
    c, d = call(m, {"contents": [{"parts": [{"text": "Responde solo: hola"}]}]})
    print(f"texto {m}: {c} {'' if c==200 else d}")
for m in sys.argv[2].split(","):
    c, d = call(m, {"contents": [{"parts": [{"text": "Anime manhwa style illustration, 16:9, a young man with short black hair in a small mountain village plaza at sunset, clean lineart, soft colors, no text"}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}})
    ok = ""
    if c == 200:
        for p in d["candidates"][0]["content"]["parts"]:
            if "inlineData" in p:
                open(f"informes/sonda/{m}.png", "wb").write(base64.b64decode(p["inlineData"]["data"])); ok = "imagen guardada"
    print(f"imagen {m}: {c} {ok if c==200 else d}")
for m in sys.argv[3].split(","):
    c, d = call(m, {"contents": [{"parts": [{"text": "Lee con voz serena y nostálgica: Aún recuerdo el olor de su pelo aquella tarde en Gul."}]}],
                    "generationConfig": {"responseModalities": ["AUDIO"],
                                         "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}}}})
    ok = ""
    if c == 200:
        p = d["candidates"][0]["content"]["parts"][0]["inlineData"]
        open(f"informes/sonda/{m}.pcm", "wb").write(base64.b64decode(p["data"])); ok = p.get("mimeType")
    print(f"voz {m}: {c} {ok if c==200 else d}")
