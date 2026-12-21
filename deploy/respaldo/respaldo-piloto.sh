#!/bin/bash
# Copia diaria cifrada de lo que solo existe en la VM, a un bucket privado de Cloud Storage.
# Se instala en /usr/local/sbin/ con instalar.sh y la lanza respaldo-piloto.timer.
#
# Sube con la API de Cloud Storage y ifGenerationMatch=0: a la cuenta de la VM le basta con
# poder CREAR archivos. No puede leer, sobrescribir ni borrar las copias anteriores.
# /etc/formularios.env y /etc/denue.env quedan fuera a proposito: guardan claves.
set -euo pipefail
umask 077

BUCKET="${BUCKET:-respaldo-piloto-web-armando-2026}"
CLAVE="${CLAVE:-/root/.respaldo-clave}"
RAIZ="${RAIZ:-}"          # solo para las pruebas
METADATA="${METADATA:-http://metadata.google.internal}"
STORAGE="${STORAGE:-https://storage.googleapis.com}"

[ -s "$CLAVE" ] || { echo "Falta la frase de cifrado en $CLAVE" >&2; exit 1; }
NOMBRE="piloto-$(date -u +%Y%m%d-%H%M%S).tar.gz.gpg"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

DATOS="$(readlink -f "$RAIZ/var/lib/formularios")"
[ -d "$DATOS" ] || { echo "No existe $RAIZ/var/lib/formularios" >&2; exit 1; }
mkdir -p "$TMP/copia/formularios"

# Copia consistente de la base del directorio aunque se este usando.
if [ -f "$DATOS/directorio.sqlite" ]; then
  python3 - "$DATOS/directorio.sqlite" "$TMP/copia/formularios/directorio.sqlite" <<'PY'
import sqlite3, sys
origen = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
destino = sqlite3.connect(sys.argv[2])
origen.backup(destino)
estado = destino.execute("PRAGMA integrity_check").fetchone()[0]
destino.close(); origen.close()
sys.exit(0 if estado == "ok" else "La copia de la base no paso integrity_check: " + estado)
PY
fi
find "$DATOS" -maxdepth 1 -type f -name '*.jsonl' -exec cp -p {} "$TMP/copia/formularios/" \;

for ruta in etc/caddy etc/systemd/system/formularios.service etc/systemd/system/denue-sync.service \
            etc/systemd/system/denue-sync.timer etc/logrotate.d/caddy-acceso var/lib/directorio-publico; do
  [ -e "$RAIZ/$ruta" ] || { echo "Aviso: no existe /$ruta"; continue; }
  mkdir -p "$TMP/copia/$(dirname "$ruta")"
  cp -a "$RAIZ/$ruta" "$TMP/copia/$ruta"
done
( cd "$TMP/copia" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > "$TMP/SHA256SUMS"
mv "$TMP/SHA256SUMS" "$TMP/copia/SHA256SUMS"

tar -czf "$TMP/copia.tar.gz" -C "$TMP/copia" .
gpg --batch --yes --quiet --no-symkey-cache --homedir "$TMP" --pinentry-mode loopback \
  --passphrase-file "$CLAVE" --symmetric --cipher-algo AES256 -o "$TMP/$NOMBRE" "$TMP/copia.tar.gz"

TOKEN="$(curl -fsS -m 20 -H 'Metadata-Flavor: Google' \
  "$METADATA/computeMetadata/v1/instance/service-accounts/default/token" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')"
# El token va por la entrada estandar, para que no se vea en la lista de procesos.
printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" |
  curl -fsS -m 600 --retry 3 -K - -o /dev/null -X POST -T "$TMP/$NOMBRE" \
    -H 'Content-Type: application/octet-stream' \
    "$STORAGE/upload/storage/v1/b/$BUCKET/o?uploadType=media&ifGenerationMatch=0&name=$NOMBRE"
echo "Respaldo subido: $NOMBRE ($(stat -c %s "$TMP/$NOMBRE") bytes)"
