"""Reescribe el <head> SEO de las paginas del sitio (idempotente: borra el bloque anterior)."""
import json, re, sys, pathlib

RAIZ = pathlib.Path(sys.argv[1])
BASE = "https://acambaro.com.mx"
OG_IMG = BASE + "/assets/img/og-acambaro.png"
INI, FIN = "  <!-- SEO: inicio (generado por scripts/seo-cabeceras.py; ver docs/seo.md) -->", "  <!-- SEO: fin -->"

ORG = {
    "@type": "Organization", "@id": BASE + "/#organizacion",
    "name": "Acambaro.com.mx", "alternateName": ["acambaro.com.mx", "Directorio de Acámbaro"],
    "url": BASE + "/", "logo": BASE + "/assets/img/apple-touch-icon.png",
    "email": "ceo@acambaro.com.mx",
    "address": {"@type": "PostalAddress", "addressLocality": "Acámbaro", "addressRegion": "Guanajuato", "addressCountry": "MX"},
    "areaServed": {"@type": "City", "name": "Acámbaro, Guanajuato"},
    "sameAs": ["https://www.youtube.com/@AcambaroComMX", "https://www.facebook.com/acambaroguanajuatomexico/", "https://www.linkedin.com/company/acambaro-com-mx/", "https://www.instagram.com/acambarocommx/"],
}
ORG_REF = {"@id": BASE + "/#organizacion"}
SDDA = {
    "@type": "ProfessionalService", "@id": BASE + "/sdda/#sdda",
    "name": "SDDA — Servicios Digitales de Acámbaro", "alternateName": "SDDA",
    "url": BASE + "/sdda/", "image": OG_IMG, "parentOrganization": ORG_REF,
    "description": "Consultoría de administración y mercadotecnia para dueños de negocios de 5 a 50 personas.",
    "address": ORG["address"], "areaServed": ORG["areaServed"], "email": ORG["email"],
}
SDDA_REF = {"@id": BASE + "/sdda/#sdda"}

def migas(*pares):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (n, u) in enumerate(pares)]}

def oferta(nombre, precio, desc, extra=None):
    o = {"@type": "Offer", "price": str(precio), "priceCurrency": "MXN",
         "itemOffered": {"@type": "Service", "name": nombre, "description": desc, "provider": SDDA_REF}}
    if precio:
        o["priceSpecification"] = {"@type": "PriceSpecification", "price": precio, "priceCurrency": "MXN",
                                   "valueAddedTaxIncluded": False, **(extra or {})}
    return o

IVA_INCL = {"valueAddedTaxIncluded": True}

def preguntas(archivo):
    faq = json.loads((RAIZ / "data" / archivo).read_text())["faq"]
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]}

PAGINAS = {
    "index.html": dict(ruta="/", titulo="Directorio de negocios de Acámbaro, Guanajuato — acambaro.com.mx",
        desc="Encuentra negocios y servicios de Acámbaro, Guanajuato, por categoría. Anuncia tu negocio o pide un diagnóstico exprés gratuito de tu presencia en internet.",
        ld=[ORG, {"@type": "WebSite", "@id": BASE + "/#sitio", "name": "acambaro.com.mx", "url": BASE + "/",
                  "inLanguage": "es-MX", "publisher": ORG_REF}]),
    "anunciar.html": dict(ruta="/anunciar.html", titulo="Anunciar mi negocio en Acámbaro — acambaro.com.mx",
        desc="Da de alta tu negocio en el directorio de Acámbaro y conoce los espacios de anunciante: portada, categoría y ficha básica.",
        ld=[migas(("Inicio", "/"), ("Anunciar mi negocio", "/anunciar.html"))]),
    "aviso-de-privacidad.html": dict(ruta="/aviso-de-privacidad.html", titulo="Aviso de privacidad — acambaro.com.mx",
        desc="Qué datos recaba acambaro.com.mx, para qué los usa, cuánto tiempo los guarda y cómo ejercer tus derechos ARCO."),
    "acerca-del-directorio.html": dict(ruta="/acerca-del-directorio.html", titulo="Acerca del directorio — acambaro.com.mx",
        desc="De dónde vienen los datos del directorio de Acámbaro, por qué algunos están enmascarados y cómo el dueño de un negocio aprueba, corrige o da de baja su ficha.",
        ld=[migas(("Inicio", "/"), ("Acerca del directorio", "/acerca-del-directorio.html"))]),
    # Plantillas que se llenan con JavaScript y hoy solo muestran fichas de ejemplo: fuera del indice
    # hasta que haya fichas reales (ver docs/seo.md).
    "categoria.html": dict(ruta="/categoria.html", titulo="Categoría — Directorio de negocios de Acámbaro",
        desc="Negocios de Acámbaro, Guanajuato, por categoría.", robots="noindex, follow"),
    "negocio.html": dict(ruta="/negocio.html", titulo="Ficha de negocio — Directorio de negocios de Acámbaro",
        desc="Ficha de un negocio del directorio de Acámbaro, Guanajuato.", robots="noindex, follow"),
    "contacto/index.html": dict(ruta="/contacto/", titulo=None, desc=None,
        ld=[ORG, migas(("Inicio", "/"), ("Contacto", "/contacto/"))]),
    "preguntas-frecuentes/index.html": dict(ruta="/preguntas-frecuentes/", titulo=None, desc=None,
        ld=[migas(("Inicio", "/"), ("Preguntas frecuentes", "/preguntas-frecuentes/"))]),
    "diagnostico-expres/index.html": dict(ruta="/diagnostico-expres/", titulo=None, desc=None,
        ld=[{"@type": "Service", "name": "Diagnóstico exprés gratuito", "serviceType": "Diagnóstico de presencia digital",
             "description": "Revisión rápida y gratuita de cómo los clientes encuentran y perciben tu negocio en internet, con recomendaciones concretas: un resumen por correo y una llamada de 30 minutos.",
             "provider": ORG_REF, "areaServed": {"@type": "Country", "name": "México"},
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "MXN"}},
            migas(("Inicio", "/"), ("Diagnóstico exprés", "/diagnostico-expres/"))]),
    "diagnostico-expres/aviso-privacidad.html": dict(ruta="/diagnostico-expres/aviso-privacidad.html", titulo=None, desc=None,
        robots="noindex", sin_og=True),
    "sdda/index.html": dict(ruta="/sdda/", titulo="SDDA — consultoría de administración y mercadotecnia en Acámbaro",
        desc="SDDA trabaja con dueños de negocios de 5 a 50 personas en Acámbaro para ordenar la administración y la mercadotecnia. Primer paso: llamada de 30 minutos sin costo.",
        ld=[SDDA, migas(("Inicio", "/"), ("SDDA", "/sdda/"))]),
    "sdda/servicios.html": dict(ruta="/sdda/servicios.html", titulo="Servicios y precios de SDDA en Acámbaro",
        desc="Diagnóstico Exprés gratis, consultoría 1:1, Diagnóstico 360°, Mapa de Oportunidades, ponencias, capacitación, Impulso Digital, Taller, Sprint y Acompañamiento: qué entrega cada servicio de SDDA, cuánto dura y cuánto cuesta.",
        ld=[{"@type": "OfferCatalog", "name": "Servicios de SDDA", "provider": SDDA_REF, "itemListElement": [
                oferta("Diagnóstico Exprés", 0, "Conversación de 30 minutos para entender el negocio y decir qué conviene revisar primero."),
                oferta("Consultoría 1:1", 1200, "Sesión de 60 minutos sobre una pregunta concreta del negocio."),
                oferta("Diagnóstico Empresarial 360°", 2490, "Reporte con la evaluación del negocio, tres oportunidades con su fuente y un plan de una página."),
                oferta("Mapa de Oportunidades", 6900, "Documento con los puntos a atender en administración y mercadotecnia, por prioridad. 2 semanas."),
                oferta("Ponencia", 5990, "Charla presencial de 45 a 60 minutos sobre un tema acordado."),
                oferta("Capacitación Ejecutiva y Empresarial", 7490, "Sesión presencial de 3 horas con el equipo, hasta 10 personas."),
                oferta("Impulso Digital para PyMEs", 10990, "Estrategia de posicionamiento, calendario de acciones de 30 días y sesión de seguimiento."),
                oferta("Taller", 16900, "Sesión de 6 horas con el equipo, hasta 12 personas, sobre un tema acordado."),
                oferta("Sprint", 29900, "Un problema concreto del Mapa resuelto y documentado en 4 semanas."),
                oferta("Acompañamiento", 14900, "Trabajo continuo sobre el plan del Mapa, con revisión cada quince días.",
                       {"unitText": "MONTH"})]},
            migas(("Inicio", "/"), ("SDDA", "/sdda/"), ("Servicios", "/sdda/servicios.html"))]),
    # sdda/diagnostico.html solo lleva a /diagnostico-expres/ (A4): sin bloque SEO.
    "sdda/aliados/index.html": dict(ruta="/sdda/aliados/", titulo="Aliados de SDDA | Herramientas que instalamos",
        desc="Herramientas de otras empresas que SDDA recomienda, instala y le enseña a usar. Usted paga la licencia al fabricante; nosotros lo dejamos funcionando.",
        ld=[migas(("Inicio", "/"), ("SDDA", "/sdda/"), ("Aliados", "/sdda/aliados/"))]),
    # Sin Product de Proton: sus productos no son de SDDA. Solo los paquetes de servicio de SDDA llevan
    # Offer, con IVA incluido (decisión de Armando, 26 dic 2026).
    "sdda/aliados/proton.html": dict(ruta="/sdda/aliados/proton.html", titulo="Proton con SDDA | Correo y contraseñas seguros",
        desc="Correo, contraseñas, archivos y conexión protegidos con Proton, instalados y explicados por SDDA en Acámbaro. Usted paga a Proton; nosotros se lo dejamos funcionando.",
        ld=[migas(("Inicio", "/"), ("SDDA", "/sdda/"), ("Aliados", "/sdda/aliados/"), ("Proton", "/sdda/aliados/proton.html")),
            {"@type": "OfferCatalog", "name": "Paquetes de SDDA con Proton", "provider": SDDA_REF, "itemListElement": [
                oferta("Arranque seguro", 2099, "Una persona y un producto de Proton: elegir el plan, instalar en celular y computadora, pasar contraseñas o correo y guía impresa.", IVA_INCL),
                oferta("Correo con el nombre de su negocio", 4199, "Dominio propio en Proton Mail, migración de correos y contactos, firma, alias, filtros y una hora de capacitación. Hasta 3 buzones.", IVA_INCL),
                oferta("Negocio bajo llave", 7699, "Plan de Proton para el equipo, correo, contraseñas compartidas, nube y VPN, capacitación por persona y revisión a los 30 días. Hasta 3 personas.", IVA_INCL)]},
            preguntas("proton.json")]),
    "citas/index.html": dict(ruta="/citas/", titulo=None, desc=None,
        ld=[SDDA, migas(("Inicio", "/"), ("SDDA", "/sdda/"), ("Agendar una cita", "/citas/"))]),
}

def esc(t):
    return t.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")

for rel, p in PAGINAS.items():
    f = RAIZ / rel; s = f.read_text()
    s = re.sub(r"\n" + re.escape(INI) + r".*?" + re.escape(FIN), "", s, flags=re.S)
    s = s.replace('<html lang="es">', '<html lang="es-MX">', 1)
    if p["titulo"]:
        s = re.sub(r"<title>.*?</title>", "<title>" + esc(p["titulo"]) + "</title>", s, count=1)
    if p["desc"]:
        s = re.sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="' + esc(p["desc"]) + '">', s, count=1)
    titulo = re.search(r"<title>(.*?)</title>", s).group(1)
    m = re.search(r'<meta name="description" content="([^"]*)">', s)
    desc = m.group(1) if m else ""
    url = BASE + p["ruta"]
    pre = "../" * rel.count("/")
    out = [INI, f'  <link rel="canonical" href="{url}">']
    robots = p.get("robots")
    if robots and robots.startswith("noindex"):
        s = re.sub(r'\s*<meta name="robots" content="[^"]*">', "", s)
        out.append(f'  <meta name="robots" content="{robots}">')
    else:
        out.append('  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">')
    if not p.get("sin_og"):
        out += [
            '  <meta property="og:type" content="website">',
            '  <meta property="og:locale" content="es_MX">',
            '  <meta property="og:site_name" content="acambaro.com.mx">',
            f'  <meta property="og:title" content="{titulo}">',
            f'  <meta property="og:description" content="{desc}">',
            f'  <meta property="og:url" content="{url}">',
            f'  <meta property="og:image" content="{OG_IMG}">',
            '  <meta property="og:image:width" content="1200">',
            '  <meta property="og:image:height" content="630">',
            '  <meta property="og:image:alt" content="acambaro.com.mx: directorio de negocios de Acámbaro, Guanajuato">',
            '  <meta name="twitter:card" content="summary_large_image">',
        ]
    out += ['  <meta name="theme-color" content="#123f5c">',
            f'  <link rel="apple-touch-icon" href="{pre}assets/img/apple-touch-icon.png">']
    if p.get("ld"):
        grafo = list(p["ld"])
        # Cada pagina se lee sola: incluir completo el nodo al que se hace referencia por @id.
        texto = json.dumps(grafo)
        if "#sdda" in texto and SDDA not in grafo: grafo.insert(0, SDDA)
        if "#organizacion" in json.dumps(grafo) and ORG not in grafo: grafo.insert(0, ORG)
        datos = {"@context": "https://schema.org", "@graph": grafo}
        js = json.dumps(datos, ensure_ascii=False, indent=1).replace("</", "<\\/")
        out.append('  <script type="application/ld+json">\n' + js + "\n  </script>")
    out.append(FIN)
    ancla = re.search(r'\n  <link rel="icon"[^\n]*', s)
    s = s[:ancla.end()] + "\n" + "\n".join(out) + s[ancla.end():]
    f.write_text(s)
    print("ok", rel)
