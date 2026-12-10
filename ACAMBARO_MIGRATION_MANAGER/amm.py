#!/usr/bin/env python3
"""ACAMBARO MIGRATION MANAGER. Desde la raiz del repositorio:

  python3 ACAMBARO_MIGRATION_MANAGER/amm.py diagnose
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py audit
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py backup   [--ejecutar] [--wxr ARCHIVO.xml] | --verificar [DIR]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py extract  [--respaldo DIR] [--simulacro]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py transform [--simulacro]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py migrate  [--ejecutar] [--destino preparacion|repo] [--confirmar] [--reanudar]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py validate [--base URL] [--sin-red]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py prelaunch [--fase antes|despues] [--base URL] [--con-qa]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py rollback [--solo-procedimiento]
  python3 ACAMBARO_MIGRATION_MANAGER/amm.py report

Simulacro por omision en backup y migrate (no escriben nada fuera de trabajo/resultados). Escribir en el
repositorio exige ademas --confirmar. Ningun comando cambia DNS, la VM, WordPress.com ni publica fichas.
Codigos de salida: 0 sin fallas, 1 con fallas, 2 error de configuracion o de uso.
"""

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from gestor import VERSION  # noqa: E402
from gestor import config as _config  # noqa: E402
from gestor.bitacora import Bitacora  # noqa: E402


def construir():
    p = argparse.ArgumentParser(prog="amm.py", description="Acambaro Migration Manager %s" % VERSION)
    p.add_argument("--config", help="archivo JSON de configuracion (o variable AMM_CONFIG)")
    p.add_argument("--silencioso", action="store_true", help="solo escribe en la bitacora")
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("diagnose", help="entorno, dependencias, conectividad, espacio y variables")
    sub.add_parser("audit", help="auditoria estatica del repositorio (seguridad, enlaces, SEO, datos)")
    b = sub.add_parser("backup", help="respaldo de WordPress.com (API, WXR, paginas, medios) con manifiesto")
    b.add_argument("--ejecutar", action="store_true", help="escribir el respaldo (sin esto: simulacro)")
    b.add_argument("--wxr", help="archivo WXR exportado de WordPress.com")
    b.add_argument("--verificar", nargs="?", const="ultimo", metavar="DIR",
                   help="solo verificar la integridad de un respaldo (el ultimo si no se indica)")
    x = sub.add_parser("extract", help="respaldo -> inventario estructurado")
    x.add_argument("--respaldo", metavar="DIR")
    x.add_argument("--simulacro", action="store_true")
    t = sub.add_parser("transform", help="inventario -> entradas, mapa de redirecciones y medios")
    t.add_argument("--simulacro", action="store_true")
    m = sub.add_parser("migrate", help="aplicar entradas al destino, incremental y reanudable")
    m.add_argument("--ejecutar", action="store_true", help="escribir (sin esto: simulacro)")
    m.add_argument("--destino", choices=("preparacion", "repo"), default="preparacion")
    m.add_argument("--confirmar", action="store_true", help="obligatorio para escribir en el repositorio")
    m.add_argument("--reanudar", action="store_true", help="continuar una corrida interrumpida")
    v = sub.add_parser("validate", help="comparar origen y destino y probar cada URL del mapa")
    v.add_argument("--base", help="sitio contra el que se prueban las URLs (por omision: sitio_nuevo)")
    v.add_argument("--sin-red", action="store_true")
    pl = sub.add_parser("prelaunch", help="DNS, SSL, encabezados, redirecciones, disponibilidad y humo")
    pl.add_argument("--fase", choices=("antes", "despues"), default="antes")
    pl.add_argument("--base")
    pl.add_argument("--con-qa", action="store_true", help="correr tambien scripts/qa-lanzamiento.sh")
    r = sub.add_parser("rollback", help="criterios, procedimiento y estado de la vuelta atras (no cambia nada)")
    r.add_argument("--solo-procedimiento", action="store_true")
    sub.add_parser("report", help="reporte Markdown con el ultimo resultado de cada comando")
    return p


def main(argv=None):
    args = construir().parse_args(argv)
    try:
        cfg = _config.cargar(args.config)
    except _config.ErrorConfig as e:
        print("ERROR %s" % e, file=sys.stderr)
        return 2
    bit = Bitacora(cfg, args.comando, silencioso=args.silencioso)
    c = args.comando
    if c == "diagnose":
        from gestor.lanzamiento import diagnosticar
        res = diagnosticar(cfg, bit)
    elif c == "audit":
        from gestor.lanzamiento import auditar
        res = auditar(cfg, bit)
    elif c == "backup":
        from gestor import respaldo
        if args.verificar:
            d = respaldo.ultimo(cfg) if args.verificar == "ultimo" else pathlib.Path(args.verificar)
            if not d:
                bit.falla("no hay respaldos")
            else:
                respaldo.verificar(d, bit)
            res = bit.cerrar({"respaldo": str(d) if d else None}, simulacro=None)
        else:
            res = respaldo.crear(cfg, bit, ejecutar=args.ejecutar, wxr=args.wxr)
    elif c == "extract":
        from gestor.extraccion import extraer
        res = extraer(cfg, bit, respaldo=args.respaldo, ejecutar=not args.simulacro)
    elif c == "transform":
        from gestor.transformacion import transformar
        res = transformar(cfg, bit, ejecutar=not args.simulacro)
    elif c == "migrate":
        from gestor.migracion import migrar
        res = migrar(cfg, bit, ejecutar=args.ejecutar, destino=args.destino, confirmar=args.confirmar,
                     reanudar=args.reanudar)
    elif c == "validate":
        from gestor.validacion import validar
        res = validar(cfg, bit, base=args.base, sin_red=args.sin_red)
    elif c == "prelaunch":
        from gestor.lanzamiento import prelanzamiento
        res = prelanzamiento(cfg, bit, fase=args.fase, base=args.base, con_qa=args.con_qa)
    elif c == "rollback":
        from gestor.reversion import revertir
        res = revertir(cfg, bit, verificar=not args.solo_procedimiento)
    else:
        from gestor.reporte import reportar
        res = reportar(cfg, bit)
    return 1 if res["fallas"] else 0


if __name__ == "__main__":
    sys.exit(main())
