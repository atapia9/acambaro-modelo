"""Configuracion externa: valores por omision + archivo JSON + variables de entorno.

Orden (lo ultimo manda): POR_OMISION -> archivo (--config o AMM_CONFIG) -> variables AMM_*.
No hay credenciales en el codigo ni en el archivo. La unica variable sensible, AMM_WPCOM_TOKEN,
es opcional y nunca se escribe en la bitacora (ver bitacora.enmascarar).
"""

import copy
import ipaddress
import json
import os
import pathlib
import re

DIR_HERRAMIENTA = pathlib.Path(__file__).resolve().parents[1]
RAIZ_REPO = DIR_HERRAMIENTA.parent


class ErrorConfig(Exception):
    pass


POR_OMISION = {
    # Sitio que hoy sirve acambaro.com.mx (WordPress.com) y sitio nuevo (la VM).
    "sitio_actual": "https://acambaro.com.mx",
    "sitio_nuevo": "https://piloto.acambaro.com.mx",
    "dominio": "acambaro.com.mx",
    # Sitio de WordPress.com: identificador para la API publica y direccion que queda como
    # origen temporal de lo no migrado (regla 5 de deploy/caddy/sitio.caddy).
    "wpcom_sitio": "acambaro.com.mx",
    "wpcom_api": "https://public-api.wordpress.com/wp/v2/sites",
    "wpcom_origen_transicion": "https://jatapia99-tvcaz.wordpress.com",
    "ip_vm": "35.209.123.194",
    # Direcciones de WordPress.com para el registro A (antes del corte).
    "ips_wordpress": ["192.0.78.24", "192.0.78.25"],
    # Solo se descargan medios de estos dominios (nada arbitrario).
    "hosts_medios": ["acambaro.com.mx", "jatapia99-tvcaz.wordpress.com", "i0.wp.com", "i1.wp.com",
                     "i2.wp.com", "s0.wp.com"],
    "dir_trabajo": "trabajo",
    "espacio_minimo_mb": 200,
    "reintentos": 3,
    "pausa_reintento_s": 2,
    "tiempo_espera_s": 20,
    "dias_minimos_certificado": 14,
    # Decision D3 (docs/auditoria-lanzamiento.md, 2-dic-2026): las entradas NO se migran.
    # Mientras sea false, `migrate --destino repo` se niega a escribir data/blog.json.
    "migrar_entradas": False,
    # Paginas de WordPress con equivalente en el sitio nuevo. Si destino == origen, el sitio nuevo
    # ya tiene la pagina en la misma ruta (sin redireccion).
    "equivalencias": {
        "/": "/",
        "/about/": "/sdda/",
        "/aviso-de-privacidad/": "/aviso-de-privacidad.html",
        "/contacto/": "/contacto/",
        "/preguntas-frecuentes/": "/preguntas-frecuentes/",
        "/diagnostico/": "/sdda/diagnostico.html",
        # C6 (20-dic-2026, PR #33): unica entrada con pagina propia en el sitio nuevo. Los videos y publicaciones
        # de diciembre apuntan a esta ruta; sitio.caddy responde 301 y conserva la UTM.
        "/2026/11/25/diagnostico-expres/": "/diagnostico-expres/",
    },
    # Decisiones por ruta que mandan sobre las reglas automaticas (ver transformacion.py).
    "decisiones": {},
    # Pruebas de humo: rutas que deben responder 200 en el sitio nuevo.
    "urls_humo": ["/", "/sdda/", "/sdda/servicios.html", "/sdda/diagnostico.html", "/anunciar.html",
                  "/aviso-de-privacidad.html", "/contacto/", "/preguntas-frecuentes/", "/citas/",
                  "/diagnostico-expres/", "/blog/", "/blog/feed.xml", "/robots.txt", "/sitemap.xml",
                  "/llms.txt", "/api/salud"],
    # Rutas internas que NO deben quedar publicadas.
    "urls_prohibidas": ["/README.md", "/docs/retroalimentacion.md", "/scripts/deploy-piloto.sh",
                        "/ACAMBARO_MIGRATION_MANAGER/README.md", "/.git/config"],
}

_URL = re.compile(r"^https://[a-z0-9.-]+(:\d+)?$")
_URL_LOCAL = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$")
_DOMINIO = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")

VARIABLES = {
    "AMM_CONFIG": "ruta del archivo de configuracion JSON",
    "AMM_SITIO_NUEVO": "sitio_nuevo",
    "AMM_SITIO_ACTUAL": "sitio_actual",
    "AMM_DIR_TRABAJO": "dir_trabajo",
    "AMM_WPCOM_TOKEN": "token opcional de WordPress.com (solo lectura de la API); nunca se registra",
}


def _url_valida(u, permitir_local=False):
    return bool(_URL.match(u) or (permitir_local and _URL_LOCAL.match(u)))


def validar(cfg, permitir_local=False):
    """Devuelve la lista de errores (vacia si todo esta bien)."""
    err = []
    desconocidas = set(cfg) - set(POR_OMISION) - {"_comentario"}
    if desconocidas:
        err.append("claves desconocidas: " + ", ".join(sorted(desconocidas)))
    for k in ("sitio_actual", "sitio_nuevo", "wpcom_origen_transicion", "wpcom_api"):
        v = cfg.get(k, "")
        base = v.split("/wp/")[0] if k == "wpcom_api" else v
        if not isinstance(v, str) or not _url_valida(base.rstrip("/"), permitir_local):
            err.append("%s debe ser https://dominio sin ruta final (es %r)" % (k, v))
    for k in ("dominio", "wpcom_sitio"):
        if not _DOMINIO.match(str(cfg.get(k, ""))):
            err.append("%s no es un dominio valido" % k)
    ips = [("ip_vm", cfg.get("ip_vm"))]
    ips += [("ips_wordpress[%d]" % i, v) for i, v in enumerate(cfg.get("ips_wordpress") or [])]
    for k, v in ips:
        try:
            ipaddress.ip_address(v)
        except (ValueError, TypeError):
            err.append("%s no es una IP valida" % k)
    for k in ("espacio_minimo_mb", "reintentos", "tiempo_espera_s", "dias_minimos_certificado"):
        if not isinstance(cfg.get(k), int) or cfg[k] < 0:
            err.append("%s debe ser entero >= 0" % k)
    if not isinstance(cfg.get("pausa_reintento_s"), (int, float)) or cfg["pausa_reintento_s"] < 0:
        err.append("pausa_reintento_s debe ser numero >= 0")
    if not isinstance(cfg.get("migrar_entradas"), bool):
        err.append("migrar_entradas debe ser true o false")
    for k in ("equivalencias", "decisiones"):
        d = cfg.get(k)
        if not isinstance(d, dict) or not all(isinstance(a, str) and a.startswith("/") for a in d):
            err.append("%s: las llaves deben ser rutas que empiezan con /" % k)
    for ruta, dec in (cfg.get("decisiones") or {}).items():
        if not isinstance(dec, dict) or dec.get("accion") not in ACCIONES:
            err.append("decisiones[%s].accion debe ser una de: %s" % (ruta, ", ".join(ACCIONES)))
    for k in ("urls_humo", "urls_prohibidas"):
        if not all(isinstance(r, str) and r.startswith("/") for r in cfg.get(k, [])):
            err.append("%s: cada ruta debe empezar con /" % k)
    if not re.match(r"^[A-Za-z0-9_./-]+$", str(cfg.get("dir_trabajo", ""))):
        err.append("dir_trabajo tiene caracteres no permitidos")
    tok = os.environ.get("AMM_WPCOM_TOKEN")
    if tok is not None and not re.match(r"^[A-Za-z0-9%#$&()*+,./:;=?@^_`{|}~!-]{20,}$", tok):
        err.append("AMM_WPCOM_TOKEN tiene un formato inesperado (no se muestra)")
    return err


# Acciones posibles por URL de WordPress (matriz de MAPA_MIGRACION_WORDPRESS.md).
ACCIONES = ("migrar", "transformar", "integrar-api", "mantener-wp", "archivar", "descartar")


def cargar(ruta=None, permitir_local=False):
    cfg = copy.deepcopy(POR_OMISION)
    ruta = ruta or os.environ.get("AMM_CONFIG")
    if ruta:
        p = pathlib.Path(ruta)
        if not p.is_file():
            raise ErrorConfig("no existe el archivo de configuracion %s" % p)
        try:
            propio = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ErrorConfig("%s no es JSON valido: %s" % (p, e))
        if not isinstance(propio, dict):
            raise ErrorConfig("%s debe contener un objeto JSON" % p)
        cfg.update(propio)
    for var, clave in (("AMM_SITIO_NUEVO", "sitio_nuevo"), ("AMM_SITIO_ACTUAL", "sitio_actual"),
                       ("AMM_DIR_TRABAJO", "dir_trabajo")):
        if os.environ.get(var):
            cfg[clave] = os.environ[var]
    for k in ("sitio_actual", "sitio_nuevo", "wpcom_origen_transicion"):
        if isinstance(cfg.get(k), str):
            cfg[k] = cfg[k].rstrip("/")
    errores = validar(cfg, permitir_local)
    if errores:
        raise ErrorConfig("configuracion invalida:\n  - " + "\n  - ".join(errores))
    return cfg


def dir_trabajo(cfg):
    p = pathlib.Path(cfg["dir_trabajo"])
    return p if p.is_absolute() else DIR_HERRAMIENTA / p


def token():
    return os.environ.get("AMM_WPCOM_TOKEN") or None
