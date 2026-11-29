#!/usr/bin/env bash
# estadisticas-visitas.sh — resumen de visitas del sitio a partir del registro de Caddy.
# Uso (desde la Mac, con gcloud configurado):  scripts/estadisticas-visitas.sh [dias]   (30 por omision)
# Lee /var/log/caddy/acceso.log* en la VM (solo lectura) y resume aqui; no guarda copia local.
# El registro trae la IP recortada: "visitantes" es una aproximacion (IP/24 + navegador por dia).
set -euo pipefail
DIAS="${1:-30}"
gcloud compute ssh piloto-web --quiet --command='sudo sh -c "zcat -f /var/log/caddy/acceso.log*"' 2>/dev/null \
| python3 -c '
import sys, json, time, collections, urllib.parse
dias = int(sys.argv[1]); desde = time.time() - dias*86400
BOT = ("bot","crawl","spider","slurp","curl","wget","python","go-http","scan","headless","monitor","uptime")
ACTIVO = (".css",".js",".svg",".png",".jpg",".webp",".ico",".json",".txt",".xml",".map")
pv = collections.Counter(); por_dia = collections.Counter(); vis = collections.defaultdict(set)
ref = collections.Counter(); estados = collections.Counter(); faltan = collections.Counter(); bots = 0; total = 0
for linea in sys.stdin:
    try: e = json.loads(linea)
    except ValueError: continue
    if e.get("logger","").find("access") < 0 or e.get("ts",0) < desde: continue
    r = e.get("request",{}); h = r.get("headers",{}); total += 1
    ua = (h.get("User-Agent") or [""])[0]; ruta = urllib.parse.urlsplit(r.get("uri","/")).path
    st = e.get("status",0); estados[f"{st//100}xx"] += 1
    if st == 404: faltan[ruta] += 1
    if any(b in ua.lower() for b in BOT) or not ua: bots += 1; continue
    if r.get("method") != "GET" or st != 200 or ruta.endswith(ACTIVO) or ruta.startswith("/api/"): continue
    dia = time.strftime("%Y-%m-%d", time.localtime(e["ts"]))
    pv[ruta] += 1; por_dia[dia] += 1; vis[dia].add((r.get("remote_ip"), ua))
    rf = (h.get("Referer") or [""])[0]; d = urllib.parse.urlsplit(rf).hostname or "(directo)"
    if not d.endswith("acambaro.com.mx"): ref[d] += 1
print(f"Ultimos {dias} dias · {total} peticiones en total · {bots} de robots o herramientas")
print(f"Paginas vistas (personas): {sum(pv.values())} · visitantes aprox.: {sum(len(v) for v in vis.values())}")
print("\nPor dia (paginas vistas / visitantes aprox.):")
for d in sorted(por_dia)[-14:]: print(f"  {d}  {por_dia[d]:5d}  {len(vis[d]):4d}")
print("\nPaginas mas vistas:");  [print(f"  {n:5d}  {p}") for p,n in pv.most_common(10)]
print("\nDe donde llegan:");      [print(f"  {n:5d}  {p}") for p,n in ref.most_common(8)]
print("\nRespuestas (2xx bien, 3xx redireccion, 4xx no encontrado o rechazado, 5xx falla):", ", ".join(f"{k}: {v}" for k,v in sorted(estados.items())))
print("404 mas pedidos (casi siempre escaneos):"); [print(f"  {n:5d}  {p}") for p,n in faltan.most_common(5)]
' "$DIAS"
