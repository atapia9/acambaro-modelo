#!/bin/bash
# Prueba Caddyfile.produccion y Caddyfile.piloto en local, sin DNS, certificados ni VM: no toca nada real.
#   bash deploy/caddy/pruebas/probar.sh            usa el caddy instalado
#   CADDY=/ruta/caddy bash deploy/caddy/pruebas/probar.sh
set -euo pipefail
CADDY="${CADDY:-caddy}"; PUERTO="${PUERTO:-18080}"
D="$(cd "$(dirname "$0")/../../.." && pwd)"; T="$(mktemp -d)"; pid=""; fallas=0
trap '[ -z "$pid" ] || kill "$pid" 2>/dev/null || true; rm -rf "$T"' EXIT
mkdir -p "$T/sitio" "$T/datos/actual" "$T/log"
# Mismos archivos que publica scripts/deploy-piloto.sh (su lista blanca).
blanca="$(sed -n "s/^FILES=.*grep -E '\(.*\)')\"\$/\1/p" "$D/scripts/deploy-piloto.sh")"
[ -n "$blanca" ] || { echo "No se pudo leer la lista blanca"; exit 1; }
(cd "$D" && git ls-files | grep -E "$blanca" | tar -cf - -T -) | tar -xf - -C "$T/sitio"
sed -e "s|/var/log/caddy|$T/log|" -e "s|/var/www/piloto|$T/sitio|" -e "s|/var/lib/directorio-publico|$T/datos|" \
  "$D/deploy/caddy/sitio.caddy" > "$T/sitio.caddy"

ver() { # nombre, host, ruta, codigo y destino esperados, [metodo]
  local r; r="$(curl -s -o "$T/cuerpo" -D "$T/cab" -m 10 -X "${6:-GET}" -H "Host: $2" -w '%{http_code}' "http://127.0.0.1:$PUERTO$3")"
  r="$r $(tr -d '\r' < "$T/cab" | sed -n 's/^[Ll]ocation: //p')"
  if [ "$r" = "$4 $5" ]; then echo "OK     $1"; else echo "FALLA  $1: '$r' (se esperaba '$4 $5')"; fallas=$((fallas + 1)); fi
}
que() { if eval "$2"; then echo "OK     $1"; else echo "FALLA  $1"; fallas=$((fallas + 1)); fi; }

for c in produccion piloto; do
  echo "== Caddyfile.$c"
  # Validacion del archivo real (solo cambian las rutas de disco) y copia en HTTP para probarlo.
  sed "s|/etc/caddy|$T|" "$D/deploy/caddy/Caddyfile.$c" > "$T/validar"
  "$CADDY" validate --config "$T/validar" --adapter caddyfile >"$T/val" 2>&1 && echo "OK     caddy validate" || { cat "$T/val"; exit 1; }
  sed -e "s|admin localhost:2019|admin off|" -e "s|^\([a-z.]*acambaro\.com\.mx\) {|http://\1:$PUERTO {|" "$T/validar" > "$T/Caddyfile"
  "$CADDY" run --config "$T/Caddyfile" --adapter caddyfile >"$T/caddy.log" 2>&1 & pid=$!
  listo=""; for _ in $(seq 50); do curl -s -o /dev/null "http://127.0.0.1:$PUERTO/" && { listo=1; break; }; sleep 0.1; done
  [ -n "$listo" ] && kill -0 "$pid" 2>/dev/null || { echo "Caddy no arranco (¿puerto $PUERTO ocupado?)"; tail -5 "$T/caddy.log"; exit 1; }
  W=https://jatapia99-tvcaz.wordpress.com
  if [ $c = produccion ]; then H=acambaro.com.mx; A="301 https://acambaro.com.mx"; else H=piloto.acambaro.com.mx; A="302 https://piloto.acambaro.com.mx"; fi

  for p in / /sdda/ /radio/ /contacto/ /blog/ /acerca-del-directorio.html /assets/css/estilo.css; do ver "$p" $H "$p" 200 ""; done
  for p in /ruta-inventada-prueba /a/b/c/ /2025/07/30/vision-espacio-digital-permanente-acambaro/ /2026/ /category/uncategorized/ /author/x/ /wp-admin/ /feed/otro /assets/img/; do
    ver "404 $p" $H "$p" 404 ""; que "  con la pagina propia" "grep -q 'No encontramos esta página' '$T/cuerpo'"
  done
  que "404 con encabezados de seguridad" "grep -qi '^content-security-policy:' '$T/cab' && grep -qi '^strict-transport-security:' '$T/cab' && grep -qi '^x-frame-options: deny' '$T/cab'"
  que "404 sin encabezado Server" "! grep -qi '^server:' '$T/cab'"
  if [ $c = piloto ]; then que "404 del piloto con noindex" "grep -qi '^x-robots-tag: noindex' '$T/cab'"; else que "404 de produccion sin X-Robots-Tag" "! grep -qi '^x-robots-tag:' '$T/cab'"; fi
  # Entradas del inventario de qa-lanzamiento.sh, menos la que ya tiene 301 y la que WordPress retiro.
  for p in $(grep -E '^/20' "$D/scripts/qa-lanzamiento.sh" | grep -vE '/2026/11/25/diagnostico-expres/|/2025/07/30/') /category/acambaro-com-mx/ /category/noticias-y-actualizaciones-del-proyecto/ /feed/ /feed /wp-content/uploads/2026/02/humand.png; do
    ver "WordPress ${p:0:60}" $H "$p" 302 "$W$p"
  done
  ver "WordPress conserva la consulta" $H "/feed/?utm_source=x" 302 "$W/feed/?utm_source=x"
  ver "aviso" $H /aviso-de-privacidad/ 301 /aviso-de-privacidad.html
  ver "diagnostico" $H /diagnostico/ 301 /sdda/diagnostico.html
  ver "about" $H /about/ 301 /sdda/
  ver "entrada vieja del diagnostico" $H "/2026/11/25/diagnostico-expres/?utm_source=x" 301 "/diagnostico-expres/?utm_source=x"
  for p in /README.md /.env /api/nada; do ver "interno $p" $H "$p" 404 ""; que "  sin cuerpo" "[ ! -s '$T/cuerpo' ]"; done
  ver "datos inexistentes" $H /datos/no-existe.json 404 ""
  ver "POST a una pagina" $H / 405 "" POST
  ver "POST a una ruta inventada" $H /ruta-inventada-prueba 405 "" POST
  # El receptor no corre aqui: 502 prueba que /api/* si llega al reenvio.
  ver "api/salud va al receptor" $H /api/salud 502 ""
  ver "sdda" sdda.acambaro.com.mx / ${A%% *} "${A#* }/sdda/"
  ver "sdda con UTM" sdda.acambaro.com.mx "/?utm_source=prueba" ${A%% *} "${A#* }/sdda/?utm_source=prueba"
  ver "sdda con ruta" sdda.acambaro.com.mx /servicios.html ${A%% *} "${A#* }/sdda/servicios.html"
  [ $c = piloto ] || ver "www" www.acambaro.com.mx "/x?y=1" 301 "https://acambaro.com.mx/x?y=1"
  kill "$pid"; wait "$pid" 2>/dev/null || true; pid=""
done
echo; echo "Fallas: $fallas"; [ "$fallas" -eq 0 ] && echo "PRUEBA CORRECTA"
