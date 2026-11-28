#!/usr/bin/env bash
# Endurece la VM del piloto. Se corre en la VM con una cuenta que tenga sudo
# (el usuario "deploy" no la tiene, a proposito). Desde la Mac:
#
#   scp deploy/caddy/sitio.caddy deploy/caddy/Caddyfile.piloto infra/endurecer-vm.sh piloto-web:/tmp/
#
# y en la VM (gcloud compute ssh piloto-web --zone=us-central1-a):
#
#   sudo bash /tmp/endurecer-vm.sh /tmp
#
# La configuracion de Caddy (encabezados de seguridad, formularios, solo lectura,
# 404 a lo oculto) vive en deploy/caddy/. Es idempotente y cada cambio deja respaldo.
set -euo pipefail

ORIGEN="${1:-/tmp}"
[ "$(id -u)" = 0 ] || { echo "Correr con sudo"; exit 1; }
for f in sitio.caddy Caddyfile.piloto; do
  [ -f "$ORIGEN/$f" ] || { echo "No encuentro $ORIGEN/$f"; exit 1; }
done
sello="$(date +%Y%m%d-%H%M%S)"

echo "== 1) Caddy: encabezados de seguridad y formularios"
prueba="$(mktemp -d)"
cp "$ORIGEN/sitio.caddy" "$prueba/"
sed "s|/etc/caddy/sitio.caddy|$prueba/sitio.caddy|" "$ORIGEN/Caddyfile.piloto" > "$prueba/Caddyfile"
caddy validate --config "$prueba/Caddyfile" --adapter caddyfile
rm -rf "$prueba"
cp -a /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.respaldo-$sello"
[ -f /etc/caddy/sitio.caddy ] && cp -a /etc/caddy/sitio.caddy "/etc/caddy/sitio.caddy.respaldo-$sello"
install -m 644 -o root -g root "$ORIGEN/sitio.caddy" /etc/caddy/sitio.caddy
install -m 644 -o root -g root "$ORIGEN/Caddyfile.piloto" /etc/caddy/Caddyfile
if ! systemctl reload caddy; then
  echo "Fallo la recarga: restaurando el respaldo"
  cp -a "/etc/caddy/Caddyfile.respaldo-$sello" /etc/caddy/Caddyfile
  [ -f "/etc/caddy/sitio.caddy.respaldo-$sello" ] && cp -a "/etc/caddy/sitio.caddy.respaldo-$sello" /etc/caddy/sitio.caddy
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
