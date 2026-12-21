#!/bin/bash
# Prueba monitoreo.sh con gcloud y curl de mentira: no toca Google Cloud.
set -euo pipefail
D="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; export T
echo '[]' > "$T/up"; echo '[]' > "$T/pol"; echo '[]' > "$T/can"; mkdir "$T/bin"
cat > "$T/bin/gcloud" <<'PY'
#!/usr/bin/env python3
import json,os,sys
T=os.environ["T"]; a=sys.argv[1:]; L=lambda f:json.load(open(T+"/"+f)); S=lambda f,d:json.dump(d,open(T+"/"+f,"w"))
o=dict(x[2:].split("=",1) for x in a if x.startswith("--") and "=" in x)
if a[:2]==["auth","print-access-token"]: print("tok")
elif a[:2]==["services","enable"]: pass
elif a[1:3]==["uptime","list-configs"]: print(json.dumps(L("up")))
elif a[1:3]==["uptime","create"]:
    d=L("up"); r=dict(x.split("=",1) for x in o["resource-labels"].split(","))
    d.append({"name":"projects/p/uptimeCheckConfigs/"+a[3],"displayName":a[3],"monitoredResource":{"labels":r},"httpCheck":{"path":o["path"]},"m":o["matcher-content"]}); S("up",d)
elif a[1:3]==["uptime","delete"]: S("up",[x for x in L("up") if x["name"]!=a[3]])
elif a[1:3]==["policies","list"]: print(json.dumps(L("pol")))
elif a[1:3]==["policies","create"]: S("pol",L("pol")+[dict(json.load(open(o["policy-from-file"])),name="projects/p/alertPolicies/1")])
else: sys.exit("gcloud inesperado: %s"%a)
PY
cat > "$T/bin/curl" <<'PY'
#!/usr/bin/env python3
import json,os,sys
f=os.environ["T"]+"/can"; d=json.load(open(f)); a=sys.argv
assert "Authorization: Bearer tok" in a
if "POST" in a:
    c=json.loads(a[a.index("-d")+1]); c["name"]="projects/p/notificationChannels/%d"%(len(d)+1); d.append(c); json.dump(d,open(f,"w")); print(json.dumps(c))
else: print(json.dumps({"notificationChannels":d} if d else {}))
PY
chmod +x "$T"/bin/*; export PATH="$T/bin:$PATH"; M="$D/monitoreo.sh"
cuenta() { python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))))' "$T/$1"; }
! bash "$M" instalar uno@x.mx >/dev/null; ! bash "$M" instalar uno@x.mx malo >/dev/null
bash "$M" instalar uno@x.mx dos@y.com; bash "$M" instalar uno@x.mx dos@y.com >/dev/null
[ "$(cuenta up) $(cuenta pol) $(cuenta can)" = "2 1 2" ]
bash "$M" prueba; [ "$(cuenta up)" = 3 ]
bash "$M" quitar-prueba; [ "$(cuenta up)" = 2 ]
bash "$M" ver | tee "$T/ver"; grep -q 'canales: 2' "$T/ver"
[ "$(grep -c 'listo para la prueba' "$T/ver")" = 2 ]
sed -i 's/"type": "email"/"type": "email", "verificationStatus": "UNVERIFIED"/' "$T/can"
[ "$(bash "$M" ver | grep -c 'SIN VERIFICAR')" = 2 ]
echo "PRUEBA CORRECTA"
