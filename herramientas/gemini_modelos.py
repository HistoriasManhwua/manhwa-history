#!/usr/bin/env python3
"""Lista los modelos de Gemini disponibles con la clave (sin imprimir la clave)."""
import json, os, urllib.request
k = os.environ["GEMINI_API_KEY"]
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                             headers={"x-goog-api-key": k})
d = json.load(urllib.request.urlopen(req, timeout=60))
for m in d.get("models", []):
    if "generateContent" in m.get("supportedGenerationMethods", []):
        print(m["name"].split("/")[-1])
