#!/usr/bin/env python3
"""Lista las escenas sin imagen y deja la matriz para GitHub Actions."""
import json, os, sys
t = sys.argv[1]
esc = json.load(open(f"{t}/escenas.json", encoding="utf-8"))["escenas"]
faltan = [e["id"] for e in esc if not os.path.exists(f"{t}/medios/imagenes/{e['id']}.png")]
print("Faltan:", faltan)
with open(os.environ.get("GITHUB_OUTPUT", "/dev/stdout"), "a") as f:
    f.write(f"faltan={json.dumps(faltan)}\n")
    f.write(f"hay={'true' if faltan else 'false'}\n")
