#!/bin/bash
# Prueba ensayo.sh con DNS, VM y sitio de mentira: no toca nada real. Necesita caddy instalado.
set -euo pipefail
D="$(cd "$(dirname "$0")/../.." && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; export T; mkdir "$T/bin" "$T/caddy"
cp "$D/dns/base-2026-12-20.txt" "$T/zona"; sed "s|/etc/caddy|$T/caddy|" "$D/caddy/Caddyfile.piloto" > "$T/caddy/Caddyfile"
sed "s|/var/log/caddy|$T|" "$D/caddy/sitio.caddy" > "$T/caddy/sitio.caddy"; cp "$T/caddy/Caddyfile" "$T/original"
cat > "$T/bin/dig" <<'PY'
#!/usr/bin/env python3
import os,sys
a=[x for x in sys.argv[1:] if x[0] not in "+@"]; n=a[0].rstrip(".")+"."; t=a[1]
for l in open(os.environ["T"]+"/zona"):
    x=l.rstrip("\n").split(" ",3)
    if x[0]==n and x[2] in (t,"CNAME"): print(f"{x[0]}\t{x[1]}\tIN\t{x[2]}\t{x[3]}")
PY
cat > "$T/bin/gcloud" <<'B'
#!/bin/bash
case "$*" in *"compute ssh"*) sed "s|/etc/caddy|$T/caddy|g" | bash -s;; *) exit 9;; esac
B
cat > "$T/bin/systemctl" <<'B'
#!/bin/bash
echo "$*" >> "$T/systemctl"
B
cat > "$T/bin/curl" <<'B'
#!/bin/bash
u="${@: -1}"
case "$u" in *sdda*) printf '302 https://piloto.acambaro.com.mx/sdda/';; *ensayo*) grep -q ensayo "$T/zona" && grep -q '^restart' "$T/systemctl" && printf '200 ' || { printf '000 '; exit 60; };; *) printf '200 ';; esac
B
printf '#!/bin/bash\nexec "$@"\n' > "$T/bin/sudo"; chmod +x "$T"/bin/*; export PATH="$T/bin:$PATH" PAUSA=0.2 ESTADO="$T/e"
S="$D/ensayo/ensayo.sh"
echo no | bash "$S" ida >/dev/null; cmp "$T/original" "$T/caddy/Caddyfile"
(sleep 1; echo 'ensayo.acambaro.com.mx. 300 A 35.209.123.194' >> "$T/zona") & echo ENSAYO | bash "$S" ida
grep -q ensayo "$T/caddy/Caddyfile"; ! bash "$S" ida </dev/null >/dev/null 2>&1
(sleep 1; sed '/^ensayo/d' "$T/zona" > "$T/z" && cat "$T/z" > "$T/zona") & bash "$S" vuelta | tee "$T/sal"
grep -q 'ENSAYO APROBADO' "$T/sal"; cmp "$T/original" "$T/caddy/Caddyfile"
# ida sin DNS: se detiene sola y la vuelta deja todo igual
! echo ENSAYO | TOPE=1 bash "$S" ida >"$T/sal2" 2>&1; grep -q 'ALTO' "$T/sal2"; bash "$S" vuelta >/dev/null; cmp "$T/original" "$T/caddy/Caddyfile"
echo "PRUEBA CORRECTA"
