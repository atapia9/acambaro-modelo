"""Modulo 5. Migracion: inserta o actualiza entradas en un destino, de forma incremental y reanudable.

Destinos:
  preparacion (por omision)  trabajo/preparacion/blog.json + trabajo/preparacion/medios/ (copia de data/blog.json)
  repo                       data/blog.json + assets/img/wp-* del repositorio. Exige --confirmar y
                             "migrar_entradas": true en la configuracion (decision D3 vigente: false).
Nunca despliega, nunca hace commit y nunca toca la VM: publicar sigue siendo push a main.

Idempotencia: cada entrada se reconoce por origen.wp_id; si su huella (sha256 del contenido de origen)
no cambio, no se toca. Reanudar: trabajo/estado-migracion.json guarda lo procesado despues de cada entrada.
"""

import json
import pathlib
import shutil

from . import bitacora as _b
from . import config as _config
from . import respaldo as _r


def _cargar(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def migrar(cfg, bit, ejecutar=False, destino="preparacion", confirmar=False, reanudar=False):
    trabajo = _config.dir_trabajo(cfg)
    origen = trabajo / "transformacion" / "entradas-blog.json"
    if not origen.is_file():
        bit.falla("no hay transformacion; correr primero: amm.py transform")
        return bit.cerrar(simulacro=not ejecutar)
    if destino == "repo":
        if not cfg["migrar_entradas"]:
            bit.falla("destino repo rechazado: la configuracion dice migrar_entradas=false (decision D3). "
                      "Cambiarla solo si se revoca D3")
            return bit.cerrar(simulacro=not ejecutar)
        if ejecutar and not confirmar:
            bit.falla("escribir en data/blog.json del repositorio exige --confirmar")
            return bit.cerrar(simulacro=not ejecutar)
        archivo = _config.RAIZ_REPO / "data" / "blog.json"
        dir_medios = _config.RAIZ_REPO / "assets" / "img"
    elif destino == "preparacion":
        archivo = trabajo / "preparacion" / "blog.json"
        dir_medios = trabajo / "preparacion" / "medios"
        if ejecutar and not archivo.is_file():
            archivo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(_config.RAIZ_REPO / "data" / "blog.json"), str(archivo))
    else:
        bit.falla("destino desconocido: %s" % destino)
        return bit.cerrar(simulacro=not ejecutar)

    base = archivo if archivo.is_file() else _config.RAIZ_REPO / "data" / "blog.json"
    blog = _cargar(base)
    nuevas = _cargar(origen)["entradas"]
    ruta_estado = trabajo / "estado-migracion.json"
    estado = _cargar(ruta_estado) if reanudar and ruta_estado.is_file() else {}
    if estado and estado.get("destino") != destino:
        bit.falla("el estado guardado es de otro destino (%s); correr sin --reanudar" % estado.get("destino"))
        return bit.cerrar(simulacro=not ejecutar)
    estado = estado or {"destino": destino, "inicio": _b.ahora().isoformat(timespec="seconds"),
                        "procesados": {}, "errores": []}
    estado["fin"] = None

    por_id = {(e.get("origen") or {}).get("wp_id"): i for i, e in enumerate(blog["entradas"]) if e.get("origen")}
    conteo = {"insertar": 0, "actualizar": 0, "sin_cambio": 0, "omitida_reanudar": 0, "error": 0}
    for e in nuevas:
        wid, huella = e["origen"]["wp_id"], e["origen"]["sha256"]
        if estado["procesados"].get(str(wid)) == huella:
            conteo["omitida_reanudar"] += 1
            continue
        try:
            limpia = {k: v for k, v in e.items() if k != "revisar"}
            if wid in por_id:
                actual = blog["entradas"][por_id[wid]]
                if actual.get("origen", {}).get("sha256") == huella:
                    conteo["sin_cambio"] += 1
                else:
                    blog["entradas"][por_id[wid]] = limpia
                    conteo["actualizar"] += 1
                    bit.info("%s %s" % ("actualizaria" if not ejecutar else "actualizada", e["slug"]))
            else:
                if any(x["slug"] == e["slug"] for x in blog["entradas"]):
                    raise ValueError("slug %s ocupado por otra entrada" % e["slug"])
                blog["entradas"].append(limpia)
                por_id[wid] = len(blog["entradas"]) - 1
                conteo["insertar"] += 1
                bit.info("%s %s" % ("insertaria" if not ejecutar else "insertada", e["slug"]))
            if ejecutar:
                _b.escribir_json(archivo, blog)
                estado["procesados"][str(wid)] = huella
                _b.escribir_json(ruta_estado, estado)
        except (KeyError, ValueError) as ex:
            conteo["error"] += 1
            estado["errores"].append({"wp_id": wid, "error": str(ex), "fecha": _b.ahora().isoformat()})
            bit.falla("entrada %s: %s" % (wid, ex))

    mapa_medios = trabajo / "transformacion" / "medios-mapa.json"
    resp = _r.ultimo(cfg)
    copiados = 0
    if mapa_medios.is_file() and resp:
        fuentes = {a["fuente"]: resp / a["ruta"] for a in _cargar(resp / "manifiesto.json")["archivos"]}
        for url, local in _cargar(mapa_medios).items():
            dest = dir_medios / pathlib.Path(local).name
            src = fuentes.get(url)
            if not src or not src.is_file():
                bit.aviso("medio sin respaldo: %s" % url)
                continue
            if dest.is_file() and _r.sha256(dest) == _r.sha256(src):
                continue
            copiados += 1
            if ejecutar:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(str(src), str(dest))
    if ejecutar:
        estado["fin"] = _b.ahora().isoformat(timespec="seconds")
        _b.escribir_json(ruta_estado, estado)
    bit.info("entradas: %s; medios %s: %d" % (", ".join("%s=%d" % kv for kv in conteo.items()),
                                              "copiados" if ejecutar else "por copiar", copiados))
    bit.comprobar(conteo["error"] == 0, "migracion a %s sin errores" % destino,
                  "migracion a %s con %d errores (ver %s)" % (destino, conteo["error"], ruta_estado))
    if ejecutar and destino == "repo":
        bit.manual("revisar el diff, correr python3 scripts/blog-generar.py y abrir un PR; nada se publico")
    return bit.cerrar({"destino": destino, "archivo": str(archivo), "conteo": conteo,
                       "medios": copiados}, simulacro=not ejecutar)
