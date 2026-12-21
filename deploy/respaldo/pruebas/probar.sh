#!/bin/bash
# Prueba completa sin tocar Google Cloud: VM, metadatos y Cloud Storage de mentira.
set -euo pipefail
D="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"
trap 'kill $SP 2>/dev/null; rm -rf "$T"' EXIT
mkdir -p "$T/vm/var/lib/formularios" "$T/vm/etc/caddy" "$T/vm/var/lib/directorio-publico/v1" "$T/bucket"
printf '{"a":1}\n{"a":2}\n' > "$T/vm/var/lib/formularios/diagnostico.jsonl"
echo x > "$T/vm/etc/caddy/Caddyfile"; echo y > "$T/vm/etc/caddy/sitio.caddy"
echo '{}' > "$T/vm/var/lib/directorio-publico/v1/d.json"; ln -s v1 "$T/vm/var/lib/directorio-publico/actual"
echo SECRETO > "$T/vm/etc/formularios.env"
python3 -c "import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);c.execute('PRAGMA journal_mode=WAL');c.execute('create table fichas(id)');c.executemany('insert into fichas values(?)',[(i,) for i in range(50)]);c.commit()" "$T/vm/var/lib/formularios/directorio.sqlite"
echo 'frase de prueba larga 123' > "$T/clave"
cat > "$T/srv.py" <<'PY'
import http.server,json,os,sys,urllib.parse as u
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_GET(s):
        ok=s.headers.get("Metadata-Flavor")=="Google"; s.send_response(200 if ok else 403); s.end_headers(); s.wfile.write(json.dumps({"access_token":"tok"}).encode())
    def do_POST(s):
        q=u.parse_qs(u.urlparse(s.path).query); b=s.rfile.read(int(s.headers["Content-Length"])); f=os.path.join(sys.argv[1],q["name"][0])
        c=200 if s.headers.get("Authorization")=="Bearer tok" and q["ifGenerationMatch"]==["0"] and not os.path.exists(f) else 403
        if c==200: open(f,"wb").write(b)
        s.send_response(c); s.end_headers(); s.wfile.write(b"{}")
h=http.server.HTTPServer(("127.0.0.1",0),H); print(h.server_port,flush=True); h.serve_forever()
PY
python3 "$T/srv.py" "$T/bucket" > "$T/puerto" & SP=$!
for _ in $(seq 50); do [ -s "$T/puerto" ] && break; sleep .1; done
U="http://127.0.0.1:$(cat "$T/puerto")"; export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
CLAVE="$T/clave" RAIZ="$T/vm" METADATA="$U" STORAGE="$U" bash "$D/respaldo-piloto.sh"
F="$(ls "$T"/bucket/*.gpg)"
CLAVE="$T/clave" bash "$D/3-restaurar-prueba.sh" "$F" | tee "$T/sal"
grep -q 'OK  todos' "$T/sal"; grep -q '50 fichas' "$T/sal"; grep -q '2 formularios/diagnostico.jsonl' "$T/sal"
gpg --batch --quiet --homedir "$T" --pinentry-mode loopback --passphrase-file "$T/clave" -d "$F" | tar -tz > "$T/lista"
! grep -q 'formularios.env' "$T/lista"
echo mala > "$T/mala"; ! CLAVE="$T/mala" bash "$D/3-restaurar-prueba.sh" "$F" >/dev/null 2>&1
echo "PRUEBA CORRECTA"
