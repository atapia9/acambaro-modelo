#!/bin/bash
# Paso 2, dentro de la VM:  sudo bash 2-instalar.sh
# Pide la frase de cifrado (tu la escribes), instala el respaldo diario y hace la primera copia.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Correlo con sudo" >&2; exit 1; }
cd "$(dirname "$0")"
command -v gpg >/dev/null || { apt-get update -q && apt-get install -y -q gnupg; }
if [ ! -s /root/.respaldo-clave ]; then
  read -rs -p "Frase de cifrado (la de tu gestor de contrasenas): " a; echo
  read -rs -p "Otra vez: " b; echo
  [ "$a" = "$b" ] && [ "${#a}" -ge 16 ] || { echo "No coinciden o tiene menos de 16 caracteres" >&2; exit 1; }
  ( umask 077; printf '%s\n' "$a" > /root/.respaldo-clave ); unset a b
fi
install -m 700 respaldo-piloto.sh /usr/local/sbin/respaldo-piloto.sh
install -m 644 respaldo-piloto.service respaldo-piloto.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now respaldo-piloto.timer
systemctl start respaldo-piloto.service || { journalctl -u respaldo-piloto.service -n 20 --no-pager; exit 1; }
journalctl -u respaldo-piloto.service -n 5 --no-pager
systemctl list-timers respaldo-piloto.timer --no-pager
echo "Para comparar en el paso 3:"
find /var/lib/formularios/ -maxdepth 1 -name '*.jsonl' -exec wc -l {} +
