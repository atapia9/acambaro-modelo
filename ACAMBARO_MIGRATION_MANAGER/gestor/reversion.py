"""Modulo 8. Reversion: verifica que la vuelta atras sea posible y guia los pasos. NUNCA cambia DNS,
la VM ni WordPress.com: esos pasos son manuales y estan en PLAN_ROLLBACK.md.
"""

from . import config as _config
from . import red
from . import respaldo as _r
from .lanzamiento import _dig

CRITERIOS = [
    "La portada de acambaro.com.mx no responde 200 durante mas de 10 minutos seguidos.",
    "Certificado TLS no emitido 30 minutos despues de que el DNS apunta a la VM.",
    "Bucle de redirecciones entre el sitio nuevo y WordPress.com que no se corrige en 15 minutos.",
    "Los formularios (/api/diagnostico, /api/levantamiento) fallan y no se corrigen en 30 minutos.",
    "El correo @acambaro.com.mx deja de recibirse (MX, SPF o DKIM alterados).",
    "Se publica por error un dato que debia ir enmascarado, o una ficha que su dueno pidio retirar, y no se puede "
    "quitar en 15 minutos (las fichas del DENUE enmascaradas no cuentan).",
]

PASOS = [
    "1. WordPress.com -> Dominios -> acambaro.com.mx -> Registros DNS: borrar el A de @ que apunta a la VM "
    "(no borrar www: ya existia). WordPress.com restituye sus A. No empezar por 'Restaurar registros A por defecto': "
    "podria borrar sdda y piloto (PLAN_ROLLBACK.md, seccion 3).",
    "2. WordPress.com -> Dominios: volver a marcar acambaro.com.mx como dominio principal del sitio.",
    "3. VM (opcional, si se quiere volver al Caddyfile del piloto): sudo cp /etc/caddy/Caddyfile.piloto.bak "
    "/etc/caddy/Caddyfile && sudo caddy validate --config /etc/caddy/Caddyfile && sudo systemctl reload caddy",
    "4. Workflow: si ya se cambio el paso 'Verificar' a produccion, revertir ese commit.",
    "5. Comprobar: amm.py rollback --verificar (debe decir que el DNS apunta a WordPress) y "
    "scripts/qa-lanzamiento.sh (piloto).",
    "6. Registrar hora, causa y decision en deploy/ESTADO.md.",
]


def revertir(cfg, bit, verificar=True):
    bit.info("Criterios para activar la vuelta atras (basta uno):")
    for c in CRITERIOS:
        bit.info("  - " + c)
    bit.info("Procedimiento (manual; esta herramienta no lo ejecuta):")
    for p in PASOS:
        bit.info("  " + p)
    if not verificar:
        return bit.cerrar(simulacro=True)

    dom = cfg["dominio"]
    a = _dig("A", dom) or []
    if set(a) <= set(cfg["ips_wordpress"]) and a:
        bit.bien("estado: %s apunta a WordPress.com %s (sitio anterior activo)" % (dom, a))
    elif a == [cfg["ip_vm"]]:
        bit.info("estado: %s apunta a la VM %s (sitio nuevo activo)" % (dom, a))
    else:
        bit.falla("estado: %s apunta a %s (ni WordPress ni la VM)" % (dom, a))
    r = red.obtener(cfg["wpcom_origen_transicion"] + "/", cfg, bitacora=bit)
    bit.comprobar(r.estado in (200, 301), "WordPress.com sigue en linea (%s)" % r.estado,
                  "WordPress.com no responde (%s %s): sin el no hay vuelta atras" % (r.estado, r.error or ""))
    r = red.obtener(cfg["sitio_nuevo"] + "/", cfg, bitacora=bit)
    bit.comprobar(r.estado == 200, "el piloto responde 200", "el piloto responde %s" % r.estado)
    resp = _r.ultimo(cfg)
    if resp:
        _r.verificar(resp, bit)
    else:
        bit.falla("no hay respaldo de WordPress: la vuelta atras depende de que WordPress.com siga intacto")
    bit.manual("en la VM: ls -l /etc/caddy/Caddyfile.piloto.bak (respaldo del Caddyfile antes del corte)")
    bit.manual("TTL del registro A en 300 s al menos 24 h antes del corte")
    return bit.cerrar(simulacro=None)
