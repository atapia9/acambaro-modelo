"""Pruebas de cargar_autorizadas.py, de la migracion 1 -> 2 (columna alias) y de alias.json.
Usan los registros ficticios de ejemplo-denue.json; no usan la red ni la base de la VM.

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
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)

import cargar_autorizadas as ca  # noqa: E402
import comun  # noqa: E402
import denue_sync  # noqa: E402
import publicar  # noqa: E402
from test_denue_sync import registros_validos  # noqa: E402

M = publicar.MARCA
CLEE = "EJ0000000000000002"   # persona fisica: el DENUE usa su nombre como nombre del negocio (como Nely)

FICHAS = {"fichas": [
    {
        "id_actual": "negocio-de-prueba",
        "origen": "denue",
        "denue_id": 900000002,
        "agregados": {"categoria": "esteticas-y-barberias", "giro": "Estética", "horario": "Lunes a sábado",
                      "descripcion": "Corte y peinado.", "whatsapp": "524170000009"},
        "campos_denue": {"nombre_comercial": "Estética de Prueba", "calle": "Calle Autorizada",
                         "num_exterior": "64-A", "telefono": "417 000 0009"},
        "campos_aprobados": ["nombre_comercial", "calle", "num_exterior", "telefono"],
        "autorizacion_medio": "whatsapp",
        "autorizacion_fecha": "2026-12-20",
    },
    {
        "id_actual": "propia-001",
        "origen": "propia",
        "agregados": {"categoria": "servicios-profesionales", "giro": "Consultoría", "whatsapp": "525600000001"},
        "campos_denue": {"nombre_comercial": "Propia de Prueba", "telefono": "560 000 0001",
                         "web": "https://example.com/"},
        "campos_aprobados": ["nombre_comercial", "telefono", "web"],
        "autorizacion_medio": None,
        "autorizacion_fecha": "2026-12-08",
    },
]}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="prueba-autorizadas-")
        self.db = os.path.join(self.tmp, "directorio.sqlite")
        self.publico = os.path.join(self.tmp, "publico")
        self.fichas = copy.deepcopy(FICHAS)
        self.env = {"DIRECTORIO_DB": self.db, "DIRECTORIO_FICHAS": os.path.join(self.tmp, "fichas.json")}
        self.crear_base()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def crear_base(self, version_1=False):
        """Base con la primera corrida del DENUE ya aplicada. version_1: como quedo antes de la migracion."""
        con = comun.conectar(self.db)
        if version_1:
            with open(comun.ESQUEMA, encoding="utf-8") as f:
                con.executescript(f.read())
        else:
            comun.crear_si_falta(con)
        sync_id = con.execute("INSERT INTO sync_log (inicio, fin, edicion_denue, estado, recibido) "
                              "VALUES ('2026-12-02T10:00:00Z', '2026-12-02T10:05:00Z', '11/2026', 'ok', 7)").lastrowid
        con.execute("BEGIN IMMEDIATE")
        denue_sync.aplicar(con, {"edicion": "11/2026"}, registros_validos(), sync_id, "2026-12-02T10:01:00Z")
        con.execute("COMMIT")
        con.close()

    def correr(self, simulacro=False, representantes=None):
        with open(self.env["DIRECTORIO_FICHAS"], "w", encoding="utf-8") as f:
            json.dump(self.fichas, f, ensure_ascii=False)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err):
            codigo = ca.correr(simulacro=simulacro, representantes=representantes, env=self.env, salida=out)
        self.salida = out.getvalue() + err.getvalue()
        return codigo

    def con(self):
        c = sqlite3.connect(self.db)
        c.row_factory = sqlite3.Row
        return c

    def ficha(self, clee):
        return self.con().execute("SELECT * FROM fichas WHERE clee = ?", (clee,)).fetchone()

    def foto(self):
        c = self.con()
        return ([tuple(r) for r in c.execute("SELECT * FROM fichas ORDER BY clee")],
                [tuple(r) for r in c.execute("SELECT * FROM revisiones ORDER BY id")],
                c.execute("PRAGMA user_version").fetchone()[0])


class Carga(Base):
    def test_ficha_denue(self):
        antes = self.con().execute("SELECT count(*) FROM fichas").fetchone()[0]
        self.assertEqual(self.correr(representantes=["negocio-de-prueba=Nombre Ficticio"]), ca.SALIDA_BIEN)
        f = self.ficha(CLEE)
        self.assertEqual(f["alias"], "negocio-de-prueba")
        self.assertEqual(f["nombre_comercial"], "Estética de Prueba")
        self.assertEqual(f["calle"], "Calle Autorizada")
        self.assertEqual(f["telefono"], "417 000 0009")
        self.assertEqual(f["whatsapp"], "524170000009")
        self.assertEqual(f["categoria"], "esteticas-y-barberias")
        self.assertEqual(f["estado_verificacion"], "verificado_por_acambaro")
        self.assertEqual(f["autorizacion_medio"], "whatsapp")
        self.assertEqual(f["autorizacion_fecha"], "2026-12-20")
        self.assertEqual(f["representante_nombre"], "Nombre Ficticio")
        self.assertEqual(set(json.loads(f["campos_modificados"])),
                         {"nombre_comercial", "calle", "num_exterior", "telefono"})
        self.assertEqual(set(json.loads(f["campos_aprobados"])),
                         {"nombre_comercial", "calle", "num_exterior", "telefono"})
        # Una sola alta: la propia. La del DENUE se actualizo, no se duplico.
        self.assertEqual(self.con().execute("SELECT count(*) FROM fichas").fetchone()[0], antes + 1)
        self.assertEqual(self.con().execute("SELECT count(*) FROM fichas WHERE denue_id = 900000002").fetchone()[0], 1)
        self.assertNotIn("Nombre Ficticio", self.salida)

    def test_valor_igual_al_denue_no_cuenta_como_modificado(self):
        self.fichas["fichas"][0]["campos_denue"]["calle"] = "EJEMPLO SEGUNDA"
        self.correr()
        self.assertNotIn("calle", json.loads(self.ficha(CLEE)["campos_modificados"]))

    def test_ficha_propia(self):
        self.correr()
        f = self.ficha("ACA-1")
        self.assertEqual(f["origen"], "propia")
        self.assertIsNone(f["denue_id"])
        self.assertEqual(f["alias"], "propia-001")
        self.assertEqual(f["nombre_comercial"], "Propia de Prueba")
        self.assertEqual(f["web"], "https://example.com/")
        self.assertIsNone(f["autorizacion_medio"])
        self.assertEqual(json.loads(f["campos_modificados"]), [])

    def test_propia_sigue_la_numeracion(self):
        c = self.con()
        c.execute("INSERT INTO fichas (clee, origen, nombre_comercial) VALUES ('ACA-7', 'propia', 'Otra')")
        c.commit()
        self.correr()
        self.assertEqual(self.ficha("ACA-8")["alias"], "propia-001")

    def test_propia_existente_se_actualiza(self):
        self.correr()
        self.fichas["fichas"][1]["agregados"]["giro"] = "Consultoría y capacitación"
        self.assertEqual(self.correr(), ca.SALIDA_BIEN)
        self.assertEqual(self.ficha("ACA-1")["giro"], "Consultoría y capacitación")
        self.assertIsNone(self.ficha("ACA-2"))

    def test_idempotente(self):
        self.correr(representantes=["negocio-de-prueba=Nombre Ficticio"])
        primera = self.foto()
        self.assertEqual(self.correr(representantes=["negocio-de-prueba=Nombre Ficticio"]), ca.SALIDA_BIEN)
        self.assertEqual(self.foto(), primera)
        self.assertEqual(self.salida.count("sin cambios"), 2)

    def test_quitar_un_aprobado_lo_revoca(self):
        self.correr()
        self.fichas["fichas"][0]["campos_aprobados"].remove("telefono")
        self.assertEqual(self.correr(), ca.SALIDA_BIEN)
        self.assertNotIn("telefono", json.loads(self.ficha(CLEE)["campos_aprobados"]))
        # Sigue protegido de la sincronizacion: el valor autorizado se cambio a mano.
        self.assertIn("telefono", json.loads(self.ficha(CLEE)["campos_modificados"]))

    def test_sin_representante_no_borra_el_guardado(self):
        self.correr(representantes=["negocio-de-prueba=Nombre Ficticio"])
        self.correr()
        self.assertEqual(self.ficha(CLEE)["representante_nombre"], "Nombre Ficticio")

    def test_denue_ausente_se_detiene_sin_crear_nada(self):
        self.fichas["fichas"][0]["denue_id"] = 999999999
        antes = self.foto()
        self.assertEqual(self.correr(), ca.SALIDA_DETENIDA)
        self.assertEqual(self.foto(), antes)   # tampoco se creo la propia
        self.assertIn("999999999", self.salida)

    def test_crea_respaldo(self):
        self.correr()
        self.assertTrue([a for a in os.listdir(self.tmp) if "-respaldo-" in a])


class Simulacro(Base):
    def test_no_escribe_y_no_muestra_telefonos(self):
        antes = self.foto()
        self.assertEqual(self.correr(simulacro=True, representantes=["negocio-de-prueba=Nombre Ficticio"]),
                         ca.SALIDA_BIEN)
        self.assertEqual(self.foto(), antes)
        self.assertIn("SIMULACRO", self.salida)
        self.assertIn("calle", self.salida)
        for completo in ("417 000 0009", "4170000009", "524170000009", "560 000 0001", "4170000000",
                         "Nombre Ficticio"):
            self.assertNotIn(completo, self.salida)
        self.assertIn("417" + M, self.salida)

    def test_no_migra_la_base_real(self):
        os.remove(self.db)
        self.crear_base(version_1=True)
        self.assertEqual(self.correr(simulacro=True), ca.SALIDA_BIEN)
        self.assertEqual(self.foto()[2], 1)


class Validacion(Base):
    def detenida(self):
        antes = self.foto()
        self.assertEqual(self.correr(), ca.SALIDA_DETENIDA)
        self.assertEqual(self.foto(), antes)

    def test_whatsapp_sin_52(self):
        self.fichas["fichas"][0]["agregados"]["whatsapp"] = "4170000009"
        self.detenida()

    def test_categoria_inexistente(self):
        self.fichas["fichas"][0]["agregados"]["categoria"] = "no-existe"
        self.detenida()

    def test_aprobado_que_no_es_sensible(self):
        self.fichas["fichas"][0]["campos_aprobados"].append("horario")
        self.detenida()

    def test_alias_con_caracteres_raros(self):
        self.fichas["fichas"][0]["id_actual"] = "../otra"
        self.detenida()

    def test_alias_en_uso_por_otra_ficha(self):
        c = self.con()
        c.execute("UPDATE fichas SET alias = 'negocio-de-prueba' WHERE clee = 'EJ0000000000000001'")
        c.commit()
        self.detenida()

    def test_medio_desconocido(self):
        self.fichas["fichas"][0]["autorizacion_medio"] = "chat"
        self.detenida()

    def test_representante_de_alias_desconocido(self):
        self.assertEqual(self.correr(representantes=["otro=Nombre"]), ca.SALIDA_DETENIDA)

    def test_el_json_del_repositorio_es_valido(self):
        with open(ca.FICHAS_POR_OMISION, encoding="utf-8") as f:
            fichas = ca.validar_fichas(json.load(f), ca.leer_categorias(ca.CATEGORIAS_POR_OMISION))
        self.assertEqual({f["id_actual"] for f in fichas}, {"estetica-de-nely", "sdda-001"})
        texto = json.dumps(fichas, ensure_ascii=False)
        self.assertNotIn("representante", texto)


class Sincronizacion(Base):
    def test_no_pisa_lo_protegido_y_manda_a_revision(self):
        self.correr()
        registros = registros_validos()
        registros[1].update(Nombre="OTRO NOMBRE DEL DENUE", Calle="CALLE DEL DENUE",
                            Telefono="4179999999", Estrato="6 a 10 personas")
        c = comun.conectar(self.db)
        sync_id = c.execute("INSERT INTO sync_log (inicio, edicion_denue, estado) "
                            "VALUES ('2027-05-20T10:00:00Z', '05/2027', 'en_curso')").lastrowid
        c.execute("BEGIN IMMEDIATE")
        conteo = denue_sync.aplicar(c, {"edicion": "05/2027"}, registros, sync_id, "2027-05-20T10:01:00Z")
        c.execute("COMMIT")
        c.close()
        f = self.ficha(CLEE)
        self.assertEqual(f["nombre_comercial"], "Estética de Prueba")
        self.assertEqual(f["calle"], "Calle Autorizada")
        self.assertEqual(f["telefono"], "417 000 0009")
        self.assertEqual(f["estrato"], "6 a 10 personas")      # no protegido: se actualiza
        self.assertEqual(f["whatsapp"], "524170000009")
        self.assertEqual(f["alias"], "negocio-de-prueba")
        revisiones = {r["campo"]: r["valor_denue"] for r in
                      self.con().execute("SELECT * FROM revisiones WHERE clee = ?", (CLEE,))}
        self.assertEqual(revisiones["nombre_comercial"], "OTRO NOMBRE DEL DENUE")
        self.assertEqual(revisiones["calle"], "CALLE DEL DENUE")
        self.assertEqual(revisiones["telefono"], "4179999999")
        self.assertGreaterEqual(conteo["a_revision"], 3)
        # La propia no es posible cierre aunque no venga en el DENUE.
        self.assertEqual(self.ficha("ACA-1")["estado_denue"], "presente")


    def test_la_propia_queda_fija_en_cada_sincronizacion(self):
        self.correr()
        antes = tuple(self.ficha("ACA-1"))
        for n, edicion in enumerate(("05/2027", "11/2027", "05/2028"), 1):
            registros = registros_validos()
            registros[0]["Estrato"] = "%d personas" % n        # otras fichas si cambian
            c = comun.conectar(self.db)
            sync_id = c.execute("INSERT INTO sync_log (inicio, edicion_denue, estado) VALUES (?, ?, 'en_curso')",
                                ("2027-0%d-20T10:00:00Z" % n, edicion)).lastrowid
            c.execute("BEGIN IMMEDIATE")
            denue_sync.aplicar(c, {"edicion": edicion}, registros, sync_id, "2027-0%d-20T10:01:00Z" % n)
            c.execute("COMMIT")
            c.close()
        self.assertEqual(tuple(self.ficha("ACA-1")), antes)   # ni un campo, ni la fecha de actualizacion
        self.assertEqual(self.con().execute("SELECT count(*) FROM revisiones WHERE clee = 'ACA-1'").fetchone()[0], 0)


class Publicacion(Base):
    def generar(self):
        con = comun.conectar(self.db)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                return publicar.generar(con, self.publico)
        finally:
            con.close()

    def leer(self, *ruta):
        with open(os.path.join(self.publico, "actual", *ruta), encoding="utf-8") as f:
            return json.load(f)

    def test_publica_completo_verificado_y_alias(self):
        self.correr()
        self.generar()
        f = self.leer("fichas", CLEE + ".json")
        self.assertEqual(f["nombre"], "Estética de Prueba")
        self.assertEqual(f["telefono"], "417 000 0009")
        self.assertEqual(f["direccion"]["calle"], "Calle Autorizada")
        self.assertEqual(f["direccion"]["num_exterior"], "64-A")
        self.assertEqual(f["whatsapp"], "524170000009")
        self.assertEqual(f["enmascarado"], [])
        self.assertEqual(f["verificacion"], "verificado_por_acambaro")
        self.assertNotIn(publicar.TEXTO_ENMASCARADO, f["avisos"])
        self.assertEqual(f["alias"], "negocio-de-prueba")
        self.assertIsNone(f["razon_social"])    # persona fisica, no aprobada: oculta del todo
        self.assertIn("nombre", f["fuente"]["actualizado_por_acambaro"])
        p = self.leer("fichas", "ACA-1.json")
        self.assertEqual(p["telefono"], "560 000 0001")
        self.assertEqual(p["web"], "https://example.com/")
        self.assertIsNone(p["fuente"])
        self.assertEqual(self.leer("alias.json"), {"negocio-de-prueba": CLEE, "propia-001": "ACA-1"})
        resumen = {n["id"]: n for n in self.leer("directorio.json")["negocios"]}
        self.assertTrue(resumen[CLEE]["verificada"])
        self.assertTrue(resumen["ACA-1"]["verificada"])
        self.assertNotIn("Nombre Ficticio", json.dumps(f, ensure_ascii=False))

    def test_aprobacion_revocada_vuelve_a_enmascarar(self):
        self.correr()
        self.fichas["fichas"][0]["campos_aprobados"].remove("telefono")
        self.correr()
        self.generar()
        f = self.leer("fichas", CLEE + ".json")
        self.assertEqual(f["telefono"], "417" + M)
        self.assertIn("telefono", f["enmascarado"])

    def test_ultimos_solo_autorizadas(self):
        self.correr()
        c = self.con()
        # Verificada pero con datos enmascarados: no autorizo la ficha completa.
        c.execute("UPDATE fichas SET estado_verificacion = 'reclamado_por_dueno', aprobacion_fecha = '2026-12-21' "
                  "WHERE clee = 'EJ0000000000000001'")
        c.commit()
        self.generar()
        resumen = {n["id"]: n for n in self.leer("directorio.json")["negocios"]}
        autorizadas = {k for k, n in resumen.items() if n["autorizada"]}
        self.assertEqual(autorizadas, {CLEE, "ACA-1"})
        self.assertEqual(resumen[CLEE]["fecha_autorizacion"], "2026-12-20")
        self.assertEqual(resumen["ACA-1"]["fecha_autorizacion"], "2026-12-08")
        self.assertIsNone(resumen["EJ0000000000000004"]["fecha_autorizacion"])
        texto = json.dumps(self.leer("directorio.json"), ensure_ascii=False)
        for interno in ("autorizacion_medio", "representante", "aprobacion_fecha"):
            self.assertNotIn(interno, texto)

    def test_posible_cierre_sale_de_ultimos(self):
        self.correr()
        c = self.con()
        c.execute("UPDATE fichas SET estado_denue = 'posible_cierre', ausencias = 1 WHERE clee = ?", (CLEE,))
        c.commit()
        self.generar()
        resumen = {n["id"]: n for n in self.leer("directorio.json")["negocios"]}
        self.assertFalse(resumen[CLEE]["autorizada"])

    def test_alias_de_ficha_dada_de_baja_no_se_publica(self):
        self.correr()
        c = self.con()
        c.execute("UPDATE fichas SET baja_solicitada = 1, fecha_baja = '2027-01-01' WHERE clee = ?", (CLEE,))
        c.commit()
        self.generar()
        self.assertEqual(self.leer("alias.json"), {"propia-001": "ACA-1"})

    def test_sin_alias_publica_un_mapa_vacio(self):
        self.generar()
        self.assertEqual(self.leer("alias.json"), {})


class Migracion(Base):
    def test_de_1_a_2_sin_perder_datos(self):
        os.remove(self.db)
        self.crear_base(version_1=True)
        c = self.con()
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 1)
        c.execute("UPDATE fichas SET giro = 'Dato previo' WHERE clee = ?", (CLEE,))
        c.commit()
        antes = [tuple(r) for r in c.execute("SELECT * FROM fichas ORDER BY clee")]
        c.close()

        con = comun.conectar(self.db)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(comun.migrar(con), 2)
            self.assertEqual(comun.migrar(con), 2)     # la segunda vez no hace nada
        con.close()

        c = self.con()
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 2)
        despues = [tuple(r) for r in c.execute("SELECT * FROM fichas ORDER BY clee")]
        self.assertEqual([r[:-1] for r in despues], antes)      # misma fila, alias al final
        self.assertTrue(all(r[-1] is None for r in despues))
        self.assertEqual(self.ficha(CLEE)["giro"], "Dato previo")
        c.execute("UPDATE fichas SET alias = 'uno' WHERE clee = 'EJ0000000000000001'")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE fichas SET alias = 'uno' WHERE clee = 'EJ0000000000000003'")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE fichas SET alias = 'con espacio' WHERE clee = 'EJ0000000000000003'")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE fichas SET alias = ? WHERE clee = 'EJ0000000000000003'", ("a" * 41,))

    def test_base_nueva_queda_en_la_ultima_version(self):
        self.assertEqual(self.foto()[2], comun.VERSION_ESQUEMA)

    def test_publicar_migra_una_base_vieja(self):
        os.remove(self.db)
        self.crear_base(version_1=True)
        con = comun.conectar(self.db)
        with contextlib.redirect_stderr(io.StringIO()):
            publicar.generar(con, self.publico)
        con.close()
        self.assertEqual(self.foto()[2], 2)

    def test_carga_real_migra_la_base(self):
        os.remove(self.db)
        self.crear_base(version_1=True)
        self.assertEqual(self.correr(), ca.SALIDA_BIEN)
        self.assertEqual(self.foto()[2], 2)
        self.assertEqual(self.ficha(CLEE)["alias"], "negocio-de-prueba")


if __name__ == "__main__":
    unittest.main()
