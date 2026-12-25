#!/usr/bin/env python3
"""Paso 1: guion con Gemini.

1. Biblia de la historia (personajes con aspecto visual fijo por etapa, lugares, capítulos).
   Se guarda en historias/<historia>/biblia.json y se reutiliza en todos los pedidos.
2. Texto narrado de cada capítulo (primera persona), en historias/<historia>/capitulos/NN.md.
3. División en escenas (texto + descripción visual + personajes + plano + movimiento),
   en trabajos/<id>/escenas.json.

Uso: python pasos/guion.py pedidos/<pedido>.json
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
from gemini import Gemini

SISTEMA = """Eres guionista de novela web romántica y dramática narrada en primera persona para vídeos de YouTube
con imágenes estilo manhwa. Escribes en español neutro, natural y cuidado, comprensible en España y Latinoamérica.
Nada de modismos ni vulgarismos de España ni de un país concreto (tío, hostia, vale, guay, coger, piso, móvil, ordenador...) y nunca
"vosotros"/"os": usa "ustedes" y palabras comunes (apartamento, teléfono, computadora, tomar el autobús).
Reglas de estilo:
- Emoción contenida y honesta, sin melodrama ni morbo. Es una historia personal y sensible: trátala con respeto.
- Recuerdos sensoriales concretos (olores, luz, sonidos, texturas, lugares) en vez de adjetivos vacíos.
- Nada de clichés huecos ("mi corazón se rompió en mil pedazos", "el destino quiso"); busca imágenes propias.
- Diálogos breves y creíbles, como hablaría la gente real de un pueblo pequeño y después de la ciudad.
- Ritmo de narración oral: frases cortas y medias, pausas, alguna frase que golpea. Pensado para escucharse.
- Drama romántico realista: sin poderes, sin regresión, sin elementos sobrenaturales.
- Historia original: no copies ni menciones obras, personajes ni marcas existentes.
- Nunca uses rayas largas ni guiones como signo de puntuación; para diálogos usa comillas « ».
Respondes SIEMPRE con JSON válido, sin texto fuera del JSON."""

def cargar(p, defecto=None):
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return defecto

def guardar(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

def sin_rayas(t):
    return re.sub(r"\s*[—–]\s*", ", ", t)

PROMPT_BIBLIA = """Lee la idea original de la historia y crea su BIBLIA para un vídeo narrado de unos {minutos} minutos
(unas {palabras} palabras de narración en total, repartidas en {ncap} capítulos).

IDEA ORIGINAL DEL AUTOR (respétala en todo; los puntos clave no se pueden perder):
<<<
{idea}
>>>

Indicaciones extra del autor:
{extra}

Devuelve este JSON:
{{
 "titulo": "título del vídeo en español, evocador, sin clickbait falso",
 "titulo_alternativo": "otro título posible",
 "logline": "una frase",
 "tema": "de qué trata en el fondo",
 "narrador": "id del personaje que narra",
 "personajes": [
   {{"id": "alei", "nombre": "...", "rol": "...", "personalidad": "...", "voz_y_forma_de_hablar": "...",
     "aspectos": {{
        "nino":   {{"edad": 9,  "tags": "etiquetas EN INGLÉS estilo danbooru para un modelo de imagen anime: sexo (1boy/1girl), edad visual, color y forma exacta del pelo, color de ojos, rasgos distintivos de la cara, complexión, y ropa habitual de esa etapa con colores concretos"}},
        "joven":  {{"edad": 20, "tags": "..."}},
        "adulto": {{"edad": 35, "tags": "..."}}
     }}
   }}
 ],
 "lugares": [
   {{"id": "gul_plaza", "nombre": "...", "descripcion": "en español", "tags": "etiquetas en inglés del fondo: arquitectura, vegetación, luz, época del año"}}
 ],
 "capitulos": [
   {{"n": 1, "titulo": "...", "etapa": "nino|joven|adulto", "resumen": "qué pasa, con detalle (5 a 8 frases)",
     "emocion": "emoción dominante", "recuerdos_sensoriales": ["..."], "personajes": ["ids"], "lugares": ["ids"],
     "palabras": 0}}
 ]
}}
Condiciones:
- Los personajes secundarios que no tienen nombre en la idea, nómbralos tú con nombres coherentes con el mundo
  (un pueblo pequeño hispano llamado GUL y después una ciudad y el extranjero).
- Los rasgos de la CARA y el PELO de cada personaje deben ser los mismos en todas sus etapas (solo cambian edad,
  peinado si procede y ropa), para que se le reconozca en todo el vídeo. Rasgos muy distinguibles entre personajes.
- Incluye solo los aspectos (nino/joven/adulto) que el personaje necesite.
- La suma de "palabras" de los capítulos debe ser cerca de {palabras}.
- Sigue el orden de los hechos de la idea original, con un arco claro y un final sereno, no vengativo.
"""

PROMPT_CAPITULO = """BIBLIA DE LA HISTORIA:
{biblia}

CAPÍTULOS YA ESCRITOS (resumen de lo anterior):
{anteriores}

Escribe ahora el texto narrado COMPLETO del capítulo {n}: «{titulo}».
Resumen del capítulo: {resumen}
Extensión: unas {palabras} palabras (no menos del 90 %).
Narra {narrador} en primera persona y en pasado, como si lo recordara años después.
{foco}
Devuelve: {{"texto": "el capítulo completo, en párrafos separados por \\n\\n", "resumen_para_siguiente": "3 frases"}}"""

PROMPT_ESCENAS = """BIBLIA (personajes, aspectos y lugares):
{biblia}

TEXTO NARRADO DEL CAPÍTULO {n} (etapa por defecto: {etapa}):
<<<
{texto}
>>>

Divide el texto en ESCENAS visuales consecutivas para un vídeo estilo manhwa/anime, como un guion gráfico.
- Cada escena lleva un trozo LITERAL y consecutivo del texto (sin cambiar ni saltarse palabras), de 7 a 14 palabras,
  que dure unos 3 o 4 segundos al leerlo en voz alta. Corta siempre en una pausa natural (coma o punto).
- Juntando todos los "texto" en orden debe salir el capítulo entero.
- Varía los planos como una serie de anime: primer plano de cara con emoción, plano medio, plano general del lugar,
  detalle (manos, objetos, un teléfono, una carta), plano por encima del hombro.
- Un mismo personaje con el mismo aspecto en todo el capítulo salvo que el texto diga lo contrario.
- Planos "detalle" o sin personajes: como mucho 1 de cada 10 escenas, y solo de objetos con peso en la historia
  (la cinta roja, unas manos, una carta, el río). Nada de suelos, piedras o hierba sin significado.
- Si el texto habla de la infancia («de niños», «cuando éramos niños», recuerdos de Gul a los nueve años...), TODOS los
  personajes de esa escena van con su aspecto @nino, nunca un adulto o joven al lado de un niño.
Devuelve:
{{"escenas": [
 {{"texto": "...",
   "personajes": ["alei@joven"],
   "lugar": "id de lugar",
   "plano": "primer_plano|plano_medio|plano_general|detalle|sobre_hombro",
   "visual": "descripción EN INGLÉS de la imagen, en etiquetas separadas por comas: qué hace cada personaje, pose, expresión facial concreta, objetos, hora del día, luz, encuadre",
   "movimiento": "descripción EN INGLÉS del movimiento del clip de 3 segundos: gesto o cambio de expresión concreto y movimiento de cámara suave (slow push-in, pan...)",
   "importancia": 1}}
]}}
"importancia": 3 = momento clave emocional, 2 = importante, 1 = transición. Máximo 3 personajes por escena."""


def main():
    pedido_path = sys.argv[1]
    pedido = cargar(pedido_path)
    pid = pedido["id"]
    hist = pedido["historia"]
    hdir = f"historias/{hist}"
    tdir = f"trabajos/{pid}"
    os.makedirs(tdir, exist_ok=True)
    if pedido.get("reutilizar") and not os.path.exists(f"{tdir}/escenas.json"):
        # reutiliza el guion de otro trabajo (mismo texto y escenas) para comparar solo imagen/animación
        import shutil
        src = f"trabajos/{pedido['reutilizar']}"
        for f in os.listdir(src):
            if f.endswith((".json", ".md")) and f not in ("tiempos.json", "informe.md"):
                shutil.copy(f"{src}/{f}", f"{tdir}/{f}")
        d = cargar(f"{tdir}/escenas.json")
        d["pedido"] = pid
        guardar(f"{tdir}/escenas.json", d)
        print("Guion reutilizado de", src)
    if pedido.get("reutilizar"):
        if pedido.get("gancho"):
            poner_gancho(tdir, hdir, Gemini(registro_path=f"{tdir}/registro_gemini.json"))
        return
    g = Gemini(registro_path=f"{tdir}/registro_gemini.json")
    print("Modelos Gemini en orden de preferencia:", g.modelos)

    minutos = pedido.get("minutos_historia_completa", 65)
    palabras = int(minutos * 145)
    ncap = pedido.get("capitulos_historia", 12)

    # 1. Biblia
    biblia_p = f"{hdir}/biblia.json"
    biblia = cargar(biblia_p)
    if not biblia:
        idea = open(f"{hdir}/idea.md", encoding="utf-8").read()
        extra = open(f"{hdir}/indicaciones.md", encoding="utf-8").read() if os.path.exists(f"{hdir}/indicaciones.md") else "(ninguna)"
        biblia = g.json(PROMPT_BIBLIA.format(minutos=minutos, palabras=palabras, ncap=ncap, idea=idea, extra=extra),
                        sistema=SISTEMA, temperatura=0.8)
        guardar(biblia_p, biblia)
        print("Biblia creada:", biblia.get("titulo"))
    biblia_txt = json.dumps({k: biblia[k] for k in ("titulo", "tema", "narrador", "personajes", "lugares", "capitulos")},
                            ensure_ascii=False)
    narrador = biblia.get("narrador", "el protagonista")

    # 2. Capítulos que pide este pedido
    if pedido.get("prueba"):
        caps = [{"n": 0, "titulo": pedido["prueba"]["titulo"], "resumen": pedido["prueba"]["resumen"],
                 "etapa": pedido["prueba"].get("etapa", "joven"), "palabras": pedido["prueba"].get("palabras", 150)}]
    else:
        quiero = pedido.get("capitulos")  # None = todos
        caps = [c for c in biblia["capitulos"] if not quiero or c["n"] in quiero]

    resumen_prev = []
    for c in biblia["capitulos"]:
        cp = f"{hdir}/capitulos/{c['n']:02d}.json"
        if os.path.exists(cp):
            resumen_prev.append(f"Cap {c['n']}: {cargar(cp).get('resumen_para_siguiente', '')}")

    todas = []
    for c in caps:
        cp = f"{hdir}/capitulos/{c['n']:02d}.json" if c["n"] else f"{tdir}/capitulo_prueba.json"
        cap = cargar(cp)
        if not cap:
            foco = ""
            if c["n"] == 0:
                foco = ("Este texto es un fragmento independiente para un vídeo corto de prueba de 1 minuto: "
                        "tiene que entenderse solo, empezar con un gancho y cerrar con una frase que deje huella.")
            prev = "\n".join(r for r in resumen_prev if not r.startswith(f"Cap {c['n']}:")) or "(es el primero)"
            cap = g.json(PROMPT_CAPITULO.format(biblia=biblia_txt, anteriores=prev, n=c["n"], titulo=c["titulo"],
                                                resumen=c["resumen"], palabras=c.get("palabras") or 700,
                                                narrador=narrador, foco=foco),
                         sistema=SISTEMA, temperatura=0.9)
            cap["texto"] = sin_rayas(cap["texto"])
            cap.update({"n": c["n"], "titulo": c["titulo"], "etapa": c.get("etapa", "joven")})
            guardar(cp, cap)
            with open(cp.replace(".json", ".md"), "w", encoding="utf-8") as f:
                f.write(f"# {c['titulo']}\n\n{cap['texto']}\n")
            resumen_prev.append(f"Cap {c['n']}: {cap.get('resumen_para_siguiente', '')}")
        # 3. Escenas
        ep = f"{tdir}/escenas_cap{c['n']:02d}.json"
        esc = cargar(ep)
        if not esc:
            esc = g.json(PROMPT_ESCENAS.format(biblia=biblia_txt, n=c["n"], etapa=cap.get("etapa", "joven"),
                                               texto=cap["texto"]),
                         sistema=SISTEMA, temperatura=0.5, calidad=False)
            if isinstance(esc, dict):
                esc = esc.get("escenas", [])
            elif esc and isinstance(esc[0], dict) and "escenas" in esc[0]:
                esc = esc[0]["escenas"]
            for e in esc:
                e["texto"] = sin_rayas(e["texto"]).strip()
                e["capitulo"] = c["n"]
            guardar(ep, esc)
        todas.extend(esc)

    for i, e in enumerate(todas):
        e["id"] = f"e{i:04d}"
    guardar(f"{tdir}/escenas.json", {"pedido": pid, "historia": hist, "titulo": biblia.get("titulo"),
                                     "escenas": todas})
    print(f"{len(todas)} escenas en {tdir}/escenas.json")
    if pedido.get("gancho", not pedido.get("prueba") and (not pedido.get("capitulos") or 1 in pedido["capitulos"])):
        poner_gancho(tdir, hdir, g)


PROMPT_GANCHO = """BIBLIA:
{biblia}

Escribe el GANCHO con el que empieza el vídeo (lo primero que se oye, antes de volver al principio de la historia).
Narra {narrador} en primera persona. Máximo 45 palabras en total, repartidas en 3 o 4 escenas visuales.
La PRIMERA escena debe contener literalmente esta frase dicha por {narrador} a Karin, entre comillas « »:
«{frase}»
La última escena tiene que llevar de vuelta a la infancia en GUL (por ejemplo: «Pero para entenderlo, tengo que volver a Gul, cuando aún éramos niños.»), sin desvelar más de la cuenta.
Ambiente: noche de lluvia, luz cálida de farolas, emoción contenida, nada de melodrama.
Devuelve {{"escenas": [ {{"texto": "...", "personajes": ["alei@joven"], "lugar": "id", "plano": "primer_plano|plano_medio|plano_general|detalle|sobre_hombro",
 "visual": "etiquetas EN INGLÉS: pose, expresión, lluvia, luz", "movimiento": "EN INGLÉS: gesto sutil, mirada, pelo y ropa con el viento, respiración, cámara lenta", "importancia": 3}} ]}}"""


def poner_gancho(tdir, hdir, g):
    """Antepone el gancho de apertura (frase de ruptura) a las escenas del trabajo, una sola vez."""
    d = cargar(f"{tdir}/escenas.json")
    if any(e.get("gancho") for e in d["escenas"]):
        return
    biblia = cargar(f"{hdir}/biblia.json")
    frase = "Siempre estaré si me necesitas, pero mi corazón se cerró para ti."
    btxt = json.dumps({k: biblia[k] for k in ("titulo", "narrador", "personajes", "lugares")}, ensure_ascii=False)
    gan = g.json(PROMPT_GANCHO.format(biblia=btxt, narrador=biblia.get("narrador", "alei"), frase=frase),
                 sistema=SISTEMA, temperatura=0.7)["escenas"]
    for e in gan:
        e["texto"] = sin_rayas(e["texto"]).strip()
        e["gancho"] = True
        e["capitulo"] = -1
        e["importancia"] = max(2, int(e.get("importancia", 3)))
    todas = gan + d["escenas"]
    for i, e in enumerate(todas):
        e["id"] = f"e{i:04d}"
    d["escenas"] = todas
    guardar(f"{tdir}/escenas.json", d)
    print(f"Gancho de {len(gan)} escenas añadido")


if __name__ == "__main__":
    main()
