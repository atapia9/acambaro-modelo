#!/usr/bin/env bash
# Pruebas automaticas de la auditoria de prelanzamiento (2-dic-2026): baterias 1, 2, 4 y 6.
# Solo hace peticiones GET/HEAD y consultas DNS; no envia formularios ni cambia nada.
#   scripts/qa-lanzamiento.sh                              # piloto
#   scripts/qa-lanzamiento.sh https://acambaro.com.mx      # despues del corte
set -uo pipefail

BASE="${1:-https://piloto.acambaro.com.mx}"
BASE="${BASE%/}"
fallas=0
ok()    { printf 'OK     %s\n' "$1"; }
falla() { printf 'FALLA  %s\n' "$1"; fallas=$((fallas + 1)); }
codigo() { curl -s -o /dev/null -m 20 -w '%{http_code}' "$BASE$1"; }

echo "== Bateria 1: conectividad, encabezados e indexacion ($BASE)"
cab="$(curl -sSI -m 20 "$BASE/" | tr -d '\r')"
[ "$(codigo /)" = 200 ] && ok "portada 200" || falla "la portada no responde 200"
for h in strict-transport-security content-security-policy x-content-type-options x-frame-options referrer-policy permissions-policy; do
  grep -qi "^$h:" <<<"$cab" && ok "encabezado $h" || falla "falta el encabezado $h"
done
if [[ "$BASE" == *piloto* ]]; then
  grep -qi '^x-robots-tag:.*noindex' <<<"$cab" && ok "el piloto lleva noindex" || falla "el piloto NO lleva noindex"
else
  grep -qi '^x-robots-tag:.*noindex' <<<"$cab" && falla "PRODUCCION lleva noindex" || ok "produccion sin noindex"
fi
curl -s -m 20 "$BASE/robots.txt" | grep -q '^Sitemap: https://acambaro.com.mx/sitemap.xml' && ok "robots.txt declara el sitemap" || falla "robots.txt sin Sitemap"
sm="$(curl -s -m 20 "$BASE/sitemap.xml")"
grep -qE 'piloto\.|github\.io' <<<"$sm" && falla "el sitemap tiene dominios de prueba" || ok "sitemap solo con acambaro.com.mx"

echo "== Bateria 2 y 6: datos ficticios, marca heredada y legal"
paginas="/ /blog/ /anunciar.html /categoria.html /negocio.html /contacto/ /preguntas-frecuentes/ /sdda/ /sdda/aliados/ /sdda/aliados/proton.html /sdda/diagnostico.html /citas/ /aviso-de-privacidad.html"
for p in $paginas; do
  c="$(codigo "$p")"; [ "$c" = 200 ] || { falla "$p responde $c"; continue; }
  html="$(curl -s -m 20 "$BASE$p")"
  grep -qiE 'negocio de ejemplo|modelo de prueba|524170000000' <<<"$html" && falla "$p tiene texto o datos de prueba"
  grep -qiE 'selector de bloques|99\.99|Blog de WordPress' <<<"$html" && falla "$p tiene restos del mural de pixeles"
  grep -q 'No pertenece ni representa al Gobierno Municipal' <<<"$html" || falla "$p sin deslinde municipal"
  grep -q 'aviso-de-privacidad\|aviso-privacidad' <<<"$html" || falla "$p sin enlace al aviso"
  grep -qE '(informacion|contacto)@acambaro\.com\.mx' <<<"$html" && falla "$p muestra un correo que no existe"
done
datos="$(curl -s -m 20 "$BASE/data/directorio.json")"
grep -qE '"ficticio": *true|"ej-' <<<"$datos" && falla "data/directorio.json publica fichas ficticias" || ok "sin fichas ficticias publicadas"
aviso="$(curl -s -m 20 "$BASE/aviso-de-privacidad.html")"
for t in '20 de marzo de 2025' 'Anticorrupci' 'privacidad@acambaro.com.mx' '20 días hábiles'; do
  grep -q "$t" <<<"$aviso" && ok "aviso: $t" || falla "aviso sin: $t"
done

echo "== Bateria 4: URLs del WordPress actual"
# Inventario tomado de https://acambaro.com.mx/sitemap.xml el 2-dic-2026.
while read -r ruta; do
  read -r c saltos final < <(curl -s -o /dev/null -m 30 -L -w '%{http_code} %{num_redirects} %{url_effective}\n' "$BASE$ruta")
  if [[ "$ruta" == /20* ]]; then printf 'INFO   %s -> %s (entrada de blog, no se migra)\n' "$ruta" "$c"
  elif [ "$c" = 200 ] && [ "$saltos" -le 1 ]; then ok "$ruta -> $final ($saltos salto)"; else falla "$ruta -> $c con $saltos saltos ($final)"; fi
done <<'URLS'
/about/
/preguntas-frecuentes/
/contacto/
/aviso-de-privacidad/
/2026/11/29/vista-previa-nuevo-sitio-acambaro/
/2026/11/25/diagnostico-expres/
/2026/11/20/oferta-especial-conexion-emprendedora-unadm-2026/
/2026/09/06/directorio-negocios-enero-2027/
/2026/04/07/privacidad-digital-para-directivos-alternativa-segura-a-gmail/
/2026/02/20/impulsa-la-transformacion-digital-de-tu-empresa-en-acambaro-con-una-consultoria-gratuita-en-recursos-humanos/
/2025/11/25/video-explicativo-del-proyecto/
/2025/11/05/%e2%9c%88%ef%b8%8f-de-american-airlines-a-acambaro-com-mx-el-poder-de-conectar-tecnologia-vision-y-comunidad/
/2025/07/30/vision-espacio-digital-permanente-acambaro/
URLS

echo "== Pagina 404 y redirecciones (1-ene-2027; regla en deploy/caddy/sitio.caddy, pasos 5 y 5 bis)"
va() { # ruta o URL, codigo y destino esperados
  local u="$1" r; [[ "$u" == http* ]] || u="$BASE$u"
  r="$(curl -s -o /dev/null -m 20 -w '%{http_code} %{redirect_url}' "$u")"
  [ "$r" = "$2 $3" ] && ok "$1 -> $r" || falla "$1 -> $r (se esperaba $2 $3)"
}
W=https://jatapia99-tvcaz.wordpress.com
va / 200 ""; va /sdda/ 200 ""; va /radio/ 200 ""
va /ruta-inventada-prueba 404 ""
curl -s -m 20 "$BASE/ruta-inventada-prueba" | grep -q 'No encontramos esta página' && ok "la 404 es la pagina propia" || falla "la 404 no muestra la pagina propia"
curl -sI -m 20 "$BASE/ruta-inventada-prueba" | grep -qi '^content-security-policy:' && ok "la 404 lleva encabezados de seguridad" || falla "la 404 va sin encabezados de seguridad"
va /2026/11/20/oferta-especial-conexion-emprendedora-unadm-2026/ 302 "$W/2026/11/20/oferta-especial-conexion-emprendedora-unadm-2026/"
va /feed/ 302 "$W/feed/"
va https://sdda.acambaro.com.mx/ 301 https://acambaro.com.mx/sdda/
va "https://sdda.acambaro.com.mx/?utm_source=prueba" 301 "https://acambaro.com.mx/sdda/?utm_source=prueba"

echo "== Correo del dominio (DNS)"
mx="$(dig +short MX acambaro.com.mx)"; spf="$(dig +short TXT acambaro.com.mx | grep spf1)"; dmarc="$(dig +short TXT _dmarc.acambaro.com.mx)"
grep -q protonmail <<<"$mx" && ok "MX en Proton" || falla "MX inesperado: $mx"
grep -q bluetie <<<"$spf" && falla "el SPF aun autoriza a bluetie.com" || ok "SPF sin proveedores heredados"
grep -qE 'p=(quarantine|reject)' <<<"$dmarc" && ok "DMARC con politica" || falla "DMARC sin politica estricta"
grep -q 'rua=' <<<"$dmarc" && ok "DMARC con reportes" || falla "DMARC sin rua"
echo "MANUAL envie un correo a contraloria@acambaro.com.mx desde otra cuenta: debe rebotar (sin catch-all)."

echo; echo "Fallas: $fallas"
[ "$fallas" -eq 0 ]
