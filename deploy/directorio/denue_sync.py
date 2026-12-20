#!/usr/bin/env python3
"""Sincronizacion semestral del DENUE (INEGI) con la base del directorio. Rama PROD.

Plan: docs/plan-denue-prod.md, seccion d. Solo biblioteca estandar de Python (3.8 o mas nueva).

Uso:
  denue_sync.py                     corrida real
  denue_sync.py --simulacro         hace todo sobre una copia de la base y solo reporta
  denue_sync.py --forzar-edicion    permite repetir la misma EDICION_DENUE que la ultima corrida buena
  denue_sync.py --sin-publicar      no regenera los JSON publicos al terminar

Pasos: respaldo -> Cuantificar -> BuscarAreaAct por lotes -> validacion (si falla, se detiene SIN
tocar las fichas y avisa) -> aplicacion en una sola transaccion -> JSON publicos -> resumen por correo.

Variables de entorno: deploy/directorio/denue.env.ejemplo. Ademas:
  DENUE_URL_BASE          raiz de la API (por omision la del INEGI; las pruebas usan un servidor local)
  DENUE_MUNICIPIO_NOMBRE  nombre del municipio en el campo Ubicacion (por omision Acambaro)
  DENUE_REINTENTOS_S      esperas entre reintentos, en segundos (por omision 5,20,60)
  DIRECTORIO_SCIAN        ruta de scian-categorias.json
  DIRECTORIO_PUBLICO      carpeta de los JSON publicos (publicar.py)

El token va dentro de la URL, asi que la URL completa NUNCA se registra: los errores se informan con
la operacion, el lote y el codigo HTTP, y todo texto de salida pasa por comun.limpiar().

Codigos de salida: 0 bien, 2 detenida por validacion (fichas intactas), 1 error.
"""

import argparse
import fcntl
import glob
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402
from comun import log  # noqa: E402

URL_INEGI = "https://www.inegi.org.mx/app/api/denue/v1/consulta"  # vigente al 20 dic 2026

# Campos que trae cada registro de BuscarAreaAct, tal como respondio la API el 20 dic 2026 (simulacro del
# paso 6). La validacion exige EXACTAMENTE este juego; si la API cambia, la sincronizacion se detiene.
# Los que no se usan aqui (AGEB, manzana, fecha de alta, etc.) solo quedan en denue_crudo: nunca se publican.
CAMPOS_ESPERADOS = frozenset([
    "CLEE", "Id", "Nombre", "Razon_social", "CLASE_ACTIVIDAD_ID", "Clase_actividad", "Estrato",
    "Tipo_vialidad", "Calle", "Num_Exterior", "Num_Interior", "Colonia", "CP", "Ubicacion",
    "Telefono", "Correo_e", "Sitio_internet", "Tipo", "Latitud", "Longitud",
    "AGEB", "AreaGeo", "EDIFICIO", "EDIFICIO_PISO", "Fecha_Alta", "Manzana", "SECTOR_ACTIVIDAD_ID",
    "SUBSECTOR_ACTIVIDAD_ID", "RAMA_ACTIVIDAD_ID", "SUBRAMA_ACTIVIDAD_ID", "Tipo_Asentamiento",
    "nom_corredor_industrial", "numero_local", "tipo_corredor_industrial",
])

# Columnas del grupo 1 (DENUE) que se comparan en cada corrida.
COLUMNAS_DENUE = (
    "denue_id", "nombre_comercial", "razon_social", "scian_clase", "actividad", "estrato",
    "tipo_vialidad", "calle", "num_exterior", "num_interior", "colonia", "cp", "localidad",
    "lat", "lon", "telefono", "correo", "web", "tipo_unidad",
)

SALIDA_BIEN, SALIDA_ERROR, SALIDA_DETENIDA = 0, 1, 2
RESPALDOS_A_CONSERVAR = 2
TIEMPO_MAX_S = 30


class Detenida(Exception):
    """La validacion fallo: no se toca ninguna ficha."""


class ErrorDenue(Exception):
    """Fallo al consultar la API. El mensaje nunca lleva la URL."""


# --- Configuracion ------------------------------------------------------------------------------

def leer_config(env=None):
    env = os.environ if env is None else env

    def entero(nombre, omision):
        try:
            return int(env.get(nombre, "") or omision)
        except ValueError:
            raise Detenida("%s no es un numero" % nombre)

    def decimal(nombre, omision):
        try:
            return float(env.get(nombre, "") or omision)
        except ValueError:
            raise Detenida("%s no es un numero" % nombre)

    cfg = {
        "token": env.get("INEGI_TOKEN", "").strip(),
        "entidad": env.get("DENUE_ENTIDAD", "11").strip(),
        "municipio": env.get("DENUE_MUNICIPIO", "").strip(),
        "municipio_nombre": env.get("DENUE_MUNICIPIO_NOMBRE", "Acámbaro").strip(),
        "edicion": env.get("EDICION_DENUE", "").strip(),
        "lote": entero("DENUE_LOTE", 500),
        "pausa": decimal("DENUE_PAUSA_S", 2),
        "tolerancia": decimal("DENUE_TOLERANCIA", 0),
        "caida_max": decimal("DENUE_CAIDA_MAX", 10),
        "db": env.get("DIRECTORIO_DB", "/var/lib/formularios/directorio.sqlite"),
        "scian": env.get("DIRECTORIO_SCIAN", comun.SCIAN_POR_OMISION),
        "publico": env.get("DIRECTORIO_PUBLICO", "/var/lib/directorio-publico"),
        "url_base": env.get("DENUE_URL_BASE", URL_INEGI).rstrip("/"),
        "reintentos": [float(x) for x in (env.get("DENUE_REINTENTOS_S", "") or "5,20,60").split(",")],
    }
    comun.registrar_secreto(cfg["token"])
    faltan = [n for n, k in (("INEGI_TOKEN", "token"), ("DENUE_MUNICIPIO", "municipio"),
                             ("EDICION_DENUE", "edicion")) if not cfg[k]]
    if faltan:
        raise Detenida("faltan variables: " + ", ".join(faltan))
    if not (cfg["entidad"].isdigit() and cfg["municipio"].isdigit()):
        raise Detenida("DENUE_ENTIDAD y DENUE_MUNICIPIO deben ser claves numericas")
    if cfg["lote"] < 1:
        raise Detenida("DENUE_LOTE debe ser 1 o mas")
    return cfg


# --- API del DENUE --------------------------------------------------------------------------------
# Rutas comprobadas contra la API real el 20 dic 2026 (simulacro del paso 6). Estan aisladas aqui para
# corregirlas en un solo lugar.

def ruta_cuantificar(cfg):
    # Cuantificar/{actividad}/{area geografica}/{estrato}
    return "Cuantificar/0/%s%s/0" % (cfg["entidad"], cfg["municipio"])


def ruta_buscar_area_act(cfg, inicial, final):
    # BuscarAreaAct/{entidad}/{municipio}/{localidad}/{AGEB}/{manzana}/{sector}/{subsector}/{rama}/
    #               {clase}/{nombre}/{registro inicial}/{registro final}/{id}
    return "BuscarAreaAct/%s/%s/0/0/0/0/0/0/0/0/%d/%d/0" % (
        cfg["entidad"], cfg["municipio"], inicial, final)


def consultar(cfg, ruta, operacion):
    """GET a la API con reintentos. Devuelve el JSON. Nunca registra ni propaga la URL."""
    url = "%s/%s/%s" % (cfg["url_base"], ruta, cfg["token"])
    req = urllib.request.Request(url, headers={"User-Agent": "directorio-acambaro/1.0",
                                               "Accept": "application/json"})
    esperas = list(cfg["reintentos"])
    intento = 0
    while True:
        intento += 1
        motivo = None
        try:
            with urllib.request.urlopen(req, timeout=TIEMPO_MAX_S) as r:
                cuerpo = r.read()
            try:
                return json.loads(cuerpo.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                motivo = "respuesta que no es JSON"
        except urllib.error.HTTPError as e:
            motivo = "HTTP %d" % e.code
            e.close()
        except Exception as e:  # red, DNS, tiempo agotado. Solo el tipo: el texto puede traer la URL.
            motivo = type(e).__name__
        if not esperas:
            raise ErrorDenue("%s fallo tras %d intentos (%s)" % (operacion, intento, motivo))
        espera = esperas.pop(0)
        log("api:", operacion, "intento", intento, "fallo (%s); reintento en %ss" % (motivo, espera))
        time.sleep(espera)


def contar_esperado(cfg):
    datos = consultar(cfg, ruta_cuantificar(cfg), "Cuantificar")
    # La API devuelve una fila por cada nivel del SCIAN ("AE": sector de 2 digitos, subsector de 3, rama de 4...)
    # y cada nivel ya suma el total del municipio: se suman solo las filas del nivel mas corto. Sumarlas todas
    # contaba cada unidad varias veces (simulacro del 20 dic 2026: 17955 = 3 x 5985).
    if not isinstance(datos, list) or not datos:
        raise ErrorDenue("Cuantificar: respuesta inesperada")
    try:
        nivel = min(len(str(d["AE"]).strip()) for d in datos)
        return sum(int(str(d["Total"]).replace(",", "")) for d in datos if len(str(d["AE"]).strip()) == nivel)
    except (KeyError, TypeError, ValueError):
        raise ErrorDenue("Cuantificar: respuesta sin AE o sin un Total numerico")


def extraer(cfg, esperado):
    registros = []
    max_lotes = math.ceil(esperado * (1 + cfg["tolerancia"] / 100.0) / cfg["lote"]) + 2
    inicial = 1
    for n in range(1, max_lotes + 1):
        final = inicial + cfg["lote"] - 1
        datos = consultar(cfg, ruta_buscar_area_act(cfg, inicial, final), "BuscarAreaAct lote %d" % n)
        if not isinstance(datos, list):
            raise ErrorDenue("BuscarAreaAct lote %d: respuesta inesperada" % n)
        registros.extend(datos)
        log("api: lote", n, "registros", inicial, "a", final, "->", len(datos))
        if len(datos) < cfg["lote"]:
            return registros
        inicial = final + 1
        time.sleep(cfg["pausa"])
    raise ErrorDenue("BuscarAreaAct: mas de %d lotes; la API no deja de devolver registros" % max_lotes)


# --- Validacion -----------------------------------------------------------------------------------

def validar(cfg, registros, esperado, recibido_anterior):
    """Lanza Detenida con el primer problema que encuentre. No toca la base."""
    municipio = comun.normalizar(cfg["municipio_nombre"])
    vistos = set()
    for i, r in enumerate(registros, 1):
        if not isinstance(r, dict):
            raise Detenida("registro %d no es un objeto" % i)
        campos = set(r)
        if campos != CAMPOS_ESPERADOS:
            faltan = sorted(CAMPOS_ESPERADOS - campos)
            sobran = sorted(campos - CAMPOS_ESPERADOS)
            raise Detenida("registro %d: campos distintos a los esperados (faltan %s; sobran %s)"
                           % (i, faltan or "-", sobran or "-"))
        clee = str(r["CLEE"]).strip()
        if not clee:
            raise Detenida("registro %d sin CLEE" % i)
        if clee in vistos:
            raise Detenida("CLEE repetido: %s" % clee)
        vistos.add(clee)
        if not str(r["Id"]).strip().isdigit():
            raise Detenida("registro %s: Id no numerico" % clee)
        scian = str(r["CLASE_ACTIVIDAD_ID"]).strip()
        if scian and not re.fullmatch(r"\d{6}", scian):
            raise Detenida("registro %s: clase SCIAN mal formada" % clee)
        partes = [comun.normalizar(p) for p in str(r["Ubicacion"]).split(",")]
        if len(partes) < 2 or partes[1] != municipio:
            raise Detenida("registro %s es de otro municipio (Ubicacion: %s)" % (clee, r["Ubicacion"]))
        for k in ("Latitud", "Longitud"):
            v = str(r[k]).strip()
            if v:
                try:
                    float(v)
                except ValueError:
                    raise Detenida("registro %s: %s no numerica" % (clee, k))
    recibido = len(registros)
    if esperado <= 0:
        raise Detenida("Cuantificar dice 0 unidades")
    diferencia = abs(recibido - esperado) * 100.0 / esperado
    if diferencia > cfg["tolerancia"]:
        raise Detenida("se esperaban %d registros (Cuantificar) y llegaron %d" % (esperado, recibido))
    if recibido_anterior:
        caida = (recibido_anterior - recibido) * 100.0 / recibido_anterior
        if caida > cfg["caida_max"]:
            raise Detenida("llegaron %d registros contra %d de la ultima corrida buena (caida de %.1f%%)"
                           % (recibido, recibido_anterior, caida))


# --- Aplicacion -----------------------------------------------------------------------------------

def _texto(v):
    v = "" if v is None else str(v).strip()
    return v or None


def _numero(v):
    v = _texto(v)
    return float(v) if v is not None else None


def a_columnas(r):
    """Registro del DENUE -> columnas del grupo 1 de `fichas`."""
    ubicacion = [p.strip() for p in str(r["Ubicacion"]).split(",")]
    return {
        "denue_id": int(str(r["Id"]).strip()),
        "nombre_comercial": _texto(r["Nombre"]) or "(sin nombre en el DENUE)",
        "razon_social": _texto(r["Razon_social"]),
        "scian_clase": _texto(r["CLASE_ACTIVIDAD_ID"]),
        "actividad": _texto(r["Clase_actividad"]),
        "estrato": _texto(r["Estrato"]),
        "tipo_vialidad": _texto(r["Tipo_vialidad"]),
        "calle": _texto(r["Calle"]),
        "num_exterior": _texto(r["Num_Exterior"]),
        "num_interior": _texto(r["Num_Interior"]),
        "colonia": _texto(r["Colonia"]),
        "cp": _texto(r["CP"]),
        "localidad": _texto(ubicacion[0]) if ubicacion else None,
        "lat": _numero(r["Latitud"]),
        "lon": _numero(r["Longitud"]),
        "telefono": _texto(r["Telefono"]),
        "correo": _texto(r["Correo_e"]),
        "web": _texto(r["Sitio_internet"]),
        "tipo_unidad": _texto(r["Tipo"]),
    }


def _lista(json_texto):
    try:
        v = json.loads(json_texto or "[]")
        return set(v) if isinstance(v, list) else set()
    except ValueError:
        return set()


def aplicar(con, cfg, registros, sync_id, fecha):
    """Escribe la extraccion en `fichas`. La llama quien abrio la transaccion. Devuelve el conteo."""
    c = {"altas": 0, "actualizadas": 0, "a_revision": 0, "posibles_cierres": 0, "omitidas_por_baja": 0}
    existentes = {f["clee"]: f for f in con.execute("SELECT * FROM fichas")}
    presentes = set()
    for r in registros:
        clee = str(r["CLEE"]).strip()
        presentes.add(clee)
        nuevo = a_columnas(r)
        crudo = json.dumps(r, ensure_ascii=False, sort_keys=True)
        actual = existentes.get(clee)
        if actual is None:
            cols = dict(nuevo, clee=clee, origen="denue", denue_crudo=crudo, edicion_denue=cfg["edicion"],
                        fecha_extraccion=fecha,
                        categoria=comun.categoria_por_scian(con, nuevo["scian_clase"]),
                        persona_fisica_probable=0 if comun.es_persona_moral(nuevo["razon_social"]) else 1)
            nombres = sorted(cols)
            con.execute("INSERT INTO fichas (%s) VALUES (%s)" % (", ".join(nombres), ", ".join("?" * len(nombres))),
                        [cols[k] for k in nombres])
            c["altas"] += 1
            continue
        if actual["baja_solicitada"]:
            c["omitidas_por_baja"] += 1
            continue
        protegidos = _lista(actual["campos_modificados"]) | _lista(actual["campos_aprobados"])
        cambios = {}
        for col in COLUMNAS_DENUE:
            if nuevo[col] == actual[col]:
                continue
            if col in protegidos:
                ya = con.execute(
                    "SELECT 1 FROM revisiones WHERE clee = ? AND campo = ? AND estado = 'pendiente' "
                    "AND valor_denue IS ?", (clee, col, _texto(nuevo[col]))).fetchone()
                if not ya:
                    con.execute("INSERT INTO revisiones (clee, campo, valor_actual, valor_denue, sync_id) "
                                "VALUES (?, ?, ?, ?, ?)",
                                (clee, col, _texto(actual[col]), _texto(nuevo[col]), sync_id))
                    c["a_revision"] += 1
            else:
                cambios[col] = nuevo[col]
        if cambios:
            c["actualizadas"] += 1
        cambios.update(denue_crudo=crudo, edicion_denue=cfg["edicion"], fecha_extraccion=fecha,
                       estado_denue="presente", ausencias=0)
        con.execute("UPDATE fichas SET %s WHERE clee = ?" % ", ".join("%s = ?" % k for k in sorted(cambios)),
                    [cambios[k] for k in sorted(cambios)] + [clee])
    for clee, f in existentes.items():
        if clee in presentes or f["origen"] != "denue" or f["baja_solicitada"]:
            continue
        con.execute("UPDATE fichas SET estado_denue = 'posible_cierre', ausencias = ausencias + 1 WHERE clee = ?",
                    (clee,))
        c["posibles_cierres"] += 1
    return c


# --- Corrida --------------------------------------------------------------------------------------

def respaldar(cfg):
    """Copia la base con la API de respaldo de sqlite3; conserva las ultimas RESPALDOS_A_CONSERVAR."""
    if not os.path.exists(cfg["db"]):
        return None
    carpeta = os.path.dirname(os.path.abspath(cfg["db"]))
    base = os.path.splitext(os.path.basename(cfg["db"]))[0]
    destino = os.path.join(carpeta, "%s-respaldo-%s.sqlite" % (base, time.strftime("%Y%m%d%H%M%S", time.gmtime())))
    origen = sqlite3.connect(cfg["db"])
    copia = sqlite3.connect(destino)
    try:
        origen.backup(copia)
    finally:
        copia.close()
        origen.close()
    os.chmod(destino, 0o600)
    for viejo in sorted(glob.glob(os.path.join(carpeta, base + "-respaldo-*.sqlite")))[:-RESPALDOS_A_CONSERVAR]:
        os.remove(viejo)
    return destino


def ultima_buena(con):
    return con.execute("SELECT edicion_denue, recibido FROM sync_log WHERE estado = 'ok' "
                       "ORDER BY id DESC LIMIT 1").fetchone()


def publicar_json(con, cfg):
    """Regenera los JSON publicos (publicar.py) desde la base ya sincronizada."""
    import publicar
    publicar.generar(con, cfg["publico"])


def resumen(estado, cfg, esperado, recibido, conteo, mensaje=None):
    renglones = ["Sincronizacion del DENUE: %s" % estado.upper(),
                 "Edicion: %s" % cfg.get("edicion", "-"),
                 "Esperados (Cuantificar): %s" % ("-" if esperado is None else esperado),
                 "Recibidos: %s" % ("-" if recibido is None else recibido)]
    for k, v in (conteo or {}).items():
        renglones.append("%s: %d" % (k.replace("_", " ").capitalize(), v))
    if mensaje:
        renglones += ["", "Motivo: %s" % mensaje]
    if estado in ("detenida", "error"):
        renglones += ["", "No se modifico ninguna ficha. Revisa el registro:",
                      "  sudo journalctl -u denue-sync --no-pager -n 100"]
    return "\n".join(renglones)


def correr(simulacro=False, forzar_edicion=False, publicar=True, env=None):
    """Una corrida completa. Devuelve el codigo de salida."""
    try:
        cfg = leer_config(env)
    except Detenida as e:
        log("detenida:", e)
        comun.enviar_correo("[directorio] Sincronizacion del DENUE detenida", "Motivo: %s" % e)
        return SALIDA_DETENIDA

    os.makedirs(os.path.dirname(os.path.abspath(cfg["db"])), exist_ok=True)
    candado = open(cfg["db"] + ".candado", "w")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("detenida: ya hay otra sincronizacion en curso")
        return SALIDA_DETENIDA

    con = comun.conectar(cfg["db"])
    if comun.crear_si_falta(con):
        log("base: creada con esquema.sql en", cfg["db"])
    if os.path.exists(cfg["scian"]):
        log("scian: cargadas", comun.cargar_scian(con, cfg["scian"]), "reglas")

    inicio = comun.ahora()
    sync_id = con.execute("INSERT INTO sync_log (inicio, edicion_denue, estado) VALUES (?, ?, 'en_curso')",
                          (inicio, cfg["edicion"])).lastrowid
    esperado = recibido = None
    conteo = None
    copia_dir = None
    try:
        anterior = ultima_buena(con)
        if anterior and anterior["edicion_denue"] == cfg["edicion"] and not forzar_edicion:
            raise Detenida("la edicion %s ya se sincronizo; ¿ya salio la nueva? (usa --forzar-edicion para repetirla)"
                           % cfg["edicion"])
        esperado = contar_esperado(cfg)
        log("api: Cuantificar ->", esperado)
        registros = extraer(cfg, esperado)
        recibido = len(registros)
        validar(cfg, registros, esperado, anterior["recibido"] if anterior else None)

        destino = con
        if simulacro:
            copia_dir = tempfile.mkdtemp(prefix="denue-simulacro-")
            ruta_copia = os.path.join(copia_dir, "copia.sqlite")
            copia = sqlite3.connect(ruta_copia)
            con.backup(copia)
            copia.close()
            destino = comun.conectar(ruta_copia)
        else:
            log("respaldo:", respaldar(cfg) or "no habia base que respaldar")

        destino.execute("BEGIN IMMEDIATE")
        try:
            # En el simulacro la copia ya trae esta fila de sync_log, asi que el mismo id sirve.
            conteo = aplicar(destino, cfg, registros, sync_id, comun.ahora())
            destino.execute("COMMIT")
        except Exception:
            destino.execute("ROLLBACK")
            raise
        finally:
            if destino is not con:
                destino.close()
        estado = "simulacro" if simulacro else "ok"
    except Detenida as e:
        _cerrar(con, sync_id, "detenido", esperado, recibido, None, str(e))
        log("detenida:", e)
        comun.enviar_correo("[directorio] Sincronizacion del DENUE detenida",
                            resumen("detenida", cfg, esperado, recibido, None, str(e)))
        return SALIDA_DETENIDA
    except Exception as e:
        motivo = str(e) if isinstance(e, ErrorDenue) else type(e).__name__ + ": " + str(e)
        _cerrar(con, sync_id, "error", esperado, recibido, None, motivo)
        log("error:", motivo)
        comun.enviar_correo("[directorio] Sincronizacion del DENUE con error",
                            resumen("error", cfg, esperado, recibido, None, motivo))
        return SALIDA_ERROR
    finally:
        if copia_dir:
            shutil.rmtree(copia_dir, ignore_errors=True)
        candado.close()

    _cerrar(con, sync_id, estado, esperado, recibido, conteo, None)
    texto = resumen(estado, cfg, esperado, recibido, conteo)
    codigo = SALIDA_BIEN
    if not simulacro and publicar:
        # Las fichas ya quedaron sincronizadas: si falla la publicacion, el sitio sigue con los JSON
        # anteriores y se avisa para correr publicar.py a mano.
        try:
            publicar_json(con, cfg)
        except Exception as e:
            log("error: publicacion fallo:", type(e).__name__, e)
            texto += "\n\nLa base quedo sincronizada, pero NO se regeneraron los JSON publicos (%s). " \
                     "Corre publicar.py a mano." % type(e).__name__
            codigo = SALIDA_ERROR
    log(texto.replace("\n", " | "))
    comun.enviar_correo("[directorio] Sincronizacion del DENUE: %s" % estado, texto)
    return codigo


def _cerrar(con, sync_id, estado, esperado, recibido, conteo, mensaje):
    conteo = conteo or {}
    con.execute(
        "UPDATE sync_log SET fin = ?, estado = ?, esperado = ?, recibido = ?, altas = ?, actualizadas = ?, "
        "a_revision = ?, posibles_cierres = ?, omitidas_por_baja = ?, mensaje = ? WHERE id = ?",
        (comun.ahora(), estado, esperado, recibido, conteo.get("altas", 0), conteo.get("actualizadas", 0),
         conteo.get("a_revision", 0), conteo.get("posibles_cierres", 0), conteo.get("omitidas_por_baja", 0),
         comun.limpiar(mensaje) if mensaje else None, sync_id))


def main(argv=None):
    p = argparse.ArgumentParser(description="Sincroniza el DENUE con la base del directorio.")
    p.add_argument("--simulacro", action="store_true", help="trabaja sobre una copia y solo reporta")
    p.add_argument("--forzar-edicion", action="store_true", help="permite repetir la ultima edicion")
    p.add_argument("--sin-publicar", action="store_true", help="no regenera los JSON publicos")
    a = p.parse_args(argv)
    return correr(simulacro=a.simulacro, forzar_edicion=a.forzar_edicion, publicar=not a.sin_publicar)


if __name__ == "__main__":
    sys.exit(main())
