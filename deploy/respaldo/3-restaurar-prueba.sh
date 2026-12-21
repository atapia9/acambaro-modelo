#!/bin/bash
# Paso 3, en Cloud Shell: baja la copia mas reciente, la descifra y comprueba que sirve.
# No toca la VM. Al terminar borra todo, porque son datos personales.
# Uso: bash 3-restaurar-prueba.sh            (o con la ruta de un .gpg ya descargado)
set -euo pipefail
umask 077
B=gs://respaldo-piloto-web-armando-2026
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
if [ $# -ge 1 ]; then cp "$1" "$T/copia.gpg"; else
  U="$(gcloud storage ls "$B/" | sort | tail -1)"; [ -n "$U" ] || { echo "El bucket esta vacio" >&2; exit 1; }
  echo "Copia: $U"; gcloud storage cp "$U" "$T/copia.gpg"
fi
if [ -n "${CLAVE:-}" ]; then X=(--batch --pinentry-mode loopback --passphrase-file "$CLAVE"); else
  read -rs -p "Frase de cifrado: " f; echo; printf '%s\n' "$f" > "$T/f"; unset f
  X=(--batch --pinentry-mode loopback --passphrase-file "$T/f"); fi
mkdir "$T/r"
gpg --quiet --homedir "$T" "${X[@]}" --decrypt "$T/copia.gpg" | tar -xz -C "$T/r"
( cd "$T/r" && sha256sum --quiet -c SHA256SUMS ) && echo "OK  todos los archivos coinciden con sus sumas"
find "$T/r/formularios" -name '*.jsonl' -exec wc -l {} + | sed "s#$T/r/##"
python3 - "$T/r/formularios/directorio.sqlite" <<'PY'
import os, sqlite3, sys
if not os.path.exists(sys.argv[1]): sys.exit("Aviso: la copia no trae directorio.sqlite")
c = sqlite3.connect(sys.argv[1])
print("Base:", c.execute("PRAGMA integrity_check").fetchone()[0], "-", c.execute("SELECT count(*) FROM fichas").fetchone()[0], "fichas")
PY
[ -f "$T/r/etc/caddy/Caddyfile" ] && [ -f "$T/r/etc/caddy/sitio.caddy" ] && echo "OK  configuracion de Caddy presente"
echo "Restauracion de prueba terminada. Anota la fecha en deploy/ESTADO.md (C7)."
