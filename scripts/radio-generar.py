#!/usr/bin/env python3
"""Genera /radio/ (el podcast) a partir de data/radio.json (idempotente).

  python3 scripts/radio-generar.py       # desde la raiz del repositorio

Escribe radio/index.html y actualiza la linea /radio/ de sitemap.xml.
El encabezado y el pie se copian de preguntas-frecuentes/index.html, igual que el blog.

Episodio nuevo: copiar el MP3 a radio/audio/ (nombre en minusculas, sin acentos ni espacios),
agregarlo a data/radio.json y correr este script. Las plataformas con "url" vacia no se muestran.
Ver docs/radio.md.
"""
import datetime, json, pathlib, re, subprocess
from html import escape

RAIZ = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://acambaro.com.mx"
URL = BASE + "/radio/"
PORTADA = "assets/img/radio-portada.jpg"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

d = json.loads((RAIZ / "data" / "radio.json").read_text())
prog = d["programa"]
plataformas = [p for p in d["plataformas"] if p["url"]]
eps = sorted(d["episodios"], key=lambda e: e["numero"], reverse=True)
for e in eps:
    assert re.fullmatch(r"[a-z0-9-]+\.mp3", e["archivo"]), e["archivo"]
    ruta = RAIZ / "radio" / "audio" / e["archivo"]
    e["bytes"] = ruta.stat().st_size
    e["seg"] = round(float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ruta)])))
for p in plataformas:
    assert p["url"].startswith("https://"), p


def fecha_larga(iso):
    f = datetime.date.fromisoformat(iso)
    return f"{f.day} de {MESES[f.month - 1]} de {f.year}"


base = (RAIZ / "preguntas-frecuentes" / "index.html").read_text()
csp = re.search(r'<meta http-equiv="Content-Security-Policy"[^>]*>', base).group(0)
css = re.search(r"assets/css/estilo\.css\?v=\d+", base).group(0)
scripts = "\n".join(re.findall(r'  <script src="\.\./assets/js/[^"]+" defer></script>', base))
cuerpo_base = base[base.index('<body class="sitio-portal">'):]
antes, resto = cuerpo_base.split('<main id="principal" class="contenedor">', 1)
pie = resto[resto.index("</main>") + len("</main>"):]

titulo = f"{prog['nombre']}: podcast para negocios de Acámbaro"
desc = prog["descripcion"]
t, ds = escape(titulo, quote=True), escape(desc, quote=True)

ld = [{
    "@type": "PodcastSeries", "@id": URL + "#podcast", "name": prog["nombre"], "url": URL,
    "description": desc, "inLanguage": "es-MX", "image": f"{BASE}/{PORTADA}",
    "publisher": {"@type": "Organization", "@id": BASE + "/#organizacion", "name": "Acambaro.com.mx", "url": BASE + "/"},
    **({"sameAs": [p["url"] for p in plataformas]} if plataformas else {}),
}] + [{
    "@type": "PodcastEpisode", "name": e["titulo"], "episodeNumber": e["numero"],
    "datePublished": e["fecha"], "description": e["resumen"], "url": f"{URL}#episodio-{e['numero']}",
    "partOfSeries": {"@id": URL + "#podcast"},
    "associatedMedia": {"@type": "AudioObject", "contentUrl": f"{URL}audio/{e['archivo']}",
                        "encodingFormat": "audio/mpeg", "duration": f"PT{e['seg'] // 60}M{e['seg'] % 60}S"},
} for e in eps] + [{
    "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Inicio", "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Radio", "item": URL}]}]
js = json.dumps({"@context": "https://schema.org", "@graph": ld}, ensure_ascii=False, indent=1).replace("</", "<\\/")


def episodio(e):
    puntos = "\n".join(f"          <li>{escape(x)}</li>" for x in e["puntos"])
    return f"""      <article class="radio__episodio" id="episodio-{e['numero']}">
        <h3>{escape(e['titulo'])}</h3>
        <p class="radio__datos">Episodio {e['numero']} · <time datetime="{e['fecha']}">{fecha_larga(e['fecha'])}</time> · {round(e['seg'] / 60)} minutos</p>
        <audio controls preload="none" data-episodio="ep{e['numero']:02d}" src="audio/{e['archivo']}">
          <a href="audio/{e['archivo']}">Descargar el episodio en MP3</a>
        </audio>
        <p>{escape(e['resumen'])}</p>
        <ul>
{puntos}
        </ul>
        <p><a href="audio/{e['archivo']}" download>Descargar MP3 ({e['bytes'] / 1e6:.1f} MB)</a></p>
      </article>"""


bloque_plataformas = ""
if plataformas:
    enlaces = "\n".join(
        f'        <a class="boton boton--claro" href="{escape(p["url"], quote=True)}" target="_blank" rel="noopener noreferrer"'
        f' data-evento="radio_plataforma" data-evento-destino="{p["id"]}">{escape(p["nombre"])}</a>' for p in plataformas)
    bloque_plataformas = f"""
    <section id="plataformas">
      <h2>Síguelo en tu aplicación</h2>
      <div class="botones">
{enlaces}
      </div>
    </section>
"""

html = f"""<!DOCTYPE html>
<html lang="es-MX">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  {csp}
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>{t}</title>
  <meta name="description" content="{ds}">
  <link rel="icon" href="../assets/img/logo-acambaro.svg" type="image/svg+xml">
  <link rel="canonical" href="{URL}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="es_MX">
  <meta property="og:site_name" content="acambaro.com.mx">
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{ds}">
  <meta property="og:url" content="{URL}">
  <meta property="og:image" content="{BASE}/{PORTADA}">
  <meta property="og:image:alt" content="Portada de {escape(prog['nombre'], quote=True)}">
  <meta name="twitter:card" content="summary">
  <meta name="theme-color" content="#123f5c">
  <link rel="apple-touch-icon" href="../assets/img/apple-touch-icon.png">
  <script type="application/ld+json">
{js}
  </script>
  <link rel="stylesheet" href="../{css}">
  <link rel="stylesheet" href="../assets/css/radio.css?v=1">
{scripts}
  <script src="../assets/js/radio.js?v=1" defer></script>
</head>
{antes}<main id="principal" class="contenedor">

    <section id="radio" class="radio__inicio">
      <img src="../{PORTADA}" alt="" width="240" height="240">
      <div>
        <h1>{escape(prog['nombre'])}</h1>
        <p>{escape(desc)}</p>
        <p class="radio__ia"><strong>Hecho con inteligencia artificial.</strong> {escape(prog['aviso_ia'])}</p>
      </div>
    </section>

    <section id="episodios">
      <h2>Episodios</h2>
{chr(10).join(episodio(e) for e in eps)}
    </section>
{bloque_plataformas}
    <section id="siguiente-paso">
      <h2>¿Tu negocio sí gana o nomás vende?</h2>
      <p>Si no estás seguro, empieza por el Diagnóstico exprés. Es gratuito.</p>
      <p><a class="boton" href="../diagnostico-expres/">Pedir mi Diagnóstico exprés</a></p>
    </section>
  </main>{pie}"""
(RAIZ / "radio" / "index.html").write_text(html)

sm = RAIZ / "sitemap.xml"
s = re.sub(r"  <url><loc>[^<]*/radio/</loc>.*?</url>\n", "", sm.read_text())
s = s.replace("</urlset>", f"  <url><loc>{URL}</loc><lastmod>{eps[0]['fecha']}</lastmod></url>\n</urlset>")
sm.write_text(s)
print("ok radio/index.html:", len(eps), "episodio(s),", len(plataformas), "plataforma(s)")
