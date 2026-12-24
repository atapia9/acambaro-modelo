"""Modulo 2. Respaldo de WordPress.com por los medios disponibles (sin acceso a la base de datos).

WordPress.com no da acceso a MySQL ni al servidor. Lo que si se puede respaldar:
  1. La API publica REST (entradas, paginas, categorias, etiquetas): siempre, sin credenciales.
  2. El archivo WXR que se descarga a mano en WordPress.com -> Herramientas -> Exportar (--wxr).
  3. El sitemap, robots.txt y una copia HTML de cada URL publica (titulos, descripciones, canonicas).
  4. Los medios referidos, solo de los dominios de `hosts_medios`.
Todo queda en trabajo/respaldos/<fecha>/ con manifiesto.json (SHA-256 por archivo) y su propia huella.
"""

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import urllib.parse
import xml.parsers.expat

from . import VERSION
from . import bitacora as _b
from . import config as _config
from . import red

TIPOS_API = ("posts", "pages", "categories", "tags", "media")


def sha256(ruta):
    h = hashlib.sha256()
    with open(str(ruta), "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def nombre_pagina(ruta):
    """Ruta de URL -> nombre de archivo seguro y estable."""
    r = urllib.parse.unquote(ruta).strip("/")
    if not r:
        return "_raiz.html"
    seguro = re.sub(r"[^A-Za-z0-9._-]+", "__", r)[:120]
    if len(r) > 100:
        seguro += "-" + hashlib.sha1(r.encode()).hexdigest()[:8]
    return seguro + ".html"


def ruta_medio(url):
    p = urllib.parse.urlsplit(url)
    partes = [re.sub(r"[^A-Za-z0-9._-]+", "_", x) for x in urllib.parse.unquote(p.path).split("/") if x]
    return "/".join([p.hostname or "sin-host"] + partes)


def host_permitido(url, cfg):
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    seguro = url.startswith("https://") or h in ("127.0.0.1", "localhost")  # http solo en pruebas locales
    return seguro and h in [x.lower() for x in cfg["hosts_medios"]]


_IMG = re.compile(r"""https?://[^\s"'()<>]+?\.(?:png|jpe?g|webp|gif|svg|pdf|mp4)""", re.I)


def urls_medios(texto, cfg):
    vistos = []
    for u in _IMG.findall(texto or ""):
        u = u.split("?")[0]
        if host_permitido(u, cfg) and u not in vistos:
            vistos.append(u)
    return vistos


def _commit():
    try:
        return subprocess.run(["git", "-C", str(_config.RAIZ_REPO), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:  # noqa: BLE001
        return None


def leer_api(cfg, bit):
    """Lee la API publica con paginacion. Devuelve {tipo: lista} y lista de faltantes."""
    datos, faltantes = {}, []
    base = "%s/%s" % (cfg["wpcom_api"], cfg["wpcom_sitio"])
    for tipo in TIPOS_API:
        lista, pagina = [], 1
        while True:
            url = "%s/%s?per_page=100&page=%d" % (base, tipo, pagina)
            r = red.obtener(url, cfg, bitacora=bit)
            if r.estado != 200:
                if tipo == "media" and r.estado in (401, 403):
                    bit.aviso("la API publica no lista la biblioteca de medios (%s): se respaldan los medios "
                              "referidos en el contenido; para la biblioteca completa usar el WXR" % r.estado)
                else:
                    bit.falla("API %s respondio %s %s" % (tipo, r.estado, r.error or ""))
                    faltantes.append({"fuente": url, "error": r.error or r.estado})
                break
            try:
                bloque = json.loads(r.texto())
            except ValueError:
                bit.falla("API %s devolvio algo que no es JSON" % tipo)
                faltantes.append({"fuente": url, "error": "no es JSON"})
                break
            lista.extend(bloque)
            total_pag = int(r.encabezados.get("x-wp-totalpages", "1") or 1)
            if pagina >= total_pag or not bloque:
                break
            pagina += 1
        if lista or tipo != "media":
            datos[tipo] = lista
            bit.info("API %s: %d" % (tipo, len(lista)))
    return datos, faltantes


def urls_sitemap(xml):
    return [u.strip() for u in re.findall(r"<loc>([^<]+)</loc>", xml)]


def revisar_wxr(ruta):
    """Rechaza un WXR con DOCTYPE o ENTITY (proteccion contra XXE y expansion de entidades).

    Lo decide el analizador XML, no una busqueda de texto: WordPress guarda el HTML de cada entrada en CDATA y ahi
    un «<!DOCTYPE html>» es solo contenido. Se lee el archivo completo, asi que tambien detecta un XML mal formado.
    """
    def prohibido(*_):
        raise ValueError("el WXR trae DOCTYPE o ENTITY: no se procesa")

    p = xml.parsers.expat.ParserCreate()
    p.StartDoctypeDeclHandler = prohibido
    p.EntityDeclHandler = prohibido
    with open(str(ruta), "rb") as f:
        datos = f.read()
    try:
        p.Parse(datos, True)
    except xml.parsers.expat.ExpatError as e:
        raise ValueError("el WXR no es un XML valido: %s" % e)
    if b"wordpress.org/export" not in datos:
        raise ValueError("no parece un archivo WXR de WordPress")


def crear(cfg, bit, ejecutar=False, wxr=None):
    trabajo = _config.dir_trabajo(cfg)
    destino = trabajo / "respaldos" / _b.sello()
    plan, faltantes = [], []

    if wxr:
        try:
            revisar_wxr(wxr)
            plan.append(("wxr/" + pathlib.Path(wxr).name, "archivo:" + str(wxr), None))
            bit.bien("WXR aceptado: %s" % pathlib.Path(wxr).name)
        except (OSError, ValueError) as e:
            bit.falla("WXR rechazado: %s" % e)
            return bit.cerrar({"respaldo": None}, simulacro=not ejecutar)
    else:
        bit.aviso("sin --wxr: el respaldo no incluye borradores, comentarios, menus ni la biblioteca de medios "
                  "completa. Exportar en WordPress.com -> Herramientas -> Exportar y repetir con --wxr")

    api, f_api = leer_api(cfg, bit)
    faltantes += f_api
    for tipo, lista in api.items():
        plan.append(("api/%s.json" % tipo, None, json.dumps(lista, ensure_ascii=False, indent=1)))

    textos = [x.get("content", {}).get("rendered", "") for t in ("posts", "pages") for x in api.get(t, [])]
    urls = [x.get("link") for t in ("posts", "pages") for x in api.get(t, []) if x.get("link")]
    for nombre in ("sitemap.xml", "robots.txt"):
        r = red.obtener(cfg["sitio_actual"] + "/" + nombre, cfg, bitacora=bit)
        if r.estado == 200:
            plan.append(("sitio/" + nombre, None, r.cuerpo))
            if nombre == "sitemap.xml":
                for u in urls_sitemap(r.texto()):
                    if u not in urls:
                        urls.append(u)
                textos.append(r.texto())
        else:
            bit.falla("%s respondio %s" % (nombre, r.estado))
            faltantes.append({"fuente": nombre, "error": r.estado})
    raiz = cfg["sitio_actual"] + "/"
    if raiz not in urls:
        urls.insert(0, raiz)

    bit.info("URLs publicas a copiar: %d" % len(urls))
    if wxr:
        textos.append(pathlib.Path(wxr).read_text(encoding="utf-8", errors="replace"))

    if not ejecutar:
        medios = []
        for t in textos:
            medios += [m for m in urls_medios(t, cfg) if m not in medios]
        bit.info("SIMULACRO: se escribirian %d archivos de API/sitio, %d paginas y al menos %d medios en %s"
                 % (len(plan), len(urls), len(medios), destino))
        return bit.cerrar({"respaldo": None, "plan": {"paginas": urls, "medios": medios}}, simulacro=True)

    destino.mkdir(parents=True, exist_ok=False)
    archivos = []

    def guardar(rel, fuente, contenido):
        p = destino / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if fuente and fuente.startswith("archivo:"):
            shutil.copyfile(fuente[8:], str(p))
        else:
            p.write_bytes(contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))
        archivos.append({"ruta": rel, "bytes": p.stat().st_size, "sha256": sha256(p),
                         "fuente": fuente if fuente and not fuente.startswith("archivo:") else (fuente or "api/sitio")})

    for rel, fuente, contenido in plan:
        guardar(rel, fuente, contenido)

    for u in urls:
        r = red.obtener(u, cfg, bitacora=bit)
        ruta = urllib.parse.urlsplit(u).path or "/"
        if r.estado == 200:
            guardar("sitio/paginas/" + nombre_pagina(ruta), u, r.cuerpo)
            textos.append(r.texto())
        else:
            bit.falla("pagina %s respondio %s" % (ruta, r.estado or r.error))
            faltantes.append({"fuente": u, "error": r.estado or r.error})

    medios = []
    for t in textos:
        medios += [m for m in urls_medios(t, cfg) if m not in medios]
    for m in medios:
        r = red.obtener(m, cfg, bitacora=bit)
        if r.estado == 200 and r.cuerpo:
            guardar("medios/" + ruta_medio(m), m, r.cuerpo)
        else:
            bit.falla("medio %s respondio %s" % (m, r.estado or r.error))
            faltantes.append({"fuente": m, "error": r.estado or r.error})

    manifiesto = {
        "herramienta": "acambaro-migration-manager %s" % VERSION,
        "creado": _b.ahora().isoformat(timespec="seconds"),
        "commit_repositorio": _commit(),
        "sitio": cfg["sitio_actual"],
        "wpcom_sitio": cfg["wpcom_sitio"],
        "con_wxr": bool(wxr),
        "cuentas": {t: len(v) for t, v in api.items()},
        "paginas": len(urls),
        "medios": len(medios),
        "archivos": sorted(archivos, key=lambda a: a["ruta"]),
        "faltantes": faltantes,
    }
    _b.escribir_json(destino / "manifiesto.json", manifiesto)
    (destino / "manifiesto.json.sha256").write_text(sha256(destino / "manifiesto.json") + "  manifiesto.json\n")
    bit.bien("respaldo en %s: %d archivos, %d faltantes" % (destino, len(archivos), len(faltantes)))
    if faltantes:
        bit.falla("el respaldo esta INCOMPLETO: %d faltantes (ver manifiesto.json)" % len(faltantes))
    verificar(destino, bit)
    return bit.cerrar({"respaldo": str(destino)}, simulacro=False)


def ultimo(cfg):
    d = _config.dir_trabajo(cfg) / "respaldos"
    candidatos = sorted(p for p in d.glob("*") if (p / "manifiesto.json").is_file()) if d.is_dir() else []
    return candidatos[-1] if candidatos else None


def verificar(destino, bit):
    """Recalcula cada huella. Devuelve True si el respaldo esta completo e intacto."""
    destino = pathlib.Path(destino)
    man = destino / "manifiesto.json"
    if not man.is_file():
        bit.falla("no hay manifiesto.json en %s" % destino)
        return False
    huella = destino / "manifiesto.json.sha256"
    bien = True
    if not huella.is_file() or huella.read_text().split()[0] != sha256(man):
        bit.falla("manifiesto.json no coincide con su huella (alterado o sin huella)")
        bien = False
    datos = json.loads(man.read_text(encoding="utf-8"))
    malos = 0
    for a in datos["archivos"]:
        p = destino / a["ruta"]
        if not p.is_file():
            bit.falla("falta %s" % a["ruta"])
            malos += 1
        elif sha256(p) != a["sha256"]:
            bit.falla("huella distinta: %s" % a["ruta"])
            malos += 1
    bit.comprobar(malos == 0, "integridad: %d archivos con huella correcta" % len(datos["archivos"]),
                  "integridad: %d archivos faltantes o alterados" % malos)
    if datos.get("faltantes"):
        bit.aviso("el manifiesto registra %d fuentes que no se pudieron respaldar" % len(datos["faltantes"]))
    return bien and malos == 0
