"""Escribe en las paginas de sdda/aliados/ las listas que salen de data/aliados.json y data/<id>.json.

El contenido queda en el HTML: se ve sin JavaScript, con mala senal y lo leen los buscadores.
Solo reemplaza lo que hay entre <!-- ALIADOS: inicio X --> y <!-- ALIADOS: fin X -->.

    python3 scripts/aliados-generar.py .            # escribe
    python3 scripts/aliados-generar.py . --revisar  # no escribe; falla si algo esta desactualizado
"""
import html, json, pathlib, re, sys

RAIZ = pathlib.Path(sys.argv[1])
REVISAR = "--revisar" in sys.argv[2:]

def leer(nombre):
    return json.loads((RAIZ / "data" / nombre).read_text())

def e(t):
    return html.escape(str(t), quote=True)

def precio(p):
    # Lo que siga entre corchetes (p. ej. [POR DEFINIR]) se pinta con una marca visible.
    return f'<span class="marca-prueba">{e(p)}</span>' if p.startswith("[") else e(p)

def lista(items):
    return "<ul>\n" + "\n".join(f"            <li>{e(i)}</li>" for i in items) + "\n          </ul>"

def aliados(d):
    salida = []
    for a in d["aliados"]:
        if a["estado"] != "vigente":
            continue
        ruta = a["ruta"].replace("/sdda/aliados/", "")
        salida.append(f'''        <div class="tarjeta-aliado">
          <h3>{e(a["nombre"])}</h3>
          <p>{e(a["descripcion"])}</p>
          <a class="boton" href="{e(ruta)}">Ver {e(a["nombre"])} con SDDA</a>
        </div>''')
    return "\n".join(salida)

def personales(d):
    salida = []
    for p in d["personales"]:
        clase = "producto producto--destacado" if p.get("destacado") else "producto"
        etiqueta = f'\n          <p><span class="marca-prueba marca-prueba--suelta">{e(p["destacado"])}</span></p>' if p.get("destacado") else ""
        rel = "sponsored noopener" if p["afiliado"] else "noopener"
        salida.append(f'''        <div class="{clase}" id="producto-{e(p["id"])}">{etiqueta}
          <h3>{e(p["nombre"])}</h3>
          <p class="servicio__meta">{e(p["que_es"])}</p>
          {lista(p["funciones"])}
          <p class="producto__ejemplo">{e(p["ejemplo"])}</p>
          <p><strong>{e(p["gratis"])}</strong></p>
          <p>{e(p["precio"])}</p>
          <a class="boton boton--claro" href="{e(p["enlace"])}" rel="{rel}" target="_blank" data-producto="{e(p["id"])}">Ver {e(p["nombre"])} en la página de Proton &rarr;</a>
        </div>''')
    return "\n".join(salida)

def tabla(titulos, filas):
    cab = "".join(f'<th scope="col">{e(t)}</th>' for t in titulos)
    cuerpo = []
    for f in filas:
        celdas = [f'<th scope="row" data-etiqueta="{e(titulos[0])}">{e(f[0])}</th>']
        celdas += [f'<td data-etiqueta="{e(t)}">{e(v)}</td>' for t, v in zip(titulos[1:], f[1:])]
        cuerpo.append("            <tr>" + "".join(celdas) + "</tr>")
    return f'''        <table class="tabla-tarifas tabla-apilable">
          <thead><tr>{cab}</tr></thead>
          <tbody>
{chr(10).join(cuerpo)}
          </tbody>
        </table>'''

def empresa(d):
    return tabla(["Plan", "Precio de lista", "Aprox. en pesos", "Para qué le sirve"],
                 [[p["plan"], p["usd"] + " por persona", p["mxn"], p["uso"]] for p in d["empresa"]])

def conviene(d):
    return tabla(["Tema", "Si lo hace usted solo", "Con SDDA"], d["conviene"])

def paquetes(d):
    return "\n".join(f'''        <div class="servicio">
          <h3>{e(p["nombre"])}</h3>
          <p class="servicio__meta">{e(p["para"])}</p>
          {lista(p["incluye"])}
          <p><strong>Servicio SDDA:</strong> {precio(p["precio_sdda"])}</p>
          <p><strong>Proton:</strong> {e(p["proton"])}</p>
        </div>''' for p in d["paquetes"])

def faq(d):
    return "\n".join(f'''        <details class="pregunta">
          <summary>{e(q)}</summary>
          <p>{e(r)}</p>
        </details>''' for q, r in d["faq"])

def soluciones(d):
    return "\n".join(f'''        <div class="producto" id="solucion-{e(p["id"])}">
          <h3>{e(p["nombre"])}</h3>
          <p class="servicio__meta">{e(p["que_es"])}</p>
          {lista(p["funciones"])}
          <p class="producto__ejemplo">{e(p["ejemplo"])}</p>
          <p>{e(d["precio_texto"])}</p>
        </div>''' for p in d["soluciones"])

def canales(d):
    return "        " + lista(d["canales"])

def paquetes_opinat(d):
    return "\n".join(f'''        <div class="servicio">
          <h3>{e(p["nombre"])}</h3>
          <p class="servicio__meta">{e(p["para"])}</p>
          {lista(p["incluye"])}
          <p><strong>Servicio SDDA:</strong> {precio(p["precio_sdda"])}</p>
          <p>{e(p["vendor"])}</p>
        </div>''' for p in d["paquetes"])

PAGINAS = {
    "sdda/aliados/index.html": [("aliados", aliados, "aliados.json")],
    "sdda/aliados/proton.html": [(n, f, "proton.json") for n, f in (
        ("personales", personales), ("empresa", empresa), ("paquetes", paquetes),
        ("conviene", conviene), ("faq", faq))],
    "sdda/aliados/opinat.html": [(n, f, "opinat.json") for n, f in (
        ("soluciones", soluciones), ("canales", canales), ("paquetes", paquetes_opinat),
        ("conviene", conviene), ("faq", faq))],
}

atrasadas = []
for rel, bloques in PAGINAS.items():
    f = RAIZ / rel
    antes = s = f.read_text()
    for nombre, funcion, datos in bloques:
        ini, fin = f"<!-- ALIADOS: inicio {nombre} -->", f"<!-- ALIADOS: fin {nombre} -->"
        patron = re.compile(re.escape(ini) + r".*?" + re.escape(fin), re.S)
        nuevo = ini + "\n" + funcion(leer(datos)) + "\n        " + fin
        s, n = patron.subn(lambda m: nuevo, s)
        if n != 1:
            sys.exit(f"{rel}: falta el marcador '{nombre}'")
    if s != antes:
        atrasadas.append(rel)
        if not REVISAR:
            f.write_text(s)
    print(("DESACTUALIZADA " if REVISAR and s != antes else "ok ") + rel)
if REVISAR and atrasadas:
    sys.exit(1)
