#!/usr/bin/env python3
"""Carga en la base del directorio las fichas con autorizacion documentada (fichas-autorizadas.json),
para que al publicar la base salgan con sus datos autorizados, sin duplicados, protegidas de las
sincronizaciones del DENUE y con sus enlaces viejos funcionando (alias). INSTALAR.md, paso 7b.

Solo biblioteca estandar de Python (3.8 o mas nueva). Mismo estilo que denue_sync.py.

Uso:
  cargar_autorizadas.py --simulacro                 muestra que cambiaria, campo por campo; no escribe
  cargar_autorizadas.py                             corrida real (respaldo previo y una sola transaccion)
  cargar_autorizadas.py --representante ALIAS=NOMBRE   guarda el nombre del representante (solo en la base)

Reglas:
  - Ficha "denue": se busca por denue_id. Si la base no la tiene, NO se crea otra: se detiene sin tocar
    nada y sale con 2.
  - Ficha "propia": se busca por alias; si no existe se crea como ACA-<n>.
  - Cada columna del DENUE que se sobrescribe con un valor distinto al del DENUE queda en
    campos_modificados: la sincronizacion ya no la toca y manda las diferencias a `revisiones`.
  - campos_aprobados del JSON reemplaza al de la base: quitar un campo del JSON revoca su aprobacion
    y publicar.py vuelve a enmascararlo.
  - Idempotente: correrlo dos veces deja la base igual.
  - No publica. Si la base ya estaba publicada, corre publicar.py despues.

Variables de entorno:
  DIRECTORIO_DB            ruta de la base (por omision /var/lib/formularios/directorio.sqlite)
  DIRECTORIO_FICHAS        ruta de fichas-autorizadas.json (por omision, junto a este script)
  DIRECTORIO_CATEGORIAS    ruta de categorias.json (por omision data/categorias.json del repositorio)

Codigos de salida: 0 bien, 2 detenida (validacion o ficha ausente; base intacta), 1 error.
"""

import argparse
import fcntl
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402
from comun import log  # noqa: E402
import denue_sync  # noqa: E402
import publicar  # noqa: E402

FICHAS_POR_OMISION = os.path.join(comun.AQUI, "fichas-autorizadas.json")
CATEGORIAS_POR_OMISION = os.path.join(comun.AQUI, "..", "..", "data", "categorias.json")

SALIDA_BIEN, SALIDA_ERROR, SALIDA_DETENIDA = 0, 1, 2

AGREGADOS = ("categoria", "giro", "descripcion", "horario", "whatsapp")
# Columnas del DENUE que se pueden fijar desde el JSON (no el identificador ni las coordenadas).
EDITABLES_DENUE = tuple(c for c in denue_sync.COLUMNAS_DENUE if c not in ("denue_id", "lat", "lon"))
MEDIOS = ("en_persona", "whatsapp", "correo", "formulario", "telefono")
RE_ID = re.compile(r"[A-Za-z0-9-]{1,40}")
RE_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")
# En el simulacro estos valores nunca salen completos.
OCULTOS = ("telefono", "whatsapp", "correo", "representante_nombre")


class Detenida(Exception):
    """Validacion fallida o ficha ausente: no se toca la base."""


# --- Lectura y validacion del JSON --------------------------------------------------------------

def leer_categorias(ruta):
    with open(ruta, encoding="utf-8") as f:
        return {c["id"] for c in json.load(f)["categorias"]}


def validar_fichas(datos, categorias):
    """Revisa todo el JSON antes de tocar la base. Devuelve la lista de fichas."""
    if not isinstance(datos, dict) or not isinstance(datos.get("fichas"), list):
        raise Detenida("el JSON debe tener una lista 'fichas'")
    vistos = set()
    for i, f in enumerate(datos["fichas"], 1):
        if not isinstance(f, dict):
            raise Detenida("ficha %d no es un objeto" % i)
        alias = f.get("id_actual")
        if not isinstance(alias, str) or not RE_ID.fullmatch(alias):
            raise Detenida("ficha %d: id_actual debe ser letras, digitos o guion (1 a 40)" % i)
        if alias in vistos:
            raise Detenida("id_actual repetido: %s" % alias)
        vistos.add(alias)
        donde = "ficha %s" % alias
        sobran = set(k for k in f if not k.startswith("_")) - {
            "id_actual", "origen", "denue_id", "agregados", "campos_denue", "campos_aprobados",
            "autorizacion_medio", "autorizacion_fecha"}
        if sobran:
            raise Detenida("%s: campos desconocidos %s" % (donde, sorted(sobran)))
        if f.get("origen") == "denue":
            if not isinstance(f.get("denue_id"), int) or isinstance(f.get("denue_id"), bool) or f["denue_id"] <= 0:
                raise Detenida("%s: origen denue requiere denue_id entero" % donde)
        elif f.get("origen") == "propia":
            if f.get("denue_id") is not None:
                raise Detenida("%s: una ficha propia no lleva denue_id" % donde)
        else:
            raise Detenida("%s: origen debe ser 'denue' o 'propia'" % donde)
        agregados = f.get("agregados") or {}
        campos_denue = f.get("campos_denue") or {}
        if not isinstance(agregados, dict) or not isinstance(campos_denue, dict):
            raise Detenida("%s: agregados y campos_denue deben ser objetos" % donde)
        if set(agregados) - set(AGREGADOS):
            raise Detenida("%s: agregados desconocidos %s" % (donde, sorted(set(agregados) - set(AGREGADOS))))
        if set(campos_denue) - set(EDITABLES_DENUE):
            raise Detenida("%s: campos del DENUE no editables %s"
                           % (donde, sorted(set(campos_denue) - set(EDITABLES_DENUE))))
        for k, v in list(agregados.items()) + list(campos_denue.items()):
            if v is not None and (not isinstance(v, str) or not v.strip()):
                raise Detenida("%s: %s debe ser texto no vacio o null" % (donde, k))
        if f["origen"] == "propia" and not campos_denue.get("nombre_comercial"):
            raise Detenida("%s: una ficha propia necesita nombre_comercial" % donde)
        wa = agregados.get("whatsapp")
        if wa is not None and not re.fullmatch(r"52\d{10}", wa):
            raise Detenida("%s: whatsapp debe ser 52 y diez digitos, sin espacios" % donde)
        cat = agregados.get("categoria")
        if cat is not None and cat not in categorias:
            raise Detenida("%s: la categoria %s no existe en categorias.json" % (donde, cat))
        tel = campos_denue.get("telefono")
        if tel is not None and len(re.sub(r"\D", "", tel)) != 10:
            raise Detenida("%s: telefono debe tener diez digitos" % donde)
        aprobados = f.get("campos_aprobados", [])
        if not isinstance(aprobados, list) or not all(isinstance(a, str) for a in aprobados):
            raise Detenida("%s: campos_aprobados debe ser una lista de nombres" % donde)
        if set(aprobados) - set(publicar.SENSIBLES):
            raise Detenida("%s: campos_aprobados solo admite %s (sobran %s)"
                           % (donde, ", ".join(publicar.SENSIBLES), sorted(set(aprobados) - set(publicar.SENSIBLES))))
        medio = f.get("autorizacion_medio")
        if medio is not None and medio not in MEDIOS:
            raise Detenida("%s: autorizacion_medio debe ser uno de %s" % (donde, ", ".join(MEDIOS)))
        fecha = f.get("autorizacion_fecha")
        if fecha is not None and (not isinstance(fecha, str) or not RE_FECHA.fullmatch(fecha)):
            raise Detenida("%s: autorizacion_fecha debe ser AAAA-MM-DD" % donde)
    return datos["fichas"]


def leer_representantes(pares, alias_validos):
    salida = {}
    for p in pares or []:
        alias, sep, nombre = p.partition("=")
        if not sep or not nombre.strip():
            raise Detenida("--representante se escribe ALIAS=NOMBRE")
        if alias not in alias_validos:
            raise Detenida("--representante: %s no esta en fichas-autorizadas.json" % alias)
        salida[alias] = nombre.strip()
    return salida


# --- Plan y aplicacion ----------------------------------------------------------------------------

def _lista(texto):
    try:
        v = json.loads(texto or "[]")
        return set(x for x in v if isinstance(x, str)) if isinstance(v, list) else set()
    except ValueError:
        return set()


def _json_lista(conjunto):
    return json.dumps(sorted(conjunto), ensure_ascii=False)


def _valores_denue(fila):
    """Valores originales del DENUE (denue_crudo); si no hay, los actuales de la fila."""
    try:
        crudo = json.loads(fila["denue_crudo"]) if fila["denue_crudo"] else None
        if crudo:
            return denue_sync.a_columnas(crudo)
    except (ValueError, KeyError, TypeError):
        pass
    return {c: fila[c] for c in denue_sync.COLUMNAS_DENUE}


def _siguiente_aca(con, reservados):
    n = 0
    for (clee,) in con.execute("SELECT clee FROM fichas WHERE clee LIKE 'ACA-%'"):
        if clee[4:].isdigit():
            n = max(n, int(clee[4:]))
    for clee in reservados:
        n = max(n, int(clee[4:]))
    return "ACA-%d" % (n + 1)


def planear(con, fichas, representantes):
    """Calcula, sin escribir, que cambia en cada ficha. Devuelve [(alias, clee, accion, cambios)].
    accion: 'alta', 'actualizar' o 'igual'. Lanza Detenida si falta una ficha del DENUE."""
    plan, ausentes, nuevos = [], [], []
    for f in fichas:
        alias = f["id_actual"]
        if f["origen"] == "denue":
            fila = con.execute("SELECT * FROM fichas WHERE denue_id = ?", (f["denue_id"],)).fetchone()
            if fila is None:
                ausentes.append("%s (DENUE Id %d)" % (alias, f["denue_id"]))
                continue
        else:
            fila = con.execute("SELECT * FROM fichas WHERE alias = ?", (alias,)).fetchone()
            if fila is not None and fila["origen"] != "propia":
                raise Detenida("el alias %s ya lo usa la ficha %s, que no es propia" % (alias, fila["clee"]))
        otro = con.execute("SELECT clee FROM fichas WHERE alias = ? AND clee IS NOT ?",
                           (alias, fila["clee"] if fila else None)).fetchone()
        if otro:
            raise Detenida("el alias %s ya lo usa otra ficha (%s)" % (alias, otro["clee"]))
        if con.execute("SELECT 1 FROM fichas WHERE clee = ?", (alias,)).fetchone() and \
                (fila is None or fila["clee"] != alias):
            raise Detenida("el alias %s es el CLEE de otra ficha" % alias)

        deseado = {"alias": alias, "estado_verificacion": "verificado_por_acambaro"}
        deseado.update(f.get("agregados") or {})
        deseado.update(f.get("campos_denue") or {})
        for k in ("autorizacion_medio", "autorizacion_fecha"):
            if f.get(k) is not None:
                deseado[k] = f[k]
        if f.get("autorizacion_fecha"):
            deseado["aprobacion_fecha"] = f["autorizacion_fecha"]
        if alias in representantes:
            deseado["representante_nombre"] = representantes[alias]
        aprobados = set(f.get("campos_aprobados") or [])

        if fila is None:
            clee = _siguiente_aca(con, nuevos)
            nuevos.append(clee)
            deseado.update(origen="propia", campos_aprobados=_json_lista(aprobados))
            plan.append((alias, clee, "alta", deseado))
            continue

        modificados = _lista(fila["campos_modificados"])
        if fila["origen"] == "denue":
            originales = _valores_denue(fila)
            modificados |= {c for c, v in (f.get("campos_denue") or {}).items() if v != originales.get(c)}
        deseado["campos_modificados"] = modificados
        # El JSON manda: quitar un campo de campos_aprobados revoca su publicacion completa.
        deseado["campos_aprobados"] = aprobados
        cambios = {}
        for col, valor in deseado.items():
            actual = fila[col]
            if col in ("campos_modificados", "campos_aprobados"):
                if valor != _lista(actual):
                    cambios[col] = _json_lista(valor)
            elif valor != actual:
                cambios[col] = valor
        plan.append((alias, fila["clee"], "actualizar" if cambios else "igual", cambios))
    if ausentes:
        raise Detenida("la base no tiene estas fichas del DENUE: %s. No se creo ninguna. "
                       "¿Ya corrio la primera sincronizacion (paso 7)?" % ", ".join(ausentes))
    return plan


def aplicar(con, plan):
    """Escribe el plan. La llama quien abrio la transaccion."""
    for _alias, clee, accion, cambios in plan:
        if accion == "alta":
            cols = dict(cambios, clee=clee)
            nombres = sorted(cols)
            con.execute("INSERT INTO fichas (%s) VALUES (%s)" % (", ".join(nombres), ", ".join("?" * len(nombres))),
                        [cols[k] for k in nombres])
        elif accion == "actualizar":
            nombres = sorted(cambios)
            con.execute("UPDATE fichas SET %s WHERE clee = ?" % ", ".join("%s = ?" % k for k in nombres),
                        [cambios[k] for k in nombres] + [clee])


def _mostrar(col, valor):
    if valor is None:
        return "(vacio)"
    if col in OCULTOS:
        return publicar.enmascarar(valor) or "(vacio)"
    texto = str(valor)
    return texto if len(texto) <= 70 else texto[:67] + "..."


def reporte(con, plan):
    renglones = []
    for alias, clee, accion, cambios in plan:
        renglones.append("%s -> %s: %s" % (alias, clee, {"alta": "ALTA", "actualizar": "ACTUALIZA",
                                                         "igual": "sin cambios"}[accion]))
        antes = None if accion == "alta" else con.execute("SELECT * FROM fichas WHERE clee = ?", (clee,)).fetchone()
        for col in sorted(cambios):
            previo = antes[col] if antes is not None else None
            renglones.append("    %-22s %s  ->  %s" % (col, _mostrar(col, previo), _mostrar(col, cambios[col])))
    return "\n".join(renglones)


# --- Corrida --------------------------------------------------------------------------------------

def correr(simulacro=False, representantes=None, env=None, salida=None):
    env = os.environ if env is None else env
    salida = salida or sys.stdout
    db = env.get("DIRECTORIO_DB", "/var/lib/formularios/directorio.sqlite")
    ruta_fichas = env.get("DIRECTORIO_FICHAS", FICHAS_POR_OMISION)
    ruta_categorias = env.get("DIRECTORIO_CATEGORIAS", CATEGORIAS_POR_OMISION)
    try:
        with open(ruta_fichas, encoding="utf-8") as f:
            fichas = validar_fichas(json.load(f), leer_categorias(ruta_categorias))
        reps = leer_representantes(representantes, {f["id_actual"] for f in fichas})
        if not os.path.exists(db):
            raise Detenida("no existe la base %s: corre antes la primera sincronizacion (paso 7)" % db)
    except Detenida as e:
        log("detenida:", e)
        return SALIDA_DETENIDA
    except (OSError, ValueError, KeyError) as e:
        log("error: no se pudo leer el JSON:", type(e).__name__, e)
        return SALIDA_ERROR

    candado = open(db + ".candado", "w")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("detenida: hay una sincronizacion en curso")
        candado.close()
        return SALIDA_DETENIDA

    copia_dir = None
    try:
        if simulacro:
            # Sobre una copia: la migracion de esquema tampoco toca la base real.
            copia_dir = tempfile.mkdtemp(prefix="autorizadas-simulacro-")
            ruta = os.path.join(copia_dir, "copia.sqlite")
            origen, copia = sqlite3.connect(db), sqlite3.connect(ruta)
            try:
                origen.backup(copia)
            finally:
                copia.close()
                origen.close()
        else:
            log("respaldo:", denue_sync.respaldar({"db": db}))
            ruta = db
        con = comun.conectar(ruta)
        try:
            comun.migrar(con)
            con.execute("BEGIN IMMEDIATE")
            try:
                plan = planear(con, fichas, reps)
                texto = reporte(con, plan)
                if not simulacro:
                    aplicar(con, plan)
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
        finally:
            con.close()
    except Detenida as e:
        log("detenida:", e)
        return SALIDA_DETENIDA
    except Exception as e:
        log("error:", type(e).__name__, e)
        return SALIDA_ERROR
    finally:
        if copia_dir:
            shutil.rmtree(copia_dir, ignore_errors=True)
        candado.close()

    print(("SIMULACRO (no se escribio nada)\n" if simulacro else "") + texto, file=salida)
    cuenta = {}
    for p in plan:
        cuenta[p[2]] = cuenta.get(p[2], 0) + 1
    log("autorizadas:", "simulacro" if simulacro else "aplicado", "|",
        ", ".join("%s %d" % (k, v) for k, v in sorted(cuenta.items())))
    return SALIDA_BIEN


def main(argv=None):
    p = argparse.ArgumentParser(description="Carga las fichas autorizadas en la base del directorio.")
    p.add_argument("--simulacro", action="store_true", help="muestra que cambiaria, sin escribir")
    p.add_argument("--representante", action="append", metavar="ALIAS=NOMBRE",
                   help="nombre del representante que autorizo (se guarda solo en la base)")
    a = p.parse_args(argv)
    return correr(simulacro=a.simulacro, representantes=a.representante)


if __name__ == "__main__":
    sys.exit(main())
