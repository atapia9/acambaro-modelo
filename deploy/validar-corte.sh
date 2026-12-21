#!/bin/bash
# C10, en la Mac o en Cloud Shell: valida Caddyfile.produccion en la VM SIN activarlo y revisa el cortafuegos. No cambia nada.
#   bash deploy/validar-corte.sh
set -euo pipefail
P=piloto-web-armando-2026; Z=us-central1-a; VM=piloto-web
R="$(cd "$(dirname "$0")/caddy" && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; mal=0

echo "== Cortafuegos: puertos abiertos a todo internet"
gcloud compute instances describe $VM --zone=$Z --project=$P --format=json > "$T/vm.json"
gcloud compute firewall-rules list --project=$P --format=json > "$T/fw.json"
python3 - "$T/vm.json" "$T/fw.json" <<'PY' || mal=1
import json, sys
vm, reglas = (json.load(open(f)) for f in sys.argv[1:])
redes = {i["network"].split("/")[-1] for i in vm["networkInterfaces"]}
tags = set(vm.get("tags", {}).get("items", [])); cuentas = {s["email"] for s in vm.get("serviceAccounts", [])}
abiertos, extra = set(), []
def rango(p): a, _, b = p.partition("-"); return int(a), int(b or a)
for r in reglas:
    if r.get("direction") != "INGRESS" or r.get("disabled") or "allowed" not in r: continue
    if r["network"].split("/")[-1] not in redes: continue
    if not {"0.0.0.0/0", "::/0"} & set(r.get("sourceRanges", [])): continue
    if r.get("targetTags") and not tags & set(r["targetTags"]): continue
    if r.get("targetServiceAccounts") and not cuentas & set(r["targetServiceAccounts"]): continue
    for a in r["allowed"]:
        pr, puertos = a["IPProtocol"], a.get("ports")
        print("  %-28s %s %s" % (r["name"], pr, ",".join(puertos or ["todos"])))
        if pr in ("icmp", "1", "58"): continue
        for p in puertos or ["0-65535"]:
            lo, hi = rango(p)
            if pr in ("tcp", "6", "all"): abiertos |= {x for x in (22, 80, 443) if lo <= x <= hi}
            if not (lo == hi and (lo in (22, 80, 443) and pr in ("tcp", "6") or lo == 443 and pr in ("udp", "17"))):
                extra.append("%s (%s %s)" % (r["name"], pr, p))
faltan = {80, 443} - abiertos
print("FALTAN puertos: %s" % sorted(faltan) if faltan else "OK  80 y 443 abiertos")
print("REVISAR, abre de mas: " + "; ".join(extra) if extra else "OK  nada abierto fuera de 22, 80 y 443")
sys.exit(1 if faltan or extra else 0)
PY

echo "== Caddy: validacion en la VM, sin activar"
base64 < "$R/Caddyfile.produccion" | tr -d '\n' > "$T/b64"
suma="$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$R/sitio.caddy")"
cat > "$T/remoto.sh" <<REMOTO
set -u
f=\$(mktemp); trap 'rm -f "\$f"' EXIT
antes=\$(sudo sha256sum /etc/caddy/Caddyfile | cut -d' ' -f1)
echo '$(cat "$T/b64")' | base64 -d > "\$f"
[ "\$(sudo sha256sum /etc/caddy/sitio.caddy | cut -d' ' -f1)" = "$suma" ] && echo "OK  sitio.caddy de la VM es el del repositorio" || { echo "DIFERENTE: sitio.caddy de la VM no es el del repositorio"; m=1; }
if sudo caddy validate --config "\$f" --adapter caddyfile >"\$f.log" 2>&1; then echo "OK  Caddyfile.produccion es valido"; else echo "FALLA la validacion:"; tail -5 "\$f.log"; m=1; fi
rm -f "\$f.log"
[ "\$(sudo sha256sum /etc/caddy/Caddyfile | cut -d' ' -f1)" = "\$antes" ] && [ "\$(systemctl is-active caddy)" = active ] && echo "OK  Caddy sigue activo con la configuracion de antes" || m=1
exit \${m:-0}
REMOTO
gcloud compute ssh $VM --zone=$Z --project=$P --command="bash -s" < "$T/remoto.sh" || mal=1
[ $mal = 0 ] && echo "C10 CORRECTO" || { echo "C10 CON PENDIENTES: revisa lo marcado arriba"; exit 1; }
