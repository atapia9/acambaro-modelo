"""Pruebas del Migration Manager contra un servidor local que imita la API publica de WordPress.com,
el sitio actual y el sitio nuevo. No usan internet ni credenciales.

Desde la raiz del repositorio:
  python3 -m unittest discover -s ACAMBARO_MIGRATION_MANAGER/pruebas -v
"""

import contextlib
import copy
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

from gestor import config as C  # noqa: E402
from gestor import extraccion, migracion, respaldo, reversion, transformacion, validacion  # noqa: E402
from gestor.bitacora import Bitacora  # noqa: E402

WXR = AQUI / "fixtures" / "wxr-ejemplo.xml"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


class Servidor:
    """modo "wp": responde como WordPress.com. modo "nuevo": como el sitio nuevo (la VM)."""

    def __init__(self):
        self.modo = "wp"
        self.fallos = 0
        srv = self

        class M(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def enviar(self, codigo, cuerpo=b"", tipo="text/html", **enc):
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                for k, v in enc.items():
                    self.send_header(k.replace("_", "-"), v)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def do_GET(self):
                b = srv.base
                ruta = self.path.split("?")[0]
                if srv.fallos:
                    srv.fallos -= 1
                    return self.enviar(503)
                if ruta.startswith("/wp/v2/sites/acambaro.com.mx/"):
                    tipo = ruta.rsplit("/", 1)[-1]
                    if tipo == "media":
                        return self.enviar(401, b'{"code":"unauthorized"}', "application/json")
                    datos = srv.api(tipo)
                    return self.enviar(200, json.dumps(datos).encode(), "application/json", X_WP_TotalPages="1")
                if ruta == "/wp-content/uploads/2026/02/humand.png":
                    return self.enviar(200, PNG, "image/png")
                if ruta == "/sitemap.xml":
                    locs = "".join("<url><loc>%s%s</loc></url>" % (b, r) for r in
                                   ("/", "/2025/11/25/entrada-con-video/", "/contacto/", "/about/"))
                    return self.enviar(200, ("<urlset>%s</urlset>" % locs).encode(), "application/xml")
                if ruta == "/robots.txt":
                    return self.enviar(200, b"User-agent: *\n", "text/plain")
                if srv.modo == "nuevo" and not self.headers.get("Host", "").startswith("localhost"):
                    if ruta == "/about/":
                        return self.enviar(301, Location=b + "/sdda/")
                    if ruta.startswith("/20") or ruta.startswith("/category/") or ruta == "/feed/":
                        return self.enviar(302, Location=srv.origen + ruta)
                pag = ("<html><head><title>T %s</title><meta name=\"description\" content=\"D %s\">"
                       "<link rel=\"canonical\" href=\"%s%s\"></head><body>ok</body></html>" % (ruta, ruta, b, ruta))
                if ruta in ("/", "/contacto/", "/about/", "/sdda/", "/2025/11/25/entrada-con-video/",
                            "/2025/11/05/%e2%9c%88%ef%b8%8f-del-avion-a-acambaro/"):
                    return self.enviar(200, pag.encode())
                return self.enviar(404, b"no")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), M)
        puerto = self.httpd.server_address[1]
        self.base = "http://127.0.0.1:%d" % puerto
        self.origen = "http://localhost:%d" % puerto
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def api(self, tipo):
        b = self.base
        img = '<p><img src="%s/wp-content/uploads/2026/02/humand.png"></p>' % b
        if tipo == "posts":
            return [
                {"id": 88, "date": "2025-11-25T10:00:00", "modified": "2025-11-26T11:00:00",
                 "slug": "entrada-con-video", "status": "publish", "link": b + "/2025/11/25/entrada-con-video/",
                 "title": {"rendered": "Entrada con video"}, "content": {"rendered": "<p>Hola</p>\n\n" + img},
                 "excerpt": {"rendered": ""}, "categories": [3], "tags": [], "featured_media": 0},
                {"id": 83, "date": "2025-11-05T09:00:00", "modified": "2025-11-05T09:00:00",
                 "slug": "%e2%9c%88%ef%b8%8f-del-avion-a-acambaro", "status": "publish",
                 "link": b + "/2025/11/05/%e2%9c%88%ef%b8%8f-del-avion-a-acambaro/",
                 "title": {"rendered": "&#x2708; Del avi&oacute;n"}, "content": {"rendered": "<p>Texto</p>"},
                 "excerpt": {"rendered": "<p>Resumen</p>"}, "categories": [2], "tags": [], "featured_media": 0},
            ]
        if tipo == "pages":
            return [
                {"id": 40, "date": "2025-07-30T00:00:00", "modified": "2025-07-30T00:00:00", "slug": "contacto",
                 "status": "publish", "link": b + "/contacto/", "title": {"rendered": "Contacto"},
                 "content": {"rendered": "<p>Escribenos</p>"}, "excerpt": {"rendered": ""}, "parent": 0},
                {"id": 1, "date": "2025-07-30T00:00:00", "modified": "2025-07-30T00:00:00", "slug": "about",
                 "status": "publish", "link": b + "/about/", "title": {"rendered": "About"},
                 "content": {"rendered": "<p>Sobre</p>"}, "excerpt": {"rendered": ""}, "parent": 0},
            ]
        if tipo == "categories":
            return [{"id": 2, "slug": "noticias", "name": "Noticias", "parent": 0, "count": 1},
                    {"id": 3, "slug": "acambaro-com-mx", "name": "Acambaro", "parent": 0, "count": 1}]
        return []

    def cerrar(self):
        self.httpd.shutdown()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = Servidor()

    @classmethod
    def tearDownClass(cls):
        cls.srv.cerrar()

    def setUp(self):
        self.srv.modo = "wp"
        self.srv.fallos = 0
        self.tmp = tempfile.mkdtemp(prefix="amm-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        b = self.srv.base
        self.cfg = copy.deepcopy(C.POR_OMISION)
        self.cfg.update(sitio_actual=b, sitio_nuevo=b, wpcom_api=b + "/wp/v2/sites",
                        wpcom_origen_transicion=self.srv.origen, hosts_medios=["127.0.0.1"],
                        dir_trabajo=self.tmp, reintentos=2, pausa_reintento_s=0, tiempo_espera_s=5,
                        equivalencias={"/": "/", "/about/": "/sdda/", "/contacto/": "/contacto/"})
        self.assertEqual(C.validar(self.cfg, permitir_local=True), [])
        # data/blog.json de prueba (el del repositorio no se toca)
        self.repo = pathlib.Path(self.tmp) / "repo"
        (self.repo / "data").mkdir(parents=True)
        (self.repo / "data" / "blog.json").write_text(json.dumps(
            {"titulo": "Blog", "descripcion": "", "entradas": [
                {"slug": "existente", "titulo": "Ya estaba", "fecha": "2026-12-01", "resumen": "r", "cuerpo": ["<p>x</p>"]}]}))
        p = mock.patch.object(C, "RAIZ_REPO", self.repo)
        p.start()
        self.addCleanup(p.stop)

    def bit(self, comando="prueba"):
        return Bitacora(self.cfg, comando, silencioso=True)

    def respaldar(self, wxr=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return respaldo.crear(self.cfg, self.bit("backup"), ejecutar=True, wxr=wxr)

    def cadena(self, wxr=None):
        """backup -> extract -> transform."""
        r = self.respaldar(wxr)
        extraccion.extraer(self.cfg, self.bit("extract"))
        transformacion.transformar(self.cfg, self.bit("transform"))
        return r


class PruebasConfig(Base):
    def test_desconocida_y_url_invalida(self):
        mal = dict(self.cfg, sitio_nuevo="http://ejemplo.com", inventada=1)
        err = C.validar(mal)
        self.assertTrue(any("inventada" in e for e in err))
        self.assertTrue(any("sitio_nuevo" in e for e in err))

    def test_config_de_ejemplo_es_valida(self):
        cfg = C.cargar(str(AQUI.parent / "config.ejemplo.json"))
        self.assertFalse(cfg["migrar_entradas"])

    def test_accion_invalida(self):
        mal = dict(self.cfg, decisiones={"/x/": {"accion": "borrar"}})
        self.assertTrue(any("accion" in e for e in C.validar(mal, permitir_local=True)))

    def test_archivo_y_variables(self):
        f = pathlib.Path(self.tmp) / "c.json"
        f.write_text(json.dumps({"reintentos": 5}))
        with mock.patch.dict(os.environ, {"AMM_SITIO_NUEVO": "https://otro.acambaro.com.mx/"}):
            cfg = C.cargar(str(f))
        self.assertEqual(cfg["reintentos"], 5)
        self.assertEqual(cfg["sitio_nuevo"], "https://otro.acambaro.com.mx")

    def test_token_nunca_en_bitacora(self):
        tok = "TOKENsecreto-1234567890abcdef"
        with mock.patch.dict(os.environ, {"AMM_WPCOM_TOKEN": tok}):
            b = self.bit()
            b.info("usando " + tok)
            b.cerrar()
        todo = "".join(p.read_text() for p in pathlib.Path(self.tmp).rglob("*") if p.is_file())
        self.assertNotIn(tok, todo)


class PruebasRespaldo(Base):
    def test_simulacro_no_escribe_respaldo(self):
        with contextlib.redirect_stdout(io.StringIO()):
            res = respaldo.crear(self.cfg, self.bit("backup"), ejecutar=False)
        self.assertTrue(res["simulacro"])
        self.assertFalse((pathlib.Path(self.tmp) / "respaldos").exists())
        self.assertEqual(len(res["plan"]["medios"]), 1)

    def test_respaldo_completo_y_verificado(self):
        res = self.respaldar()
        d = pathlib.Path(res["respaldo"])
        man = json.loads((d / "manifiesto.json").read_text())
        rutas = {a["ruta"] for a in man["archivos"]}
        self.assertIn("api/posts.json", rutas)
        self.assertIn("sitio/sitemap.xml", rutas)
        self.assertTrue(any(r.startswith("medios/127.0.0.1/wp-content/uploads") for r in rutas))
        self.assertEqual(man["cuentas"]["posts"], 2)
        self.assertEqual(res["fallas"], 0)
        self.assertTrue(respaldo.verificar(d, self.bit()))

    def test_verificar_detecta_alteracion(self):
        d = pathlib.Path(self.respaldar()["respaldo"])
        (d / "api" / "posts.json").write_text("[]")
        self.assertFalse(respaldo.verificar(d, self.bit()))

    def test_verificar_detecta_manifiesto_alterado(self):
        d = pathlib.Path(self.respaldar()["respaldo"])
        man = json.loads((d / "manifiesto.json").read_text())
        man["archivos"] = man["archivos"][:1]
        (d / "manifiesto.json").write_text(json.dumps(man))
        self.assertFalse(respaldo.verificar(d, self.bit()))

    def test_reintenta_errores_del_servidor(self):
        self.srv.fallos = 1
        self.assertEqual(self.respaldar()["fallas"], 0)

    def test_wxr_con_entidades_se_rechaza(self):
        malo = pathlib.Path(self.tmp) / "malo.xml"
        malo.write_text('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss>wordpress.org/export</rss>')
        res = self.respaldar(str(malo))
        self.assertIsNone(res["respaldo"])
        self.assertEqual(res["fallas"], 1)

    def test_wxr_con_doctype_dentro_del_contenido_se_acepta(self):
        texto = WXR.read_text(encoding="utf-8")
        self.assertIn("<content:encoded><![CDATA[", texto)
        bueno = pathlib.Path(self.tmp) / "bueno.xml"
        bueno.write_text(texto.replace("<content:encoded><![CDATA[",
                                       '<content:encoded><![CDATA[<!DOCTYPE html><!ENTITY a "b">', 1), encoding="utf-8")
        respaldo.revisar_wxr(bueno)
        self.assertEqual(len(extraccion.desde_wxr(bueno)["elementos"]), 6)

    def test_wxr_con_doctype_real_se_rechaza(self):
        texto = WXR.read_text(encoding="utf-8")
        malo = pathlib.Path(self.tmp) / "doctype.xml"
        malo.write_text(texto.replace("<rss ", '<!DOCTYPE rss SYSTEM "file:///etc/passwd">\n<rss ', 1), encoding="utf-8")
        with self.assertRaises(ValueError):
            respaldo.revisar_wxr(malo)

    def test_wxr_cortado_se_rechaza(self):
        malo = pathlib.Path(self.tmp) / "cortado.xml"
        malo.write_bytes(WXR.read_bytes()[:-200])
        with self.assertRaises(ValueError):
            respaldo.revisar_wxr(malo)

    def test_no_descarga_de_dominios_ajenos(self):
        self.assertEqual(respaldo.urls_medios('<img src="https://malo.example/x.png">', self.cfg), [])


class PruebasExtraccion(Base):
    def test_wxr(self):
        inv = extraccion.desde_wxr(WXR)
        tipos = sorted(e["tipo"] + ":" + e["estado"] for e in inv["elementos"])
        self.assertEqual(tipos, ["attachment:inherit", "page:publish", "page:publish", "post:draft",
                                 "post:publish", "post:publish"])
        self.assertEqual(inv["comentarios"], 1)
        self.assertEqual(inv["autores"], 1)
        self.assertNotIn("@ejemplo.invalid", json.dumps(inv))  # sin datos personales
        e88 = [e for e in inv["elementos"] if e["wp_id"] == 88][0]
        self.assertEqual(e88["categorias"], ["acambaro-com-mx"])
        self.assertEqual(e88["etiquetas"], ["pymes"])
        self.assertEqual(e88["imagen_destacada"], 300)

    def test_extraer_desde_api_con_seo(self):
        self.respaldar()
        res = extraccion.extraer(self.cfg, self.bit())
        self.assertEqual(res["fallas"], 0)
        inv = extraccion.cargar_inventario(self.cfg)
        contacto = [e for e in inv["elementos"] if e["ruta"] == "/contacto/"][0]
        self.assertEqual(contacto["seo"]["description"], "D /contacto/")
        self.assertTrue(contacto["seo"]["canonical"].endswith("/contacto/"))

    def test_extraer_con_wxr_usa_wxr(self):
        self.respaldar(str(WXR))
        res = extraccion.extraer(self.cfg, self.bit())
        self.assertEqual(res["fuente"], "wxr")

    def test_no_extrae_de_respaldo_alterado(self):
        d = pathlib.Path(self.respaldar()["respaldo"])
        (d / "api" / "pages.json").write_text("[]")
        self.assertGreater(extraccion.extraer(self.cfg, self.bit())["fallas"], 0)
        self.assertIsNone(extraccion.cargar_inventario(self.cfg))


class PruebasTransformacion(Base):
    def test_slug_con_emoji(self):
        self.assertEqual(transformacion.normalizar_slug("%e2%9c%88%ef%b8%8f-del-avion-a-acambaro"),
                         "del-avion-a-acambaro")
        self.assertEqual(transformacion.normalizar_slug("Acámbaro 2027"), "acambaro-2027")

    def test_limpieza_del_cuerpo(self):
        inv = extraccion.desde_wxr(WXR)
        h = [e for e in inv["elementos"] if e["wp_id"] == 88][0]["contenido_html"]
        url = "https://jatapia99-tvcaz.wordpress.com/wp-content/uploads/2026/02/humand.png"
        bloques, motivos = transformacion.limpiar_cuerpo(h, {url: "assets/img/wp-humand.png"})
        todo = " ".join(bloques)
        self.assertNotIn("<script", todo)
        self.assertNotIn("<iframe", todo)
        self.assertNotIn("onclick", todo)
        self.assertNotIn('class="x"', todo)
        self.assertIn("../../assets/img/wp-humand.png", todo)
        self.assertIn("youtube.com/embed/abc123", todo)
        self.assertEqual(len(motivos), 3)

    def test_d3_entradas_quedan_en_wordpress(self):
        self.cadena()
        mapa = json.loads((pathlib.Path(self.tmp) / "transformacion" / "mapa-redirecciones.json").read_text())
        por = {f["ruta_origen"]: f for f in mapa}
        e = por["/2025/11/25/entrada-con-video/"]
        self.assertEqual((e["accion"], e["codigo"]), ("mantener-wp", 302))
        self.assertTrue(e["destino"].startswith(self.srv.origen))
        self.assertEqual((por["/about/"]["accion"], por["/about/"]["destino"]), ("transformar", "/sdda/"))
        self.assertEqual(por["/contacto/"]["codigo"], 200)
        self.assertIn("/feed/", por)
        self.assertIn("/category/noticias/", por)

    def test_c6_diagnostico_expres_va_a_su_pagina(self):
        ruta = "/2026/11/25/diagnostico-expres/"
        accion, destino, codigo, _ = transformacion.decidir({"ruta": ruta, "tipo": "post"}, copy.deepcopy(C.POR_OMISION))
        self.assertEqual((accion, destino, codigo), ("transformar", "/diagnostico-expres/", 301))
        caddy = (AQUI.parents[1] / "deploy" / "caddy" / "sitio.caddy").read_text(encoding="utf-8")
        self.assertIn("@diagnosticoViejo path /2026/11/25/diagnostico-expres ", caddy)

    def test_migrar_entradas_true_da_301_al_blog(self):
        self.cfg["migrar_entradas"] = True
        self.cadena()
        mapa = json.loads((pathlib.Path(self.tmp) / "transformacion" / "mapa-redirecciones.json").read_text())
        e = [f for f in mapa if f.get("wp_id") == 83][0]
        self.assertEqual((e["accion"], e["codigo"], e["destino"]), ("migrar", 301, "/blog/del-avion-a-acambaro/"))
        caddy = (pathlib.Path(self.tmp) / "transformacion" / "redirecciones-propuestas.caddy").read_text()
        self.assertIn("/blog/del-avion-a-acambaro/ 301", caddy)

    def test_choque_de_slug(self):
        blog = json.loads((self.repo / "data" / "blog.json").read_text())
        blog["entradas"][0]["slug"] = "entrada-con-video"
        (self.repo / "data" / "blog.json").write_text(json.dumps(blog))
        self.cadena()
        ent = json.loads((pathlib.Path(self.tmp) / "transformacion" / "entradas-blog.json").read_text())["entradas"]
        self.assertIn("entrada-con-video-wp", [e["slug"] for e in ent])


class PruebasMigracion(Base):
    def correr(self, **k):
        return migracion.migrar(self.cfg, self.bit("migrate"), **k)

    def test_simulacro_no_escribe(self):
        self.cadena()
        res = self.correr(ejecutar=False)
        self.assertEqual(res["conteo"]["insertar"], 2)
        self.assertFalse((pathlib.Path(self.tmp) / "preparacion").exists())

    def test_idempotente_e_incremental(self):
        self.cadena()
        r1 = self.correr(ejecutar=True)
        self.assertEqual(r1["conteo"]["insertar"], 2)
        self.assertEqual(r1["medios"], 1)
        r2 = self.correr(ejecutar=True)
        self.assertEqual((r2["conteo"]["insertar"], r2["conteo"]["sin_cambio"], r2["medios"]), (0, 2, 0))
        blog = json.loads((pathlib.Path(self.tmp) / "preparacion" / "blog.json").read_text())
        self.assertEqual(len(blog["entradas"]), 3)
        self.assertNotIn("revisar", json.dumps(blog))
        # el repositorio no se toco
        self.assertEqual(len(json.loads((self.repo / "data" / "blog.json").read_text())["entradas"]), 1)

    def test_reanudar_omite_lo_procesado(self):
        self.cadena()
        self.correr(ejecutar=True)
        r = self.correr(ejecutar=True, reanudar=True)
        self.assertEqual(r["conteo"]["omitida_reanudar"], 2)

    def test_repo_rechazado_por_d3(self):
        self.cadena()
        r = self.correr(ejecutar=True, destino="repo", confirmar=True)
        self.assertEqual(r["fallas"], 1)
        self.assertEqual(len(json.loads((self.repo / "data" / "blog.json").read_text())["entradas"]), 1)

    def test_repo_exige_confirmar(self):
        self.cfg["migrar_entradas"] = True
        self.cadena()
        self.assertEqual(self.correr(ejecutar=True, destino="repo")["fallas"], 1)
        r = self.correr(ejecutar=True, destino="repo", confirmar=True)
        self.assertEqual((r["fallas"], r["conteo"]["insertar"]), (0, 2))
        self.assertTrue((self.repo / "assets" / "img" / "wp-humand.png").is_file())


class PruebasValidacion(Base):
    def test_valida_contra_sitio_nuevo(self):
        self.cadena()
        self.srv.modo = "nuevo"
        res = validacion.validar(self.cfg, self.bit("validate"))
        dif = json.loads((pathlib.Path(self.tmp) / "validacion" / "diferencias.json").read_text())
        self.assertEqual(dif["urls"], [])
        self.assertEqual(res["fallas"], 0)

    def test_detecta_redireccion_faltante(self):
        self.cadena()
        self.srv.modo = "wp"  # /about/ responde 200 en vez de 301
        validacion.validar(self.cfg, self.bit("validate"))
        dif = json.loads((pathlib.Path(self.tmp) / "validacion" / "diferencias.json").read_text())
        self.assertIn("/about/", [d["ruta"] for d in dif["urls"]])


class PruebasReversion(Base):
    def test_procedimiento_sin_tocar_nada(self):
        res = reversion.revertir(self.cfg, self.bit("rollback"), verificar=False)
        self.assertEqual(res["fallas"], 0)
        self.assertTrue(any("WordPress.com" in i for i in reversion.PASOS))


if __name__ == "__main__":
    unittest.main()
