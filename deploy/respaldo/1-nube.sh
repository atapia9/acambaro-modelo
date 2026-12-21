#!/bin/bash
# Paso 1, en Cloud Shell: bucket privado, cuenta de servicio y permiso de solo crear.
# Luego pregunta antes de detener la VM 1 o 2 minutos para asignarle la cuenta.
# Se puede repetir: lo que ya existe se deja como esta.
set -euo pipefail
P=piloto-web-armando-2026
Z=us-central1-a
VM=piloto-web
B=gs://respaldo-$P
C=respaldo-piloto@$P.iam.gserviceaccount.com

gcloud storage buckets describe "$B" --project="$P" >/dev/null 2>&1 ||
  gcloud storage buckets create "$B" --project="$P" --location=us-central1 \
    --default-storage-class=STANDARD --uniform-bucket-level-access --public-access-prevention
R="$(mktemp)"
echo '{"rule":[{"action":{"type":"Delete"},"condition":{"age":30}}]}' > "$R"
gcloud storage buckets update "$B" --lifecycle-file="$R"
rm -f "$R"

if ! gcloud iam service-accounts describe "$C" --project="$P" >/dev/null 2>&1; then
  gcloud iam service-accounts create respaldo-piloto --project="$P" --display-name="Respaldo piloto-web"
  sleep 15   # la cuenta nueva tarda unos segundos en existir para los permisos
fi
gcloud storage buckets add-iam-policy-binding "$B" --member="serviceAccount:$C" --role=roles/storage.objectCreator >/dev/null
echo "Listo: $B y $C"

if [ "$(gcloud compute instances describe $VM --zone=$Z --project=$P --format='value(serviceAccounts[0].email)')" = "$C" ]; then
  echo "La VM ya usa esa cuenta. Sigue con el paso 2."; exit 0
fi
echo "Falta asignar la cuenta a la VM. El piloto deja de responder 1 o 2 minutos."
read -r -p "Escribe DETENER para hacerlo ahora: " ok
[ "$ok" = DETENER ] || { echo "Sin cambios en la VM. Repite este script cuando convenga."; exit 0; }
trap 'gcloud compute instances start $VM --zone=$Z --project=$P' EXIT   # la VM vuelve aunque algo falle
gcloud compute instances stop $VM --zone=$Z --project=$P
# Mismos permisos que ya tenia (vistos el 20-dic-2026); solo Storage pasa de lectura a escritura.
gcloud compute instances set-service-account $VM --zone=$Z --project=$P --service-account="$C" \
  --scopes=storage-rw,logging-write,monitoring-write,pubsub,service-control,service-management,trace
trap - EXIT
gcloud compute instances start $VM --zone=$Z --project=$P
echo "VM encendida. Comprueba https://piloto.acambaro.com.mx y sigue con el paso 2."
