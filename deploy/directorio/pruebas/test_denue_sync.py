"""Pruebas de denue_sync.py contra un servidor local que imita la API del DENUE con los
registros ficticios de ejemplo-denue.json. No usan la red ni el token real.

Correr desde la raiz del repositorio:
  python3 -m unittest discover -s deploy/directorio/pruebas -v
"""

import contextlib
import copy
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

AQUI = os.path.dirname(os.path.abspath(__file__))
DIRECTORIO = os.path.dirname(AQUI)
sys.path.insert(0, DIRECTORIO)

import comun  # noqa: E402
import denue_sync  # noqa: E402

TOKEN = "TOKEN-DE-PRUEBA-7f3a9c"  # inventado; la prueba revisa que no aparezca en ninguna salida
with open(os.path.join(DIRECTORIO, "ejemplo-denue.json"), encoding="utf-8") as f:
    EJEMPLO = json.load(f)


def registros_validos():
    return [{k: v for k, v in r.items() if k != "_caso"} for r in EJEMPLO["registros"]]


def invalido(n):
    return {k: v for k, v in EJEMPLO["registros_invalidos"][n].items() if k != "_caso"}


class ApiFalsa:
    """Servidor HTTP local. Responde Cuantificar y BuscarAreaAct con la forma que dio la API real el 20 dic 2026."""

    def __init__(self):
        self.registros = registros_validos()
        self.total = None          # None = len(registros)
        self.fallos = 0            # cuantas respuestas 500 dar antes de responder bien
        self.peticiones = []
        api = self

        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                partes = self.path.strip("/").split("/")
                api.peticiones.append(partes[0])
                if partes[-1] != TOKEN:
                    return self.responder(401, {"error": "token"})
                if api.fallos > 0:
                    api.fallos -= 1
                    return self.responder(500, {"error": "falla simulada"})
                if partes[0] == "Cuantificar":
                    total = len(api.registros) if api.total is None else api.total
                    # Como la API real: una fila por nivel SCIAN, y cada nivel suma el total.
                    return self.responder(200, [{"AE": ae, "AG": partes[2], "Total": str(t)} for ae, t in (
                        ("46", total - 1), ("72", 1), ("461", total - 1), ("722", 1), ("4611", total))])
                if partes[0] == "BuscarAreaAct":
                    inicial, final = int(partes[11]), int(partes[12])
                    return self.responder(200, api.registros[inicial - 1:final])
                self.responder(404, {"error": "ruta"})

            def responder(self, codigo, datos):
                cuerpo = json.dumps(datos).encode("utf-8")
                self.send_response(codigo)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self.url = "http://127.0.0.1:%d" % self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def cerrar(self):
        self.servidor.shutdown()
        self.servidor.server_close()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="prueba-denue-")
        self.api = ApiFalsa()
        self.db = os.path.join(self.tmp, "directorio.sqlite")
        self.env = {
            "INEGI_TOKEN": TOKEN, "DENUE_ENTIDAD": "11", "DENUE_MUNICIPIO": "002",
            "DENUE_MUNICIPIO_NOMBRE": "Acámbaro", "EDICION_DENUE": "11/2026", "DENUE_LOTE": "3",
            "DENUE_PAUSA_S": "0", "DENUE_REINTENTOS_S": "0,0,0", "DIRECTORIO_DB": self.db,
            "DENUE_URL_BASE": self.api.url,
        }
        self.correos = []
        self.salida = ""

    def tearDown(self):
        self.api.cerrar()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def correr(self, **kw):
        err = io.StringIO()
        with mock.patch.object(comun, "enviar_correo", side_effect=lambda *a, **k: self.correos.append(a)), \
                contextlib.redirect_stderr(err):
            codigo = denue_sync.correr(env=dict(self.env), publicar=False, **kw)
        self.salida += err.getvalue()
        return codigo

    def con(self):
        c = sqlite3.connect(self.db)
        c.row_factory = sqlite3.Row
        return c

    def ficha(self, clee):
        return self.con().execute("SELECT * FROM fichas WHERE clee = ?", (clee,)).fetchone()

    def ultimo_log(self):
        return self.con().execute("SELECT * FROM sync_log ORDER BY id DESC LIMIT 1").fetchone()

    def nueva_edicion(self, edicion="05/2027"):
        self.env["EDICION_DENUE"] = edicion

    def editar(self, sql, *params):
        c = self.con()
        c.execute(sql, params)
        c.commit()


class Alta(Base):
    def test_primera_corrida_da_de_alta_todo_sin_verificar(self):
        self.assertEqual(self.correr(), denue_sync.SALIDA_BIEN)
        c = self.con()
        self.assertEqual(c.execute("SELECT count(*) FROM fichas").fetchone()[0], 7)
        self.assertEqual(c.execute("SELECT count(*) FROM fichas WHERE estado_verificacion != 'sin_verificar'")
                         .fetchone()[0], 0)
        log = self.ultimo_log()
        self.assertEqual((log["estado"], log["esperado"], log["recibido"], log["altas"]), ("ok", 7, 7, 7))
        self.assertEqual(self.ficha("EJ0000000000000001")["categoria"], "ferreterias-y-material")
        self.assertIsNone(self.ficha("EJ0000000000000006")["categoria"])
        self.assertEqual(self.ficha("EJ0000000000000001")["edicion_denue"], "11/2026")

    def test_persona_moral_y_fisica(self):
        self.correr()
        self.assertEqual(self.ficha("EJ0000000000000001")["persona_fisica_probable"], 0)  # SA DE CV
        self.assertEqual(self.ficha("EJ0000000000000005")["persona_fisica_probable"], 0)  # S. DE R.L. DE C.V.
        self.assertEqual(self.ficha("EJ0000000000000002")["persona_fisica_probable"], 1)
        self.assertEqual(self.ficha("EJ0000000000000004")["persona_fisica_probable"], 1)  # vacia

    def test_lotes_pequenos(self):
        self.correr()
        self.assertEqual(self.api.peticiones.count("BuscarAreaAct"), 3)  # 7 registros en lotes de 3

    def test_crea_un_respaldo_antes_de_escribir(self):
        self.correr()
        self.nueva_edicion()
        self.correr()
        respaldos = [f for f in os.listdir(self.tmp) if "-respaldo-" in f]
        self.assertTrue(respaldos)


class Validacion(Base):
    def assertDetenida(self, codigo):
        self.assertEqual(codigo, denue_sync.SALIDA_DETENIDA)
        self.assertEqual(self.ultimo_log()["estado"], "detenido")
        self.assertEqual(self.con().execute("SELECT count(*) FROM fichas").fetchone()[0], 0)
        self.assertTrue(self.correos, "debe avisar por correo")

    def test_conteo_que_no_cuadra(self):
        self.api.total = 8
        self.assertDetenida(self.correr())
        self.assertIn("se esperaban 8", self.ultimo_log()["mensaje"])

    def test_campo_faltante(self):
        self.api.registros.append(invalido(1))
        self.assertDetenida(self.correr())
        self.assertIn("Sitio_internet", self.ultimo_log()["mensaje"])

    def test_campo_de_mas(self):
        self.api.registros[0]["Campo_nuevo"] = "x"
        self.assertDetenida(self.correr())

    def test_otro_municipio(self):
        self.api.registros.append(invalido(0))
        self.assertDetenida(self.correr())
        self.assertIn("otro municipio", self.ultimo_log()["mensaje"])

    def test_clee_repetido(self):
        self.api.registros.append(copy.deepcopy(self.api.registros[0]))
        self.assertDetenida(self.correr())

    def test_sin_municipio_configurado_no_corre(self):
        self.env["DENUE_MUNICIPIO"] = ""
        self.assertEqual(self.correr(), denue_sync.SALIDA_DETENIDA)
        self.assertEqual(self.api.peticiones, [])

    def test_misma_edicion_se_detiene(self):
        self.correr()
        self.assertEqual(self.correr(), denue_sync.SALIDA_DETENIDA)
        self.assertIn("ya se sincronizo", self.ultimo_log()["mensaje"])
        self.assertEqual(self.correr(forzar_edicion=True), denue_sync.SALIDA_BIEN)

    def test_caida_grande_se_detiene(self):
        self.correr()
        self.nueva_edicion()
        del self.api.registros[3:]  # de 7 a 3, y Cuantificar tambien dice 3
        self.assertEqual(self.correr(), denue_sync.SALIDA_DETENIDA)
        self.assertIn("caida", self.ultimo_log()["mensaje"])
        self.assertEqual(self.ficha("EJ0000000000000007")["estado_denue"], "presente")


class Actualizacion(Base):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.correr(), denue_sync.SALIDA_BIEN)
        self.nueva_edicion()

    def test_actualiza_campos_no_editados(self):
        self.api.registros[0]["Estrato"] = "11 a 30 personas"
        self.correr()
        f = self.ficha("EJ0000000000000001")
        self.assertEqual(f["estrato"], "11 a 30 personas")
        self.assertEqual(f["edicion_denue"], "05/2027")
        self.assertEqual(self.ultimo_log()["actualizadas"], 1)

    def test_campo_editado_va_a_revision(self):
        self.editar("UPDATE fichas SET calle = 'CALLE CORREGIDA', campos_modificados = '[\"calle\"]' "
                    "WHERE clee = 'EJ0000000000000001'")
        self.api.registros[0]["Calle"] = "EJEMPLO RENOMBRADA"
        self.api.registros[0]["Estrato"] = "11 a 30 personas"
        self.correr()
        f = self.ficha("EJ0000000000000001")
        self.assertEqual(f["calle"], "CALLE CORREGIDA")
        self.assertEqual(f["estrato"], "11 a 30 personas")
        rev = self.con().execute("SELECT campo, valor_actual, valor_denue FROM revisiones").fetchall()
        self.assertEqual([tuple(r) for r in rev], [("calle", "CALLE CORREGIDA", "EJEMPLO RENOMBRADA")])

    def test_campo_aprobado_cambiado_va_a_revision(self):
        self.editar("UPDATE fichas SET campos_aprobados = '[\"telefono\"]' WHERE clee = 'EJ0000000000000003'")
        self.api.registros[2]["Telefono"] = "4170000001"
        self.correr()
        self.assertEqual(self.ficha("EJ0000000000000003")["telefono"], "4170000000")
        self.assertEqual(self.ultimo_log()["a_revision"], 1)

    def test_revision_no_se_duplica(self):
        self.editar("UPDATE fichas SET campos_modificados = '[\"calle\"]' WHERE clee = 'EJ0000000000000001'")
        self.api.registros[0]["Calle"] = "EJEMPLO RENOMBRADA"
        self.correr()
        self.nueva_edicion("11/2027")
        self.correr()
        self.assertEqual(self.con().execute("SELECT count(*) FROM revisiones").fetchone()[0], 1)

    def test_baja_respetada(self):
        self.editar("UPDATE fichas SET baja_solicitada = 1, fecha_baja = '2026-12-02', calle = NULL "
                    "WHERE clee = 'EJ0000000000000002'")
        self.api.registros[1]["Calle"] = "OTRA CALLE"
        self.correr()
        f = self.ficha("EJ0000000000000002")
        self.assertEqual((f["baja_solicitada"], f["calle"], f["edicion_denue"]), (1, None, "11/2026"))
        self.assertEqual(self.ultimo_log()["omitidas_por_baja"], 1)
        self.assertEqual(self.correr(forzar_edicion=True), denue_sync.SALIDA_BIEN)
        self.assertEqual(self.ficha("EJ0000000000000002")["estado_denue"], "presente")

    def test_baja_ausente_no_se_marca(self):
        self.env["DENUE_CAIDA_MAX"] = "50"
        self.editar("UPDATE fichas SET baja_solicitada = 1, fecha_baja = '2026-12-02' WHERE clee = 'EJ0000000000000002'")
        del self.api.registros[1]
        self.assertEqual(self.correr(), denue_sync.SALIDA_BIEN)
        self.assertEqual(self.ficha("EJ0000000000000002")["estado_denue"], "presente")
        self.assertEqual(self.ultimo_log()["posibles_cierres"], 0)

    def test_ausente_es_posible_cierre_y_no_se_borra(self):
        self.env["DENUE_CAIDA_MAX"] = "50"  # con 7 registros, quitar 1 es 14 %: pasaria el freno del 10 %
        del self.api.registros[6]
        self.correr()
        f = self.ficha("EJ0000000000000007")
        self.assertEqual((f["estado_denue"], f["ausencias"]), ("posible_cierre", 1))
        self.nueva_edicion("11/2027")
        self.correr()
        self.assertEqual(self.ficha("EJ0000000000000007")["ausencias"], 2)
        self.api.registros = registros_validos()
        self.nueva_edicion("05/2028")
        self.correr()
        f = self.ficha("EJ0000000000000007")
        self.assertEqual((f["estado_denue"], f["ausencias"]), ("presente", 0))

    def test_alta_propia_no_es_posible_cierre(self):
        self.editar("INSERT INTO fichas (clee, origen, nombre_comercial) VALUES ('ACA-1', 'propia', 'Alta propia')")
        self.correr()
        self.assertEqual(self.ficha("ACA-1")["estado_denue"], "presente")

    def test_alta_nueva_en_edicion_siguiente(self):
        nuevo = dict(self.api.registros[0], CLEE="EJ0000000000000008", Id="900000008", Nombre="NUEVO DE EJEMPLO")
        self.api.registros.append(nuevo)
        self.correr()
        self.assertEqual(self.ficha("EJ0000000000000008")["estado_verificacion"], "sin_verificar")
        self.assertEqual(self.ultimo_log()["altas"], 1)

    def test_simulacro_no_toca_las_fichas(self):
        self.env["DENUE_CAIDA_MAX"] = "50"
        self.api.registros[0]["Estrato"] = "11 a 30 personas"
        del self.api.registros[6]
        self.assertEqual(self.correr(simulacro=True), denue_sync.SALIDA_BIEN)
        log = self.ultimo_log()
        self.assertEqual((log["estado"], log["actualizadas"], log["posibles_cierres"]), ("simulacro", 1, 1))
        self.assertEqual(self.ficha("EJ0000000000000001")["estrato"], "6 a 10 personas")
        self.assertEqual(self.ficha("EJ0000000000000007")["estado_denue"], "presente")
        self.assertEqual(self.ficha("EJ0000000000000001")["edicion_denue"], "11/2026")


class Red(Base):
    def test_reintenta_y_sigue(self):
        self.api.fallos = 2
        self.assertEqual(self.correr(), denue_sync.SALIDA_BIEN)
        self.assertIn("reintento", self.salida)

    def test_se_rinde_tras_los_reintentos(self):
        self.api.fallos = 99
        self.assertEqual(self.correr(), denue_sync.SALIDA_ERROR)
        self.assertEqual(self.ultimo_log()["estado"], "error")
        self.assertIn("HTTP 500", self.ultimo_log()["mensaje"])

    def test_el_token_no_aparece_en_ninguna_salida(self):
        for preparar in (lambda: setattr(self.api, "fallos", 99),
                         lambda: self.env.update(DENUE_URL_BASE="http://127.0.0.1:9"),  # nadie escucha
                         lambda: None):
            preparar()
            self.correr(forzar_edicion=True)
        self.assertNotIn(TOKEN, self.salida)
        for fila in self.con().execute("SELECT mensaje FROM sync_log"):
            self.assertNotIn(TOKEN, fila[0] or "")
        self.assertNotIn(TOKEN, json.dumps(self.correos))
        with open(self.db, "rb") as f:
            self.assertNotIn(TOKEN.encode(), f.read())


class Cuantificar(unittest.TestCase):
    def contar(self, filas):
        with mock.patch.object(denue_sync, "consultar", return_value=filas):
            return denue_sync.contar_esperado({"entidad": "11", "municipio": "002"})

    def test_suma_solo_el_nivel_de_sector(self):
        # Respuesta real del 20 dic 2026: sector, subsector y rama suman lo mismo; contarlos todos triplicaba.
        self.assertEqual(self.contar(EJEMPLO["cuantificar"]), len(EJEMPLO["registros"]))
        filas = [{"AE": "11", "Total": "17"}, {"AE": "21", "Total": "4"}, {"AE": "114", "Total": "16"},
                 {"AE": "112", "Total": "1"}, {"AE": "212", "Total": "4"}, {"AE": "1141", "Total": "16"}]
        self.assertEqual(self.contar(filas), 21)

    def test_sin_ae_es_error(self):
        with self.assertRaises(denue_sync.ErrorDenue):
            self.contar([{"Total": "5"}])


class Permisos(unittest.TestCase):
    def test_base_nueva_y_sus_archivos_son_600(self):
        tmp = tempfile.mkdtemp(prefix="prueba-permisos-")
        try:
            ruta = os.path.join(tmp, "directorio.sqlite")
            viejo = os.umask(0o022)
            try:
                con = comun.conectar(ruta)
                comun.crear_si_falta(con)
                con.execute("INSERT INTO sync_log (inicio, estado) VALUES ('x', 'ok')")
                for nombre in os.listdir(tmp):
                    if nombre.startswith("directorio.sqlite") and not nombre.endswith(".candado"):
                        self.assertEqual(os.stat(os.path.join(tmp, nombre)).st_mode & 0o777, 0o600, nombre)
                con.close()
            finally:
                os.umask(viejo)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_no_cambia_una_base_que_ya_existe(self):
        tmp = tempfile.mkdtemp(prefix="prueba-permisos-")
        try:
            ruta = os.path.join(tmp, "directorio.sqlite")
            open(ruta, "w").close()
            os.chmod(ruta, 0o640)
            comun.conectar(ruta).close()
            self.assertEqual(os.stat(ruta).st_mode & 0o777, 0o640)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Reglas(unittest.TestCase):
    def test_persona_moral(self):
        for razon in ("TORNILLOS DE EJEMPLO SA DE CV", "Farmacias de Ejemplo, S. de R.L. de C.V.",
                      "EJEMPLO S A P I DE C V", "ASOCIACION CIVIL DE EJEMPLO", "EJEMPLO A.C.", "EJEMPLO SPR DE RL"):
            self.assertTrue(comun.es_persona_moral(razon), razon)
        for razon in ("", None, "PERSONA FICTICIA UNO", "JOSE A LOPEZ DE EJEMPLO", "SALVADOR DE EJEMPLO"):
            self.assertFalse(comun.es_persona_moral(razon), razon)

    def test_limpiar(self):
        comun.registrar_secreto("SECRETO-X")
        self.assertEqual(comun.limpiar("a/SECRETO-X/b"), "a/***/b")


if __name__ == "__main__":
    unittest.main()
