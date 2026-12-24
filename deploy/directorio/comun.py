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
    """Conexion en modo autocommit: cada programa abre sus transacciones con BEGIN IMMEDIATE.
    Si la base no existe, la crea con permisos 600: guarda datos personales (DENUE y solicitudes).
    SQLite da esos mismos permisos a sus archivos -wal y -shm."""
    if ruta != ":memory:" and not os.path.exists(ruta):
        os.close(os.open(ruta, os.O_CREAT | os.O_WRONLY, 0o600))
    con = sqlite3.connect(ruta, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 10000")
    return con


def crear_si_falta(con, esquema=ESQUEMA):
    """Aplica esquema.sql si la base esta vacia (user_version 0) y luego las migraciones pendientes.
    Devuelve True si la creo."""
    creada = False
    if con.execute("PRAGMA user_version").fetchone()[0] == 0:
        with open(esquema, encoding="utf-8") as f:
            con.executescript(f.read())
        creada = True
    migrar(con, avisar=not creada)
    return creada


# esquema.sql crea la version 1; cada version siguiente se aplica aqui, en orden, sobre la base que
# ya existe y sin perder datos. Una base nueva pasa por el mismo camino (crear_si_falta).
MIGRACIONES = {
    # Alias: id que ya circula en enlaces publicados (p. ej. negocio.html?id=estetica-de-nely) y que
    # publicar.py lleva al CLEE con /datos/alias.json. Misma regla que el id del sitio.
    2: (
        "ALTER TABLE fichas ADD COLUMN alias TEXT CHECK (alias IS NULL OR "
        "(length(alias) BETWEEN 1 AND 40 AND alias NOT GLOB '*[^A-Za-z0-9-]*'))",
        "CREATE UNIQUE INDEX fichas_alias ON fichas (alias)",
    ),
}
VERSION_ESQUEMA = max(MIGRACIONES)


def migrar(con, avisar=True):
    """Lleva la base a VERSION_ESQUEMA en una sola transaccion. Base vacia (0) o ya al dia: no hace
    nada. Devuelve la version final."""
    if con.execute("PRAGMA user_version").fetchone()[0] in (0, VERSION_ESQUEMA):
        return con.execute("PRAGMA user_version").fetchone()[0]
    con.execute("BEGIN IMMEDIATE")
    try:
        version = con.execute("PRAGMA user_version").fetchone()[0]  # otra conexion pudo migrar antes
        if version > VERSION_ESQUEMA:
            raise RuntimeError("la base es de la version %d y este codigo llega a la %d" % (version, VERSION_ESQUEMA))
        for n in range(version + 1, VERSION_ESQUEMA + 1):
            for sentencia in MIGRACIONES[n]:
                con.execute(sentencia)
            con.execute("PRAGMA user_version = %d" % n)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    if avisar and version < VERSION_ESQUEMA:
        log("base: migrada de la version", version, "a la", VERSION_ESQUEMA)
    return VERSION_ESQUEMA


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


# --- Nombre del negocio que lleva el de una persona (D5 y aviso de privacidad) ------------------

# Listas de nombres de pila y apellidos frecuentes, sin acentos. No son exhaustivas: un nombre poco comun se
# detecta comparandolo con la razon social; si tampoco coincide, puede escaparse.
NOMBRES_DE_PILA = frozenset("""
    JOSE JUAN MARIA GUADALUPE FRANCISCO FRANCISCA ANTONIO ANTONIA JESUS MIGUEL PEDRO ALEJANDRO ALEJANDRA MANUEL MANUELA MARGARITA
    CARMEN ROSA MARTHA MARTA ANA PATRICIA LAURA ELIZABETH LETICIA GABRIEL GABRIELA TERESA VERONICA CARLOS LUIS LUISA JORGE
    RICARDO ROBERTO FERNANDO FERNANDA RAUL ARTURO SERGIO JAVIER EDUARDO DANIEL DANIELA RAFAEL ALBERTO OSCAR ENRIQUE GERARDO
    HECTOR MARIO ANGEL ANGELICA RAMON SALVADOR MARTIN ALFREDO GUILLERMO RUBEN VICTOR SILVIA ALICIA YOLANDA ADRIAN ADRIANA
    SANDRA ARACELI CLAUDIA GLORIA NORMA MONICA DAVID PABLO JAIME JULIO CESAR ARMANDO IGNACIO GUSTAVO MARCO MARCOS HUGO IVAN
    OMAR BEATRIZ BLANCA CECILIA CRISTINA DIANA DOLORES ELENA ELSA ESPERANZA ESTELA EVA GRACIELA IRMA ISABEL JOSEFINA JUANA
    JULIA KARINA LORENA LOURDES LUCIA LUZ MAGDALENA MARISOL MIRIAM NANCY OFELIA OLGA RAQUEL REBECA ROCIO SARA SOCORRO SOFIA
    SUSANA VIRGINIA AGUSTIN ANDRES ANDREA BENITO DIEGO EMILIO ERNESTO ESTEBAN EUGENIO FELIPE FELIX GILBERTO GREGORIO
    HUMBERTO ISMAEL JOAQUIN JOEL LEONARDO LORENZO MAURICIO MOISES NICOLAS NOE RODOLFO RODRIGO ROGELIO SAMUEL SANTIAGO SAUL
    TOMAS VICENTE ABEL ABRAHAM ALFONSO ALVARO ARNULFO BERTHA CONSUELO CRISTIAN DELIA EDGAR EFRAIN ELOISA ELVIRA EMMA ERICK
    ERIKA ESTHER FABIOLA FIDEL FLORENCIO GENARO GERMAN HERMINIA HILDA HORACIO INES IRENE ISIDRO JACINTO JONATHAN LEOPOLDO
    LILIA LILIANA LUCILA MARIANA MARICELA MARISELA MIREYA NATALIA NOEMI ORALIA PAOLA PAULA PILAR RAMIRO REFUGIO REYNA ROSALIA
    ROSALBA ROSARIO RUTH SOLEDAD TANIA ULISES URIEL VALENTIN VANESSA VIVIANA XOCHITL
""".split())
APELLIDOS = frozenset("""
    HERNANDEZ GARCIA MARTINEZ LOPEZ GONZALEZ RODRIGUEZ PEREZ SANCHEZ RAMIREZ CRUZ FLORES GOMEZ MORALES VAZQUEZ VASQUEZ REYES
    JIMENEZ TORRES DIAZ GUTIERREZ RUIZ MENDOZA AGUILAR ORTIZ MORENO CASTILLO ROMERO ALVAREZ MENDEZ CHAVEZ RIVERA JUAREZ RAMOS
    DOMINGUEZ HERRERA MEDINA CASTRO VARGAS GUZMAN VELAZQUEZ ROJAS SALAZAR LUNA ORTEGA CORTES GUERRERO CONTRERAS BAUTISTA
    ESTRADA TAPIA GALLEGOS SOTO SILVA ARREOLA MUNOZ CAMPOS VEGA DELGADO CARRILLO FUENTES CABRERA NAVARRO ESPINOZA ESPINOSA
    RIOS MEJIA ACOSTA PENA LEON SERRANO MALDONADO CERVANTES NUNEZ VALDEZ PADILLA IBARRA ZAVALA OCHOA SANDOVAL AVILA MIRANDA
    ROSAS ZAMORA CARDENAS SOLIS MOLINA CAMACHO PACHECO SALINAS TREJO CORONA PINEDA ARROYO BARRERA ROSALES ALFARO VILLAGOMEZ
    VILLANUEVA OROZCO CALDERON PALOMARES SALDIVAR GUERRA MONDRAGON ALCANTAR ALANIZ HURTADO TINOCO CAMARGO RANGEL PARRA PALMA
    BARAJAS ARRIAGA MALAGON RUBIO TELLEZ ZARATE OLVERA MOTA CALVA QUINTERO ZUNIGA AYALA BENITEZ BERNAL CANO CARDOSO CORREA
    DUARTE DURAN ESCOBAR FIGUEROA FRANCO GALLARDO GALVAN LARA LOZANO LUGO MACIAS MARQUEZ MATA MERCADO MONTES MONTOYA MORA
    NIETO OLIVARES OSORIO PAREDES PONCE QUIROZ RESENDIZ RICO ROBLES ROCHA SALGADO SEGURA SERNA SIERRA SOLORZANO SUAREZ TOVAR
    TRUJILLO URIBE VALENCIA VALLE VERA VILLA VILLEGAS YANEZ ZEPEDA
""".split())
# Personajes historicos: su nombre en un negocio no senala al dueno.
_PERSONAJES = re.compile(
    r"\b(BENITO JUAREZ|MIGUEL HIDALGO|JOSE MARIA MORELOS|LAZARO CARDENAS|EMILIANO ZAPATA|FRANCISCO VILLA|"
    r"VICENTE GUERRERO|IGNACIO ALLENDE|FRANCISCO I MADERO|JUANA INES DE LA CRUZ|JUAN DE LA CRUZ)\b")
_SANTOS = frozenset(("SAN", "SANTA", "SANTO", "VIRGEN"))  # no SR ni SRA: son tratamientos de una persona
_ENLACES = frozenset(("DE", "DEL", "LA", "LAS", "LOS", "Y"))
# Actividades del DENUE cuyo nombre es el de una institucion, no el de un dueno.
_INSTITUCIONAL = re.compile(r"SECTOR PUBLICO|RELIGIOSAS|ADMINISTRACION PUBLICA|ORGANOS LEGISLATIVOS")
# El DENUE no siempre las clasifica como publicas: se reconocen tambien por el nombre.
_INSTITUCION = re.compile(r"\b(BIBLIOTECA|MUSEO|MUNICIPAL|ESCUELA PRIMARIA|ESCUELA SECUNDARIA|TELESECUNDARIA|JARDIN DE NINOS)\b")


def lleva_nombre_de_persona(nombre, razon_social="", actividad=""):
    """True si el nombre comercial lleva nombre y apellido de una persona: «SASTRERIA RAUL LOPEZ».

    1) Comparte dos o mas palabras con la razon social y una es nombre de pila (sirve para apellidos raros); o
    2) tiene un nombre de pila seguido o precedido de un apellido frecuente.
    Las instituciones publicas y religiosas y los personajes historicos no cuentan. Ante la duda, True: el
    titular siempre puede aprobar que se vea completo."""
    if _INSTITUCIONAL.search(normalizar(actividad)) or _INSTITUCION.search(normalizar(nombre)):
        return False
    palabras = re.sub(r"[^A-Z ]", " ", _PERSONAJES.sub(" / ", normalizar(nombre)).replace("/", " QQQ ")).split()
    # Un santo no es el dueno: «SAN JOSE» se quita completo.
    limpias, saltar = [], False
    for p in palabras:
        if p in _SANTOS:
            saltar = True
            limpias.append("QQQ")
        elif saltar and p in NOMBRES_DE_PILA:
            saltar = False
        elif p not in _ENLACES:
            saltar = False
            limpias.append(p)
    razon = set(re.sub(r"[^A-Z ]", " ", normalizar(razon_social)).split()) - _ENLACES
    comunes = {p for p in limpias if len(p) > 2 and p in razon}
    if len(comunes) >= 2 and comunes & NOMBRES_DE_PILA:
        return True
    for a, b in zip(limpias, limpias[1:]):
        if a != b and ((a in NOMBRES_DE_PILA and b in APELLIDOS) or (a in APELLIDOS and b in NOMBRES_DE_PILA)):
            return True
    return False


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
