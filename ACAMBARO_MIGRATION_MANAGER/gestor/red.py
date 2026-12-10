"""HTTP de solo lectura con reintentos controlados. Nunca hace POST, PUT ni DELETE."""

import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from . import VERSION
from . import config as _config

AGENTE = "acambaro-migration-manager/%s (solo lectura)" % VERSION


_CA_RESPALDO = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")
_CTX = None
ORIGEN_CA = None


def contexto():
    """Contexto TLS con verificacion SIEMPRE activa. Si el Python instalado no trae certificados raiz (pasa
    con el instalador de python.org en macOS), usa los del sistema operativo. Nunca desactiva la verificacion."""
    global _CTX, ORIGEN_CA
    if _CTX is None:
        ctx = ssl.create_default_context()
        ORIGEN_CA = "Python"
        if not ctx.cert_store_stats().get("x509_ca"):
            for ca in _CA_RESPALDO:
                try:
                    ctx.load_verify_locations(cafile=ca)
                    ORIGEN_CA = ca
                    break
                except OSError:
                    continue
            else:
                ORIGEN_CA = None
        _CTX = ctx
    return _CTX


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Respuesta:
    def __init__(self, url, estado, encabezados, cuerpo, destino=None, error=None, segundos=0.0):
        self.url = url
        self.estado = estado            # entero, o 0 si no hubo respuesta
        self.encabezados = encabezados  # dict con llaves en minusculas
        self.cuerpo = cuerpo            # bytes
        self.destino = destino          # Location absoluto si es redireccion
        self.error = error
        self.segundos = segundos

    def texto(self):
        return (self.cuerpo or b"").decode("utf-8", "replace")


def _abrir(url, cfg, metodo="GET"):
    req = urllib.request.Request(url, method=metodo, headers={"User-Agent": AGENTE})
    tok = _config.token()
    if tok and url.startswith(cfg["wpcom_api"]):
        req.add_header("Authorization", "Bearer " + tok)
    opener = urllib.request.build_opener(_SinRedireccion, urllib.request.HTTPSHandler(context=contexto()))
    t0 = time.monotonic()
    try:
        r = opener.open(req, timeout=cfg["tiempo_espera_s"])
        cuerpo = r.read() if metodo == "GET" else b""
        enc = {k.lower(): v for k, v in r.headers.items()}
        return Respuesta(url, r.status, enc, cuerpo, segundos=time.monotonic() - t0)
    except urllib.error.HTTPError as e:
        enc = {k.lower(): v for k, v in (e.headers or {}).items()}
        destino = enc.get("location")
        if destino:
            destino = urllib.parse.urljoin(url, destino)
        try:
            cuerpo = e.read() if metodo == "GET" else b""
        except Exception:
            cuerpo = b""
        return Respuesta(url, e.code, enc, cuerpo, destino=destino, segundos=time.monotonic() - t0)


def obtener(url, cfg, metodo="GET", bitacora=None):
    """Una peticion sin seguir redirecciones. Reintenta en errores de red, 429 y 5xx."""
    intentos = max(1, cfg["reintentos"])
    ultimo = None
    for n in range(1, intentos + 1):
        try:
            r = _abrir(url, cfg, metodo)
            if r.estado != 429 and r.estado < 500:
                return r
            ultimo = r
        except (urllib.error.URLError, socket.timeout, ConnectionError, ssl.SSLError, OSError) as e:
            ultimo = Respuesta(url, 0, {}, b"", error=str(getattr(e, "reason", e)))
        if n < intentos:
            if bitacora:
                bitacora.info("reintento %d/%d de %s (%s)" % (n, intentos - 1, url,
                                                              ultimo.error or ultimo.estado))
            time.sleep(cfg["pausa_reintento_s"] * n)
    return ultimo


def seguir(url, cfg, maximo=10, bitacora=None):
    """Sigue redirecciones a mano. Devuelve (cadena de Respuesta, respuesta final)."""
    cadena = []
    actual = url
    for _ in range(maximo):
        r = obtener(actual, cfg, bitacora=bitacora)
        cadena.append(r)
        if r.estado in (301, 302, 303, 307, 308) and r.destino:
            if r.destino in [c.url for c in cadena]:
                r.error = "bucle de redirecciones"
                break
            actual = r.destino
            continue
        break
    return cadena, cadena[-1]


def certificado(host, cfg, puerto=443):
    """Fecha de vencimiento (epoch) y emisor del certificado TLS del host, o (None, error)."""
    ctx = contexto()
    try:
        with socket.create_connection((host, puerto), timeout=cfg["tiempo_espera_s"]) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                c = t.getpeercert()
        vence = ssl.cert_time_to_seconds(c["notAfter"])
        emisor = dict(x[0] for x in c.get("issuer", ())).get("organizationName", "?")
        return vence, emisor
    except Exception as e:  # noqa: BLE001 - se informa tal cual
        return None, str(e)
