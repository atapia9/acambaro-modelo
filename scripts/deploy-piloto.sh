#!/usr/bin/env bash
# Publica en la VM de GCP los archivos versionados en git (el estado del commit actual).
# Se usa desde GitHub Actions, y tambien a mano desde la Mac:  scripts/deploy-piloto.sh
#
# Variables opcionales:
#   DEPLOY_HOST  destino SSH (por omision: el alias "piloto-web" de ~/.ssh/config)
#   DEPLOY_PATH  carpeta servida por Caddy (por omision: /var/www/piloto)
set -euo pipefail

DEPLOY_HOST="${DEPLOY_HOST:-piloto-web}"
DEPLOY_PATH="${DEPLOY_PATH:-/var/www/piloto}"

cd "$(git rev-parse --show-toplevel)"

# Lista BLANCA: solo lo que el sitio necesita (paginas, estilos, scripts, imagenes, datos).
# Documentos internos (docs/, *.md, infra/, scripts/) NO se publican en el servidor.
FILES="$(git ls-files | grep -E '^(robots\.txt|sitemap\.xml|llms\.txt|[^/]+\.html|(sdda|sdda/aliados|diagnostico-expres|citas|contacto|preguntas-frecuentes|blog|radio)/[^/]+\.html|blog/[^/]+/index\.html|blog/feed\.xml|radio/audio/[a-z0-9-]+\.mp3|assets/(css|js|img)/[^/]+\.(css|js|svg|png|jpg|webp)|data/[^/]+\.json)$')"
[ -n "$FILES" ] || { echo "Nada que publicar"; exit 1; }

echo "Publicando $(echo "$FILES" | wc -l | tr -d ' ') archivos (commit $(git rev-parse --short HEAD)) en $DEPLOY_HOST:$DEPLOY_PATH"

# Lo que corre en la VM. El paquete .tar.gz llega por la entrada estandar.
REMOTE='set -euo pipefail
cd "$1"
tmp="$(mktemp)"; trap "rm -f \"$tmp\"" EXIT
cat > "$tmp"
# 1) Escribir encima: el sitio nunca queda vacio durante el despliegue.
tar -xzf "$tmp" --no-same-owner -m
# 2) Borrar lo que ya no esta en el repositorio.
comm -23 <(find . -type f | sed "s|^\./||" | sort) <(tar -tzf "$tmp" | sort) |
  while IFS= read -r f; do rm -f -- "$f"; echo "  borrado: $f"; done
find . -mindepth 1 -type d -empty -delete
chmod -R u=rwX,go=rX .
echo "Listo: $(find . -type f | wc -l) archivos en $1"'

echo "$FILES" | COPYFILE_DISABLE=1 tar -czf - --no-xattrs -T - | \
  ssh "$DEPLOY_HOST" "bash -c $(printf '%q' "$REMOTE") deploy $(printf '%q' "$DEPLOY_PATH")"
