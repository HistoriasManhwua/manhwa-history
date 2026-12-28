"""Revisión automática del audio de un vídeo ya montado (28/12/2026, Adrian: «hay problemas con el audio… revisar que vaya bien todo»).
Descarga video.mp4 de un release, transcribe la narración con faster-whisper y la compara palabra a palabra con el guion
(trabajos/<id>/escenas.json). Avisa de:
  - frases que faltan, sobran (repeticiones, instrucciones leídas en voz alta) o suenan distinto al guion;
  - silencios largos en mitad de la narración y cortes bruscos;
  - saturación (muestras al máximo) y saltos de volumen entre bloques de voz.
Escribe informes/audio_<id>.md con el minuto de cada problema. Uso: python herramientas/revisar_audio.py <id> <tag_release>"""
import os, sys, json, re, subprocess, difflib, unicodedata, urllib.request
import numpy as np, soundfile as sf
ID, TAG = sys.argv[1], sys.argv[2]
REPO = os.environ.get('GITHUB_REPOSITORY', 'HistoriasManhwua/manhwa-history')
TOKEN = os.environ['GH_TOKEN']
os.makedirs('informes', exist_ok=True)


def api(url, acc='application/vnd.github+json'):
    r = urllib.request.Request(url, headers={'Authorization': f'Bearer {TOKEN}', 'Accept': acc})
    return urllib.request.urlopen(r, timeout=600)


rel = json.load(api(f'https://api.github.com/repos/{REPO}/releases/tags/{TAG}'))
aid = [a['id'] for a in rel['assets'] if a['name'] == 'video.mp4'][0]
with open('/tmp/v.mp4', 'wb') as f:
    r = api(f'https://api.github.com/repos/{REPO}/releases/assets/{aid}', 'application/octet-stream')
    while True:
        b = r.read(1 << 20)
        if not b: break
        f.write(b)
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', '/tmp/v.mp4', '-vn', '-ac', '1', '-ar', '16000', '/tmp/a.wav'], check=True)
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', '/tmp/v.mp4', '-vn', '-ac', '1', '-ar', '44100', '/tmp/a44.wav'], check=True)
os.remove('/tmp/v.mp4')

mm = lambda t: f'{int(t // 60)}:{int(t % 60):02d}'
norm = lambda w: re.sub(r'[^a-zñ0-9]', '', ''.join(c for c in unicodedata.normalize('NFD', w.lower()) if unicodedata.category(c) != 'Mn'))

esc = json.load(open(f'trabajos/{ID}/escenas.json', encoding='utf-8'))['escenas']
tiempos = json.load(open(f'trabajos/{ID}/tiempos.json', encoding='utf-8')).get('escenas', {})
guion, ref = [], []   # palabras del guion y su escena
for e in esc:
    for w in e.get('texto', '').split():
        if norm(w): guion.append(norm(w)); ref.append(e['id'])

from faster_whisper import WhisperModel
m = WhisperModel(os.environ.get('WHISPER', 'small'), device='cpu', compute_type='int8')
segs, _ = m.transcribe('/tmp/a.wav', language='es', word_timestamps=True, vad_filter=False, beam_size=5,
                       initial_prompt=' '.join(e.get('texto', '') for e in esc[:3])[:200])
oido, t_oido = [], []
for s in segs:
    for w in s.words or []:
        if norm(w.word): oido.append(norm(w.word)); t_oido.append(w.start)
print('palabras guion', len(guion), '· oídas', len(oido), flush=True)

probs = []
sm = difflib.SequenceMatcher(None, guion, oido, autojunk=False)
iguales = sum(b.size for b in sm.get_matching_blocks())
for op, a1, a2, b1, b2 in sm.get_opcodes():
    if op == 'equal': continue
    n = max(a2 - a1, b2 - b1)
    if n < 3: continue   # una o dos palabras distintas suelen ser errores de la transcripción, no del audio
    t = t_oido[min(b1, len(t_oido) - 1)] if t_oido else 0
    tipo = {'delete': 'falta en el audio', 'insert': 'sobra (no está en el guion)', 'replace': 'suena distinto al guion'}[op]
    probs.append((t, tipo, ' '.join(guion[a1:a2])[:160], ' '.join(oido[b1:b2])[:160], ref[min(a1, len(ref) - 1)]))

# señal: saturación, silencios en mitad de la narración y saltos de volumen
d, sr = sf.read('/tmp/a44.wav')
sat = float((np.abs(d) > 0.985).mean())
hop = sr // 10
rms = np.array([np.sqrt((d[i:i + hop] ** 2).mean()) for i in range(0, len(d) - hop, hop)])
voz = rms > 0.02
fin_voz = (np.where(voz)[0][-1] / 10) if voz.any() else 0
i = 0
while i < len(rms):
    if not voz[i]:
        j = i
        while j < len(rms) and not voz[j]: j += 1
        if (j - i) / 10 >= 2.2 and 3 < i / 10 < fin_voz - 3:
            probs.append((i / 10, 'silencio largo', f'{(j - i) / 10:.1f} s sin sonido', '', ''))
        i = j
    else: i += 1
# volumen medio por bloque de 20 s
bl = [float(np.median(rms[k:k + 200][voz[k:k + 200]])) for k in range(0, len(rms), 200) if voz[k:k + 200].sum() > 50]
for k in range(1, len(bl)):
    if bl[k - 1] > 0 and abs(20 * np.log10(bl[k] / bl[k - 1])) > 4.5:
        probs.append((k * 20, 'salto de volumen', f'{20 * np.log10(bl[k] / bl[k - 1]):+.1f} dB respecto a los 20 s anteriores', '', ''))

# crujidos (como una radio vieja): impulsos en la banda alta
from scipy.signal import butter, sosfilt
hh = sosfilt(butter(6, 3000, 'hp', fs=sr, output='sos'), d)
nn = int(sr * 0.1); fr = len(hh) // nn; H = hh[:fr * nn].reshape(fr, nn)
ku = ((H - H.mean(1, keepdims=True)) ** 4).mean(1) / (H.var(1) ** 2 + 1e-12)
mal, i = ku > 55, 0
while i < fr:
    if mal[i] and mal[i:i + 10].sum() >= 3:
        probs.append((i / 10, 'crujido (suena rayado)', f'{int(mal[i:i + 10].sum())} impulsos en 1 s', '', '')); i += 10
    else: i += 1
probs.sort()
L = [f'# Revisión de audio · {ID} · {TAG}', '',
     f'Coincidencia del audio con el guion: **{iguales / max(1, len(guion)):.0%}** ({len(guion)} palabras en el guion, {len(oido)} oídas).',
     f'Muestras saturadas: {sat:.3%} (bien: menos del 0,1 %).', '', f'**{len(probs)} avisos**', '']
for t, tipo, a, b, e in probs:
    L.append(f'- **{mm(t)}** · {tipo}' + (f' · escena {e}' if e else '') + (f'\n  - guion: «{a}»' if a else '') + (f'\n  - se oye: «{b}»' if b else ''))
open(f'informes/audio_{ID}.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L[:40]))
