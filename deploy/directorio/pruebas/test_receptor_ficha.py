"""Pruebas de /api/ficha en el receptor (deploy/formularios/formularios.py): el boton "Es tu negocio?".
Levantan el receptor real en un puerto local con una base de fichas ficticias. Sin red ni Resend.

Correr desde la raiz del repositorio:
  python3 -m unittest discover -s deploy/directorio/pruebas -v
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

AQUI = os.path.dirname(os.path.abspath(__file__))
DIRECTORIO = os.path.dirname(AQUI)
RAIZ = os.path.dirname(os.path.dirname(DIRECTORIO))
sys.path.insert(0, DIRECTORIO)
sys.path.insert(0, AQUI)

import comun  # noqa: E402
import denue_sync  # noqa: E402
import publicar  # noqa: E402
from test_denue_sync import registros_validos  # noqa: E402

TMP = tempfile.mkdtemp(prefix="prueba-receptor-")
DB = os.path.join(TMP, "directorio.sqlite")
PUBLICO = os.path.join(TMP, "publico")
ORIGEN = "https://piloto.acambaro.com.mx"
TOKEN = "ABCD-EFGH-JKLM-NPQR"  # inventado
HUELLA = hashlib.sha256(TOKEN.replace("-", "").encode()).hexdigest()
TEL_SOLICITANTE = "4170000009"
NOMBRE_SOLICITANTE = "Persona Solicitante Ficticia"

# El receptor lee su configuracion al importarse.
os.environ.update(DATA_DIR=os.path.join(TMP, "datos"), DIRECTORIO_DB=DB, DIRECTORIO_PUBLICO=PUBLICO,
                  DIRECTORIO_CODIGO=DIRECTORIO, RESEND_API_KEY="", FORM_TO="", FORM_FROM="")
_spec = importlib.util.spec_from_file_location(
    "formularios", os.path.join(RAIZ, "deploy", "formularios", "formularios.py"))
formularios = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(formularios)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class Receptor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), formularios.Receptor)
        cls.url = "http://127.0.0.1:%d" % cls.servidor.server_address[1]
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def setUp(self):
        for ruta in (DB, DB + "-wal", DB + "-shm"):
            if os.path.exists(ruta):
                os.remove(ruta)
        shutil.rmtree(PUBLICO, ignore_errors=True)
        con = comun.conectar(DB)
        comun.crear_si_falta(con)
        comun.cargar_scian(con, comun.SCIAN_POR_OMISION)
        sync_id = con.execute("INSERT INTO sync_log (inicio, fin, edicion_denue, estado) VALUES "
                              "('2026-12-02T10:00:00Z', '2026-12-02T10:05:00Z', '11/2026', 'ok')").lastrowid
        con.execute("BEGIN IMMEDIATE")
        denue_sync.aplicar(con, {"edicion": "11/2026"}, registros_validos(), sync_id, "2026-12-02T10:01:00Z")
        con.execute("UPDATE fichas SET token_hash = ? WHERE clee = 'EJ0000000000000005'", (HUELLA,))
        con.execute("COMMIT")
        with contextlib.redirect_stderr(io.StringIO()):
            publicar.generar(con, PUBLICO)
        con.close()
        formularios._por_ip.clear()
        formularios._por_dia.update(dia=None, n=0, avisado=False)
        formularios._fallos_token.clear()
        self.correos = []
        self.parche = mock.patch.object(formularios, "_correo",
                                        side_effect=lambda asunto, texto, etiqueta="": self.correos.append(texto))
        self.parche.start()
        self.err = contextlib.redirect_stderr(io.StringIO())
        self.err.__enter__()

    def tearDown(self):
        self.err.__exit__(None, None, None)
        self.parche.stop()

    # --- Ayudas ---------------------------------------------------------------------------------

    def enviar(self, datos, origen=ORIGEN, tipo="application/json", ruta="/api/ficha", ip="203.0.113.1"):
        cuerpo = json.dumps(datos).encode("utf-8")
        req = urllib.request.Request(self.url + ruta, data=cuerpo, method="POST", headers={
            "Content-Type": tipo, "Origin": origen, "X-Forwarded-For": ip})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def solicitud(self, tipo="aprobar", clee="EJ0000000000000001", **extra):
        d = {"clee": clee, "tipo": tipo, "nombre": NOMBRE_SOLICITANTE, "cargo": "Dueno",
             "telefono": TEL_SOLICITANTE, "correo": "solicitante@example.com", "autoriza": True}
        if tipo == "aprobar":
            d["campos_aprobar"] = ["telefono", "correo"]
        if tipo == "corregir":
            d["correcciones"] = {"horario": "Lunes a viernes de 9 a 18", "telefono": "4170000001"}
        d.update(extra)
        return d

    def con(self):
        return comun.conectar(DB)

    def ficha(self, clee):
        return self.con().execute("SELECT * FROM fichas WHERE clee = ?", (clee,)).fetchone()

    def solicitudes(self):
        return self.con().execute("SELECT * FROM solicitudes ORDER BY id").fetchall()

    def publicada(self, clee):
        return os.path.exists(os.path.join(PUBLICO, "actual", "fichas", clee + ".json"))

    # --- Aprobar, reclamar, corregir: quedan pendientes ---------------------------------------

    def test_aprobar_queda_pendiente_y_no_desenmascara(self):
        codigo, r = self.enviar(self.solicitud())
        self.assertEqual((codigo, r["estado"]), (200, "pendiente"))
        s = self.solicitudes()
        self.assertEqual(len(s), 1)
        self.assertEqual((s[0]["tipo"], s[0]["estado"]), ("aprobar", "pendiente"))
        self.assertEqual(json.loads(s[0]["detalle"])["campos_aprobar"], ["correo", "telefono"])
        self.assertEqual(self.ficha("EJ0000000000000001")["campos_aprobados"], "[]")
        with open(os.path.join(PUBLICO, "actual", "fichas", "EJ0000000000000001.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["telefono"], "417" + publicar.MARCA)

    def test_corregir_y_reclamar_quedan_pendientes(self):
        for tipo in ("corregir", "reclamar"):
            codigo, r = self.enviar(self.solicitud(tipo))
            self.assertEqual((codigo, r["estado"]), (200, "pendiente"), tipo)
        self.assertEqual(self.ficha("EJ0000000000000001")["horario"], None)
        self.assertEqual([s["tipo"] for s in self.solicitudes()], ["corregir", "reclamar"])

    # --- Baja -----------------------------------------------------------------------------------

    def test_baja_sin_contrasena_oculta_de_inmediato(self):
        self.assertTrue(self.publicada("EJ0000000000000003"))
        codigo, r = self.enviar(self.solicitud("baja", "EJ0000000000000003"))
        self.assertEqual((codigo, r["estado"]), (200, "baja_aplicada"))
        f = self.ficha("EJ0000000000000003")
        self.assertEqual(f["baja_solicitada"], 1)
        self.assertIsNotNone(f["fecha_baja"])
        self.assertEqual(self.solicitudes()[0]["estado"], "aplicada")
        self.assertFalse(self.publicada("EJ0000000000000003"))

    def test_baja_repetida(self):
        self.enviar(self.solicitud("baja", "EJ0000000000000003"))
        codigo, r = self.enviar(self.solicitud("baja", "EJ0000000000000003"))
        self.assertEqual((codigo, r["estado"]), (200, "baja_aplicada"))
        self.assertEqual(len(self.solicitudes()), 1)

    def test_baja_con_contrasena_correcta(self):
        codigo, r = self.enviar(self.solicitud("baja", "EJ0000000000000005", token="abcd efgh-jklm npqr"))
        self.assertEqual(r["estado"], "baja_aplicada")
        self.assertFalse(self.publicada("EJ0000000000000005"))

    def test_baja_con_contrasena_incorrecta_queda_pendiente(self):
        for token in ("", "ZZZZ-ZZZZ-ZZZZ-ZZZZ"):
            codigo, r = self.enviar(self.solicitud("baja", "EJ0000000000000005", token=token))
            self.assertEqual((codigo, r["estado"]), (200, "pendiente"))
        self.assertEqual(self.ficha("EJ0000000000000005")["baja_solicitada"], 0)
        self.assertTrue(self.publicada("EJ0000000000000005"))

    def test_tras_cinco_fallos_ya_no_se_comprueba(self):
        for i in range(5):
            self.enviar(self.solicitud("baja", "EJ0000000000000005", token="MAL-%d" % i), ip="203.0.113.%d" % (10 + i))
        codigo, r = self.enviar(self.solicitud("baja", "EJ0000000000000005", token=TOKEN), ip="203.0.113.50")
        self.assertEqual(r["estado"], "pendiente")
        self.assertEqual(self.ficha("EJ0000000000000005")["baja_solicitada"], 0)

    def test_la_contrasena_no_se_guarda(self):
        self.enviar(self.solicitud("baja", "EJ0000000000000005", token="ZZZZ-YYYY-XXXX-WWWW"))
        self.enviar(self.solicitud("baja", "EJ0000000000000005", token=TOKEN))
        for ruta in (DB, DB + "-wal"):
            if os.path.exists(ruta):
                with open(ruta, "rb") as f:
                    contenido = f.read()
                for t in (b"ZZZZ-YYYY-XXXX-WWWW", b"ZZZZYYYYXXXXWWWW", TOKEN.encode(), b"ABCDEFGHJKLMNPQR"):
                    self.assertNotIn(t, contenido)

    def test_aprobar_en_ficha_dada_de_baja_no_existe(self):
        self.enviar(self.solicitud("baja", "EJ0000000000000003"))
        codigo, _ = self.enviar(self.solicitud("aprobar", "EJ0000000000000003"), ip="203.0.113.2")
        self.assertEqual(codigo, 404)

    # --- Protecciones ---------------------------------------------------------------------------

    def test_origen_y_tipo(self):
        self.assertEqual(self.enviar(self.solicitud(), origen="https://otro.example.com")[0], 403)
        self.assertEqual(self.enviar(self.solicitud(), tipo="text/plain")[0], 415)
        self.assertEqual(self.solicitudes(), [])

    def test_validaciones(self):
        malos = [
            self.solicitud(tipo="borrar"),
            self.solicitud(clee="../fuera"),
            self.solicitud(clee="NO-EXISTE-0001"),
            self.solicitud(campos_aprobar=[]),
            self.solicitud(campos_aprobar=["representante_nombre"]),
            self.solicitud("corregir", correcciones={"token_hash": "x"}),
            self.solicitud("corregir", correcciones={}),
            self.solicitud(autoriza=False),
            self.solicitud(autoriza="true"),
            self.solicitud(correo="no-es-correo"),
            self.solicitud(nombre=""),
            self.solicitud(telefono=""),
            self.solicitud(mensaje="x" * 1001),
        ]
        for i, d in enumerate(malos):
            codigo, r = self.enviar(d, ip="198.51.100.%d" % i)
            self.assertIn(codigo, (404, 422), d)
            self.assertFalse(r["ok"])
        self.assertEqual(self.solicitudes(), [])

    def test_limite_por_ip(self):
        codigos = [self.enviar(self.solicitud())[0] for _ in range(6)]
        self.assertEqual(codigos, [200] * 5 + [429])

    def test_trampa(self):
        codigo, r = self.enviar(self.solicitud(sitio_web="http://spam.example.com"))
        self.assertEqual((codigo, r["ok"]), (200, True))
        self.assertEqual(self.solicitudes(), [])

    def test_sin_base_la_ruta_no_existe(self):
        with mock.patch.object(formularios, "DIRECTORIO_DB", ""):
            self.assertEqual(self.enviar(self.solicitud())[0], 404)

    # --- Correo y retencion ---------------------------------------------------------------------

    def test_correo_sin_datos_completos(self):
        self.enviar(self.solicitud("corregir"))
        self.assertEqual(len(self.correos), 1)
        texto = self.correos[0]
        self.assertIn("EJ0000000000000001", texto)
        self.assertIn("horario", texto)
        for completo in (TEL_SOLICITANTE, NOMBRE_SOLICITANTE, "solicitante@example.com", "4170000001",
                         "Lunes a viernes de 9 a 18"):
            self.assertNotIn(completo, texto)

    def test_correo_de_persona_fisica_no_lleva_su_nombre(self):
        self.enviar(self.solicitud("aprobar", "EJ0000000000000002"))
        self.assertNotIn("PERSONA FICTICIA UNO", self.correos[0])

    def test_retencion_borra_solicitudes_viejas(self):
        self.enviar(self.solicitud())
        c = self.con()
        c.execute("UPDATE solicitudes SET recibida = '2020-01-01T00:00:00Z'")
        c.execute("UPDATE fichas SET aprobacion_solicitud = 1, aprobacion_fecha = '2020-01-02' "
                  "WHERE clee = 'EJ0000000000000001'")
        c.close()
        formularios.purgar_solicitudes()
        self.assertEqual(self.solicitudes(), [])
        f = self.ficha("EJ0000000000000001")
        self.assertIsNone(f["aprobacion_solicitud"])
        self.assertEqual(f["aprobacion_fecha"], "2020-01-02")  # la constancia se queda

    # --- Lo que ya existia sigue igual --------------------------------------------------------

    def test_diagnostico_sigue_funcionando(self):
        codigo, r = self.enviar({"nombre_contacto": "Prueba", "telefono": "4170000000"}, ruta="/api/diagnostico")
        self.assertEqual((codigo, r["ok"]), (200, True))


if __name__ == "__main__":
    unittest.main()
