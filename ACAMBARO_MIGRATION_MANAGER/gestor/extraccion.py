"""Modulo 3. Extraccion: de un respaldo a un inventario estructurado (trabajo/extraccion/inventario.json).

Fuente preferida: el WXR (trae todo, tambien borradores y adjuntos). Si el respaldo no lo tiene, usa la
API publica (solo lo publicado). Los metadatos SEO salen de la copia HTML de cada pagina.
No copia al inventario datos personales: de autores y comentarios solo guarda cuantos hay.
"""

import html
import json
import pathlib
import re
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from . import bitacora as _b
from . import config as _config
from . import respaldo as _r

NS = {
    "wp": "http://wordpress.org/export/1.2/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "excerpt": "http://wordpress.org/export/1.2/excerpt/",
    "dc": "http://purl.org/dc/elements/1.1/",
}


class _Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.seo = {}
        self._en_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._en_title = True
        elif tag == "meta":
            clave = (a.get("name") or a.get("property") or "").lower()
            if clave in ("description", "robots", "og:title", "og:description", "og:image", "og:type"):
                self.seo.setdefault(clave.replace("og:", "og_"), a.get("content", ""))
        elif tag == "link" and (a.get("rel") or "").lower() == "canonical":
            self.seo.setdefault("canonical", a.get("href", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self._en_title = False

    def handle_data(self, data):
        if self._en_title:
            self.seo["title"] = (self.seo.get("title", "") + data).strip()


def seo_de(html_texto):
    p = _Meta()
    try:
        p.feed(html_texto)
    except Exception:  # noqa: BLE001 - HTML roto: se devuelve lo que se alcanzo a leer
        pass
    return p.seo


def ruta_de(url):
    return urllib.parse.urlsplit(url).path or "/"


def _t(el, camino):
    x = el.find(camino, NS)
    return (x.text or "").strip() if x is not None and x.text else ""


def desde_wxr(ruta):
    _r.revisar_wxr(ruta)
    canal = ET.parse(str(ruta)).getroot().find("channel")
    categorias = [{"slug": _t(c, "wp:category_nicename"), "nombre": _t(c, "wp:cat_name"),
                   "padre": _t(c, "wp:category_parent") or None} for c in canal.findall("wp:category", NS)]
    etiquetas = [{"slug": _t(c, "wp:tag_slug"), "nombre": _t(c, "wp:tag_name")}
                 for c in canal.findall("wp:tag", NS)]
    autores = len(canal.findall("wp:author", NS))
    elementos, comentarios = [], 0
    for it in canal.findall("item"):
        tipo = _t(it, "wp:post_type")
        cats = [c.get("nicename") for c in it.findall("category") if c.get("domain") == "category"]
        tags = [c.get("nicename") for c in it.findall("category") if c.get("domain") == "post_tag"]
        meta = {_t(m, "wp:meta_key"): _t(m, "wp:meta_value") for m in it.findall("wp:postmeta", NS)}
        n_com = len(it.findall("wp:comment", NS))
        comentarios += n_com
        link = _t(it, "link")
        e = {
            "tipo": tipo, "wp_id": int(_t(it, "wp:post_id") or 0), "slug": _t(it, "wp:post_name"),
            "url": link, "ruta": ruta_de(link) if link else None, "titulo": _t(it, "title"),
            "fecha": _t(it, "wp:post_date")[:19], "modificado": _t(it, "wp:post_modified")[:19],
            "estado": _t(it, "wp:status"), "padre": int(_t(it, "wp:post_parent") or 0) or None,
            "categorias": cats, "etiquetas": tags, "contenido_html": _t(it, "content:encoded"),
            "resumen_html": _t(it, "excerpt:encoded"), "comentarios": n_com,
            "imagen_destacada": int(meta.get("_thumbnail_id") or 0) or None,
            "metas_seo": {k: v for k, v in meta.items() if k.startswith(("_yoast", "_aioseo", "_wpcom_seo",
                                                                          "advanced_seo"))},
        }
        if tipo == "attachment":
            e["archivo"] = _t(it, "wp:attachment_url")
        elementos.append(e)
    return {"origen": "wxr", "elementos": elementos, "categorias": categorias, "etiquetas": etiquetas,
            "autores": autores, "comentarios": comentarios}


def desde_api(dir_api):
    def leer(t):
        p = pathlib.Path(dir_api) / ("%s.json" % t)
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []

    cat = {c["id"]: c for c in leer("categories")}
    tag = {c["id"]: c for c in leer("tags")}
    elementos = []
    for tipo_api, tipo in (("posts", "post"), ("pages", "page")):
        for x in leer(tipo_api):
            elementos.append({
                "tipo": tipo, "wp_id": x["id"], "slug": x.get("slug", ""), "url": x.get("link", ""),
                "ruta": ruta_de(x.get("link", "")), "titulo": html.unescape(x["title"]["rendered"]),
                "fecha": x.get("date", "")[:19], "modificado": x.get("modified", "")[:19],
                "estado": x.get("status", "publish"), "padre": x.get("parent") or None,
                "categorias": [cat[i]["slug"] for i in x.get("categories", []) if i in cat],
                "etiquetas": [tag[i]["slug"] for i in x.get("tags", []) if i in tag],
                "contenido_html": x["content"]["rendered"], "resumen_html": x["excerpt"]["rendered"],
                "comentarios": None, "imagen_destacada": x.get("featured_media") or None, "metas_seo": {},
            })
    for x in leer("media"):
        elementos.append({"tipo": "attachment", "wp_id": x["id"], "slug": x.get("slug", ""),
                          "url": x.get("link", ""), "ruta": ruta_de(x.get("link", "")),
                          "titulo": html.unescape(x.get("title", {}).get("rendered", "")),
                          "fecha": x.get("date", "")[:19], "estado": "inherit", "padre": x.get("post") or None,
                          "archivo": x.get("source_url"), "categorias": [], "etiquetas": []})
    return {"origen": "api", "elementos": elementos,
            "categorias": [{"slug": c["slug"], "nombre": html.unescape(c["name"]), "padre": c.get("parent") or None,
                            "cuenta": c.get("count")} for c in cat.values()],
            "etiquetas": [{"slug": c["slug"], "nombre": html.unescape(c["name"]), "cuenta": c.get("count")}
                          for c in tag.values()],
            "autores": None, "comentarios": None}


def extraer(cfg, bit, respaldo=None, ejecutar=True):
    d = pathlib.Path(respaldo) if respaldo else _r.ultimo(cfg)
    if not d or not (d / "manifiesto.json").is_file():
        bit.falla("no hay respaldo; correr primero: amm.py backup --ejecutar")
        return bit.cerrar(simulacro=not ejecutar)
    if not _r.verificar(d, bit):
        bit.falla("el respaldo no pasa la verificacion de integridad: no se extrae")
        return bit.cerrar(simulacro=not ejecutar)
    wxrs = sorted((d / "wxr").glob("*.xml")) if (d / "wxr").is_dir() else []
    try:
        inv = desde_wxr(wxrs[0]) if wxrs else desde_api(d / "api")
    except (ET.ParseError, ValueError, KeyError) as e:
        bit.falla("no se pudo leer la fuente: %s" % e)
        return bit.cerrar(simulacro=not ejecutar)
    bit.info("fuente: %s" % ("WXR " + wxrs[0].name if wxrs else "API publica"))

    paginas = d / "sitio" / "paginas"
    medios_respaldados = {a["fuente"] for a in json.loads((d / "manifiesto.json").read_text())["archivos"]}
    for e in inv["elementos"]:
        e["medios"] = _r.urls_medios(e.get("contenido_html", "") + " " + (e.get("archivo") or ""), cfg)
        e["medios_faltantes"] = [m for m in e["medios"] if m not in medios_respaldados]
        copia = paginas / _r.nombre_pagina(e["ruta"]) if e.get("ruta") else None
        e["seo"] = seo_de(copia.read_text(encoding="utf-8", errors="replace")) if copia and copia.is_file() else {}
        if e["tipo"] in ("post", "page") and e["estado"] == "publish" and not e["seo"]:
            bit.aviso("sin copia HTML para %s: no hay metadatos SEO" % e["ruta"])

    sitemap = d / "sitio" / "sitemap.xml"
    inv["urls_sitemap"] = [ruta_de(u) for u in _r.urls_sitemap(sitemap.read_text())] if sitemap.is_file() else []
    cuentas = {}
    for e in inv["elementos"]:
        clave = "%s:%s" % (e["tipo"], e["estado"])
        cuentas[clave] = cuentas.get(clave, 0) + 1
    inv["cuentas"] = cuentas
    inv["respaldo"] = str(d)
    inv["extraido"] = _b.ahora().isoformat(timespec="seconds")

    ids = [e["wp_id"] for e in inv["elementos"]]
    bit.comprobar(len(ids) == len(set(ids)), "identificadores de origen unicos (%d)" % len(ids),
                  "hay identificadores de WordPress repetidos")
    usadas = {c for e in inv["elementos"] for c in e.get("categorias", [])}
    conocidas = {c["slug"] for c in inv["categorias"]}
    bit.comprobar(usadas <= conocidas, "relaciones: las %d categorias usadas existen" % len(usadas),
                  "categorias usadas que no existen: %s" % sorted(usadas - conocidas))
    faltan = sorted({m for e in inv["elementos"] for m in e["medios_faltantes"]})
    bit.comprobar(not faltan, "todos los medios referidos estan en el respaldo",
                  "%d medios referidos no estan en el respaldo" % len(faltan), aviso=True)
    for k, v in sorted(cuentas.items()):
        bit.info("inventario %s: %d" % (k, v))
    if ejecutar:
        _b.escribir_json(_config.dir_trabajo(cfg) / "extraccion" / "inventario.json", inv)
        bit.bien("inventario escrito en trabajo/extraccion/inventario.json")
    return bit.cerrar({"cuentas": cuentas, "fuente": inv["origen"]}, simulacro=not ejecutar)


def cargar_inventario(cfg):
    p = _config.dir_trabajo(cfg) / "extraccion" / "inventario.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
