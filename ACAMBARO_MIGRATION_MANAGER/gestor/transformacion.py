"""Modulo 4. Transformacion: del inventario al modelo de destino.

Produce en trabajo/transformacion/:
  entradas-blog.json             entradas en el formato de data/blog.json (+ "origen" con el id de WordPress)
  mapa-redirecciones.json/.csv   una fila por URL de WordPress: accion, destino, codigo y motivo
  redirecciones-propuestas.caddy lineas `redir` para revisar a mano (NO se instalan solas)
  medios-mapa.json               URL de cada medio -> archivo en assets/img/ (prefijo wp-)
"""

import csv
import hashlib
import html
import io
import json
import re
import unicodedata
import urllib.parse

from . import bitacora as _b
from . import config as _config
from . import extraccion as _x

_SLUG = re.compile(r"^[a-z0-9-]+$")


def normalizar_slug(slug):
    s = urllib.parse.unquote(slug or "").lower()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return re.sub(r"-{2,}", "-", s)[:90].strip("-")


def texto_plano(h):
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def nombre_medio(url):
    base = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]).lower()
    base = re.sub(r"[^a-z0-9._-]+", "-", base)
    return "wp-" + base


def limpiar_cuerpo(h, medios_mapa):
    """HTML de WordPress -> lista de bloques seguros para blog-generar.py. Devuelve (bloques, motivos)."""
    motivos = []
    h = re.sub(r"<!--.*?-->", "", h or "", flags=re.S)
    if re.search(r"<script", h, re.I):
        motivos.append("tenia <script> (quitado)")
        h = re.sub(r"<script[^>]*>.*?</script>", "", h, flags=re.S | re.I)

    def iframe(m):
        src = re.search(r'src="([^"]+)"', m.group(0))
        motivos.append("tenia un video o insercion (iframe): se cambio por un enlace")
        return '<p><a href="%s">Ver el video</a></p>' % html.escape(src.group(1)) if src else ""

    h = re.sub(r"<iframe[^>]*>.*?</iframe>", iframe, h, flags=re.S | re.I)
    if re.search(r"\son\w+\s*=", h, re.I):
        motivos.append("tenia atributos on* (quitados)")
        h = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", h, flags=re.I)
    h = re.sub(r'\s(class|id|style|srcset|sizes|data-[\w-]+)="[^"]*"', "", h)
    for url, local in medios_mapa.items():
        h = h.replace(url, "../../" + local)
    if re.search(r"https://[^\"']*(wp-content|wordpress\.com|wp\.com)", h):
        motivos.append("quedan enlaces a WordPress (revisar)")
    bloques = [b.strip() for b in re.split(r"\n\s*\n|(?<=</p>)\s*(?=<)", h) if b.strip()]
    return bloques, motivos


def decidir(e, cfg):
    """Fila del mapa para un elemento del inventario."""
    ruta = e["ruta"]
    if ruta in cfg["decisiones"]:
        d = cfg["decisiones"][ruta]
        return d["accion"], d.get("destino"), d.get("codigo"), d.get("motivo", "decision en la configuracion")
    if ruta in cfg["equivalencias"]:
        dest = cfg["equivalencias"][ruta]
        if dest == ruta:
            return "migrar", ruta, 200, "el sitio nuevo ya tiene esta pagina en la misma ruta"
        return "transformar", dest, 301, "equivalente en el sitio nuevo"
    if e["tipo"] == "post":
        if cfg["migrar_entradas"]:
            return "migrar", "/blog/%s/" % e["slug_nuevo"], 301, "entrada migrada al blog nativo"
        return ("mantener-wp", cfg["wpcom_origen_transicion"] + ruta, 302,
                "decision D3: las entradas no se migran; siguen en WordPress.com mientras dure la transicion")
    if e["tipo"] == "page":
        return ("mantener-wp", cfg["wpcom_origen_transicion"] + ruta, 302,
                "pagina sin equivalente: decidir migrar, archivar o descartar")
    return "archivar", None, None, "adjunto: queda en el respaldo"


def filas_fijas(inv, cfg):
    """URLs de WordPress que no son entradas ni paginas pero tienen trafico o enlaces."""
    origen = cfg["wpcom_origen_transicion"]
    filas = [
        {"ruta_origen": "/feed/", "tipo": "feed", "titulo": "Feed RSS de WordPress",
         "accion": "mantener-wp", "destino": origen + "/feed/", "codigo": 302,
         "motivo": "suscriptores del feed viejo; al retirar WordPress: 301 a /blog/feed.xml (docs/blog.md)"},
        {"ruta_origen": "/wp-content/uploads/*", "tipo": "medios", "titulo": "Archivos subidos",
         "accion": "mantener-wp", "destino": origen + "/wp-content/uploads/*", "codigo": 302,
         "motivo": "imagenes indexadas y enlazadas; quedan en el respaldo"},
        {"ruta_origen": "/author/*", "tipo": "autor", "titulo": "Paginas de autor",
         "accion": "descartar", "destino": "/", "codigo": 301,
         "motivo": "sin contenido propio; el sitio nuevo no tiene autores"},
    ]
    for c in inv.get("categorias", []):
        if c.get("cuenta") == 0:
            continue
        ruta = "/category/%s/" % c["slug"]
        if cfg["migrar_entradas"]:
            filas.append({"ruta_origen": ruta, "tipo": "categoria", "titulo": c["nombre"], "accion": "descartar",
                          "destino": "/blog/", "codigo": 301, "motivo": "el blog nativo no tiene categorias"})
        else:
            filas.append({"ruta_origen": ruta, "tipo": "categoria", "titulo": c["nombre"],
                          "accion": "mantener-wp", "destino": origen + ruta, "codigo": 302,
                          "motivo": "archivo de categoria de las entradas que siguen en WordPress"})
    return filas


def slugs_existentes():
    p = _config.RAIZ_REPO / "data" / "blog.json"
    try:
        return {e["slug"]: e for e in json.loads(p.read_text(encoding="utf-8"))["entradas"]}
    except (OSError, ValueError, KeyError):
        return {}


def transformar(cfg, bit, ejecutar=True):
    inv = _x.cargar_inventario(cfg)
    if not inv:
        bit.falla("no hay inventario; correr primero: amm.py extract")
        return bit.cerrar(simulacro=not ejecutar)
    existentes = slugs_existentes()
    medios_mapa, nombres = {}, {}
    for e in inv["elementos"]:
        for m in e.get("medios", []):
            n = nombre_medio(m)
            if n in nombres and nombres[n] != m:
                n = n.replace("wp-", "wp-%s-" % hashlib.sha1(m.encode()).hexdigest()[:6], 1)
            nombres[n] = m
            medios_mapa[m] = "assets/img/" + n

    entradas, mapa, usados = [], [], set()
    for e in inv["elementos"]:
        if e["tipo"] not in ("post", "page") or e["estado"] != "publish":
            continue
        slug = normalizar_slug(e["slug"]) or "entrada-%d" % e["wp_id"]
        if e["tipo"] == "post":
            choque = existentes.get(slug)
            if (choque and (choque.get("origen") or {}).get("wp_id") != e["wp_id"]) or slug in usados:
                bit.aviso("el slug %s ya existe en el blog nativo: se usa %s-wp" % (slug, slug))
                slug += "-wp"
            usados.add(slug)
        e["slug_nuevo"] = slug
        accion, destino, codigo, motivo = decidir(e, cfg)
        mapa.append({"ruta_origen": e["ruta"], "tipo": e["tipo"], "wp_id": e["wp_id"], "titulo": e["titulo"],
                     "accion": accion, "destino": destino, "codigo": codigo, "motivo": motivo,
                     "seo_title": e.get("seo", {}).get("title"), "seo_description": e.get("seo", {}).get("description"),
                     "canonical": e.get("seo", {}).get("canonical")})
        if e["tipo"] != "post":
            continue
        cuerpo, motivos = limpiar_cuerpo(e["contenido_html"], medios_mapa)
        resumen = texto_plano(e.get("resumen_html")) or texto_plano(e["contenido_html"])[:220]
        if not resumen:
            alt = re.search(r'alt="([^"]+)"', e["contenido_html"] or "")
            resumen = texto_plano(alt.group(1) if alt else e["titulo"])
            motivos.append("la entrada no tiene texto (solo imagen o video): resumen tomado del %s"
                           % ("texto alternativo" if alt else "titulo"))
        entrada = {
            "slug": slug, "titulo": texto_plano(e["titulo"]), "fecha": e["fecha"][:10],
            "resumen": resumen, "cuerpo": cuerpo,
            "origen": {"wp_id": e["wp_id"], "url": e["url"], "modificado": e.get("modificado"),
                       "sha256": hashlib.sha256(e["contenido_html"].encode()).hexdigest()},
            "revisar": motivos,
        }
        faltan = [k for k in ("slug", "titulo", "fecha", "resumen") if not entrada[k]] + ([] if cuerpo else ["cuerpo"])
        if faltan or not _SLUG.match(slug):
            bit.falla("entrada %d (%s): campos obligatorios vacios o slug invalido: %s"
                      % (e["wp_id"], e["ruta"], faltan or slug))
            continue
        if motivos:
            bit.aviso("entrada %s: %s" % (slug, "; ".join(motivos)))
        entradas.append(entrada)

    mapa += filas_fijas(inv, cfg)
    for ruta, dest in sorted(cfg["equivalencias"].items()):
        if ruta not in [f["ruta_origen"] for f in mapa]:
            mapa.append({"ruta_origen": ruta, "tipo": "ruta", "titulo": "", "accion":
                         "migrar" if dest == ruta else "transformar", "destino": dest,
                         "codigo": 200 if dest == ruta else 301, "motivo": "equivalencia de la configuracion"})
    rutas = [f["ruta_origen"] for f in mapa]
    bit.comprobar(len(rutas) == len(set(rutas)), "mapa sin rutas repetidas (%d filas)" % len(mapa),
                  "el mapa tiene rutas repetidas")
    ids = [x["origen"]["wp_id"] for x in entradas]
    bit.comprobar(len(ids) == len(set(ids)), "entradas con id de origen unico (%d)" % len(entradas),
                  "entradas con id de origen repetido")
    sin_mapa = [u for u in inv.get("urls_sitemap", []) if u not in rutas]
    bit.comprobar(not sin_mapa, "cada URL del sitemap de WordPress tiene fila en el mapa",
                  "URLs del sitemap sin decision: %s" % sin_mapa)
    resumen = {}
    for f in mapa:
        resumen[f["accion"]] = resumen.get(f["accion"], 0) + 1
    bit.info("acciones: %s" % ", ".join("%s=%d" % kv for kv in sorted(resumen.items())))

    if ejecutar:
        d = _config.dir_trabajo(cfg) / "transformacion"
        _b.escribir_json(d / "entradas-blog.json", {"entradas": entradas})
        _b.escribir_json(d / "mapa-redirecciones.json", mapa)
        _b.escribir_json(d / "medios-mapa.json", medios_mapa)
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["ruta_origen", "tipo", "wp_id", "titulo", "accion", "destino",
                                            "codigo", "motivo", "seo_title", "seo_description", "canonical"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(mapa)
        _b.escribir_atomico(d / "mapa-redirecciones.csv", buf.getvalue())
        lineas = ["# PROPUESTA generada por amm.py transform el %s. NO se instala sola." % _b.ahora().date(),
                  "# Revisar y copiar a mano en la regla 4 de deploy/caddy/sitio.caddy."]
        for f in mapa:
            if f["codigo"] == 301 and "*" not in f["ruta_origen"] and f["destino"]:
                lineas.append("redir %-60s %s 301" % (f["ruta_origen"], f["destino"]))
        _b.escribir_atomico(d / "redirecciones-propuestas.caddy", "\n".join(lineas) + "\n")
        bit.bien("transformacion escrita en trabajo/transformacion/")
    return bit.cerrar({"acciones": resumen, "entradas": len(entradas)}, simulacro=not ejecutar)
