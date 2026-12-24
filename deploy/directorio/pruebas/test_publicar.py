"""Pruebas de publicar.py: reglas de publicacion, enmascarado y JSON publicos.
Usan los registros ficticios de ejemplo-denue.json.

Correr desde la raiz del repositorio:
  python3 -m unittest discover -s deploy/directorio/pruebas -v
"""

import contextlib
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)

import comun  # noqa: E402
import denue_sync  # noqa: E402
import publicar  # noqa: E402
from test_denue_sync import ApiFalsa, TOKEN, registros_validos  # noqa: E402

M = publicar.MARCA


class Enmascarar(unittest.TestCase):
    def test_tres_caracteres_y_marca(self):
        casos = {
            "4170000000": "417" + M,
            "417 000 0000": "417" + M,
            "ventas@example.com": "ven" + M,
            "www.example.com": "www" + M,
            "ÑANDÚ DE EJEMPLO": "ÑAN" + M,
            "A B CDEF": "A B C" + M,
            "TORNILLOS DE EJEMPLO SA DE CV": "TOR" + M,
        }
        for valor, esperado in casos.items():
            self.assertEqual(publicar.enmascarar(valor), esperado, valor)

    def test_cortos_se_enmascaran_completos(self):
        for valor in ("7", "12", "305", "S/N", " 12 "):
            self.assertEqual(publicar.enmascarar(valor), M, valor)

    def test_vacios(self):
        self.assertIsNone(publicar.enmascarar(None))
        self.assertIsNone(publicar.enmascarar("   "))

    def test_largo_fijo(self):
        self.assertEqual(len(publicar.enmascarar("ABCD")), len(publicar.enmascarar("ABCDEFGHIJKLMNOPQRSTUVWXYZ")))

    def test_acentos_descompuestos_cuentan_como_una_letra(self):
        nfd = unicodedata.normalize("NFD", "ÑÚÉXYZ")
        self.assertEqual(publicar.enmascarar(nfd), "ÑÚÉ" + M)


class Publicacion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="prueba-publicar-")
        self.publico = os.path.join(self.tmp, "publico")
        self.con = comun.conectar(os.path.join(self.tmp, "directorio.sqlite"))
        comun.crear_si_falta(self.con)
        comun.cargar_scian(self.con, comun.SCIAN_POR_OMISION)
        sync_id = self.con.execute(
            "INSERT INTO sync_log (inicio, fin, edicion_denue, estado) "
            "VALUES ('2026-12-02T10:00:00Z', '2026-12-02T10:05:00Z', '11/2026', 'ok')").lastrowid
        self.con.execute("BEGIN IMMEDIATE")
        denue_sync.aplicar(self.con, {"edicion": "11/2026"}, registros_validos(), sync_id, "2026-12-02T10:01:00Z")
        self.con.execute("COMMIT")

    def tearDown(self):
        self.con.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sql(self, consulta, *params):
        self.con.execute(consulta, params)

    def generar(self):
        with contextlib.redirect_stderr(io.StringIO()):
            return publicar.generar(self.con, self.publico)

    def ficha(self, clee):
        ruta = os.path.join(self.publico, "actual", "fichas", clee + ".json")
        if not os.path.exists(ruta):
            return None
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)

    def resumen(self):
        with open(os.path.join(self.publico, "actual", "directorio.json"), encoding="utf-8") as f:
            return json.load(f)

    def todo_lo_publicado(self):
        textos = []
        for raiz, _, archivos in os.walk(os.path.join(self.publico, "actual") + "/"):
            for a in archivos:
                with open(os.path.join(raiz, a), encoding="utf-8") as f:
                    textos.append(f.read())
        return "\n".join(textos)

    # --- Lo basico -----------------------------------------------------------------------------

    def test_publica_todas_y_el_resumen(self):
        self.assertEqual(self.generar(), 7)
        r = self.resumen()
        self.assertEqual(r["_meta"]["total"], 7)
        self.assertEqual(r["_meta"]["edicion_denue"], "11/2026")
        self.assertIn("no es un producto oficial del INEGI", r["_meta"]["fuente"])
        self.assertEqual({n["id"] for n in r["negocios"]}, {"EJ%016d" % i for i in range(1, 8)})

    def test_persona_moral(self):
        self.generar()
        f = self.ficha("EJ0000000000000001")
        self.assertEqual(f["nombre"], "FERRETERIA EL TORNILLO FICTICIO")
        self.assertEqual(f["razon_social"], "TOR" + M)
        self.assertEqual(f["telefono"], "417" + M)
        self.assertEqual(f["correo"], "ven" + M)
        self.assertEqual(f["web"], "www" + M)
        self.assertEqual(f["direccion"]["calle"], "EJE" + M)
        self.assertEqual(f["direccion"]["num_exterior"], M)
        self.assertEqual(f["direccion"]["colonia"], "COLONIA DE EJEMPLO")
        self.assertEqual(f["direccion"]["cp"], "38600")
        self.assertEqual(set(f["enmascarado"]),
                         {"razon_social", "telefono", "correo", "web", "calle", "num_exterior"})
        self.assertIn(publicar.TEXTO_ENMASCARADO, f["avisos"])

    def test_nombre_de_persona_se_enmascara_y_razon_social_no_sale(self):
        self.generar()
        f = self.ficha("EJ0000000000000002")
        self.assertEqual(f["nombre"], "PER" + M)
        self.assertIsNone(f["razon_social"])
        self.assertIn("nombre_comercial", f["enmascarado"])
        self.assertNotIn("PERSONA FICTICIA", self.todo_lo_publicado())

    def test_persona_fisica_con_nombre_comercial(self):
        self.generar()
        f = self.ficha("EJ0000000000000003")
        self.assertEqual(f["nombre"], "TORTILLERIA LA MAZORCA DE EJEMPLO")
        self.assertIsNone(f["razon_social"])
        self.assertEqual(f["direccion"]["num_interior"], M)

    def test_reconoce_nombre_y_apellido(self):
        si = [("SASTRERIA RAUL LOPEZ PEREZ", "", ""), ("Tienda Antonio González", "", ""), ("GUSTAVO GARCIA", "", ""),
              ("LOPEZ PEREZ JUAN", "", ""), ("TALLER SR. JUAN LOPEZ", "", ""), ("SEÑORA ROSA LUNA", "", ""),
              ("DRA. MA. TERESA DE LA CRUZ", "", ""),
              ("TALLER JOSE CHINCHILLA", "CHINCHILLA RARO JOSE", "")]
        no = [("ABARROTES EL SOL", "", ""), ("HILOS Y ESTAMBRES MARTIN", "", ""), ("TACOS LOPEZ", "LOPEZ RUIZ ANA", ""),
              ("FARMACIA SAN JOSE", "", ""), ("TEMPLO SAN JUAN DE LA CRUZ", "", ""), ("PANADERIA SAN MARTIN TORRES", "", ""),
              ("COLEGIO BENITO JUAREZ", "", ""), ("ESTETICA ROSA", "GARCIA ROSA", ""), ("", "", ""),
              ("CENTRO DE SALUD PEDRO LOPEZ", "", "Centros de atención del sector público"),
              ("BIBLIOTECA PUBLICA MUNICIPAL ALBERTO QUINTERO", "", ""), ("MUSEO JOSE CARDOSO", "", "")]
        for caso in si:
            self.assertTrue(publicar.comun.lleva_nombre_de_persona(*caso), caso)
        for caso in no:
            self.assertFalse(publicar.comun.lleva_nombre_de_persona(*caso), caso)
        self.assertFalse(publicar.comun.lleva_nombre_de_persona(None, None, None))

    def test_nombre_con_persona_sale_enmascarado_y_se_puede_aprobar(self):
        self.sql("UPDATE fichas SET nombre_comercial = 'SASTRERIA RAUL LOPEZ' WHERE clee = 'EJ0000000000000003'")
        self.generar()
        f = self.ficha("EJ0000000000000003")
        self.assertEqual(f["nombre"], "SAS" + M)
        self.assertIn("nombre_comercial", f["enmascarado"])
        self.assertNotIn("RAUL LOPEZ", self.todo_lo_publicado())
        self.sql("UPDATE fichas SET campos_aprobados = '[\"nombre_comercial\"]' WHERE clee = 'EJ0000000000000003'")
        self.generar()
        self.assertEqual(self.ficha("EJ0000000000000003")["nombre"], "SASTRERIA RAUL LOPEZ")

    def test_sin_datos_de_contacto(self):
        self.generar()
        f = self.ficha("EJ0000000000000004")
        self.assertIsNone(f["telefono"])
        self.assertNotIn("telefono", f["enmascarado"])
        self.assertEqual(f["direccion"]["calle"], "ÑAN" + M)

    def test_sin_coordenadas(self):
        self.generar()
        f = self.ficha("EJ0000000000000001")
        self.assertIsNone(f["ubicacion"])
        texto = self.todo_lo_publicado()
        for clave in ('"lat"', '"lon"', '"Latitud"', '"Longitud"'):
            self.assertNotIn(clave, texto)

    # --- Boton de ficha en Google -----------------------------------------------------------------

    def test_sin_verificar_no_lleva_denue_id(self):
        self.generar()
        for clee in ("EJ%016d" % i for i in range(1, 8)):
            self.assertIsNone(self.ficha(clee)["denue_id"], clee)
        self.assertNotIn('"denue_id": 9', self.todo_lo_publicado())

    def test_apagado_ni_reclamada_ni_verificada_lleva_denue_id(self):
        # Mientras el asistente no valide al titular (ficha-google-acambaro#1), nadie lo lleva.
        self.assertFalse(publicar.FICHA_GOOGLE_HABILITADA)
        self.sql("UPDATE fichas SET estado_verificacion = 'reclamado_por_dueno' WHERE clee = 'EJ0000000000000001'")
        self.sql("UPDATE fichas SET estado_verificacion = 'verificado_por_acambaro' WHERE clee = 'EJ0000000000000003'")
        self.generar()
        for clee in ("EJ%016d" % i for i in range(1, 8)):
            self.assertIsNone(self.ficha(clee)["denue_id"], clee)
        self.assertNotIn('"denue_id": 9', self.todo_lo_publicado())

    @mock.patch.object(publicar, "FICHA_GOOGLE_HABILITADA", True)
    def test_encendido_reclamada_o_verificada_lleva_denue_id(self):
        self.sql("UPDATE fichas SET estado_verificacion = 'reclamado_por_dueno' WHERE clee = 'EJ0000000000000001'")
        self.sql("UPDATE fichas SET estado_verificacion = 'verificado_por_acambaro' WHERE clee = 'EJ0000000000000003'")
        self.generar()
        for clee in ("EJ0000000000000001", "EJ0000000000000003"):
            esperado = self.con.execute("SELECT denue_id FROM fichas WHERE clee = ?", (clee,)).fetchone()[0]
            self.assertIsNotNone(esperado)
            self.assertEqual(self.ficha(clee)["denue_id"], esperado)
        self.assertIsNone(self.ficha("EJ0000000000000002")["denue_id"])
        # El resumen del directorio no lo lleva: solo la ficha.
        self.assertTrue(all("denue_id" not in n for n in self.resumen()["negocios"]))

    # --- Aprobacion ----------------------------------------------------------------------------

    def test_dato_aprobado_sale_completo(self):
        self.sql("UPDATE fichas SET campos_aprobados = '[\"telefono\", \"calle\"]' WHERE clee = 'EJ0000000000000001'")
        self.generar()
        f = self.ficha("EJ0000000000000001")
        self.assertEqual(f["telefono"], "4170000000")
        self.assertEqual(f["direccion"]["calle"], "EJEMPLO PRIMERA")
        self.assertEqual(f["correo"], "ven" + M)
        self.assertNotIn("telefono", f["enmascarado"])

    def test_todo_aprobado_quita_el_aviso(self):
        self.sql("UPDATE fichas SET campos_aprobados = ? WHERE clee = 'EJ0000000000000001'",
                 json.dumps(list(publicar.SENSIBLES)))
        self.generar()
        f = self.ficha("EJ0000000000000001")
        self.assertEqual(f["enmascarado"], [])
        self.assertNotIn(publicar.TEXTO_ENMASCARADO, f["avisos"])

    def test_resumen_lleva_whatsapp_y_verificacion_para_los_destacados(self):
        self.sql("UPDATE fichas SET whatsapp = '524170000001', estado_verificacion = 'verificado_por_acambaro' "
                 "WHERE clee = 'EJ0000000000000001'")
        self.generar()
        por_id = {n["id"]: n for n in self.resumen()["negocios"]}
        self.assertEqual(por_id["EJ0000000000000001"]["whatsapp"], "524170000001")
        self.assertTrue(por_id["EJ0000000000000001"]["verificada"])
        self.assertIsNone(por_id["EJ0000000000000003"]["whatsapp"])
        self.assertFalse(por_id["EJ0000000000000003"]["verificada"])

    # --- Baja, cierre, fuente -------------------------------------------------------------------

    def test_baja_no_se_publica(self):
        self.generar()
        self.assertIsNotNone(self.ficha("EJ0000000000000003"))
        self.sql("UPDATE fichas SET baja_solicitada = 1, fecha_baja = '2026-12-02' WHERE clee = 'EJ0000000000000003'")
        self.assertEqual(self.generar(), 6)
        self.assertIsNone(self.ficha("EJ0000000000000003"))
        self.assertNotIn("EJ0000000000000003", [n["id"] for n in self.resumen()["negocios"]])
        self.assertNotIn("MAZORCA", self.todo_lo_publicado())

    def test_posible_cierre(self):
        self.sql("UPDATE fichas SET estado_denue = 'posible_cierre', ausencias = 1 WHERE clee = 'EJ0000000000000007'")
        self.generar()
        f = self.ficha("EJ0000000000000007")
        self.assertTrue(f["posible_cierre"])
        self.assertIn(publicar.TEXTO_POSIBLE_CIERRE, f["avisos"])
        self.sql("UPDATE fichas SET ausencias = 2 WHERE clee = 'EJ0000000000000007'")
        self.generar()
        self.assertIsNone(self.ficha("EJ0000000000000007"))

    def test_fuente_fechas_y_cambios(self):
        self.sql("UPDATE fichas SET campos_modificados = '[\"calle\", \"telefono\", \"lat\", \"lon\"]' "
                 "WHERE clee = 'EJ0000000000000001'")
        self.generar()
        fuente = self.ficha("EJ0000000000000001")["fuente"]
        self.assertEqual(fuente["texto"], "Fuente: INEGI, Directorio Estadístico Nacional de Unidades Económicas "
                                          "(DENUE), edición 11/2026.")
        self.assertEqual(fuente["fecha_extraccion"], "2026-12-02")
        self.assertEqual(fuente["ultima_sincronizacion"], "2026-12-02")
        self.assertEqual(fuente["actualizado_por_acambaro"], ["calle", "teléfono", "ubicación"])

    def test_alta_propia_sin_leyenda_del_inegi(self):
        self.sql("INSERT INTO fichas (clee, origen, nombre_comercial, telefono, campos_aprobados) "
                 "VALUES ('ACA-1', 'propia', 'Alta propia de ejemplo', '4170000000', '[\"telefono\"]')")
        self.generar()
        f = self.ficha("ACA-1")
        self.assertIsNone(f["fuente"])
        self.assertEqual(f["telefono"], "4170000000")

    # --- Lo que nunca debe salir --------------------------------------------------------------

    def test_ningun_dato_sensible_sin_aprobar_sale_completo(self):
        """Recorre TODOS los JSON generados y busca el valor completo de cada dato sensible
        no aprobado. Valores de menos de 5 caracteres se omiten (pueden coincidir con otro texto)."""
        self.sql("UPDATE fichas SET representante_nombre = 'REPRESENTANTE FICTICIO', representante_cargo = 'Cargo X', "
                 "token_hash = ? WHERE clee = 'EJ0000000000000005'", "ab" * 32)
        self.generar()
        texto = self.todo_lo_publicado()
        revisados = 0
        for f in self.con.execute("SELECT * FROM fichas"):
            for campo in publicar.SENSIBLES:
                valor = f[campo]
                if not valor or len(valor) < 5:
                    continue
                if campo == "nombre_comercial" and not publicar.nombre_parece_de_persona(f):
                    continue  # el nombre comercial es publico (rev. 1)
                self.assertNotIn(valor, texto, "%s de %s salio completo" % (campo, f["clee"]))
                revisados += 1
        self.assertGreater(revisados, 15)
        for prohibido in ("REPRESENTANTE FICTICIO", "Cargo X", "ab" * 32, "Correo_e", "Razon_social", TOKEN):
            self.assertNotIn(prohibido, texto)

    # --- Escritura ----------------------------------------------------------------------------

    def test_cambio_de_golpe_y_versiones(self):
        for _ in range(3):
            self.generar()
        versiones = [d for d in os.listdir(self.publico) if d.startswith("v-")]
        self.assertEqual(len(versiones), publicar.VERSIONES_A_CONSERVAR)
        self.assertTrue(os.path.islink(os.path.join(self.publico, "actual")))
        self.assertIn(os.readlink(os.path.join(self.publico, "actual")), versiones)

    def test_permisos_legibles_por_caddy(self):
        self.generar()
        ruta = os.path.join(self.publico, "actual", "directorio.json")
        self.assertEqual(stat.S_IMODE(os.stat(ruta).st_mode), 0o644)

    def test_clee_raro_no_se_usa_como_ruta(self):
        self.sql("INSERT INTO fichas (clee, origen, nombre_comercial) VALUES ('../fuera', 'propia', 'x')")
        with self.assertRaises(ValueError):
            self.generar()
        self.assertFalse(os.path.exists(os.path.join(self.publico, "fuera.json")))


class SincronizacionPublica(unittest.TestCase):
    """La sincronizacion termina regenerando los JSON."""

    def test_sync_publica_al_terminar(self):
        tmp = tempfile.mkdtemp(prefix="prueba-sync-publica-")
        api = ApiFalsa()
        try:
            env = {"INEGI_TOKEN": TOKEN, "DENUE_MUNICIPIO": "002", "EDICION_DENUE": "11/2026",
                   "DENUE_LOTE": "10", "DENUE_PAUSA_S": "0", "DENUE_REINTENTOS_S": "0",
                   "DIRECTORIO_DB": os.path.join(tmp, "d.sqlite"), "DENUE_URL_BASE": api.url,
                   "DIRECTORIO_PUBLICO": os.path.join(tmp, "publico")}
            with mock.patch.object(comun, "enviar_correo"), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(denue_sync.correr(env=env), denue_sync.SALIDA_BIEN)
            with open(os.path.join(tmp, "publico", "actual", "directorio.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["_meta"]["total"], 7)
        finally:
            api.cerrar()
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
