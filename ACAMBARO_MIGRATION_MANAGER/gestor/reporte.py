"""report: junta el ultimo resultado de cada comando en un reporte Markdown."""

import json

from . import bitacora as _b
from . import config as _config

ORDEN = ["diagnose", "audit", "backup", "extract", "transform", "migrate", "validate", "prelaunch", "rollback"]


def reportar(cfg, bit):
    d = _config.dir_trabajo(cfg) / "resultados"
    lineas = ["# Reporte del Migration Manager", "",
              "Generado: %s. Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por "
              "Armando Tapia." % _b.ahora().strftime("%Y-%m-%d %H:%M"), "",
              "| Comando | Fecha | Simulacro | OK | Avisos | Fallas |", "| :-- | :-- | :-: | --: | --: | --: |"]
    detalle = []
    for c in ORDEN:
        p = d / ("ultimo-%s.json" % c)
        if not p.is_file():
            lineas.append("| %s | no ejecutado | | | | |" % c)
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        lineas.append("| %s | %s | %s | %d | %d | %d |" % (c, r["fecha"][:16].replace("T", " "),
                      {True: "si", False: "no", None: "n/a"}[r.get("simulacro")], r["ok"], r["avisos"], r["fallas"]))
        malos = [i for i in r["items"] if i["estado"] in ("FALLA", "AVISO", "MANUAL")]
        if malos:
            detalle += ["", "## %s" % c, ""] + ["- **%s** %s" % (i["estado"], i["msg"]) for i in malos]
    total = sum(json.loads((d / ("ultimo-%s.json" % c)).read_text())["fallas"]
                for c in ORDEN if (d / ("ultimo-%s.json" % c)).is_file())
    texto = "\n".join(lineas + detalle + ["", "Fallas totales: %d" % total, ""])
    salida = _config.dir_trabajo(cfg) / ("reporte-%s.md" % _b.sello())
    _b.escribir_atomico(salida, texto)
    print(texto)
    bit.bien("reporte en %s" % salida)
    return bit.cerrar(simulacro=None)
