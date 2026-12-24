#!/usr/bin/env python3
"""Genera los JSON publicos del directorio desde la base, ya filtrados y ENMASCARADOS. Rama PROD.

Plan: docs/plan-denue-prod.md, secciones e, f y g. Solo biblioteca estandar de Python (3.8 o mas nueva).

Este es el UNICO lugar que decide que sale de la VM. Todo se arma por lista blanca: un campo que no
se agrega aqui a proposito no se publica. Nunca salen: coordenadas, representante, autorizacion,
token, denue_crudo, notas, ni el valor completo de un dato sensible que el titular no aprobo.

Salida, dentro de DIRECTORIO_PUBLICO (servida por Caddy en /datos/):
  actual -> v-<nanosegundos>/     enlace simbolico; se cambia de golpe al terminar
  v-<marca>/directorio.json       resumen ligero para portada, categorias y buscador
  v-<marca>/fichas/<clee>.json    una ficha por negocio publicado
  v-<marca>/alias.json            {alias: clee} de las fichas publicadas con alias (enlaces viejos)
Se conservan las 2 versiones mas recientes.

Uso:  publicar.py            (DIRECTORIO_DB y DIRECTORIO_PUBLICO del entorno)
      import publicar; publicar.generar(con)   (desde denue_sync.py o el receptor)
"""

import fcntl
import json
import os
import re
import shutil
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402
from comun import log  # noqa: E402

MARCA = "•••••"            # largo fijo a proposito: no revela el largo del dato
VISIBLES = 3                 # caracteres que quedan a la vista (sin contar espacios)
AUSENCIAS_PARA_OCULTAR = 2   # extracciones seguidas sin aparecer en el DENUE
VERSIONES_A_CONSERVAR = 2

# Campos sensibles: se enmascaran salvo que esten en campos_aprobados.
SENSIBLES = ("nombre_comercial", "razon_social", "calle", "num_exterior", "num_interior",
             "telefono", "correo", "web")

# Como se nombran en la leyenda "Acambaro.com.mx actualizo: ..."
EN_PALABRAS = {
    "nombre_comercial": "nombre", "razon_social": "razón social", "scian_clase": "clasificación SCIAN",
    "actividad": "actividad", "estrato": "número de personas que trabajan", "tipo_vialidad": "tipo de vialidad",
    "calle": "calle", "num_exterior": "número exterior", "num_interior": "número interior",
    "colonia": "colonia", "cp": "código postal", "localidad": "localidad", "lat": "ubicación",
    "lon": "ubicación", "telefono": "teléfono", "correo": "correo", "web": "sitio web",
    "tipo_unidad": "tipo de establecimiento", "denue_id": "identificador del DENUE",
}

COLUMNAS_LEIDAS = (
    "clee", "origen", "denue_id", "nombre_comercial", "razon_social", "actividad", "estrato", "tipo_vialidad", "calle",
    "num_exterior", "num_interior", "colonia", "cp", "localidad", "telefono", "correo", "web", "edicion_denue",
    "fecha_extraccion", "estado_denue", "ausencias", "categoria", "giro", "descripcion", "horario", "whatsapp",
    "persona_fisica_probable", "campos_aprobados", "estado_verificacion", "campos_modificados",
    "baja_solicitada", "creada", "alias", "aprobacion_fecha", "autorizacion_fecha",
)

TEXTO_FUENTE = ("Fuente: INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE), "
                "edición %s.")
TEXTO_ENMASCARADO = "Algunos datos están enmascarados hasta que el titular del negocio apruebe su publicación."
TEXTO_POSIBLE_CIERRE = "Puede haber cerrado: no apareció en la última actualización del DENUE."


# --- Reglas -------------------------------------------------------------------------------------

def enmascarar(valor):
    """Primeros tres caracteres (sin contar espacios) y una marca de largo fijo.
    Tres caracteres o menos: solo la marca. Vacio: None."""
    if valor is None:
        return None
    texto = unicodedata.normalize("NFC", str(valor)).strip()
    if not texto:
        return None
    if len(re.sub(r"\s", "", texto)) <= VISIBLES:
        return MARCA
    visibles, contados = [], 0
    for c in texto:
        if contados == VISIBLES:
            break
        visibles.append(c)
        if not c.isspace():
            contados += 1
    return "".join(visibles).rstrip() + MARCA


def _lista(texto):
    try:
        v = json.loads(texto or "[]")
        return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
    except ValueError:
        return []


def nombre_parece_de_persona(f):
    """D5: el nombre del negocio es el de su dueno (persona fisica) o lleva su nombre y apellido."""
    if not f["persona_fisica_probable"]:
        return False
    if f["razon_social"] and comun.normalizar(f["nombre_comercial"]) == comun.normalizar(f["razon_social"]):
        return True
    return comun.lleva_nombre_de_persona(f["nombre_comercial"], f["razon_social"], f["actividad"])


def se_publica(f):
    if f["baja_solicitada"]:
        return False
    if f["estado_denue"] == "posible_cierre" and f["ausencias"] >= AUSENCIAS_PARA_OCULTAR:
        return False
    return True


def valores_publicos(f):
    """Devuelve ({campo: valor a publicar}, [campos enmascarados]) para los campos sensibles."""
    aprobados = set(_lista(f["campos_aprobados"]))
    salida, enmascarados = {}, []
    for campo in SENSIBLES:
        valor = f[campo]
        if campo == "razon_social" and valor and f["persona_fisica_probable"] and campo not in aprobados:
            salida[campo] = None          # persona fisica: oculta del todo, ni tres caracteres
            continue
        sensible = campo != "nombre_comercial" or nombre_parece_de_persona(f)
        if valor and sensible and campo not in aprobados:
            salida[campo] = enmascarar(valor)
            enmascarados.append(campo)
        else:
            salida[campo] = valor
    return salida, enmascarados


def _fecha(iso):
    return (iso or "")[:10] or None


# Estados en que SDDA ya comprobó al titular: solo ahí la ficha ofrecerá el asistente de Google
# (repo ficha-google-acambaro), que muestra el registro COMPLETO del DENUE a quien lo abre.
ESTADOS_CON_FICHA_GOOGLE = ("reclamado_por_dueno", "verificado_por_acambaro")

# Apagado hasta cerrar ficha-google-acambaro#1: el asistente aún no valida que quien abre el enlace
# sea el titular, y el estado de la ficha no lo prueba (revisión de Codex del PR 4, P1). Con False
# ninguna ficha publica denue_id y el sitio no pinta el botón. Encender solo cuando el asistente
# exija la autorización del titular.
FICHA_GOOGLE_HABILITADA = False


def denue_id_para_google(f):
    """Identificador del DENUE que usa el botón «Solicitar mi ficha en Google Maps».
    None mientras el asistente no valide al titular (FICHA_GOOGLE_HABILITADA) o la ficha no esté
    reclamada o verificada: así nadie más abre el registro completo."""
    if not FICHA_GOOGLE_HABILITADA:
        return None
    if f["origen"] != "denue" or f["estado_verificacion"] not in ESTADOS_CON_FICHA_GOOGLE:
        return None
    return f["denue_id"] or None


def ficha_publica(f, ultima_sync):
    """La ficha completa tal como la ve el sitio. Lista blanca: nada mas sale."""
    v, enmascarados = valores_publicos(f)
    modificados = []
    for campo in _lista(f["campos_modificados"]):
        palabra = EN_PALABRAS.get(campo)
        if palabra and palabra not in modificados:
            modificados.append(palabra)
    fuente = None
    if f["origen"] == "denue":
        fuente = {
            "texto": TEXTO_FUENTE % (f["edicion_denue"] or "sin dato"),
            "edicion": f["edicion_denue"],
            "fecha_extraccion": _fecha(f["fecha_extraccion"]),
            "ultima_sincronizacion": _fecha(ultima_sync),
            "actualizado_por_acambaro": modificados,
        }
    avisos = []
    if enmascarados:
        avisos.append(TEXTO_ENMASCARADO)
    if f["estado_denue"] == "posible_cierre":
        avisos.append(TEXTO_POSIBLE_CIERRE)
    return {
        "id": f["clee"],
        "alias": f["alias"],  # id con el que ya circulaban enlaces (cargar_autorizadas.py); None si no hay
        "nombre": v["nombre_comercial"],
        "categoria": f["categoria"],
        "giro": f["giro"] or f["actividad"],
        "actividad": f["actividad"],
        "estrato": f["estrato"],
        "descripcion": f["descripcion"],
        "horario": f["horario"],
        "whatsapp": f["whatsapp"],
        "telefono": v["telefono"],
        "correo": v["correo"],
        "web": v["web"],
        "razon_social": v["razon_social"],
        "direccion": {
            "tipo_vialidad": f["tipo_vialidad"],
            "calle": v["calle"],
            "num_exterior": v["num_exterior"],
            "num_interior": v["num_interior"],
            "colonia": f["colonia"],
            "cp": f["cp"],
            "localidad": f["localidad"],
        },
        "ubicacion": None,  # D6: no se publica; el sitio muestra "Ubicacion (Proximamente)"
        "denue_id": denue_id_para_google(f),  # apagado; luego, solo fichas reclamadas o verificadas
        "enmascarado": enmascarados,
        "verificacion": f["estado_verificacion"],
        "posible_cierre": f["estado_denue"] == "posible_cierre",
        "fuente": fuente,
        "avisos": avisos,
        "fecha_alta": _fecha(f["creada"]),
        # Solo la fecha (sin quien ni como): ordena «Últimos negocios agregados».
        "fecha_autorizacion": _fecha(f["aprobacion_fecha"] or f["autorizacion_fecha"]),
    }


def autorizada(p):
    """El titular autorizo ver su ficha completa: alguien la verifico, nada sale enmascarado, hay fecha de
    autorizacion y no parece cerrada. Solo estas entran en «Últimos negocios agregados»."""
    return (p["verificacion"] != "sin_verificar" and not p["enmascarado"] and bool(p["fecha_autorizacion"])
            and not p["posible_cierre"])


def resumen_publico(p):
    """Renglon ligero del directorio.json, sacado de la ficha publica (ya enmascarada)."""
    return {
        "id": p["id"], "nombre": p["nombre"], "categoria": p["categoria"], "giro": p["giro"],
        "colonia": p["direccion"]["colonia"], "fecha_alta": p["fecha_alta"],
        "verificada": p["verificacion"] != "sin_verificar", "posible_cierre": p["posible_cierre"],
        "autorizada": autorizada(p), "fecha_autorizacion": p["fecha_autorizacion"],
        # Lo usan los destacados de la portada (espacios.js). Solo lo da el dueno; la ficha ya lo publica.
        "whatsapp": p["whatsapp"],
    }


# --- Escritura ----------------------------------------------------------------------------------

def _escribir(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
    os.chmod(ruta, 0o644)


RE_ID = re.compile(r"[A-Za-z0-9-]{1,40}")


def _nombre_seguro(clee):
    """El CLEE se usa como nombre de archivo: solo letras, digitos y guion."""
    if not RE_ID.fullmatch(clee or ""):
        raise ValueError("CLEE con caracteres no permitidos para un nombre de archivo")
    return clee


def generar(con, destino=None):
    """Regenera la carpeta publica. Devuelve cuantas fichas publico."""
    destino = destino or os.environ.get("DIRECTORIO_PUBLICO", "/var/lib/directorio-publico")
    if not os.path.isdir(destino):
        # En la VM la crea la instalacion (dueno formularios, grupo caddy); aqui solo para pruebas.
        os.makedirs(destino)
        os.chmod(destino, 0o755)
    comun.migrar(con)  # una base anterior a la columna alias se pone al dia antes de leerla
    with open(os.path.join(destino, ".candado"), "w") as candado:
        fcntl.flock(candado, fcntl.LOCK_EX)
        # Lectura consistente: todo sale de la misma foto de la base.
        con.execute("BEGIN")
        try:
            # Solo las columnas que usan las reglas: sin denue_crudo, representante ni token (y menos memoria:
            # el receptor la llama tras cada baja y tiene MemoryMax=64M).
            fichas = con.execute("SELECT %s FROM fichas ORDER BY clee" % ", ".join(COLUMNAS_LEIDAS)).fetchall()
            fila = con.execute("SELECT fin, edicion_denue FROM sync_log WHERE estado = 'ok' "
                               "ORDER BY id DESC LIMIT 1").fetchone()
        finally:
            con.execute("COMMIT")
        ultima_sync = fila["fin"] if fila else None

        # Marca en nanosegundos, de largo fijo: dos publicaciones seguidas (p. ej., dos bajas en el mismo
        # segundo) no chocan, y el orden alfabetico de las carpetas es el cronologico.
        marca = time.time_ns()
        while os.path.exists(os.path.join(destino, "v-%020d" % marca)):
            marca += 1
        version = os.path.join(destino, "v-%020d" % marca)
        os.makedirs(os.path.join(version, "fichas"), mode=0o755)
        os.chmod(version, 0o755)
        os.chmod(os.path.join(version, "fichas"), 0o755)
        negocios = []
        alias = {}
        try:
            for f in fichas:
                if not se_publica(f):
                    continue
                p = ficha_publica(f, ultima_sync)
                _escribir(os.path.join(version, "fichas", _nombre_seguro(f["clee"]) + ".json"), p)
                negocios.append(resumen_publico(p))
                # Solo fichas que se publican; el alias pasa por la misma regla que el id del sitio.
                if f["alias"] and RE_ID.fullmatch(f["alias"]) and f["alias"] != f["clee"]:
                    alias[f["alias"]] = f["clee"]
            _escribir(os.path.join(version, "alias.json"), alias)
            _escribir(os.path.join(version, "directorio.json"), {
                "_meta": {
                    "generado": comun.ahora(),
                    "edicion_denue": fila["edicion_denue"] if fila else None,
                    "ultima_sincronizacion": _fecha(ultima_sync),
                    "total": len(negocios),
                    "fuente": "INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE). "
                              "Este directorio no es un producto oficial del INEGI ni está avalado por él.",
                },
                "negocios": negocios,
            })
        except Exception:
            shutil.rmtree(version, ignore_errors=True)
            raise

        # Cambio de golpe: se crea un enlace nuevo y se renombra encima del anterior.
        enlace = os.path.join(destino, "actual")
        temporal = enlace + ".nuevo"
        if os.path.lexists(temporal):
            os.remove(temporal)
        os.symlink(os.path.basename(version), temporal)
        os.replace(temporal, enlace)

        versiones = sorted(d for d in os.listdir(destino) if d.startswith("v-"))
        for viejo in versiones[:-VERSIONES_A_CONSERVAR]:
            shutil.rmtree(os.path.join(destino, viejo), ignore_errors=True)
    log("publicacion:", len(negocios), "fichas en", version)
    return len(negocios)


def main():
    db = os.environ.get("DIRECTORIO_DB", "/var/lib/formularios/directorio.sqlite")
    if not os.path.exists(db):
        log("publicacion: no existe la base", db)
        return 1
    generar(comun.conectar(db))
    return 0


if __name__ == "__main__":
    sys.exit(main())
