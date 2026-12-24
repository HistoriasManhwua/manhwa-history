"""Cliente mínimo de la API gratuita de Gemini, con reintentos y recuento de errores de cupo."""
import json, os, time, urllib.request, urllib.error

PREFERENCIA = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3-flash-preview", "gemini-flash-latest",
               "gemini-3.1-pro-preview", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]
BASE = "https://generativelanguage.googleapis.com/v1beta"

class Gemini:
    def __init__(self, registro_path=None):
        self.key = os.environ["GEMINI_API_KEY"]
        self.registro_path = registro_path
        self.reg = {"llamadas": 0, "errores_cupo_429": 0, "otros_errores": 0, "modelos_usados": {}}
        if registro_path and os.path.exists(registro_path):
            try:
                self.reg.update(json.load(open(registro_path)))
            except Exception:
                pass
        self.modelos = self._modelos()

    def _req(self, url, body=None, timeout=300):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, headers={
            "x-goog-api-key": self.key, "Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(r, timeout=timeout))

    def _modelos(self):
        try:
            d = self._req(f"{BASE}/models?pageSize=200")
            disp = {m["name"].split("/")[-1] for m in d.get("models", [])
                    if "generateContent" in m.get("supportedGenerationMethods", [])}
        except Exception:
            disp = set(PREFERENCIA)
        orden = [m for m in PREFERENCIA if m in disp]
        forzado = os.environ.get("GEMINI_MODELO")
        if forzado:
            orden = [forzado] + [m for m in orden if m != forzado]
        return orden or PREFERENCIA

    def _guardar(self):
        if self.registro_path:
            json.dump(self.reg, open(self.registro_path, "w"), indent=1, ensure_ascii=False)

    def json(self, prompt, sistema=None, temperatura=0.9, max_intentos=9, calidad=True):
        """Devuelve el JSON que genera el modelo. Cambia de modelo si uno agota el cupo."""
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperatura,
                                     "responseMimeType": "application/json",
                                     "maxOutputTokens": 32768}}
        if sistema:
            body["systemInstruction"] = {"parts": [{"text": sistema}]}
        ultimo = None
        lista = self.modelos if calidad else [m for m in self.modelos if "pro" not in m] or self.modelos
        im, fallos = 0, 0
        for intento in range(max_intentos):
            modelo = lista[min(im, len(lista) - 1)]
            self.reg["llamadas"] += 1
            try:
                d = self._req(f"{BASE}/models/{modelo}:generateContent", body)
                txt = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
                txt = txt.strip()
                if txt.startswith("```"):
                    txt = txt.strip("`").split("\n", 1)[1]
                res = json.loads(txt)
                self.reg["modelos_usados"][modelo] = self.reg["modelos_usados"].get(modelo, 0) + 1
                self._guardar()
                return res
            except urllib.error.HTTPError as e:
                ultimo = f"HTTP {e.code}"
                cuerpo = e.read().decode(errors="ignore")
                fallos += 1
                if e.code == 429:
                    self.reg["errores_cupo_429"] += 1
                    espera = 20 * fallos
                    if "limit: 0" in cuerpo or fallos >= 2:
                        im, fallos, espera = im + 1, 0, 2
                else:
                    self.reg["otros_errores"] += 1
                    espera = 5
                    if e.code in (400, 403, 404) or fallos >= 2:
                        im, fallos = im + 1, 0
                print(f"Gemini {modelo}: {ultimo}, reintento en {espera}s", flush=True)
                self._guardar()
                time.sleep(espera)
            except Exception as e:
                ultimo = repr(e)[:200]
                self.reg["otros_errores"] += 1
                print(f"Gemini {modelo}: {ultimo}", flush=True)
                self._guardar()
                time.sleep(5)
        raise RuntimeError(f"Gemini no respondió: {ultimo}")
