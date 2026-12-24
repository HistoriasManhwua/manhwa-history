#!/usr/bin/env python3
"""Calcula el reparto en paralelo (matriz de GitHub Actions) para fichas y escenas."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
tdir = sys.argv[1]
max_partes = int(sys.argv[2]) if len(sys.argv) > 2 else 20
esc = json.load(open(f"{tdir}/escenas.json", encoding="utf-8"))
biblia = json.load(open(f"historias/{esc['historia']}/biblia.json", encoding="utf-8"))
from imagenes import personajes_de, resolver
pers = personajes_de(biblia)
claves = sorted({resolver(e["personajes"][0], pers) for e in esc["escenas"]
                     if len(e.get("personajes", [])) == 1 and e.get("plano") != "detalle"} - {None})
n_esc = len(esc["escenas"])
p_esc = max(1, min(max_partes, n_esc))
p_fic = max(1, min(max_partes, len(claves)))
out = os.environ.get("GITHUB_OUTPUT", "/dev/stdout")
with open(out, "a") as f:
    f.write(f"escenas={json.dumps(list(range(p_esc)))}\n")
    f.write(f"n_escenas={p_esc}\n")
    f.write(f"fichas={json.dumps(list(range(p_fic)))}\n")
    f.write(f"n_fichas={p_fic}\n")
print(n_esc, "escenas;", len(claves), "fichas:", claves)
