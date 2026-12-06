#!/usr/bin/env python3
"""Receptor de los formularios de acambaro.com.mx (diagnostico y levantamiento) y de los
eventos de analitica propia (clics y conversiones, assets/js/analitica.js).

Corre en la VM detras de Caddy (que le pasa /api/*), solo en 127.0.0.1. Sin dependencias:
solo la biblioteca estandar de Python 3.

Por cada envio valido:
  1. lo agrega a  <DATA_DIR>/<formulario>.jsonl  (una linea JSON por envio), y
  2. avisa por correo con la API de Resend.
Si el correo falla, el envio ya quedo guardado: no se pierde ningun prospecto.

Rutas:
  POST /api/diagnostico    contrato: docs/crm-diagnostico-integracion.md, seccion 4
  POST /api/levantamiento  contrato: assets/js/levantamiento.js (registro del representante)
  POST /api/evento         evento de analitica (sin datos personales; ver docs/analitica.md).
                           Se guarda en <DATA_DIR>/eventos.jsonl sin IP ni navegador y sin correo.
  POST /api/ficha          boton "Es tu negocio?" de cada ficha del directorio (rama PROD): aprobar,
                           reclamar, corregir o pedir baja. Se guarda en la base del directorio
                           (SQLite). La baja oculta la ficha de inmediato. Solo existe si DIRECTORIO_DB
                           esta definida. Plan: docs/plan-denue-prod.md, seccion h.
  GET  /api/salud          comprobacion simple

Variables de entorno (en /etc/formularios.env, nunca en el repositorio):
  RESEND_API_KEY   llave de Resend. Sin ella, no se manda correo (modo prueba: solo se guarda).
  FORM_FROM        remitente, de un dominio verificado en Resend (p. ej. "Formularios <formularios@...>")
  FORM_TO          a quien le llegan los avisos (una o varias direcciones separadas por coma)
  DATA_DIR         carpeta donde se guardan los envios (por omision /var/lib/formularios)
  PORT             puerto local (por omision 8090)
  FORM_ORIGINS     origenes desde los que se aceptan envios, separados por coma
                   (por omision los tres dominios del sitio)
  RETENCION_DIAS   dias que se conservan los envios guardados (por omision 365; 0 = sin borrar)
  EVENTOS_RETENCION_DIAS  dias que se conservan los eventos de analitica (por omision 91, igual que el
                   registro de visitas de Caddy; 0 = sin borrar)
  DIRECTORIO_DB    base del directorio (rama PROD). Vacia: /api/ficha no existe
  DIRECTORIO_PUBLICO  carpeta de los JSON publicos que regenera publicar.py
  DIRECTORIO_CODIGO   carpeta de comun.py y publicar.py (por omision /opt/directorio)
"""

import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA_DIR = os.environ.get("DATA_DIR", "/var/lib/formularios")
PORT = int(os.environ.get("PORT", "8090"))
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
FORM_FROM = os.environ.get("FORM_FROM", "").strip()
FORM_TO = [d.strip() for d in os.environ.get("FORM_TO", "").split(",") if d.strip()]
FORM_ORIGINS = {o.strip().rstrip("/") for o in os.environ.get(
    "FORM_ORIGINS",
    "https://acambaro.com.mx,https://www.acambaro.com.mx,https://piloto.acambaro.com.mx",
).split(",") if o.strip()}
RETENCION_DIAS = int(os.environ.get("RETENCION_DIAS", "365"))
EVENTOS_RETENCION_DIAS = int(os.environ.get("EVENTOS_RETENCION_DIAS", "91"))
DIRECTORIO_DB = os.environ.get("DIRECTORIO_DB", "").strip()
DIRECTORIO_PUBLICO = os.environ.get("DIRECTORIO_PUBLICO", "/var/lib/directorio-publico")
DIRECTORIO_CODIGO = os.environ.get("DIRECTORIO_CODIGO", "/opt/directorio")

MAX_CUERPO = 16 * 1024          # bytes por envio
LIMITE_IP = (5, 10 * 60)        # 5 envios por IP cada 10 minutos, por formulario
LIMITE_DIA = 200                # tope total de envios por dia (freno ante abuso)
TRAMPA = "sitio_web"            # campo oculto: las personas lo dejan vacio, los bots no
TIEMPO_ESPERA = 15              # segundos maximos por conexion (clientes lentos no acaparan hilos)

# Eventos de analitica: van aparte de los formularios para que nunca gasten su tope diario.
MAX_EVENTO = 2 * 1024           # bytes por evento
LIMITE_IP_EVENTO = (60, 10 * 60)  # 60 eventos por IP cada 10 minutos
LIMITE_DIA_EVENTO = 20000       # tope total de eventos por dia (sin aviso: se descartan en silencio)
TIPO_EVENTO = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
# Campos aceptados: nombre -> largo maximo. Lo demas se descarta. Ninguno identifica a la persona.
CAMPOS_EVENTO = {
    "tipo": 40, "pagina": 200, "destino": 200, "negocio": 60, "accion": 30,
    "utm_source": 100, "utm_medium": 100, "utm_campaign": 100, "utm_content": 100, "utm_term": 100,
}

# Campos aceptados por formulario: nombre -> (tipo, largo maximo, obligatorio)
FORMULARIOS = {
    "diagnostico": {
        "titulo": "Diagnóstico Exprés",
        "campos": {
            "nombre_contacto": (str, 120, True),
            "nombre_negocio": (str, 160, False),
            "telefono": (str, 30, True),
            "tamano_equipo": (str, 20, False),
            "tema": (str, 2000, False),
            "origen": (str, 60, False),
            "pagina": (str, 200, False),
            "estado_inicial": (str, 30, False),
            "fecha_solicitud": (str, 40, False),
        },
        "asunto": lambda d: "Diagnóstico Exprés: %s" % (d.get("nombre_negocio") or d["nombre_contacto"]),
    },
    "levantamiento": {
        "titulo": "Alta de negocio en el directorio",
        "campos": {
            "negocio": (str, 160, True),
            "giro": (str, 160, False),
            "categoria": (str, 60, False),
            "scian_elegido": (str, 20, False),
            "descripcion": (str, 1000, False),
            "direccion": (str, 300, False),
            "horario": (str, 200, False),
            "telefono": (str, 30, False),
            "whatsapp": (str, 30, False),
            "representante": (str, 120, True),
            "cargo": (str, 120, False),
            "autoriza": (bool, 0, True),
            "medio": (str, 30, False),
            "fecha": (str, 40, False),
        },
        "asunto": lambda d: "Alta de negocio: %s" % d["negocio"],
    },
}

# Boton "Es tu negocio?" (/api/ficha). Plan: docs/plan-denue-prod.md, seccion h.
TIPOS_FICHA = ("aprobar", "reclamar", "corregir", "baja")
CLEE_VALIDO = re.compile(r"^[A-Za-z0-9-]{1,40}$")
CORREO_VALIDO = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")
# Campos que el titular puede pedir corregir -> largo maximo.
CORREGIBLES = {
    "nombre_comercial": 160, "calle": 120, "num_exterior": 20, "num_interior": 20, "colonia": 120, "cp": 10,
    "telefono": 30, "correo": 160, "web": 200, "giro": 160, "descripcion": 1000, "horario": 200, "whatsapp": 30,
}
INTENTOS_TOKEN = (5, 24 * 3600)  # fallos de contrasena por ficha en 24 h; despues ya no se comprueba

_candado = threading.Lock()
_por_ip = defaultdict(deque)
_por_dia = {"dia": None, "n": 0, "avisado": False}
_eventos_por_ip = defaultdict(deque)
_eventos_por_dia = {"dia": None, "n": 0}
_fallos_token = defaultdict(deque)
_modulos_directorio = {}


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log(*partes):
    print(ahora(), *partes, file=sys.stderr, flush=True)


def permitido(ip, formulario):
    """Limite por IP y tope diario. Devuelve True si se acepta el envio."""
    t = time.time()
    hoy = time.strftime("%Y-%m-%d", time.gmtime(t))
    n, ventana = LIMITE_IP
    with _candado:
        if _por_dia["dia"] != hoy:
            _por_dia.update(dia=hoy, n=0, avisado=False)
        if _por_dia["n"] >= LIMITE_DIA:
            if not _por_dia["avisado"]:
                _por_dia["avisado"] = True
                threading.Thread(target=avisar_tope, daemon=True).start()
            return False
        cola = _por_ip[(ip, formulario)]
        while cola and t - cola[0] > ventana:
            cola.popleft()
        if len(cola) >= n:
            return False
        cola.append(t)
        _por_dia["n"] += 1
        # Limpieza ocasional para que el diccionario no crezca sin fin.
        if len(_por_ip) > 5000:
            for k in [k for k, v in _por_ip.items() if not v or t - v[-1] > ventana]:
                del _por_ip[k]
        return True


def permitido_evento(ip):
    """Limite por IP y tope diario de eventos, independientes de los formularios."""
    t = time.time()
    hoy = time.strftime("%Y-%m-%d", time.gmtime(t))
    n, ventana = LIMITE_IP_EVENTO
    with _candado:
        if _eventos_por_dia["dia"] != hoy:
            _eventos_por_dia.update(dia=hoy, n=0)
        if _eventos_por_dia["n"] >= LIMITE_DIA_EVENTO:
            return False
        cola = _eventos_por_ip[ip]
        while cola and t - cola[0] > ventana:
            cola.popleft()
        if len(cola) >= n:
            return False
        cola.append(t)
        _eventos_por_dia["n"] += 1
        if len(_eventos_por_ip) > 5000:
            for k in [k for k, v in _eventos_por_ip.items() if not v or t - v[-1] > ventana]:
                del _eventos_por_ip[k]
        return True


def validar_evento(datos):
    """Devuelve (evento_limpio, None) o (None, mensaje_de_error)."""
    if not isinstance(datos, dict):
        return None, "Formato invalido."
    limpio = {}
    for nombre, largo in CAMPOS_EVENTO.items():
        valor = datos.get(nombre)
        if not isinstance(valor, str):
            continue
        valor = " ".join(valor.split())[:largo]
        if valor:
            limpio[nombre] = valor
    if not TIPO_EVENTO.match(limpio.get("tipo", "")):
        return None, "Tipo de evento invalido."
    return limpio, None


def validar(formulario, datos):
    """Devuelve (registro_limpio, None) o (None, mensaje_de_error)."""
    if not isinstance(datos, dict):
        return None, "Formato invalido."
    esquema = FORMULARIOS[formulario]["campos"]
    limpio = {}
    for nombre, (tipo, largo, obligatorio) in esquema.items():
        valor = datos.get(nombre)
        if tipo is bool:
            valor = valor is True
            if obligatorio and not valor:
                return None, "Falta la autorizacion."
        else:
            valor = valor if isinstance(valor, str) else ""
            valor = " ".join(valor.split()) if nombre not in ("tema", "descripcion") else valor.strip()
            if len(valor) > largo:
                return None, "El campo %s es demasiado largo." % nombre
            if obligatorio and not valor:
                return None, "Falta el campo %s." % nombre
        limpio[nombre] = valor
    return limpio, None


def guardar(formulario, registro):
    os.makedirs(DATA_DIR, mode=0o700, exist_ok=True)
    ruta = os.path.join(DATA_DIR, formulario + ".jsonl")
    linea = json.dumps(registro, ensure_ascii=False) + "\n"
    with _candado:
        fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(linea)


def enviar_correo(formulario, registro):
    """Aviso por correo con Resend de un envio ya guardado. Devuelve True si se envio."""
    info = FORMULARIOS[formulario]
    asunto = " ".join(info["asunto"](registro).split())[:150]
    renglones = ["%s — recibido %s" % (info["titulo"], registro["recibido"]), ""]
    for k, v in registro.items():
        if k in ("recibido", "formulario"):
            continue
        if isinstance(v, bool):
            v = "si" if v else "no"
        renglones.append("%s: %s" % (k, v if v != "" else "—"))
    return _correo(asunto, "\n".join(renglones), formulario)


def _correo(asunto, texto, etiqueta="aviso"):
    """Manda un correo de texto plano con Resend. Devuelve True si se envio."""
    if not (RESEND_API_KEY and FORM_FROM and FORM_TO):
        log("correo: sin configurar (modo prueba)", etiqueta)
        return False
    cuerpo = json.dumps({
        "from": FORM_FROM,
        "to": FORM_TO,
        "subject": asunto,
        "text": texto,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=cuerpo,
        method="POST",
        headers={
            "Authorization": "Bearer " + RESEND_API_KEY,
            "Content-Type": "application/json",
            "User-Agent": "formularios-acambaro/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            log("correo: enviado", etiqueta, r.status)
            return True
    except urllib.error.HTTPError as e:
        log("correo: Resend respondio", e.code, e.read()[:300].decode("utf-8", "replace"))
    except Exception as e:  # red, DNS, tiempo agotado
        log("correo: fallo", repr(e))
    return False


def avisar_tope():
    """Un solo correo al dia si se llega al tope: puede ser abuso y hay prospectos rechazados."""
    log("limite: se alcanzo el tope diario de", LIMITE_DIA, "envios")
    _correo(
        "[formularios] Se alcanzo el tope diario de envios",
        "El receptor llego a %d envios hoy (UTC) y esta rechazando los siguientes hasta manana.\n"
        "Puede ser abuso (bots) o un dia con mucha demanda. Revisa:\n"
        "  sudo journalctl -u formularios --since today --no-pager\n"
        "Para subir el tope cambia LIMITE_DIA en /opt/formularios/formularios.py y reinicia." % LIMITE_DIA,
    )


def purgar():
    """Borra los envios con mas de RETENCION_DIAS dias y los eventos con mas de
    EVENTOS_RETENCION_DIAS dias (aviso de privacidad)."""
    archivos = [(f, RETENCION_DIAS) for f in FORMULARIOS] + [("eventos", EVENTOS_RETENCION_DIAS)]
    for formulario, dias in archivos:
        if dias <= 0:
            continue
        limite = datetime.now(timezone.utc).timestamp() - dias * 86400
        ruta = os.path.join(DATA_DIR, formulario + ".jsonl")
        if not os.path.exists(ruta):
            continue
        with _candado:
            with open(ruta, encoding="utf-8") as f:
                lineas = f.readlines()
            quedan = []
            for linea in lineas:
                try:
                    recibido = datetime.fromisoformat(json.loads(linea)["recibido"]).timestamp()
                except (ValueError, KeyError, TypeError):
                    recibido = None  # linea ilegible: se conserva para revisarla a mano
                if recibido is None or recibido >= limite:
                    quedan.append(linea)
            if len(quedan) != len(lineas):
                tmp = ruta + ".tmp"
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.writelines(quedan)
                os.replace(tmp, ruta)
                log("retencion: borrados", len(lineas) - len(quedan), "registros viejos de", formulario)


def purgar_solicitudes():
    """Borra las solicitudes de /api/ficha con mas de RETENCION_DIAS dias. La constancia de la
    aprobacion, la autorizacion y la baja se queda en la ficha (fecha y medio)."""
    if not DIRECTORIO_DB or RETENCION_DIAS <= 0 or not os.path.exists(DIRECTORIO_DB):
        return
    comun, _ = directorio()
    limite = datetime.fromtimestamp(time.time() - RETENCION_DIAS * 86400, timezone.utc) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    con = comun.conectar(DIRECTORIO_DB)
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute("UPDATE fichas SET aprobacion_solicitud = NULL WHERE aprobacion_solicitud IN "
                    "(SELECT id FROM solicitudes WHERE recibida < ?)", (limite,))
        n = con.execute("DELETE FROM solicitudes WHERE recibida < ?", (limite,)).rowcount
        con.execute("COMMIT")
        if n:
            log("retencion: borradas", n, "solicitudes de fichas")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def purgar_cada_dia():
    while True:
        for tarea in (purgar, purgar_solicitudes):
            try:
                tarea()
            except Exception as e:  # nunca tumbar el receptor por la limpieza
                log("retencion: fallo", tarea.__name__, repr(e))
        time.sleep(24 * 3600)


# --- Boton "Es tu negocio?" (rama PROD) -------------------------------------------------------

def directorio():
    """Importa comun.py y publicar.py desde DIRECTORIO_CODIGO (una sola vez)."""
    if not _modulos_directorio:
        if DIRECTORIO_CODIGO not in sys.path:
            sys.path.insert(0, DIRECTORIO_CODIGO)
        import comun as _comun
        import publicar as _publicar
        _modulos_directorio.update(comun=_comun, publicar=_publicar)
    return _modulos_directorio["comun"], _modulos_directorio["publicar"]


def validar_ficha(datos, sensibles):
    """Devuelve (solicitud_limpia, None) o (None, mensaje_de_error). No guarda la contrasena."""
    if not isinstance(datos, dict):
        return None, "Formato invalido."
    clee = datos.get("clee")
    tipo = datos.get("tipo")
    if not isinstance(clee, str) or not CLEE_VALIDO.match(clee):
        return None, "Ficha invalida."
    if tipo not in TIPOS_FICHA:
        return None, "Tipo de solicitud invalido."

    def texto(nombre, largo, obligatorio=False):
        v = datos.get(nombre)
        v = " ".join(v.split()) if isinstance(v, str) else ""
        if len(v) > largo:
            raise ValueError("El campo %s es demasiado largo." % nombre)
        if obligatorio and not v:
            raise ValueError("Falta el campo %s." % nombre)
        return v

    try:
        limpio = {
            "clee": clee, "tipo": tipo,
            "nombre": texto("nombre", 120, True),
            "cargo": texto("cargo", 120),
            "telefono": texto("telefono", 30, True),
            "correo": texto("correo", 160),
            "mensaje": texto("mensaje", 1000),
        }
    except ValueError as e:
        return None, str(e)
    if limpio["correo"] and not CORREO_VALIDO.match(limpio["correo"]):
        return None, "El correo no parece valido."
    if datos.get("autoriza") is not True:
        return None, "Falta la confirmacion."
    detalle = {}
    if limpio["mensaje"]:
        detalle["mensaje"] = limpio["mensaje"]
    if tipo == "aprobar":
        campos = datos.get("campos_aprobar")
        if not isinstance(campos, list) or not campos or not all(c in sensibles for c in campos):
            return None, "Elige que datos quieres publicar."
        detalle["campos_aprobar"] = sorted(set(campos))
    if tipo == "corregir":
        cambios = datos.get("correcciones")
        if not isinstance(cambios, dict) or not cambios:
            return None, "Escribe que datos quieres corregir."
        limpias = {}
        for campo, valor in cambios.items():
            if campo not in CORREGIBLES or not isinstance(valor, str):
                return None, "Campo a corregir invalido."
            valor = valor.strip() if campo == "descripcion" else " ".join(valor.split())
            if len(valor) > CORREGIBLES[campo]:
                return None, "La correccion de %s es demasiado larga." % campo
            limpias[campo] = valor
        detalle["correcciones"] = limpias
    limpio["detalle"] = detalle
    token = datos.get("token")
    limpio["_token"] = token if isinstance(token, str) and len(token) <= 40 else ""
    return limpio, None


def token_valido(clee, token, token_hash):
    """Compara la huella del token (decision-dueno-de-la-ficha.md, seccion 9). Limita los fallos por ficha."""
    if not token_hash:
        return False
    t = time.time()
    n, ventana = INTENTOS_TOKEN
    with _candado:
        cola = _fallos_token[clee]
        while cola and t - cola[0] > ventana:
            cola.popleft()
        if len(cola) >= n:
            log("token: demasiados intentos fallidos para una ficha; no se comprueba")
            return False
    normal = re.sub(r"[\s-]", "", token or "").upper()
    if normal and hmac.compare_digest(hashlib.sha256(normal.encode("utf-8")).hexdigest(), token_hash):
        return True
    if normal:
        with _candado:
            _fallos_token[clee].append(t)
    return False


def aviso_ficha(sol, sol_id, nombre_publico, estado):
    """Correo al equipo. Sin datos completos (plan, seccion f): solo lo necesario para buscar la
    solicitud en la base de la VM."""
    comun, publicar = directorio()
    campos = sol["detalle"].get("campos_aprobar") or sorted(sol["detalle"].get("correcciones", {}))
    renglones = [
        "Solicitud #%d (%s) - %s" % (sol_id, sol["tipo"], estado),
        "Ficha: %s - %s" % (sol["clee"], nombre_publico),
        "Quien la pide: %s (%s)" % (publicar.enmascarar(sol["nombre"]), sol["cargo"] or "sin cargo"),
        "Telefono: %s" % publicar.enmascarar(sol["telefono"]),
        "Correo: %s" % (publicar.enmascarar(sol["correo"]) or "-"),
        "Campos: %s" % (", ".join(campos) or "-"),
        "",
        "Los datos completos estan en la base del directorio de la VM, tabla solicitudes, id %d." % sol_id,
    ]
    if sol["tipo"] != "baja" or estado != "baja aplicada":
        renglones.append("Antes de aplicarla, comprueba la identidad (p. ej., llamando al telefono de la ficha).")
    _correo("Directorio: %s de %s" % (sol["tipo"], sol["clee"]), "\n".join(renglones), "ficha")


def recibir_solicitud_ficha(sol):
    """Guarda la solicitud y, si es una baja que procede, oculta la ficha y regenera los JSON.
    Devuelve (codigo_http, respuesta)."""
    comun, publicar = directorio()
    token = sol.pop("_token")
    con = comun.conectar(DIRECTORIO_DB)
    try:
        con.execute("BEGIN IMMEDIATE")
        f = con.execute("SELECT * FROM fichas WHERE clee = ?", (sol["clee"],)).fetchone()
        if f is None or (f["baja_solicitada"] and sol["tipo"] != "baja"):
            con.execute("ROLLBACK")
            return 404, {"ok": False, "error": "No encontramos esa ficha."}
        if f["baja_solicitada"]:  # baja repetida: no hay nada que hacer
            con.execute("ROLLBACK")
            return 200, {"ok": True, "estado": "baja_aplicada",
                         "mensaje": "La ficha ya no se muestra en el directorio."}
        sol_id = con.execute(
            "INSERT INTO solicitudes (clee, tipo, nombre, cargo, telefono, correo, detalle, autoriza) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 1)",
            (sol["clee"], sol["tipo"], sol["nombre"], sol["cargo"] or None, sol["telefono"],
             sol["correo"] or None, json.dumps(sol["detalle"], ensure_ascii=False))).lastrowid
        baja = sol["tipo"] == "baja" and (not f["token_hash"] or token_valido(sol["clee"], token, f["token_hash"]))
        if baja:
            hoy = comun.ahora()
            con.execute("UPDATE fichas SET baja_solicitada = 1, fecha_baja = ? WHERE clee = ?", (hoy, sol["clee"]))
            con.execute("UPDATE solicitudes SET estado = 'aplicada', resuelta = ?, nota_interna = ? WHERE id = ?",
                        (hoy, "Baja inmediata por formulario" + (" con contrasena" if f["token_hash"] else ""),
                         sol_id))
        con.execute("COMMIT")
        nombre_publico = publicar.valores_publicos(f)[0]["nombre_comercial"]
    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()

    log("ficha: solicitud", sol["tipo"], "guardada", "(baja aplicada)" if baja else "(pendiente)")
    if baja:
        try:
            lectura = comun.conectar(DIRECTORIO_DB)
            try:
                publicar.generar(lectura, DIRECTORIO_PUBLICO)
            finally:
                lectura.close()
        except Exception as e:  # la baja ya quedo en la base; se avisa para publicar a mano
            log("ficha: no se regeneraron los JSON tras la baja:", type(e).__name__)
            _correo("[directorio] Baja sin publicar", "La baja de %s quedo en la base, pero publicar.py fallo (%s). "
                    "Corre publicar.py a mano para ocultar la ficha." % (sol["clee"], type(e).__name__), "ficha")
        aviso_ficha(sol, sol_id, nombre_publico, "baja aplicada")
        return 200, {"ok": True, "estado": "baja_aplicada",
                     "mensaje": "Listo: la ficha ya no se muestra en el directorio."}
    aviso_ficha(sol, sol_id, nombre_publico, "pendiente")
    if sol["tipo"] == "baja":
        mensaje = ("Recibimos tu solicitud. Esta ficha tiene contrasena y no coincidio, asi que la revisaremos "
                   "y te llamaremos antes de retirarla.")
    else:
        mensaje = ("Recibimos tu solicitud. Te llamaremos para confirmar que eres el titular del negocio antes "
                   "de aplicar los cambios.")
    return 200, {"ok": True, "estado": "pendiente", "mensaje": mensaje}


class Receptor(BaseHTTPRequestHandler):
    server_version = "formularios"
    sys_version = ""
    timeout = TIEMPO_ESPERA  # aplica a cada lectura del socket

    def log_message(self, fmt, *args):
        pass  # el registro util lo hace log(); no guardar IPs en cada peticion

    def responder(self, codigo, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def ip(self):
        # Caddy pone la IP real del visitante en X-Forwarded-For; el servicio solo escucha en 127.0.0.1.
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[-1].strip()

    def do_GET(self):
        if self.path == "/api/salud":
            return self.responder(200, {"ok": True})
        self.responder(404, {"ok": False, "error": "No existe."})

    def do_POST(self):
        formulario = self.path.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
        es_evento = formulario == "evento"
        es_ficha = formulario == "ficha" and bool(DIRECTORIO_DB)
        if not self.path.startswith("/api/") or (formulario not in FORMULARIOS and not es_evento and not es_ficha):
            return self.responder(404, {"ok": False, "error": "No existe."})
        # Solo el propio sitio puede enviar: el navegador siempre manda Origin en un POST con fetch.
        origen = (self.headers.get("Origin") or "").rstrip("/")
        if origen not in FORM_ORIGINS:
            log("origen: rechazado", origen[:80] or "(sin Origin)")
            return self.responder(403, {"ok": False, "error": "Origen no permitido."})
        # Tipo EXACTO: "text/plain; application/json" no requiere permiso previo (CORS) y se rechaza.
        tipo = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if tipo != "application/json":
            return self.responder(415, {"ok": False, "error": "Se espera JSON."})
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = -1
        if largo <= 0 or largo > (MAX_EVENTO if es_evento else MAX_CUERPO):
            return self.responder(413, {"ok": False, "error": "Envio demasiado grande."})
        try:
            datos = json.loads(self.rfile.read(largo).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.responder(400, {"ok": False, "error": "Formato invalido."})

        if es_evento:
            return self.recibir_evento(datos)

        # Campo trampa lleno: se responde como si todo saliera bien y no se guarda nada.
        if isinstance(datos, dict) and str(datos.get(TRAMPA) or "").strip():
            log("trampa: envio descartado", formulario)
            return self.responder(200, {"ok": True})

        if es_ficha:
            return self.recibir_ficha(datos)

        registro, error = validar(formulario, datos)
        if error:
            return self.responder(422, {"ok": False, "error": error})
        if not permitido(self.ip(), formulario):
            log("limite: envio rechazado", formulario)
            return self.responder(429, {"ok": False, "error": "Demasiados envios. Intente mas tarde."})

        registro = {"formulario": formulario, "recibido": ahora(), **registro}
        try:
            guardar(formulario, registro)
        except OSError as e:
            log("guardar: fallo", repr(e))
            return self.responder(500, {"ok": False, "error": "No se pudo guardar. Intente mas tarde."})
        log("guardado:", formulario)
        enviar_correo(formulario, registro)
        self.responder(200, {"ok": True})

    def recibir_ficha(self, datos):
        try:
            _, publicar = directorio()
        except ImportError as e:
            log("ficha: no se encontro el codigo del directorio en", DIRECTORIO_CODIGO, type(e).__name__)
            return self.responder(503, {"ok": False, "error": "Servicio no disponible. Intente mas tarde."})
        solicitud, error = validar_ficha(datos, publicar.SENSIBLES)
        if error:
            return self.responder(422, {"ok": False, "error": error})
        if not permitido(self.ip(), "ficha"):
            log("limite: envio rechazado", "ficha")
            return self.responder(429, {"ok": False, "error": "Demasiados envios. Intente mas tarde."})
        try:
            codigo, respuesta = recibir_solicitud_ficha(solicitud)
        except Exception as e:
            log("ficha: fallo", type(e).__name__)
            return self.responder(500, {"ok": False, "error": "No se pudo guardar. Intente mas tarde."})
        self.responder(codigo, respuesta)

    def recibir_evento(self, datos):
        evento, error = validar_evento(datos)
        if error:
            return self.responder(422, {"ok": False, "error": error})
        if not permitido_evento(self.ip()):
            # Sin log por evento: un rafagazo de bots no debe llenar el journal.
            return self.responder(429, {"ok": False, "error": "Demasiados eventos."})
        try:
            guardar("eventos", {"recibido": ahora(), **evento})
        except OSError as e:
            log("guardar evento: fallo", repr(e))
            return self.responder(500, {"ok": False})
        self.responder(200, {"ok": True})


def main():
    threading.Thread(target=purgar_cada_dia, daemon=True).start()
    servidor = ThreadingHTTPServer(("127.0.0.1", PORT), Receptor)
    servidor.daemon_threads = True
    log("escuchando en 127.0.0.1:%d, datos en %s, correo %s" % (
        PORT, DATA_DIR, "activo" if (RESEND_API_KEY and FORM_FROM and FORM_TO) else "SIN CONFIGURAR (modo prueba)"))
    log("directorio: /api/ficha", "activo con " + DIRECTORIO_DB if DIRECTORIO_DB else "apagado (sin DIRECTORIO_DB)")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
