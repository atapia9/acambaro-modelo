#!/bin/bash
# Monitoreo externo del sitio con Google Cloud (C8). Se corre en Cloud Shell. No toca la VM ni el DNS.
#   bash monitoreo.sh instalar correo1 correo2   verificaciones del piloto y alerta por correo
#   bash monitoreo.sh prueba                     verificacion que falla a proposito, para recibir el correo
#   bash monitoreo.sh quitar-prueba              borra esa verificacion
#   bash monitoreo.sh corte                      suma acambaro.com.mx y www (SOLO despues del corte)
#   bash monitoreo.sh ver                        lista lo que hay
# Se puede repetir: lo que ya existe no se duplica. Guia: LEEME.md
set -euo pipefail
P=piloto-web-armando-2026
API="https://monitoring.googleapis.com/v3/projects/$P/notificationChannels"
POLITICA="Sitio caido"
PRUEBA="prueba-de-alerta"

# Nombre interno de lo que tenga ese displayName (vacio si no existe).
buscar() { python3 -c 'import json,sys
print("\n".join(x["name"] for x in json.load(sys.stdin) if x.get("displayName")==sys.argv[1]))' "$1"; }
verificaciones() { gcloud monitoring uptime list-configs --project="$P" --format=json; }

# verificar NOMBRE HOST RUTA TEXTO: cada 5 minutos desde 3 regiones, con certificado valido.
verificar() {
  local lista; lista="$(verificaciones)"
  if [ -n "$(buscar "$1" <<<"$lista")" ]; then echo "Ya existe: $1"; return; fi
  gcloud monitoring uptime create "$1" --project="$P" --resource-type=uptime-url \
    --resource-labels="host=$2,project_id=$P" --protocol=https --path="$3" --validate-ssl=true \
    --period=5 --timeout=10 --regions=usa-iowa,usa-virginia,usa-oregon --matcher-content="$4"
  echo "Creada: $1 (https://$2$3)"
}

api() { curl -sS --fail-with-body -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "Content-Type: application/json" "$@"; }

canal() {   # imprime el nombre interno del canal de ese correo; lo crea si falta
  local r c; r="$(api "$API?pageSize=100")"
  c="$(python3 -c 'import json,sys
for x in json.load(sys.stdin).get("notificationChannels",[]):
    if x.get("type")=="email" and x.get("labels",{}).get("email_address","").lower()==sys.argv[1].lower(): print(x["name"]); break' "$1" <<<"$r")"
  if [ -z "$c" ]; then
    r="$(api -X POST "$API" -d "$(python3 -c 'import json,sys
print(json.dumps({"type":"email","displayName":"Correo "+sys.argv[1],"labels":{"email_address":sys.argv[1]}}))' "$1")")"
    c="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["name"])' <<<"$r")"
  fi
  echo "$c"
}

estado_canales() {   # Google puede pedir verificar un correo; sin eso, el aviso no llega.
  api "$API?pageSize=100" | python3 -c 'import json,sys
for x in json.load(sys.stdin).get("notificationChannels",[]):
    if x.get("type")!="email": continue
    v=x.get("verificationStatus"); print("Correo:",x["labels"]["email_address"],"| SIN VERIFICAR: verificalo en Monitoring > Alerting > Edit notification channels" if v=="UNVERIFIED" else "| listo para la prueba")'
}

case "${1:-}" in
instalar)
  [ $# = 3 ] || { echo "Uso: bash monitoreo.sh instalar correo1 correo2"; exit 1; }
  for m in "$2" "$3"; do [[ "$m" == ?*@?*.?* ]] || { echo "Correo no valido: $m"; exit 1; }; done
  gcloud services enable monitoring.googleapis.com --project="$P"
  verificar piloto-portada piloto.acambaro.com.mx / "Acambaro.com.mx"
  verificar piloto-salud piloto.acambaro.com.mx /api/salud '"ok": true'
  lista="$(gcloud monitoring policies list --project="$P" --format=json)"
  if [ -n "$(buscar "$POLITICA" <<<"$lista")" ]; then
    echo "Ya existe la alerta: $POLITICA (los correos no se cambian; editalos en la consola)"
  else
    c1="$(canal "$2")"; c2="$(canal "$3")"
    f="$(mktemp)"; trap 'rm -f "$f"' EXIT
    # Una sola condicion para TODAS las verificaciones del proyecto, separadas por check_id:
    # las que se agreguen despues (corte, prueba) quedan cubiertas sin tocar la alerta.
    python3 - "$POLITICA" "$c1" "$c2" > "$f" <<'PY'
import json, sys
print(json.dumps({
  "displayName": sys.argv[1], "combiner": "OR", "enabled": True,
  "notificationChannels": sys.argv[2:],
  "documentation": {"mimeType": "text/markdown", "content":
    "El sitio no responde desde 2 o mas regiones. Primero: abrir la pagina desde el celular. "
    "Si no abre: `gcloud compute ssh piloto-web --zone=us-central1-a` y `systemctl status caddy formularios`. "
    "Criterios de vuelta atras: PLAN_ROLLBACK.md."},
  "conditions": [{"displayName": "Falla en 2 o mas regiones durante 5 minutos", "conditionThreshold": {
    "filter": 'metric.type="monitoring.googleapis.com/uptime_check/check_passed" AND resource.type="uptime_url"',
    "aggregations": [{"alignmentPeriod": "1200s", "perSeriesAligner": "ALIGN_NEXT_OLDER",
      "crossSeriesReducer": "REDUCE_COUNT_FALSE", "groupByFields": ["metric.label.check_id", "resource.label.host"]}],
    "comparison": "COMPARISON_GT", "thresholdValue": 1, "duration": "300s", "trigger": {"count": 1}}}]}))
PY
    gcloud monitoring policies create --project="$P" --policy-from-file="$f"
    echo "Creada la alerta: $POLITICA, a $2 y $3"
  fi
  estado_canales
  echo "Sigue: bash monitoreo.sh prueba";;
prueba)
  # /README.md existe en el repositorio y Caddy lo bloquea: siempre responde 404.
  verificar "$PRUEBA" piloto.acambaro.com.mx /README.md "Acambaro.com.mx"
  echo "Espera el correo de alerta (calcula de 10 a 20 minutos). Al recibirlo: bash monitoreo.sh quitar-prueba";;
quitar-prueba)
  lista="$(verificaciones)"; n="$(buscar "$PRUEBA" <<<"$lista")"
  [ -n "$n" ] || { echo "No hay verificacion de prueba."; exit 0; }
  gcloud monitoring uptime delete "$n" --project="$P" --quiet
  echo "Borrada. Quedan:"; verificaciones | python3 -c 'import json,sys; [print(" -",x["displayName"]) for x in json.load(sys.stdin)]';;
corte)
  ip="$(python3 -c 'import socket; print(*sorted({a[4][0] for a in socket.getaddrinfo("acambaro.com.mx",443,socket.AF_INET)}))')"
  [ "$ip" = 35.209.123.194 ] || { echo "acambaro.com.mx apunta a $ip, no a la VM. Correr despues del corte."; exit 1; }
  verificar sitio-portada acambaro.com.mx / "Acambaro.com.mx"
  verificar sitio-salud acambaro.com.mx /api/salud '"ok": true'
  verificar sitio-www www.acambaro.com.mx / "Acambaro.com.mx";;
ver)
  verificaciones | python3 -c 'import json,sys
for x in json.load(sys.stdin): print("Verificacion:",x["displayName"],"->",x["monitoredResource"]["labels"]["host"]+x["httpCheck"].get("path","/"))'
  gcloud monitoring policies list --project="$P" --format=json | python3 -c 'import json,sys
for x in json.load(sys.stdin): print("Alerta:",x["displayName"],"| activa:",x.get("enabled",True),"| canales:",len(x.get("notificationChannels",[])))'
  estado_canales;;
*) sed -n '2,9p' "$0"; exit 1;;
esac
