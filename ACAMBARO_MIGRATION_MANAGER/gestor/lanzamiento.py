"""Modulos 1 y 7: diagnostico del entorno, auditoria estatica del repositorio y comprobaciones previas
al lanzamiento (DNS, certificados, encabezados, redirecciones, disponibilidad y humo). Solo lectura.
"""

import html as _html
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.parse

from . import config as _config
from . import red
from . import respaldo as _r

RAIZ = _config.RAIZ_REPO


# ---------------------------------------------------------------- utilidades
def _dig(tipo, nombre):
    if not shutil.which("dig"):
        if tipo == "A":
            try:
                return sorted(set(socket.gethostbyname_ex(nombre)[2]))
            except OSError:
                return []
        return None
    try:
        out = subprocess.run(["dig", "+short", "+time=5", "+tries=2", tipo, nombre, "@1.1.1.1"],
                             capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    return [x.strip().strip('"') for x in out.splitlines() if x.strip()]


def _git_ls(patron):
    out = subprocess.run(["git", "-C", str(RAIZ), "ls-files", patron], capture_output=True, text=True).stdout
    return [RAIZ / x for x in out.splitlines() if x]


# ---------------------------------------------------------------- Modulo 1: diagnose
def diagnosticar(cfg, bit):
    v = sys.version_info
    bit.comprobar(v >= (3, 8), "Python %d.%d.%d" % v[:3], "Python %d.%d: se requiere 3.8 o mas nuevo" % v[:2])
    for prog, necesario in (("git", True), ("dig", False), ("curl", False), ("bash", False)):
        bit.comprobar(bool(shutil.which(prog)), "%s disponible" % prog,
                      "%s no esta instalado%s" % (prog, "" if necesario else " (opcional: %s)" % {
                          "dig": "DNS de MX/TXT en prelaunch", "curl": "scripts/qa-lanzamiento.sh",
                          "bash": "scripts/qa-lanzamiento.sh"}[prog]), aviso=not necesario)
    bit.comprobar((RAIZ / ".git").exists(), "repositorio git en %s" % RAIZ, "no se encontro el repositorio")
    rama = subprocess.run(["git", "-C", str(RAIZ), "branch", "--show-current"], capture_output=True,
                          text=True).stdout.strip()
    bit.info("rama actual: %s" % (rama or "(desacoplada)"))
    for var, desc in _config.VARIABLES.items():
        bit.info("%s: %s (%s)" % (var, "definida" if os.environ.get(var) else "sin definir", desc))
    trabajo = _config.dir_trabajo(cfg)
    trabajo.mkdir(parents=True, exist_ok=True)
    prueba = trabajo / ".prueba-escritura"
    try:
        prueba.write_text("ok")
        prueba.unlink()
        bit.bien("carpeta de trabajo con permiso de escritura: %s" % trabajo)
    except OSError as e:
        bit.falla("no se puede escribir en %s: %s" % (trabajo, e))
    libre = shutil.disk_usage(str(trabajo)).free // (1024 * 1024)
    bit.comprobar(libre >= cfg["espacio_minimo_mb"], "espacio libre: %d MB" % libre,
                  "espacio libre insuficiente: %d MB (minimo %d)" % (libre, cfg["espacio_minimo_mb"]))
    ign = (RAIZ / ".gitignore").read_text() if (RAIZ / ".gitignore").is_file() else ""
    bit.comprobar("ACAMBARO_MIGRATION_MANAGER/trabajo/" in ign, ".gitignore excluye la carpeta de trabajo",
                  ".gitignore NO excluye ACAMBARO_MIGRATION_MANAGER/trabajo/ (el WXR trae datos personales)")
    red.contexto()
    bit.comprobar(red.ORIGEN_CA is not None, "certificados raiz para TLS: %s" % red.ORIGEN_CA,
                  "no hay certificados raiz: en macOS correr 'Install Certificates.command' de Python")
    for nombre, url in (("sitio actual", cfg["sitio_actual"] + "/"), ("sitio nuevo", cfg["sitio_nuevo"] + "/"),
                        ("API de WordPress.com", "%s/%s/posts?per_page=1" % (cfg["wpcom_api"], cfg["wpcom_sitio"])),
                        ("receptor de formularios", cfg["sitio_nuevo"] + "/api/salud")):
        r = red.obtener(url, cfg, bitacora=bit)
        bit.comprobar(r.estado == 200, "conectividad %s: 200 (%.1f s)" % (nombre, r.segundos),
                      "conectividad %s: %s %s" % (nombre, r.estado, r.error or ""))
    ips = _dig("A", cfg["dominio"])
    bit.info("DNS A %s: %s" % (cfg["dominio"], ips))
    resp = _r.ultimo(cfg)
    bit.comprobar(bool(resp), "hay respaldo: %s" % (resp.name if resp else ""),
                  "todavia no hay ningun respaldo (amm.py backup --ejecutar)", aviso=True)
    return bit.cerrar(simulacro=None)


# ---------------------------------------------------------------- audit (estatica, del repositorio)
def enlaces_rotos(paginas):
    rotos = []
    for p in paginas:
        s = p.read_text(encoding="utf-8")
        for m in re.finditer(r'(?:href|src)="([^"]+)"', s):
            u = _html.unescape(m.group(1))
            if u.startswith("https://acambaro.com.mx/"):
                u = "/" + u[len("https://acambaro.com.mx/"):]
            elif re.match(r"^(https?:|mailto:|tel:|#|data:|javascript:)", u):
                continue
            ruta = urllib.parse.unquote(urllib.parse.urlsplit(u).path)
            if not ruta:
                continue
            t = RAIZ / ruta.lstrip("/") if ruta.startswith("/") else (p.parent / ruta).resolve()
            if t.is_dir():
                t = t / "index.html"
            if not t.exists():
                rotos.append((str(p.relative_to(RAIZ)), u))
    return sorted(set(rotos))


def auditar(cfg, bit):
    paginas = _git_ls("*.html")
    bit.info("paginas HTML versionadas: %d" % len(paginas))
    sin_csp = [str(p.relative_to(RAIZ)) for p in paginas if "Content-Security-Policy" not in p.read_text()]
    bit.comprobar(not sin_csp, "CSP en todas las paginas", "paginas sin CSP: %s" % sin_csp)
    en_linea = [str(p.relative_to(RAIZ)) for p in paginas
                if re.search(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>", p.read_text())]
    bit.comprobar(not en_linea, "sin scripts en linea (la CSP no los permitiria)", "scripts en linea: %s" % en_linea)
    manejadores = [str(p.relative_to(RAIZ)) for p in paginas if re.search(r"<[^>]+\son[a-z]+\s*=", p.read_text())]
    bit.comprobar(not manejadores, "sin manejadores on* en el HTML", "manejadores on* en: %s" % manejadores)
    rotos = enlaces_rotos(paginas)
    bit.comprobar(not rotos, "enlaces internos: ninguno roto", "%d enlaces internos rotos: %s" % (len(rotos), rotos[:10]))

    sm = (RAIZ / "sitemap.xml").read_text()
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    ajenos = [u for u in locs if not u.startswith("https://acambaro.com.mx/")]
    bit.comprobar(not ajenos, "sitemap: %d URLs, todas de acambaro.com.mx" % len(locs), "sitemap con dominios ajenos: %s" % ajenos)
    en_sm = {u[len("https://acambaro.com.mx/"):] for u in locs}
    sin_archivo = [u for u in en_sm if not ((RAIZ / u).is_file() or (RAIZ / u / "index.html").is_file())]
    bit.comprobar(not sin_archivo, "sitemap: cada URL tiene su archivo", "sitemap apunta a archivos inexistentes: %s" % sin_archivo)
    indexables = []
    for p in paginas:
        t = p.read_text()
        rel = str(p.relative_to(RAIZ))
        if rel == "404.html" or re.search(r'name="robots" content="noindex', t):
            continue
        indexables.append(rel[:-len("index.html")] if rel.endswith("index.html") else rel)
    faltan = sorted(x for x in indexables if x not in en_sm)
    bit.comprobar(not faltan, "sitemap: todas las paginas indexables estan", "paginas indexables fuera del sitemap: %s" % faltan,
                  aviso=True)

    for j in _git_ls("data/*.json"):
        try:
            json.loads(j.read_text(encoding="utf-8"))
        except ValueError as e:
            bit.falla("%s no es JSON valido: %s" % (j.name, e))
    d = json.loads((RAIZ / "data" / "directorio.json").read_text(encoding="utf-8"))
    ficticios = [n.get("id") for n in d.get("negocios", []) if n.get("ficticio") or str(n.get("id", "")).startswith("ej-")]
    bit.comprobar(not ficticios, "directorio publicado: %d fichas, ninguna ficticia" % len(d.get("negocios", [])),
                  "fichas ficticias en data/directorio.json: %s" % ficticios)
    oblig = ("id", "nombre", "categoria", "fecha_alta")
    incompletas = [n.get("id") for n in d.get("negocios", []) if any(not n.get(k) for k in oblig)]
    bit.comprobar(not incompletas, "fichas con campos obligatorios completos", "fichas incompletas: %s" % incompletas)
    cat_json = json.loads((RAIZ / "data" / "categorias.json").read_text(encoding="utf-8"))
    cats = {c["id"] for c in (cat_json["categorias"] if isinstance(cat_json, dict) else cat_json)}
    sin_cat = [n["id"] for n in d.get("negocios", []) if n.get("categoria") not in cats]
    bit.comprobar(not sin_cat, "cada ficha apunta a una categoria existente", "fichas con categoria inexistente: %s" % sin_cat)

    patron = re.compile(r"(re_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY|"
                        r"ghp_[A-Za-z0-9]{36}|xox[bp]-[A-Za-z0-9-]{20,})")
    sospechosos = []
    for p in _git_ls("*"):
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".pyc") or not p.is_file():
            continue
        try:
            if patron.search(p.read_text(encoding="utf-8", errors="ignore")):
                sospechosos.append(str(p.relative_to(RAIZ)))
        except OSError:
            pass
    bit.comprobar(not sospechosos, "sin patrones de secretos en archivos versionados", "posibles secretos en: %s" % sospechosos)
    rastreados = [str(p.relative_to(RAIZ)) for p in _git_ls("*")
                  if re.search(r"(\.env$|\.sqlite$|\.db$|\.pem$|\.key$|\.jsonl$)", str(p))]
    bit.comprobar(not rastreados, "sin bases, llaves ni .env versionados", "archivos sensibles versionados: %s" % rastreados)

    wf = (RAIZ / ".github" / "workflows" / "deploy-piloto.yml").read_text()
    usos = re.findall(r"uses:\s*(\S+)", wf)
    sueltos = [u for u in usos if not re.search(r"@[0-9a-f]{40}$", u)]
    bit.comprobar(not sueltos, "acciones de GitHub fijadas por SHA", "acciones sin fijar: %s" % sueltos)
    bit.comprobar("refs/heads/main" in wf, "el workflow solo despliega desde main",
                  "el workflow puede desplegar otra rama con workflow_dispatch", aviso=True)
    dep = (RAIZ / "scripts" / "deploy-piloto.sh").read_text()
    lista = re.search(r"grep -E '([^']+)'", dep)
    bit.comprobar(bool(lista) and ".md" not in lista.group(1) and "ACAMBARO" not in lista.group(1),
                  "el despliegue usa lista blanca sin .md ni la herramienta de migracion",
                  "revisar la lista blanca de scripts/deploy-piloto.sh")
    caddy = (RAIZ / "deploy" / "caddy" / "sitio.caddy").read_text()
    for enc in ("Strict-Transport-Security", "Content-Security-Policy", "X-Content-Type-Options", "X-Frame-Options",
                "Referrer-Policy", "Permissions-Policy"):
        bit.comprobar(enc in caddy, "sitio.caddy declara %s" % enc, "sitio.caddy sin %s" % enc)
    bit.comprobar(re.search(r"@oculto path .*\*\.md", caddy) is not None, "Caddy responde 404 a .md, .sh, .py, .env",
                  "Caddy no bloquea archivos internos")
    return bit.cerrar(simulacro=None)


# ---------------------------------------------------------------- Modulo 7: prelaunch
def prelanzamiento(cfg, bit, fase="antes", base=None, con_qa=False):
    dom = cfg["dominio"]
    base = (base or (cfg["sitio_nuevo"] if fase == "antes" else "https://" + dom)).rstrip("/")
    bit.info("fase: %s del corte; sitio que se prueba: %s" % (fase, base))

    a = _dig("A", dom) or []
    if fase == "antes":
        bit.comprobar(set(a) <= set(cfg["ips_wordpress"]) and a, "DNS A %s -> WordPress %s (sin cambiar aun)" % (dom, a),
                      "DNS A %s -> %s (se esperaba WordPress)" % (dom, a), aviso=True)
    else:
        bit.comprobar(a == [cfg["ip_vm"]], "DNS A %s -> %s (la VM)" % (dom, a),
                      "DNS A %s -> %s (se esperaba solo %s)" % (dom, a, cfg["ip_vm"]))
    piloto = _dig("A", urllib.parse.urlsplit(cfg["sitio_nuevo"]).hostname) or []
    bit.comprobar(cfg["ip_vm"] in piloto, "DNS del piloto -> %s" % piloto, "DNS del piloto -> %s" % piloto)
    mx = _dig("MX", dom)
    if mx is None:
        bit.aviso("sin dig: no se comprobaron MX, SPF ni DMARC")
    else:
        bit.comprobar(any("protonmail" in x for x in mx), "MX en Proton (el correo no se toca)", "MX inesperado: %s" % mx)
        txt = _dig("TXT", dom) or []
        spf = [t for t in txt if "v=spf1" in t]
        bit.comprobar(len(spf) == 1, "un solo registro SPF", "SPF: %d registros" % len(spf))
        dmarc = " ".join(_dig("TXT", "_dmarc." + dom) or [])
        bit.comprobar(re.search(r"p=(quarantine|reject)", dmarc) is not None, "DMARC con politica", "DMARC sin politica estricta")

    hosts = [urllib.parse.urlsplit(cfg["sitio_nuevo"]).hostname, "sdda." + dom]
    if fase == "despues":
        hosts += [dom, "www." + dom]
    for h in hosts:
        vence, emisor = red.certificado(h, cfg)
        if vence is None:
            bit.falla("certificado de %s: %s" % (h, emisor))
            continue
        dias = int((vence - time.time()) // 86400)
        bit.comprobar(dias >= cfg["dias_minimos_certificado"], "certificado de %s: %d dias (%s)" % (h, dias, emisor),
                      "certificado de %s vence en %d dias" % (h, dias))

    r = red.obtener(base + "/", cfg, bitacora=bit)
    for enc in ("strict-transport-security", "content-security-policy", "x-content-type-options", "x-frame-options",
                "referrer-policy", "permissions-policy"):
        bit.comprobar(enc in r.encabezados, "encabezado %s" % enc, "falta el encabezado %s" % enc)
    noindex = "noindex" in r.encabezados.get("x-robots-tag", "")
    if "piloto" in base:
        bit.comprobar(noindex, "el piloto lleva noindex", "el piloto NO lleva noindex")
    else:
        bit.comprobar(not noindex, "produccion sin noindex", "PRODUCCION lleva noindex")

    lentas = []
    for ruta in cfg["urls_humo"]:
        r = red.obtener(base + ruta, cfg, bitacora=bit)
        if r.segundos > 2:
            lentas.append(ruta)
        bit.comprobar(r.estado == 200, "humo %s -> 200 (%.2f s)" % (ruta, r.segundos), "humo %s -> %s %s"
                      % (ruta, r.estado, r.error or ""))
    bit.comprobar(not lentas, "todas las pruebas de humo en menos de 2 s", "respuestas lentas (>2 s): %s" % lentas, aviso=True)
    for ruta in cfg["urls_prohibidas"]:
        r = red.obtener(base + ruta, cfg, bitacora=bit)
        bit.comprobar(r.estado == 404, "%s no se publica (404)" % ruta, "%s responde %s: debe ser 404" % (ruta, r.estado))

    if fase == "antes":
        esperado = ("302", cfg["sitio_nuevo"] + "/sdda/")
    else:
        esperado = ("301", "https://%s/sdda/" % dom)
        r = red.obtener("https://www.%s/x?y=1" % dom, cfg, bitacora=bit)
        bit.comprobar(r.estado == 301 and r.destino == "https://%s/x?y=1" % dom, "www -> 301 al dominio, conserva ruta",
                      "www respondio %s %s" % (r.estado, r.destino))
    r = red.obtener("https://sdda.%s/" % dom, cfg, bitacora=bit)
    bit.comprobar((str(r.estado), r.destino) == esperado, "atajo sdda -> %s %s" % esperado,
                  "atajo sdda -> %s %s (se esperaba %s %s)" % ((r.estado, r.destino) + esperado))

    # Paso 1 del corte: el subdominio de WordPress.com debe ser el principal (si no, bucle).
    r = red.obtener(cfg["wpcom_origen_transicion"] + "/contacto/", cfg, bitacora=bit)
    paso1 = r.estado == 200
    bit.comprobar(paso1, "WordPress.com ya sirve %s como dominio principal (paso 1 hecho)" % cfg["wpcom_origen_transicion"],
                  "WordPress.com aun redirige %s (%s): hacer el paso 1 ANTES de tocar el DNS, o habra bucle"
                  % (cfg["wpcom_origen_transicion"], r.estado), aviso=(fase == "antes"))
    cadena, final = red.seguir(base + "/2026/11/20/oferta-especial-conexion-emprendedora-unadm-2026/", cfg, bitacora=bit)
    bit.comprobar(final.estado == 200 and not final.error, "entrada de WordPress alcanzable desde %s (%d saltos)"
                  % (base, len(cadena) - 1), "entrada de WordPress: %s %s" % (final.estado, final.error or ""))

    if con_qa:
        qa = RAIZ / "scripts" / "qa-lanzamiento.sh"
        p = subprocess.run(["bash", str(qa), base], capture_output=True, text=True, timeout=900)
        fallas = re.search(r"Fallas: (\d+)", p.stdout)
        bit.comprobar(p.returncode == 0, "scripts/qa-lanzamiento.sh: 0 fallas",
                      "scripts/qa-lanzamiento.sh: %s fallas" % (fallas.group(1) if fallas else "?"))

    for m in ("revision legal del aviso de privacidad y decisiones D1, D2 y D5",
              "formularios probados de punta a punta con llegada del correo",
              "respaldo de WordPress hecho con --wxr y verificado (amm.py backup --verificar)",
              "vuelta atras ensayada (PLAN_ROLLBACK.md, seccion Ensayo)",
              "GA4 configurado (conservacion 14 meses, Signals apagado)",
              "congelamiento de cambios en main declarado"):
        bit.manual(m)
    res = bit.cerrar({"fase": fase, "base": base, "paso1_wordpress": paso1}, simulacro=None)
    go = res["fallas"] == 0
    print("\nCRITERIO AUTOMATICO: %s (%d fallas). Faltan los %d puntos MANUAL de CHECKLIST_PRELANZAMIENTO.md."
          % ("GO" if go else "NO-GO", res["fallas"], sum(1 for i in res["items"] if i["estado"] == "MANUAL")))
    return res
