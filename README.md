# Manhwa History

Proceso automático y gratuito para crear vídeos narrados de estilo manhwa/anime para el canal de YouTube «Manhwa History»: guion, imágenes, animación, voz, subtítulos y montaje. Todo se ejecuta en GitHub Actions (gratis e ilimitado en un repositorio público) y, para la animación con IA, en las GPU gratuitas de Kaggle. Los vídeos terminados se publican como [Releases](../../releases) del repositorio, nunca en el PC.

## Cómo lanzar un vídeo

1. Crea o edita un archivo en `pedidos/` (por ejemplo `pedidos/historia1-cap01-03.json`) y súbelo (commit + push). Cualquier cambio en un `.json` de `pedidos/` lanza el proceso.
2. También se puede lanzar a mano: pestaña **Actions** > **Vídeo (guion, imágenes, voz y montaje)** > **Run workflow**, escribiendo la ruta del pedido.
3. Al terminar aparece una release nueva con `video.mp4`, los cortos verticales `corto_N.mp4`, los subtítulos y (si se pidió) el avatar y el banner del canal. El informe con tiempos queda en `trabajos/<id>/informe.md` y el enlace en `trabajos/<id>/enlace_release.txt`.

Ejemplo de pedido (vídeo largo, capítulos 1 a 3 de la historia 1, animación en Kaggle):

```json
{
 "id": "alei-karin-parte1",
 "historia": "01-alei-y-karin",
 "capitulos": [1, 2, 3],
 "motor_imagen": "kaggle",
 "animar": "importantes",
 "canal": false
}
```

Campos:

| Campo | Qué hace |
|---|---|
| `id` | Nombre del trabajo (carpeta `trabajos/<id>`). |
| `historia` | Carpeta en `historias/` con `idea.md`, `indicaciones.md` y, cuando ya exista, `biblia.json` y `capitulos/`. |
| `capitulos` | Lista de capítulos a incluir. Sin este campo, todos (vídeo completo). |
| `prueba` | En lugar de capítulos, un fragmento independiente (título, resumen, palabras). Se usó para el minuto de prueba. |
| `motor_imagen` | `kaggle` (GPU, con animación Wan) o `actions` (CPU de GitHub, en paralelo, solo movimiento 2.5D). |
| `animar` | Con Kaggle: `clave` (solo importancia 3), `importantes` (2 y 3, por defecto), `todas` o `ninguna`. |
| `wan` | Ajustes opcionales de animación: `{"WAN_ALTO": 480, "WAN_ANCHO": 832, "WAN_FRAMES": 73, "WAN_PASOS": 30}`. |
| `canal` | `true` para generar también avatar y banner del canal. |
| `musica` | Ruta opcional a una pista en `musica/` (solo con licencia comercial clara, anotada en `musica/LICENCIAS.md`). |
| `minutos_historia_completa`, `capitulos_historia` | Solo para la primera vez que se crea la biblia de una historia. |

## Pautas de estilo del canal (aprobadas por Adrian)

1. Webtoon ROMÁNTICO coreano: caras realistas y expresivas, luz cálida, lluvia, cafeterías, autobuses, pueblo y ciudad reales. Nada de efectos de poder ni estética de acción (está en el estilo y en los negativos de `pasos/imagenes.py`).
2. Expresiones antes que acción: la animación Wan se pide para miradas, parpadeos, manos, pelo y ropa con el viento y respiración (`kaggle/animar.py`).
3. Ningún plano quieto más de 3,5 s: el montaje parte las escenas largas en tomas de 3,5 s como máximo, con otro encuadre y movimiento de cámara.
4. Voz pausada y cercana: tempo al 94 % y 0,8 s de silencio tras los momentos duros (escenas de importancia 3). Música triste o melancólica muy suave (volumen 6 %) y solo con licencia comercial clara (`musica/LICENCIAS.md`; con `"musica": "auto"` se usa una pista de Kevin MacLeod, CC BY 4.0, y el crédito sale en las notas de la release).
5. Gancho en los primeros 30 s: el vídeo largo empieza con la frase de ruptura y vuelve a la infancia (`"gancho": true`, por defecto en el vídeo que incluye el capítulo 1).
6. Título de conflicto en una frase: opciones en `historias/<h>/titulos.md`.
7. Toque personal: reflexión final escrita en pantalla, editable en `historias/<h>/reflexion.md`.

## Qué hace cada paso

1. **Guion** (`pasos/guion.py`, Gemini, plan gratuito). Con la idea del autor crea la *biblia* (`historias/<h>/biblia.json`): personajes con etiquetas visuales fijas por etapa (niño, joven, adulto) para que se reconozcan en todo el vídeo, lugares y capítulos. Después escribe cada capítulo en primera persona (`historias/<h>/capitulos/NN.md`) y lo divide en escenas de 3 a 4 segundos: texto narrado literal, descripción visual, personajes, plano, movimiento e importancia. Usa el mejor modelo Flash disponible en el plan gratuito y cambia de modelo si uno agota el cupo; cuenta llamadas y errores de cupo en `trabajos/<id>/registro_gemini.json`. La biblia y los capítulos se guardan en el repo y se reutilizan: cada historia se escribe una sola vez.
2. **Imágenes** (`pasos/imagenes.py`). Animagine XL 4.0 (SDXL anime). Primero una *ficha* (retrato de referencia) por personaje y etapa con semilla fija; luego cada escena repite las etiquetas fijas del personaje y usa IP-Adapter Plus Face con su ficha como referencia de cara. También calcula un mapa de profundidad por imagen (Depth Anything V2 Small).
   - En Kaggle: 2 GPU T4 en paralelo.
   - En GitHub Actions (sin GPU): una matriz de hasta 20 trabajos en paralelo, cada uno con una parte de las escenas.
3. **Animación** (`kaggle/animar.py`, solo en Kaggle). Wan 2.2 TI2V-5B convierte la imagen de cada escena elegida en un clip de 3 s con movimiento real (gesto, expresión, cámara). Para caber en una T4, el codificador de texto se usa una vez y se libera, y cada GPU carga solo el transformador y el VAE.
4. **Voz** (`pasos/voz.py`). Por defecto Gemini TTS (voz masculina «Charon», tono narrador sereno y nostálgico), leída por bloques largos para una entonación natural y alineada palabra a palabra con faster-whisper para sincronizar escenas y subtítulos. Si Gemini no responde, usa automáticamente Kokoro-82M (voz `em_alex`), abierta, con tiempos exactos frase a frase.
5. **Montaje** (`pasos/montaje.py`, ffmpeg + OpenCV). Cada escena dura lo que su narración. Si hay clip animado se usa; si no, movimiento 2.5D (profundidad + paralaje + zoom suave, con movimientos de cámara variados según el plano). Subtítulos en MAYÚSCULAS, blancos con borde negro grueso, abajo y frase a frase. Vídeo 1920x1080 a 24 fps. Además crea cortos verticales 1080x1920 de hasta 58 s (fondo desenfocado, imagen en el centro, subtítulos).
6. **Publicación**. Release del repo con los archivos y el informe de tiempos.

## Licencias (todas permiten uso comercial)

| Pieza | Modelo o recurso | Licencia | Notas |
|---|---|---|---|
| Imágenes (elegido) | [Animagine XL 3.1](https://huggingface.co/cagliostrolab/animagine-xl-3.1) | Fair AI Public License 1.0-SD | Elegido tras la comparativa (`trabajos/prueba-1min/control/comparativa.jpg`) por ser el más cercano a la referencia de anime de romance adulto. Las imágenes generadas se pueden usar comercialmente (la FAQ oficial remite a la cláusula de CreativeML Open RAIL++-M: el licenciante no reclama derechos sobre lo generado); si algún día se publicara un modelo derivado, tendría que ser público con la misma licencia. |
| Imágenes (alternativas) | Animagine XL 4.0 y SDXL base 1.0 | CreativeML Open RAIL++-M | Uso comercial permitido; probados en la comparativa. |
| Descartado | FLUX.1-schnell | Apache 2.0 | En Hugging Face está tras un acceso con aceptación de condiciones y hace falta un token de Hugging Face; no se pudo probar. |
| Coherencia de cara | IP-Adapter Plus Face SDXL (h94/IP-Adapter) y su codificador de imagen | Apache 2.0 | |
| VAE en GPU | madebyollin/sdxl-vae-fp16-fix | MIT | Solo en Kaggle (fp16). |
| Profundidad 2.5D | Depth Anything V2 **Small** | Apache 2.0 | Ojo: las versiones Base y Large son CC BY-NC (no comerciales); no cambiar a ellas. |
| Animación | Wan 2.2 TI2V-5B (Wan-AI) | Apache 2.0 | |
| Voz principal | Gemini TTS (API de Google, plan gratuito) | Términos de la API de Gemini | No es un modelo abierto. Según los términos adicionales de la API, Google no reclama la propiedad del contenido generado; en el plan gratuito Google puede usar las peticiones para mejorar sus productos (no enviar datos personales). Revisa los términos vigentes antes de monetizar. |
| Voz de respaldo | Kokoro-82M (hexgrad), voz `em_alex` | Apache 2.0 (modelo y voces) | Totalmente abierta. Para usarla siempre: variable `VOZ_MOTOR=kokoro`. |
| Alineación | faster-whisper (SYSTRAN) y pesos Whisper (OpenAI) | MIT | |
| Guion | Gemini (Flash, plan gratuito) | Términos de la API de Gemini | Historias originales: el guion no copia obras existentes. |
| Fuente de subtítulos | Luckiest Guy (Google Fonts) | Apache 2.0 | `fuentes/LICENSE.txt`. |
| Música | Ninguna por ahora | | Solo pistas con licencia comercial clara (por ejemplo, bibliotecas libres de derechos que permitan monetizar), anotadas en `musica/LICENCIAS.md`. |

En YouTube hay que marcar la casilla de contenido alterado o sintético cuando corresponda.

## Límites y tiempos

- **Kaggle**: 30 h de GPU por semana (se renueva cada sábado, ver `kaggle quota`), sesiones de hasta 12 h, 2 GPU T4 de 16 GB. **Requisito**: la cuenta de Kaggle tiene que estar **verificada por teléfono**; sin eso los kernels se ejecutan sin GPU y sin internet (es lo que pasó en el diagnóstico, ver `informes/diagnostico.md`).
- **GitHub Actions**: minutos ilimitados en repositorio público; cada trabajo dura como máximo 6 h y se pueden ejecutar unos 20 en paralelo.
- **Gemini plan gratuito**: los modelos Pro no tienen cupo gratuito en esta clave; se usan los Flash. La voz por Gemini tiene un cupo diario limitado: un vídeo de 1 hora necesita unas 25 peticiones de voz (bloques de unos 2 minutos y medio); si se agota, el proceso pasa a Kokoro.
- Tiempos medidos: ver la tabla del final, que se actualiza con cada prueba.

### Plan para un vídeo de 1 hora (unas 850 escenas)

- Guion: menos de 1 h.
- Imágenes en Kaggle (estimado, pendiente de medir con GPU): unos 25 a 30 s por imagen en T4, con 2 GPU unas 3,5 h en total.
- Animación Wan: es lo más caro. Con «importantes» (aprox. 40 % de escenas, unas 340) y unos 4 a 6 min por clip en T4, son entre 11 y 17 h con 2 GPU. Para máxima calidad conviene **repartir el vídeo largo en 2 o 3 semanas de cupo**: un pedido por bloque de capítulos (por ejemplo, capítulos 1 a 5 la primera semana, 6 a 10 la segunda, 11 a 14 la tercera), y animar «todas» solo si hay cupo de sobra.
- Voz y montaje en GitHub Actions: 1 a 2 h.

## Estructura

```
pedidos/          pedidos de vídeo (un push aquí lanza el proceso)
historias/<h>/    idea original, indicaciones, biblia y capítulos
trabajos/<id>/    escenas, tiempos e informe de cada vídeo (los medios pesados van a artefactos y releases)
pasos/            guion, imágenes, voz, montaje, informe
kaggle/           kernel de Kaggle y animación Wan
herramientas/     lanzador de Kaggle y diagnósticos
canal/            textos de los perfiles (YouTube, TikTok) y palabras clave
fuentes/          fuente de los subtítulos
informes/         diagnósticos (Kaggle, Gemini)
```

Diagnóstico: cambiar `pedidos/diagnostico.txt` (o lanzar el flujo «Diagnóstico» a mano) comprueba la cuota y la GPU de Kaggle y qué modelos de Gemini responden en el plan gratuito, y deja el informe en `informes/diagnostico.md`.

## Tiempos medidos

Prueba de 1 minuto (`pedidos/prueba-1min.json`, 15 escenas, diciembre de 2026), sin GPU de Kaggle (cuenta sin verificar):

| Paso | Dónde | Tiempo real |
|---|---|---|
| Biblia + capítulo de prueba + escenas | Gemini Flash (gratuito) | unos 15 min la primera vez (8 errores de cupo con reintentos); después se reutiliza |
| Ficha de personaje 1024x1024, 28 pasos | CPU de GitHub Actions | media 47 min por imagen |
| Imagen de escena 1344x768, 28 pasos, IP-Adapter | CPU de GitHub Actions | media 36 min por imagen (unas 1 h 45 min en total con 15 trabajos en paralelo) |
| Imágenes del canal (5 bases) | CPU de GitHub Actions | 28 a 51 min por imagen |
| Voz (Gemini TTS) + alineación whisper medium | CPU de GitHub Actions | 72 s para 1 minuto de audio, alineación 96 % |
| Montaje 2.5D + subtítulos + 2 cortos | CPU de GitHub Actions | unos 3 min |
| Animación Wan 2.2 en Kaggle | T4 | sin medir todavía (requiere la verificación por teléfono) |

Lecciones de la prueba:
- La CPU de GitHub sirve para pruebas y para las imágenes del canal, pero es demasiado lenta para iterar la calidad y para un vídeo de 1 hora: hace falta la GPU de Kaggle.
- Gemini TTS a veces lee en voz alta las instrucciones de estilo: por eso se le envía solo el texto, se recorta lo que lea antes del guion y, si la alineación baja del 85 %, se pide otra lectura (y si no mejora, se usa Kokoro).
- Si una escena falla (por ejemplo, el runner se queda sin memoria), el flujo **Completar vídeo** (`pedidos/completar.json`) reutiliza todo lo ya generado en una ejecución anterior, rehace solo lo que falte y publica de nuevo.
