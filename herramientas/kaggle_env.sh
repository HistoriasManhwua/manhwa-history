#!/usr/bin/env bash
# Prepara la autenticación de Kaggle sin imprimir secretos.
# Acepta el token nuevo (KGAT_...) o la clave clásica.
set -euo pipefail
mkdir -p ~/.kaggle
if [[ "${KAGGLE_KEY:-}" == KGAT_* ]]; then
  echo "KAGGLE_API_TOKEN=${KAGGLE_KEY}" >> "$GITHUB_ENV"
  printf '%s' "$KAGGLE_KEY" > ~/.kaggle/access_token
  chmod 600 ~/.kaggle/access_token
  echo "Kaggle: usando token de API (KGAT_)"
else
  python3 - <<'PY'
import json, os
p = os.path.expanduser("~/.kaggle/kaggle.json")
json.dump({"username": os.environ["KAGGLE_USERNAME"], "key": os.environ["KAGGLE_KEY"]}, open(p, "w"))
os.chmod(p, 0o600)
PY
  echo "Kaggle: usando clave clásica"
fi
