#!/usr/bin/env bash
# Ejecuta un comando guardando su salida; si falla, deja el final del registro como anotación
# de error de GitHub (se puede leer sin permisos especiales desde la API pública de check-runs).
LOG=$(mktemp)
"$@" 2>&1 | tee "$LOG"
RC=${PIPESTATUS[0]}
if [ "$RC" -ne 0 ]; then
  MSG=$(tail -c 3500 "$LOG" | sed -e 's/%/%25/g' | sed -e ':a;N;$!ba;s/\n/%0A/g' -e 's/\r/%0D/g')
  echo "::error title=Fallo en $1::${MSG}"
fi
exit $RC
