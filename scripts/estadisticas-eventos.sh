#!/usr/bin/env bash
# estadisticas-eventos.sh — resumen de la analitica propia (clics y conversiones).
# Uso (desde la Mac, con gcloud configurado):  scripts/estadisticas-eventos.sh [dias]   (30 por omision)
# Lee /var/lib/formularios/eventos.jsonl en la VM (solo lectura) y resume aqui; no guarda copia local.
# Los eventos los manda assets/js/analitica.js y los guarda el receptor (docs/analitica.md).
# Complementa a scripts/estadisticas-visitas.sh (paginas vistas, del registro de Caddy).
set -euo pipefail
DIAS="${1:-30}"
gcloud compute ssh piloto-web --quiet --command='sudo cat /var/lib/formularios/eventos.jsonl 2>/dev/null || true' 2>/dev/null \
| python3 -c '
import sys, json, collections
from datetime import datetime, timezone, timedelta
dias = int(sys.argv[1]); desde = datetime.now(timezone.utc) - timedelta(days=dias)
tipos = collections.Counter(); por_dia = collections.Counter(); redes = collections.Counter()
negocios = collections.Counter(); campanas = collections.Counter(); conv_campana = collections.Counter()
formularios = collections.Counter(); paginas_cta = collections.Counter(); salidas = collections.Counter(); n = 0
plataformas = collections.Counter(); episodios = collections.Counter()
CONVERSION = ("formulario_enviado", "diagnostico_formulario", "cita_reserva", "whatsapp", "telefono", "correo")
for linea in sys.stdin:
    try: e = json.loads(linea); t = datetime.fromisoformat(e["recibido"])
    except (ValueError, KeyError): continue
    if t < desde: continue
    n += 1; tipo = e.get("tipo", "?"); tipos[tipo] += 1; por_dia[t.astimezone().strftime("%Y-%m-%d")] += 1
    camp = " / ".join(x for x in (e.get("utm_source"), e.get("utm_campaign")) if x)
    if tipo == "llegada_campana": campanas[camp or "(sin nombre)"] += 1
    if tipo in CONVERSION and camp: conv_campana[f"{camp} -> {tipo}"] += 1
    if tipo == "red_social": redes[e.get("destino", "?")] += 1
    if tipo == "directorio": negocios["%s (%s)" % (e.get("negocio", "?"), e.get("accion", "?"))] += 1
    if tipo == "formulario_enviado": formularios[e.get("destino", "?")] += 1
    if tipo in ("cta_diagnostico", "diagnostico_formulario"): paginas_cta["%s desde %s" % (tipo, e.get("pagina", "?"))] += 1
    if tipo == "salida": salidas[e.get("destino", "?")] += 1
    if tipo == "radio_plataforma": plataformas[e.get("destino", "?")] += 1
    if tipo == "radio_reproduccion": episodios[e.get("destino", "?")] += 1
def bloque(titulo, c, k=10):
    print(f"\n{titulo}:")
    if not c: print("  (nada)"); return
    for p, v in c.most_common(k): print(f"  {v:5d}  {p}")
print(f"Ultimos {dias} dias · {n} eventos")
bloque("Por tipo", tipos, 20)
print("\nPor dia:"); [print(f"  {d}  {por_dia[d]:5d}") for d in sorted(por_dia)[-14:]]
bloque("Formularios enviados", formularios)
bloque("Hacia el Diagnostico expres (clic y desde que pagina)", paginas_cta)
bloque("Llegadas por campana (utm_source / utm_campaign)", campanas)
bloque("Conversiones atribuidas a una campana", conv_campana)
bloque("Redes sociales (clics de salida)", redes)
bloque("Radio: clics por plataforma", plataformas)
bloque("Radio: reproducciones por episodio (en /radio/)", episodios, 20)
bloque("Directorio: clics por negocio (reporte al anunciante)", negocios)
bloque("Otros sitios a los que salen", salidas, 8)
' "$DIAS"
