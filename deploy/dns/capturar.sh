#!/bin/bash
# Captura los registros DNS publicos de acambaro.com.mx y los compara con la base (C9). Solo lectura.
#   bash deploy/dns/capturar.sh
# Pregunta al servidor de WordPress.com, no a una copia en cache: el TTL que sale es el configurado.
# Salida 0: igual a la base. Salida 3: hay diferencias (despues del corte, solo deben cambiar los A de la raiz).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; Z=acambaro.com.mx; NS="${NS:-ns1.wordpress.com}"; BASE="${BASE:-$D/base-2026-12-20.txt}"
command -v dig >/dev/null || { echo "Falta dig. En Cloud Shell: sudo apt-get install -y dnsutils"; exit 1; }
SAL="${1:-$HOME/dns-$Z-$(date +%Y%m%d-%H%M).txt}"
crudo="$(mktemp)"; trap 'rm -f "$crudo"' EXIT
awk '{print $1, $3}' "$BASE" | sort -u | while read -r n t; do
  dig +noall +answer +time=5 +tries=3 "$n" "$t" "@$NS" </dev/null | awk -v t="$t" '$4==t'
done > "$crudo"
# Mismos nombres por si aparecio un registro A o AAAA que no estaba.
for n in "$Z." "www.$Z." "ensayo.$Z."; do
  for t in A AAAA; do dig +noall +answer +time=5 +tries=3 "$n" "$t" "@$NS" </dev/null | awk -v t="$t" -v n="$n" '$4==t && $1==n'; done
done >> "$crudo"
[ -s "$crudo" ] || { echo "El DNS no respondio. No se guardo nada."; exit 1; }
awk '{n=tolower($1); ttl=$2; t=$4; $1=$2=$3=$4=""; sub(/^ +/,""); gsub(/\\;/,";"); print n, ttl, t, $0}' "$crudo" | LC_ALL=C sort -u > "$SAL"
echo "Guardado: $SAL ($(wc -l < "$SAL" | tr -d ' ') registros)"
if diff <(LC_ALL=C sort -u "$BASE") "$SAL"; then echo "IGUAL a la base del 20-dic-2026"; else
  echo "DIFERENTE: < es la base, > es lo de ahora"; exit 3; fi
