"""Piezas compartidas de la base del directorio (rama PROD): conexion, registro sin secretos,
reglas de persona moral, categoria por SCIAN y aviso por correo.

Solo biblioteca estandar de Python (3.8 o mas nueva). Plan: docs/plan-denue-prod.md.
"""

import json
import os
import re
import sqlite3
import sys
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
ESQUEMA = os.path.join(AQUI, "esquema.sql")
# En el repositorio, data/ esta dos carpetas arriba. En la VM se indica con DIRECTORIO_SCIAN.
SCIAN_POR_OMISION = os.path.join(AQUI, "..", "..", "data", "scian-categorias.json")


def ahora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- Registro sin secretos -------------------------------------------------------------------

_secretos = []


def registrar_secreto(valor):
    """Todo texto que pase por limpiar() saldra con este valor sustituido por ***."""
    if valor and valor not in _secretos:
        _secretos.append(valor)


def limpiar(texto):
    texto = str(texto)
    for s in _secretos:
        texto = texto.replace(s, "***")
    return texto


def log(*partes):
    print(ahora(), limpiar(" ".join(str(p) for p in partes)), file=sys.stderr, flush=True)


# --- Base -------------------------------------------------------------------------------------

def conectar(ruta):
    """Conexion en modo autocommit: cada programa abre sus transacciones con BEGIN IMMEDIATE."""
    con = sqlite3.connect(ruta, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 10000")
    return con


def crear_si_falta(con, esquema=ESQUEMA):
    """Aplica esquema.sql si la base esta vacia (user_version 0). Devuelve True si la creo."""
    if con.execute("PRAGMA user_version").fetchone()[0] != 0:
        return False
    with open(esquema, encoding="utf-8") as f:
        con.executescript(f.read())
    return True


def cargar_scian(con, ruta):
    """Reemplaza la tabla scian_categoria con las reglas del JSON. Devuelve cuantas cargo."""
    with open(ruta, encoding="utf-8") as f:
        reglas = json.load(f)["reglas"]
    con.execute("BEGIN IMMEDIATE")
    try:
        con.execute("DELETE FROM scian_categoria")
        con.executemany("INSERT INTO scian_categoria (prefijo_scian, categoria) VALUES (?, ?)",
                        [(r["prefijo"], r["categoria"]) for r in reglas])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return len(reglas)


def categoria_por_scian(con, scian):
    """Categoria del prefijo SCIAN mas largo que coincida, o None."""
    if not scian:
        return None
    fila = con.execute(
        "SELECT categoria FROM scian_categoria WHERE substr(?, 1, length(prefijo_scian)) = prefijo_scian "
        "ORDER BY length(prefijo_scian) DESC LIMIT 1", (scian,)).fetchone()
    return fila[0] if fila else None


# --- Reglas de texto ----------------------------------------------------------------------------

def normalizar(texto):
    """Mayusculas sin acentos ni puntuacion, espacios simples. 'Ñ' se conserva como 'N'."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    t = re.sub(r"[.,;:]", " ", t)
    return " ".join(t.split())


# Regimenes societarios al final de la razon social. Se juntan antes las letras sueltas
# ("S A DE C V" -> "SA DE CV"). POR REVISAR con Armando: la lista no es exhaustiva.
_LETRAS_SUELTAS = re.compile(r"\b([A-Z])\s(?=[A-Z]\b)")
_REGIMEN = re.compile(
    r"(?:^|\s)(SAPI|SAB|SAS|SA|S DE RL|SRL|SC|SCL|SCP|SNC|AC|SPR|SPR DE RL|SPR DE RI|IAP|ABP|SOFOM)"
    r"(?:\s+DE\s+(?:CV|RL|RI|RS|RL DE CV|CV ENR))?(?:\s+ENR)?$"
)
_PALABRAS_MORAL = re.compile(
    r"\b(SOCIEDAD|ASOCIACION CIVIL|COOPERATIVA|INSTITUCION DE ASISTENCIA|FIDEICOMISO)\b"
)


def es_persona_moral(razon_social):
    """True si la razon social parece de persona moral. Vacia o sin regimen: False
    (persona fisica probable, plan seccion f)."""
    t = normalizar(razon_social)
    if not t:
        return False
    juntas = t
    while True:
        nuevo = _LETRAS_SUELTAS.sub(r"\1", juntas)
        if nuevo == juntas:
            break
        juntas = nuevo
    return bool(_REGIMEN.search(juntas) or _PALABRAS_MORAL.search(juntas))


# --- Correo -------------------------------------------------------------------------------------

def enviar_correo(asunto, texto, etiqueta="directorio"):
    """Correo de texto plano con Resend (mismas variables que el receptor: /etc/formularios.env).
    Sin configurar, solo lo registra. Devuelve True si se envio. Todo pasa por limpiar()."""
    clave = os.environ.get("RESEND_API_KEY", "").strip()
    remitente = os.environ.get("FORM_FROM", "").strip()
    destino = [d.strip() for d in os.environ.get("FORM_TO", "").split(",") if d.strip()]
    asunto, texto = limpiar(asunto)[:150], limpiar(texto)
    if not (clave and remitente and destino):
        log("correo: sin configurar (modo prueba)", etiqueta, "|", asunto)
        return False
    cuerpo = json.dumps({"from": remitente, "to": destino, "subject": asunto, "text": texto}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.resend.com/emails", data=cuerpo, method="POST",
        headers={"Authorization": "Bearer " + clave, "Content-Type": "application/json",
                 "User-Agent": "directorio-acambaro/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            log("correo: enviado", etiqueta, r.status)
            return True
    except urllib.error.HTTPError as e:
        log("correo: Resend respondio", e.code)
    except Exception as e:  # red, DNS, tiempo agotado
        log("correo: fallo", type(e).__name__)
    return False
