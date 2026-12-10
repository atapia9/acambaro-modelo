"""Bitacora (archivo + consola), resultados por comando y escritura atomica."""

import datetime
import json
import os
import pathlib
import tempfile

from . import config as _config

TZ = datetime.timezone(datetime.timedelta(hours=-6))  # Mexico centro


def ahora():
    return datetime.datetime.now(TZ)


def sello():
    return ahora().strftime("%Y%m%d-%H%M%S")


def enmascarar(texto):
    tok = _config.token()
    texto = str(texto)
    return texto.replace(tok, "***") if tok else texto


def escribir_atomico(ruta, contenido):
    """Escribe en un temporal y lo cambia de golpe: un corte a la mitad no deja el archivo roto."""
    ruta = pathlib.Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = contenido.encode("utf-8") if isinstance(contenido, str) else contenido
    fd, tmp = tempfile.mkstemp(dir=str(ruta.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
        os.replace(tmp, str(ruta))
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def escribir_json(ruta, obj):
    escribir_atomico(ruta, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


class Bitacora:
    """Registra cada paso con nivel. Cuenta fallas y avisos para el resumen y el codigo de salida."""

    def __init__(self, cfg, comando, silencioso=False):
        self.cfg = cfg
        self.comando = comando
        self.silencioso = silencioso
        self.fallas = 0
        self.avisos = 0
        self.ok = 0
        self.items = []
        d = _config.dir_trabajo(cfg) / "bitacora"
        d.mkdir(parents=True, exist_ok=True)
        self.archivo = d / ("amm-%s.log" % ahora().strftime("%Y%m%d"))

    def _linea(self, nivel, msg):
        msg = enmascarar(msg)
        linea = "%s [%s] %-6s %s" % (ahora().strftime("%Y-%m-%d %H:%M:%S"), self.comando, nivel, msg)
        with open(str(self.archivo), "a", encoding="utf-8") as f:
            f.write(linea + "\n")
        if not self.silencioso:
            print("%-6s %s" % (nivel, msg))

    def info(self, msg):
        self._linea("INFO", msg)

    def bien(self, msg, **datos):
        self.ok += 1
        self.items.append(dict(estado="OK", msg=enmascarar(msg), **datos))
        self._linea("OK", msg)

    def aviso(self, msg, **datos):
        self.avisos += 1
        self.items.append(dict(estado="AVISO", msg=enmascarar(msg), **datos))
        self._linea("AVISO", msg)

    def falla(self, msg, **datos):
        self.fallas += 1
        self.items.append(dict(estado="FALLA", msg=enmascarar(msg), **datos))
        self._linea("FALLA", msg)

    def manual(self, msg):
        self.items.append(dict(estado="MANUAL", msg=msg))
        self._linea("MANUAL", msg)

    def comprobar(self, condicion, msg_ok, msg_falla, aviso=False, **datos):
        if condicion:
            self.bien(msg_ok, **datos)
        elif aviso:
            self.aviso(msg_falla, **datos)
        else:
            self.falla(msg_falla, **datos)
        return condicion

    def cerrar(self, extra=None, simulacro=None):
        res = {
            "comando": self.comando,
            "fecha": ahora().isoformat(timespec="seconds"),
            "simulacro": simulacro,
            "ok": self.ok,
            "avisos": self.avisos,
            "fallas": self.fallas,
            "items": self.items,
        }
        if extra:
            res.update(extra)
        d = _config.dir_trabajo(self.cfg) / "resultados"
        escribir_json(d / ("%s-%s.json" % (self.comando, sello())), res)
        escribir_json(d / ("ultimo-%s.json" % self.comando), res)
        if not self.silencioso:
            print("\nResumen %s: %d OK, %d avisos, %d fallas%s" % (
                self.comando, self.ok, self.avisos, self.fallas,
                " (SIMULACRO: no se escribio nada fuera de trabajo/)" if simulacro else ""))
        return res
