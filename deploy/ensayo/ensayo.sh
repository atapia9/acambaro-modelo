#!/bin/bash
# Ensayo del corte con vuelta atras cronometrada (C11). Se corre en la Mac. Guia: LEEME.md
#   bash deploy/ensayo/ensayo.sh antes    revisa que todo este listo (no cambia nada)
#   bash deploy/ensayo/ensayo.sh ida      publica ensayo.acambaro.com.mx y arranca el cronometro
#   bash deploy/ensayo/ensayo.sh vuelta   lo deshace, comprueba y detiene el cronometro
# "vuelta" se puede correr en cualquier momento, aunque "ida" haya fallado a la mitad.
# No toca la raiz, www, sdda ni piloto. El registro DNS lo agrega y lo borra Armando a mano.
set -euo pipefail
P=piloto-web-armando-2026; Z=us-central1-a; VM=piloto-web; IP=35.209.123.194
H=ensayo.acambaro.com.mx; NS="ns1.wordpress.com ns2.wordpress.com ns3.wordpress.com"
D="$(cd "$(dirname "$0")/.." && pwd)"; E="${ESTADO:-$HOME/ensayo-acambaro}"; PAUSA="${PAUSA:-5}"; TOPE="${TOPE:-900}"
mkdir -p "$E"
ahora() { date +%s; }
mmss() { printf '%d min %02d s' $(($1/60)) $(($1%60)); }
decir() { echo "$*"; echo "$(date '+%H:%M:%S') $*" >> "$E/registro.txt"; }
vm() { gcloud compute ssh $VM --zone=$Z --project=$P --quiet --command="sudo bash -s"; }
# Se pregunta solo a los servidores de WordPress.com. No abrir ensayo.* antes de tiempo en el navegador:
# el comodin quedaria guardado hasta 4 horas en el DNS de tu red.
registro() { dig +noall +answer +time=5 +tries=2 "$H" A "@$1" </dev/null | awk -v h="$H." -v ip=$IP 'tolower($1)==h && $4=="A" && $5==ip{print "si"}'; }
codigo() { curl -s -o /dev/null -m 15 -w '%{http_code} %{redirect_url}' "$@" 2>/dev/null || true; }
vecinos() {   # el piloto y el atajo de SDDA deben seguir igual
  local m=0
  [ "$(codigo https://piloto.acambaro.com.mx/)" = "200 " ] && echo "OK  piloto" || { echo "FALLA  piloto"; m=1; }
  [ "$(codigo https://piloto.acambaro.com.mx/api/salud)" = "200 " ] && echo "OK  formularios" || { echo "FALLA  formularios"; m=1; }
  [ "$(codigo https://sdda.acambaro.com.mx/)" = "302 https://piloto.acambaro.com.mx/sdda/" ] && echo "OK  sdda" || { echo "FALLA  sdda"; m=1; }
  return $m
}

case "${1:-}" in
antes)
  mal=0
  echo "== Respaldo (C7)"
  gcloud storage ls -l "gs://respaldo-$P/" --project=$P | python3 -c '
import sys, datetime as d
f=[l.split() for l in sys.stdin if ".gpg" in l]
if not f: sys.exit("FALLA  no hay copias")
u=max(f,key=lambda x:x[1]); h=(d.datetime.now(d.timezone.utc)-d.datetime.strptime(u[1],"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=d.timezone.utc)).total_seconds()/3600
print("Ultima copia: hace %.0f horas (%d en total)"%(h,len(f))); sys.exit("FALLA  tiene mas de 26 horas" if h>26 else print("OK  respaldo"))' || mal=1
  echo "== DNS (C9)"; bash "$D/dns/capturar.sh" "$E/dns-antes.txt" || mal=1
  bash "$D/validar-corte.sh" || mal=1
  echo "== Sitios"; vecinos || mal=1
  [ $mal = 0 ] && decir "LISTO PARA EL ENSAYO" || { decir "NO EMPEZAR: hay pendientes arriba"; exit 1; };;
ida)
  [ ! -f "$E/inicio" ] || { echo "Ya hay un ensayo empezado. Corre: bash $0 vuelta"; exit 1; }
  read -r -p "Escribe ENSAYO para empezar: " ok; [ "$ok" = ENSAYO ] || { echo "Sin cambios."; exit 0; }
  decir "Caddy: agregando $H"
  vm <<'REMOTO'
set -eu
C=/etc/caddy/Caddyfile; B=$C.antes-ensayo.bak
! grep -q 'ensayo\.acambaro' $C || { echo "El Caddyfile ya tiene el ensayo: corre vuelta primero"; exit 1; }
cp -p $C $B; n=$(mktemp); cat $C > "$n"
printf '\nensayo.acambaro.com.mx {\n\timport sitio\n\theader X-Robots-Tag "noindex, nofollow"\n}\n' >> "$n"
caddy validate --config "$n" --adapter caddyfile >/dev/null 2>&1 || { rm -f "$n"; echo "No valida; no se cambio nada"; exit 1; }
cat "$n" > $C; rm -f "$n"
systemctl reload caddy || { cat $B > $C; systemctl reload caddy; echo "Fallo la recarga; se restauro"; exit 1; }
echo "OK  Caddy recargado"
REMOTO
  ahora > "$E/inicio"; ini=$(cat "$E/inicio"); decir "CRONOMETRO EN MARCHA"
  echo; echo ">>> En WordPress.com > Dominios > acambaro.com.mx > Registros DNS, AGREGA:"
  echo ">>>   Tipo A   Nombre ensayo   Valor $IP   TTL 300"; echo "Espero a que aparezca (no hace falta oprimir nada)..."
  for s in $NS; do until [ "$(registro "$s")" = si ]; do
    [ $(($(ahora)-ini)) -lt "$TOPE" ] || { decir "ALTO: pasaron 15 minutos sin DNS. Corre: bash $0 vuelta"; exit 1; }; sleep "$PAUSA"; done; done
  decir "DNS visto a los $(mmss $(($(ahora)-ini)))"
  # Caddy ya intento el certificado antes del DNS y espacia los reintentos: reiniciarlo lo pide de inmediato.
  echo "systemctl restart caddy && echo 'OK  Caddy reiniciado'" | vm
  until [ "$(codigo --resolve "$H:443:$IP" "https://$H/")" = "200 " ]; do
    [ $(($(ahora)-ini)) -lt "$TOPE" ] || { decir "ALTO: pasaron 15 minutos sin certificado. Corre: bash $0 vuelta"; exit 1; }; sleep "$PAUSA"; done
  decir "IDA CORRECTA a los $(mmss $(($(ahora)-ini))): $H responde 200 con certificado valido"
  vecinos || decir "ALTO: fallo un sitio vecino"
  echo; echo "Sigue de inmediato: bash $0 vuelta";;
vuelta)
  v=$(ahora); ini=$(cat "$E/inicio" 2>/dev/null || echo "$v"); decir "VUELTA ATRAS EN MARCHA"
  echo; echo ">>> En WordPress.com > Registros DNS, BORRA solo el registro A  ensayo -> $IP"
  echo ">>> No toques ningun otro registro. Espero a que desaparezca..."
  for s in $NS; do while :; do
    # Sin respuesta del servidor no cuenta como borrado.
    if dig +noall +answer +time=5 +tries=2 acambaro.com.mx A "@$s" </dev/null | grep -q . && [ -z "$(registro "$s")" ]; then break; fi
    [ $(($(ahora)-v)) -lt "$TOPE" ] || { decir "ALTO: el registro sigue en el DNS despues de 15 minutos"; exit 1; }; sleep "$PAUSA"; done; done
  decir "DNS restaurado a los $(mmss $(($(ahora)-v)))"
  vm <<'REMOTO'
set -eu
C=/etc/caddy/Caddyfile; B=$C.antes-ensayo.bak
if grep -q 'ensayo\.acambaro' $C; then
  caddy validate --config $B --adapter caddyfile >/dev/null 2>&1 || { echo "El respaldo no valida: no se cambio nada"; exit 1; }
  cat $B > $C; systemctl reload caddy; cmp -s $B $C; echo "OK  Caddyfile restaurado"
else echo "OK  el Caddyfile no tenia el ensayo"; fi
systemctl is-active --quiet caddy && echo "OK  Caddy activo"
REMOTO
  mal=0; vecinos || mal=1; bash "$D/dns/capturar.sh" "$E/dns-despues.txt" || mal=1
  f=$(ahora); rm -f "$E/inicio"; echo
  decir "Vuelta atras: $(mmss $((f-v))) | Ensayo completo: $(mmss $((f-ini)))"
  if [ $mal = 0 ] && [ $((f-ini)) -le 900 ]; then decir "ENSAYO APROBADO (meta: 15 minutos o menos)"; else decir "ENSAYO NO APROBADO: revisa lo marcado o el tiempo"; exit 1; fi
  echo "Registro: $E/registro.txt";;
*) sed -n '2,8p' "$0"; exit 1;;
esac
