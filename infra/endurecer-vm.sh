#!/usr/bin/env bash
# Endurece la VM del piloto. Se corre UNA vez, en la VM, con una cuenta que tenga sudo
# (el usuario "deploy" no la tiene, a proposito):
#
#   scp infra/Caddyfile infra/endurecer-vm.sh <tu-usuario-admin>@35.209.123.194:/tmp/
#   ssh <tu-usuario-admin>@35.209.123.194 'sudo bash /tmp/endurecer-vm.sh /tmp/Caddyfile'
#
# Es idempotente: correrlo dos veces no rompe nada. Cada cambio deja respaldo.
set -euo pipefail

CADDYFILE_NUEVO="${1:-/tmp/Caddyfile}"
[ "$(id -u)" = 0 ] || { echo "Correr con sudo"; exit 1; }
[ -f "$CADDYFILE_NUEVO" ] || { echo "No encuentro $CADDYFILE_NUEVO"; exit 1; }
sello="$(date +%Y%m%d-%H%M%S)"

echo "== 1) Caddy: encabezados de seguridad"
caddy validate --config "$CADDYFILE_NUEVO" --adapter caddyfile
cp -a /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.respaldo-$sello"
install -m 644 -o root -g root "$CADDYFILE_NUEVO" /etc/caddy/Caddyfile
if ! systemctl reload caddy; then
  echo "Fallo la recarga: restaurando el respaldo"
  cp -a "/etc/caddy/Caddyfile.respaldo-$sello" /etc/caddy/Caddyfile
  systemctl reload caddy
  exit 1
fi

echo "== 2) Apagar LLMNR (puerto 5355, no se usa en un servidor)"
install -d /etc/systemd/resolved.conf.d
printf '[Resolve]\nLLMNR=no\nMulticastDNS=no\n' > /etc/systemd/resolved.conf.d/sin-llmnr.conf
systemctl restart systemd-resolved

echo "== 3) SSH: solo llaves, sin root, sin reenvios"
cat > /etc/ssh/sshd_config.d/10-endurecer.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
LoginGraceTime 30
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
EOF
sshd -t
systemctl reload ssh

echo "== 4) fail2ban para SSH y parches automaticos"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq fail2ban unattended-upgrades >/dev/null
cat > /etc/fail2ban/jail.d/sshd.local <<'EOF'
[sshd]
enabled = true
backend = systemd
maxretry = 5
findtime = 10m
bantime = 1h
EOF
systemctl enable --now fail2ban unattended-upgrades
systemctl restart fail2ban

echo "== 5) Permisos de la carpeta publicada"
chown -R deploy:deploy /var/www/piloto
chmod 755 /var/www/piloto

echo
echo "Listo. Respaldo de Caddy: /etc/caddy/Caddyfile.respaldo-$sello"
echo "Comprueba:  curl -sI https://piloto.acambaro.com.mx/ | grep -i -E 'strict|content-security|x-frame'"
echo "Recuerda: en la consola de GCP (VPC > Firewall) deja abiertos solo 22, 80 y 443."
