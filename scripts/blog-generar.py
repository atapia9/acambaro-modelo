#!/usr/bin/env python3
"""Genera el blog a partir de data/blog.json (idempotente).

  python3 scripts/blog-generar.py        # desde la raiz del repositorio

Escribe:
  blog/index.html                  indice de entradas
  blog/<slug>/index.html           una pagina por entrada (borra las de entradas retiradas)
  blog/feed.xml                    feed RSS 2.0 (lo que se reparte a lectores y agregadores)
  sitemap.xml                      reemplaza las lineas /blog/ por las vigentes

El encabezado y el pie se copian de preguntas-frecuentes/index.html, asi que el blog
siempre lleva la misma navegacion que el resto del sitio. Ver docs/blog.md.
"""
import json, re, sys, pathlib, datetime
from email.utils import format_datetime
from html import escape
from xml.sax.saxutils import escape as xesc

RAIZ = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://acambaro.com.mx"
OG_IMG = BASE + "/assets/img/og-acambaro.png"
CSS = "assets/css/estilo.css?v=19"
TZ = datetime.timezone(datetime.timedelta(hours=-6))  # Mexico central, sin horario de verano

datos = json.loads((RAIZ / "data" / "blog.json").read_text())
entradas = sorted(datos["entradas"], key=lambda e: (e["fecha"], e.get("hora", "12:00")), reverse=True)
for e in entradas:
    assert re.fullmatch(r"[a-z0-9-]+", e["slug"]), e["slug"]
    datetime.date.fromisoformat(e["fecha"])
    datetime.time.fromisoformat(e.get("hora", "12:00"))

# ---- Plantilla: <head> propio + encabezado y pie tomados de una pagina existente -------------
base = (RAIZ / "preguntas-frecuentes" / "index.html").read_text()
csp = re.search(r'<meta http-equiv="Content-Security-Policy"[^>]*>', base).group(0)
cuerpo_base = base[base.index('<body class="sitio-portal">'):]
pre_main, resto = cuerpo_base.split('<main id="principal" class="contenedor">', 1)
pie = resto[resto.index("</main>") + len("</main>"):]

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
def fecha_larga(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"

def con_prefijo(html, pre):
    return re.sub(r'(href|src)="\.\./', lambda m: f'{m.group(1)}="{pre}', html)

def pagina(ruta, profundidad, titulo, desc, tipo, cuerpo, ld, extra_og=""):
    pre = "../" * profundidad
    url = BASE + ruta
    t, d = escape(titulo, quote=True), escape(desc, quote=True)
    js = json.dumps({"@context": "https://schema.org", "@graph": ld}, ensure_ascii=False, indent=1).replace("</", "<\\/")
    cabeza = f"""<!DOCTYPE html>
<html lang="es-MX">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  {csp}
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
  <meta http-equiv="Pragma" content="no-cache">
  <meta http-equiv="Expires" content="0">
  <title>{t}</title>
  <meta name="description" content="{d}">
  <link rel="icon" href="{pre}assets/img/logo-acambaro.svg" type="image/svg+xml">
  <link rel="alternate" type="application/rss+xml" title="{escape(datos['titulo'], quote=True)}" href="{pre}blog/feed.xml">
  <!-- SEO: generado por scripts/blog-generar.py -->
  <link rel="canonical" href="{url}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <meta property="og:type" content="{tipo}">
  <meta property="og:locale" content="es_MX">
  <meta property="og:site_name" content="acambaro.com.mx">
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{d}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{OG_IMG}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="acambaro.com.mx: directorio de negocios de Acámbaro, Guanajuato">
{extra_og}  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#123f5c">
  <link rel="apple-touch-icon" href="{pre}assets/img/apple-touch-icon.png">
  <script type="application/ld+json">
{js}
  </script>
  <link rel="stylesheet" href="{pre}{CSS}">
  <script src="{pre}assets/js/tema.js?v=1" defer></script>
  <script src="{pre}assets/js/analitica.js?v=5" defer></script>
  <script src="{pre}assets/js/clima.js?v=2" defer></script>
</head>
"""
    return cabeza + con_prefijo(pre_main, pre) + '<main id="principal" class="contenedor">\n' + cuerpo + "\n  </main>" + con_prefijo(pie, pre)

def migas(*pares):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(pares)]}

ORG_REF = {"@id": BASE + "/#organizacion"}
BLOQUE_RSS = ('<p class="blog__rss"><a href="{h}">Suscribirse por RSS</a> '
              '<span>Copia el enlace en tu lector de noticias (Feedly, NetNewsWire, Inoreader…).</span></p>')

# ---- Indice -----------------------------------------------------------------------------------
lista = "\n".join(f"""      <article class="blog__entrada">
        <h2><a href="{e['slug']}/">{escape(e['titulo'])}</a></h2>
        <p class="blog__fecha"><time datetime="{e['fecha']}">{fecha_larga(e['fecha'])}</time></p>
        <p>{escape(e['resumen'])}</p>
      </article>""" for e in entradas)
indice = pagina("/blog/", 1, "Blog — acambaro.com.mx", datos["descripcion"], "website",
    f"""    <section class="blog">
      <h1>Blog</h1>
      <p>{escape(datos['descripcion'])}</p>
      {BLOQUE_RSS.format(h='feed.xml')}
{lista}
    </section>""",
    [{"@type": "Blog", "@id": BASE + "/blog/#blog", "name": datos["titulo"], "url": BASE + "/blog/",
      "inLanguage": "es-MX", "publisher": ORG_REF},
     migas(("Inicio", "/"), ("Blog", "/blog/"))])
(RAIZ / "blog").mkdir(exist_ok=True)
(RAIZ / "blog" / "index.html").write_text(indice)

# ---- Entradas ---------------------------------------------------------------------------------
for i, e in enumerate(entradas):
    ruta = f"/blog/{e['slug']}/"
    iso = e["fecha"]
    cuerpo = f"""    <article class="blog blog--entrada">
      <p class="blog__volver"><a href="../">← Todas las entradas</a></p>
      <h1>{escape(e['titulo'])}</h1>
      <p class="blog__fecha"><time datetime="{iso}">{fecha_larga(iso)}</time></p>
{chr(10).join('      ' + b for b in e['cuerpo'])}
      {BLOQUE_RSS.format(h='../feed.xml')}
    </article>"""
    ld = [{"@type": "BlogPosting", "headline": e["titulo"], "description": e["resumen"],
           "datePublished": iso, "dateModified": e.get("modificada", iso), "inLanguage": "es-MX",
           "mainEntityOfPage": BASE + ruta, "image": OG_IMG,
           "author": ORG_REF, "publisher": ORG_REF, "isPartOf": {"@id": BASE + "/blog/#blog"}},
          migas(("Inicio", "/"), ("Blog", "/blog/"), (e["titulo"], ruta))]
    extra = f'  <meta property="article:published_time" content="{iso}">\n'
    p = RAIZ / "blog" / e["slug"]; p.mkdir(exist_ok=True)
    (p / "index.html").write_text(pagina(ruta, 2, f"{e['titulo']} — acambaro.com.mx", e["resumen"], "article", cuerpo, ld, extra))

# Entradas retiradas: borrar su carpeta para que no sigan publicadas (el despliegue sube lo versionado).
vigentes = {e["slug"] for e in entradas}
for d in (RAIZ / "blog").iterdir():
    if d.is_dir() and d.name not in vigentes and [x.name for x in d.iterdir()] == ["index.html"]:
        (d / "index.html").unlink(); d.rmdir(); print("retirada:", d.name)

# ---- Feed RSS 2.0 -----------------------------------------------------------------------------
def absolutas(html, ruta):
    """El feed se lee fuera del sitio: los enlaces relativos de la entrada pasan a absolutos."""
    from urllib.parse import urljoin
    return re.sub(r'(href|src)="([^"#:]+)"', lambda m: f'{m.group(1)}="{urljoin(BASE + ruta, m.group(2))}"', html)

def pub(iso, hora="12:00"):
    d = datetime.date.fromisoformat(iso)
    t = datetime.time.fromisoformat(hora)
    return format_datetime(datetime.datetime(d.year, d.month, d.day, t.hour, t.minute, tzinfo=TZ))

items = []
for e in entradas:
    ruta = f"/blog/{e['slug']}/"; url = BASE + ruta
    html = absolutas("".join(e["cuerpo"]), ruta).replace("]]>", "]]]]><![CDATA[>")
    items.append(f"""    <item>
      <title>{xesc(e['titulo'])}</title>
      <link>{url}</link>
      <guid isPermaLink="true">{url}</guid>
      <pubDate>{pub(e['fecha'], e.get('hora', '12:00'))}</pubDate>
      <description>{xesc(e['resumen'])}</description>
      <content:encoded><![CDATA[{html}]]></content:encoded>
    </item>""")
feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">
  <channel>
    <title>{xesc(datos['titulo'])}</title>
    <link>{BASE}/blog/</link>
    <description>{xesc(datos['descripcion'])}</description>
    <language>es-MX</language>
    <lastBuildDate>{pub(entradas[0]['fecha'], entradas[0].get('hora', '12:00'))}</lastBuildDate>
    <atom:link href="{BASE}/blog/feed.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
  </channel>
</rss>
"""
(RAIZ / "blog" / "feed.xml").write_text(feed)

# ---- Sitemap ----------------------------------------------------------------------------------
sm = (RAIZ / "sitemap.xml").read_text()
sm = "".join(l for l in sm.splitlines(keepends=True) if f"{BASE}/blog/" not in l)
nuevas = [(f"{BASE}/blog/", entradas[0]["fecha"])] + [(f"{BASE}/blog/{e['slug']}/", e.get("modificada", e["fecha"])) for e in entradas]
bloque = "".join(f"  <url><loc>{u}</loc><lastmod>{f}</lastmod></url>\n" for u, f in nuevas)
sm = sm.replace("</urlset>", bloque + "</urlset>")
(RAIZ / "sitemap.xml").write_text(sm)
print(f"ok: {len(entradas)} entrada(s), blog/index.html, blog/feed.xml, sitemap.xml")
