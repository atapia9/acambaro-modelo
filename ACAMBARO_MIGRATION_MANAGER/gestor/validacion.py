"""Modulo 6. Validacion: compara origen y destino y prueba cada URL del mapa contra un sitio.

Escribe trabajo/validacion/diferencias.json. No escribe nada mas.
"""

import json
import urllib.parse

from . import bitacora as _b
from . import config as _config
from . import extraccion as _x
from . import red
from . import respaldo as _r


def _ruta(u):
    return urllib.parse.urlsplit(u).path or "/"


def probar_url(fila, base, cfg, bit):
    """Compara la primera respuesta del sitio con lo que dice el mapa. Devuelve dict de diferencia o None."""
    if "*" in fila["ruta_origen"] or not fila.get("codigo"):
        return None
    ruta = urllib.parse.quote(urllib.parse.unquote(fila["ruta_origen"]), safe="/%")
    cadena, final = red.seguir(base + ruta, cfg, bitacora=bit)
    primero = cadena[0]
    esperado = fila["codigo"]
    obs = {"ruta": fila["ruta_origen"], "accion": fila["accion"], "esperado": esperado,
           "obtenido": primero.estado, "destino_obtenido": primero.destino, "saltos": len(cadena) - 1,
           "final": final.estado, "error": final.error}
    if esperado == 200:
        bien = primero.estado == 200
    elif fila["accion"] == "mantener-wp":
        bien = primero.estado in (301, 302) and (primero.destino or "").startswith(cfg["wpcom_origen_transicion"])
    else:
        bien = primero.estado == esperado and _ruta(primero.destino or "") == _ruta(fila["destino"]) \
            and final.estado == 200
    if bien and final.error:
        bien = False
    if bien:
        bit.bien("%s -> %s %s" % (fila["ruta_origen"], primero.estado, primero.destino or ""))
        return None
    bit.falla("%s: se esperaba %s (%s) y respondio %s %s, final %s %s" % (
        fila["ruta_origen"], esperado, fila["accion"], primero.estado, primero.destino or "",
        final.estado, final.error or ""))
    return obs


def validar(cfg, bit, base=None, sin_red=False):
    trabajo = _config.dir_trabajo(cfg)
    base = (base or cfg["sitio_nuevo"]).rstrip("/")
    dif = {"base": base, "cuentas": {}, "urls": [], "medios": [], "relaciones": []}

    resp = _r.ultimo(cfg)
    if resp:
        _r.verificar(resp, bit)
    else:
        bit.falla("no hay respaldo verificable")
    inv = _x.cargar_inventario(cfg)
    if not inv:
        bit.falla("no hay inventario (amm.py extract)")
        return bit.cerrar(simulacro=None)
    mp = trabajo / "transformacion" / "mapa-redirecciones.json"
    ent = trabajo / "transformacion" / "entradas-blog.json"
    if not mp.is_file() or not ent.is_file():
        bit.falla("no hay transformacion (amm.py transform)")
        return bit.cerrar(simulacro=None)
    mapa = json.loads(mp.read_text(encoding="utf-8"))
    entradas = json.loads(ent.read_text(encoding="utf-8"))["entradas"]

    publicados = [e for e in inv["elementos"] if e["tipo"] in ("post", "page") and e["estado"] == "publish"]
    posts = [e for e in publicados if e["tipo"] == "post"]
    con_fila = {f.get("wp_id") for f in mapa}
    faltan = [e["ruta"] for e in publicados if e["wp_id"] not in con_fila]
    dif["cuentas"] = {"publicados_origen": len(publicados), "entradas_origen": len(posts),
                      "filas_mapa": len(mapa), "entradas_transformadas": len(entradas)}
    bit.comprobar(not faltan, "cuentas: %d publicados en origen, todos con fila en el mapa" % len(publicados),
                  "elementos publicados sin fila en el mapa: %s" % faltan)
    bit.comprobar(len(entradas) == len(posts), "cuentas: %d entradas de origen = %d transformadas"
                  % (len(posts), len(entradas)), "cuentas: %d entradas de origen, %d transformadas"
                  % (len(posts), len(entradas)))

    for destino_nombre, archivo in (("preparacion", trabajo / "preparacion" / "blog.json"),
                                    ("repo", _config.RAIZ_REPO / "data" / "blog.json")):
        if not archivo.is_file():
            continue
        migradas = {(e.get("origen") or {}).get("wp_id") for e in
                    json.loads(archivo.read_text(encoding="utf-8"))["entradas"] if e.get("origen")}
        migradas.discard(None)
        dif["cuentas"]["en_" + destino_nombre] = len(migradas)
        if migradas:
            faltan_d = sorted({x["origen"]["wp_id"] for x in entradas} - migradas)
            bit.comprobar(not faltan_d, "destino %s: las %d entradas migradas estan" % (destino_nombre, len(migradas)),
                          "destino %s: faltan las entradas %s" % (destino_nombre, faltan_d))
        else:
            bit.info("destino %s: sin entradas migradas (D3: esperado mientras migrar_entradas=false)"
                     % destino_nombre)

    if resp:
        fuentes = {a["fuente"] for a in json.loads((resp / "manifiesto.json").read_text())["archivos"]}
        for e in inv["elementos"]:
            for m in e.get("medios", []):
                if m not in fuentes:
                    dif["medios"].append({"ruta": e["ruta"], "medio": m})
        bit.comprobar(not dif["medios"], "medios: todos los referidos estan respaldados",
                      "medios: %d referidos sin respaldo" % len(dif["medios"]))

    conocidas = {c["slug"] for c in inv["categorias"]}
    for e in inv["elementos"]:
        for c in e.get("categorias", []):
            if c not in conocidas:
                dif["relaciones"].append({"ruta": e["ruta"], "categoria": c})
    bit.comprobar(not dif["relaciones"], "relaciones: categorias consistentes",
                  "relaciones: %d categorias sin definicion" % len(dif["relaciones"]))

    if sin_red:
        bit.info("sin probar URLs (--sin-red)")
    else:
        bit.info("probando %d filas del mapa contra %s" % (len(mapa), base))
        for f in mapa:
            d = probar_url(f, base, cfg, bit)
            if d:
                dif["urls"].append(d)
    _b.escribir_json(trabajo / "validacion" / "diferencias.json", dif)
    bit.info("diferencias en trabajo/validacion/diferencias.json")
    return bit.cerrar({"cuentas": dif["cuentas"], "diferencias_url": len(dif["urls"])}, simulacro=None)
