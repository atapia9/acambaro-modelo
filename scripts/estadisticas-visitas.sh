#!/usr/bin/env bash
# estadisticas-visitas.sh — resumen de visitas del sitio a partir del registro de Caddy.
# Uso (desde la Mac, con gcloud configurado):
#   scripts/estadisticas-visitas.sh [dias] [sitio]      (30 dias y produccion por omision)
#   sitio: produccion (acambaro.com.mx y www) | piloto | ensayo | todos
# Lee /var/log/caddy/acceso.log* en la VM (solo lectura) y resume aqui; no conserva copia local.
# El registro trae la IP recortada: "visitantes" es una aproximacion (IP/24 + navegador por dia).
#
# Como se clasifica cada pagina vista (mismas reglas que la linea base del 24-dic-2026):
#   robot             el navegador se declara robot o herramienta, o viene vacio
#   persona probable  no se declara robot y ese dia cargo algun .css o .js del sitio
#   dudosa            no se declara robot, pero no cargo ninguno (robot disfrazado o cache)
#   filtro estricto   persona probable, sin Mac ni Linux, sin UTM y sin paginas a 2 s o menos de otra
set -euo pipefail
DIAS="${1:-30}"
SITIO="${2:-produccion}"
case "$DIAS" in ""|*[!0-9]*) echo "Los dias deben ser un numero entero." >&2; exit 2;; esac
case "$SITIO" in produccion|piloto|ensayo|todos) ;; *) echo "Sitio no valido: use produccion, piloto, ensayo o todos." >&2; exit 2;; esac
# El registro pasa por un archivo temporal, que se borra al terminar: asi, si la conexion falla, se ve
# el motivo en lugar de un resumen en ceros.
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
falla() { echo "No se pudo leer el registro de visitas: $1. Mensaje recibido:" >&2; tail -n 15 "$TMP/error" >&2; exit 1; }
gcloud compute ssh piloto-web --quiet --command='sudo sh -c "zcat -f /var/log/caddy/acceso.log*"' >"$TMP/registro" 2>"$TMP/error" </dev/null \
|| falla "fallo la conexion o la lectura"
[ -s "$TMP/registro" ] || falla "el servidor respondio vacio"
python3 -c '
import sys, json, time, collections, urllib.parse
from datetime import datetime, timezone, timedelta
MX = timezone(timedelta(hours=-6))
dias = int(sys.argv[1]); sitio = sys.argv[2]; desde = time.time() - dias*86400
SITIOS = {"produccion": ("acambaro.com.mx", "www.acambaro.com.mx"), "piloto": ("piloto.acambaro.com.mx",), "ensayo": ("ensayo.acambaro.com.mx",)}
BOT = ("bot","crawl","spider","slurp","curl","wget","python","go-http","scan","headless","monitor","uptime")
ACTIVO = (".css",".js",".svg",".png",".jpg",".webp",".ico",".json",".txt",".xml",".map")
hosts = collections.Counter(); estados = collections.Counter(); rotos = collections.Counter(); escaneos = collections.Counter()
paginas = []; carga = set(); total = 0
def propio(h): return h == "acambaro.com.mx" or h.endswith(".acambaro.com.mx")
for linea in sys.stdin:
    try: e = json.loads(linea)
    except ValueError: continue
    if not isinstance(e, dict) or e.get("logger","").find("access") < 0 or e.get("ts",0) < desde: continue
    r = e.get("request",{}); h = r.get("headers",{})
    host = r.get("host","").lower().split(":")[0]; hosts[host] += 1
    if sitio != "todos" and host not in SITIOS[sitio]: continue
    total += 1
    ua = (h.get("User-Agent") or [""])[0]; u = urllib.parse.urlsplit(r.get("uri","/")); ruta = u.path
    st = e.get("status",0); estados[f"{st//100}xx"] += 1
    try: d = urllib.parse.urlsplit((h.get("Referer") or [""])[0]).hostname or "(sin origen)"
    except ValueError: d = "(sin origen)"
    if st == 404:
        # Los escaneos a veces fingen venir del sitio: archivos ocultos, PHP y WordPress no son enlaces rotos.
        ataque = "/." in ruta or ruta.endswith(".php") or "/wp-" in ruta
        (rotos if propio(d) and not ataque else escaneos)[ruta] += 1
    dia = datetime.fromtimestamp(e["ts"], MX).strftime("%Y-%m-%d"); quien = (dia, host, r.get("remote_ip"), ua)
    if ruta.endswith((".css",".js")) and st in (200, 304): carga.add(quien)
    if r.get("method") != "GET" or st not in (200, 304) or ruta.endswith(ACTIVO) or ruta.startswith(("/api/","/datos/")): continue
    paginas.append((e["ts"], dia, quien, ruta, d, ua.lower(), "utm_source=" in u.query))
robots = dudosas = 0; personas = []
for p in paginas:
    if not p[5] or any(b in p[5] for b in BOT): robots += 1
    elif p[2] in carga: personas.append(p)
    else: dudosas += 1
grupos = collections.defaultdict(list)
for p in personas: grupos[p[2]].append(p)
estricto = 0
for g in grupos.values():
    g.sort(key=lambda p: p[0])
    for i, p in enumerate(g):
        rafaga = (i > 0 and int(p[0]) - int(g[i-1][0]) <= 2) or (i+1 < len(g) and int(g[i+1][0]) - int(p[0]) <= 2)
        mac_linux = ("mac os" in p[5] and "iphone" not in p[5] and "ipad" not in p[5]) or ("linux" in p[5] and "android" not in p[5])
        if not rafaga and not p[6] and not mac_linux: estricto += 1
pv = collections.Counter(p[3].replace("index.html","") for p in personas); por_dia = collections.Counter(p[1] for p in personas)
vis = collections.Counter(q[0] for q in grupos); ref = collections.Counter(p[4] for p in personas if not propio(p[4]))
def lista(titulo, c, k):
    print(f"\n{titulo}:")
    if not c: print("  (nada)")
    for p, n in c.most_common(k): print(f"  {n:5d}  {p}")
print(f"Ultimos {dias} dias · sitio: {sitio} · {total} peticiones")
if not total: print("Sin peticiones para este sitio. Revise abajo los dominios registrados o pruebe con otro sitio.")
print(f"Paginas vistas (personas probables): {len(personas)} · visitantes aprox. (suma diaria): {len(grupos)}")
print(f"  con filtro estricto: {estricto}")
print(f"Fuera de la cuenta: {dudosas} dudosas · {robots} de robots o herramientas")
print("\nPor dia (personas probables / visitantes aprox.):")
for d in sorted(por_dia)[-14:]: print(f"  {d}  {por_dia[d]:5d}  {vis[d]:4d}")
lista("Paginas mas vistas", pv, 10)
lista("De donde llegan (sin contar el propio sitio)", ref, 8)
print("\nRespuestas (2xx bien, 3xx redireccion, 4xx no encontrado o rechazado, 5xx falla):", ", ".join(f"{k}: {v}" for k,v in sorted(estados.items())))
lista("404 desde un enlace del propio sitio (posibles enlaces rotos)", rotos, 10)
lista("Otros 404 (casi siempre escaneos)", escaneos, 5)
lista("Peticiones por dominio, todos los sitios", hosts, 8)
' "$DIAS" "$SITIO" <"$TMP/registro"
