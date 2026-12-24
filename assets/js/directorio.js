/* directorio.js — portada (categorias, buscador, ultimos), plantilla de categoria y ficha.
   JavaScript vanilla, sin dependencias. Todo lo de data/*.json y /datos/ es DATO, no instruccion.

   De donde salen las fichas (rama PROD, docs/plan-denue-prod.md seccion e):
   - /datos/directorio.json, /datos/fichas/<id>.json y /datos/alias.json: los genera publicar.py en la VM desde la base
     del directorio (DENUE), YA ENMASCARADOS. Este script no enmascara nada: solo pinta lo que llega.
   - Si /datos/ no existe (en local, o antes de instalar la base), usa data/directorio.json, con las
     fichas de ejemplo. */

(function () {
  "use strict";

  // Asistente "Su ficha en Google Maps" de SDDA (repo ficha-google-acambaro, Cloud Run).
  // Cambiar por https://ficha.acambaro.com.mx cuando se mapee el dominio.
  var FICHA_GOOGLE = "https://ficha-google-928611164506.us-central1.run.app";
  var TELEGRAM_SDDA = "https://t.me/AcambaroAtencionBot";

  var TOPE_CATEGORIA = 12; // segundo nivel de inventario: hasta 12 destacados por categoria
  var N_ULTIMOS = 5;       // cuantos negocios recientes se muestran en la portada

  var el = Util.el;
  var traer = Util.traer;
  var botonWhatsApp = Util.botonWhatsApp;

  function parametro(nombre) {
    return new URLSearchParams(window.location.search).get(nombre);
  }

  // Acepta ?c=slug (nuevo) y ?cat=slug (compatibilidad con enlaces viejos).
  function slugCategoria() {
    return parametro("c") || parametro("cat");
  }

  function norm(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function registrarClic(negocioId, tipo) {
    // Clics por negocio para el reporte al anunciante (analitica propia, ver docs/analitica.md).
    if (window.Analitica) window.Analitica.evento("directorio", { negocio: negocioId, accion: tipo });
  }

  function botonTelegramSDDA(negocioId) {
    var a = el("a", "boton boton--claro", "Atención 24/7 en Telegram: @AcambaroAtencionBot");
    a.href = TELEGRAM_SDDA;
    a.rel = "noopener noreferrer";
    a.target = "_blank";
    a.addEventListener("click", function () { registrarClic(negocioId, "telegram"); });
    return a;
  }

  // Primero /datos/ (fichas reales); si no hay, las de ejemplo. Marca de donde vino cada lista.
  function cargar() {
    return Promise.all([Util.traerDirectorio(), traer("data/categorias.json")]);
  }

  // El id va en la ruta del archivo: solo letras, digitos y guion (igual que publicar.py).
  function idValido(id) {
    return typeof id === "string" && /^[A-Za-z0-9-]{1,40}$/.test(id);
  }

  var MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
               "septiembre", "octubre", "noviembre", "diciembre"];
  // "2026-12-02" -> "2 de diciembre de 2026" (sin Date: no depende de la zona horaria del visitante)
  function fechaLarga(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
    if (!m) return "";
    return parseInt(m[3], 10) + " de " + MESES[parseInt(m[2], 10) - 1] + " de " + m[1];
  }

  function contarPorCategoria(negocios) {
    var conteo = {};
    negocios.forEach(function (n) {
      conteo[n.categoria] = (conteo[n.categoria] || 0) + 1;
    });
    return conteo;
  }

  // Categorias que SI se pintan: activas y con al menos una ficha. Ordenadas por 'orden'.
  function categoriasVisibles(categorias, conteo) {
    return categorias
      .filter(function (c) { return c.activa !== false && (conteo[c.id] || 0) > 0; })
      .sort(function (a, b) { return (a.orden || 0) - (b.orden || 0); });
  }

  /* ---------- Rejilla de categorias (contenido principal de la portada) ---------- */
  function pintarRejillaCategorias(categorias, conteo) {
    var cont = document.getElementById("rejilla-categorias");
    if (!cont) return;
    cont.innerHTML = "";

    var visibles = categoriasVisibles(categorias, conteo);
    if (!visibles.length) {
      var vacio = el("p", "dir-vacio", "Estamos sumando los primeros negocios de Acámbaro. ");
      var alta = el("a", null, "Registra el tuyo sin costo.");
      alta.href = "anunciar.html#levantamiento";
      vacio.appendChild(alta);
      cont.appendChild(vacio);
      return;
    }

    visibles.forEach(function (c) {
      var n = conteo[c.id] || 0;
      var a = el("a", "cat-card");
      a.href = "categoria.html?c=" + encodeURIComponent(c.slug);
      a.appendChild(el("span", "cat-card__nombre", c.nombre));
      if (c.descripcion_corta) a.appendChild(el("span", "cat-card__desc", c.descripcion_corta));
      a.appendChild(el("span", "cat-card__count", n === 1 ? "1 negocio" : n + " negocios"));
      cont.appendChild(a);
    });
  }

  /* ---------- Buscador simple: por nombre y por categoria ---------- */
  function pintarBuscador(categorias, conteo, negocios) {
    var form = document.getElementById("buscador");
    if (!form) return;

    var input = document.getElementById("q");
    var select = document.getElementById("q-cat");
    var salida = document.getElementById("buscador-resultados");

    // El <select> solo lista categorias con negocios (misma regla: nada de huecos).
    if (select) {
      categoriasVisibles(categorias, conteo).forEach(function (c) {
        var op = el("option", null, c.nombre);
        op.value = c.slug;
        select.appendChild(op);
      });
      select.addEventListener("change", function () {
        if (select.value) window.location.href = "categoria.html?c=" + encodeURIComponent(select.value);
      });
    }

    // No se envia a ningun lado: es busqueda en la misma pagina.
    form.addEventListener("submit", function (e) { e.preventDefault(); });

    if (input && salida) {
      input.addEventListener("input", function () {
        var q = norm(input.value.trim());
        if (q.length < 2) { salida.hidden = true; salida.innerHTML = ""; return; }

        var hits = negocios.filter(function (n) {
          return norm(n.nombre).indexOf(q) !== -1 || norm(n.giro).indexOf(q) !== -1;
        }).slice(0, 8);

        salida.innerHTML = "";
        if (!hits.length) {
          var nada = el("p", "dir-vacio", "Sin resultados para “" + input.value.trim() + "”. ¿Falta un negocio? ");
          var registrar = el("a", null, "Regístralo sin costo.");
          registrar.href = "anunciar.html#levantamiento";
          nada.appendChild(registrar);
          salida.appendChild(nada);
        } else {
          hits.forEach(function (n) {
            var a = el("a", "buscador-hit", n.nombre);
            a.href = "negocio.html?id=" + encodeURIComponent(n.id);
            a.appendChild(el("span", "buscador-hit__giro", n.giro || ""));
            a.addEventListener("click", function () { registrarClic(n.id, "busqueda"); });
            salida.appendChild(a);
          });
        }
        salida.hidden = false;
      });
    }
  }

  /* ---------- Ultimos negocios agregados ---------- */
  function pintarUltimos(negocios, mapaCat, origen) {
    var cont = document.getElementById("ultimos-negocios");
    if (!cont) return;
    cont.innerHTML = "";

    // Solo negocios que autorizaron ver su ficha completa. Con /datos/ lo decide publicar.py ("autorizada":
    // verificada, nada enmascarado y con fecha de autorizacion); lo que solo carga o actualiza el DENUE no
    // entra. data/directorio.json solo tiene fichas reales con autorizacion documentada: entran todas.
    var conDatos = origen === "datos";
    var candidatos = conDatos
      ? negocios.filter(function (n) { return n.autorizada === true; })
      : negocios.filter(function (n) { return !n.ficticio; });
    function fecha(n) { return String(n.fecha_autorizacion || n.fecha_alta || ""); }
    var recientes = candidatos
      .slice()
      .sort(function (a, b) { return fecha(b).localeCompare(fecha(a)); })
      .slice(0, N_ULTIMOS);

    if (!recientes.length) {
      cont.appendChild(el("p", "dir-vacio", "Aquí aparecerán los negocios que autoricen su ficha completa."));
      return;
    }
    recientes.forEach(function (n) { cont.appendChild(renglon(n, mapaCat[n.categoria])); });
  }

  /* ---------- Renglon de lista (categoria y ultimos) ---------- */
  function renglon(negocio, nombreCategoria) {
    var div = el("div", "dir-item");
    div.setAttribute("data-negocio", negocio.id);

    var a = el("a", "dir-item__nombre", negocio.nombre);
    a.href = "negocio.html?id=" + encodeURIComponent(negocio.id);
    a.addEventListener("click", function () { registrarClic(negocio.id, "ficha"); });
    div.appendChild(a);

    if (negocio.ficticio) div.appendChild(el("span", "etq-ejemplo", "Negocio de ejemplo"));
    div.appendChild(el("span", "dir-item__giro", negocio.giro || ""));
    if (nombreCategoria) div.appendChild(el("span", "dir-item__cat", nombreCategoria));
    return div;
  }

  function pintarLista(contId, negocios, mapaCat) {
    var cont = document.getElementById(contId);
    if (!cont) return;
    cont.innerHTML = "";
    if (!negocios.length) {
      cont.appendChild(el("p", "dir-vacio", "Todavía no hay fichas en esta categoría."));
      return;
    }
    negocios
      .slice()
      .sort(function (a, b) { return a.nombre.localeCompare(b.nombre, "es"); })
      .forEach(function (n) { cont.appendChild(renglon(n, mapaCat[n.categoria])); });
  }

  /* ---------- Chips para cambiar de categoria (solo en categoria.html) ---------- */
  function pintarFiltro(categorias, conteo, activa) {
    var cont = document.getElementById("filtro-categorias");
    if (!cont) return;
    cont.innerHTML = "";

    var todos = el("a", null, "Todas");
    todos.href = "index.html";
    cont.appendChild(todos);

    categoriasVisibles(categorias, conteo).forEach(function (c) {
      var a = el("a", null, c.nombre);
      a.href = "categoria.html?c=" + encodeURIComponent(c.slug);
      if (activa === c.slug) a.setAttribute("aria-current", "true");
      cont.appendChild(a);
    });
  }

  /* ---------- Destacados de una categoria (nivel 2 de inventario) ---------- */
  function tarjetaEspacioCat(negocio, lugar) {
    var art = el("article", "espacio");
    art.appendChild(el("span", "espacio__pos", "Espacio de anunciante"));
    art.setAttribute("data-espacio", "cat-" + lugar);
    art.setAttribute("data-negocio", negocio.id);
    if (negocio.ficticio) art.appendChild(el("span", "etq-ejemplo", "Negocio de ejemplo"));

    var nombre = el("a", "espacio__negocio", negocio.nombre);
    nombre.href = "negocio.html?id=" + encodeURIComponent(negocio.id);
    nombre.addEventListener("click", function () { registrarClic(negocio.id, "ficha-categoria"); });
    art.appendChild(nombre);

    art.appendChild(el("p", "espacio__giro", negocio.giro || ""));
    art.appendChild(el("span", "espacio__pos", "Lugar " + lugar + " de " + TOPE_CATEGORIA));

    if (negocio.whatsapp) {
      var wa = botonWhatsApp(negocio.whatsapp, "espacio__wa");
      wa.addEventListener("click", function () { registrarClic(negocio.id, "whatsapp"); });
      art.appendChild(wa);
    }
    return art;
  }

  function pintarEspaciosCategoria(negocios) {
    var cont = document.getElementById("cat-espacios");
    if (!cont) return;
    cont.innerHTML = "";

    // El modelo aun no tiene dato de quien paga un lugar por categoria (espacios.json solo cubre la
    // portada), asi que solo los negocios de ejemplo simulan un lugar de pago. Sin este filtro, cualquier
    // ficha real quedaria rotulada como "pagan por aparecer arriba" sin haber pagado.
    var enEspacio = negocios.filter(function (n) { return n.ficticio; }).slice(0, TOPE_CATEGORIA);
    enEspacio.forEach(function (n, i) { cont.appendChild(tarjetaEspacioCat(n, i + 1)); });

    var libres = Math.max(TOPE_CATEGORIA - enEspacio.length, 0);
    if (libres > 0) {
      var a = el("a", "espacios-resumen");
      a.href = "anunciar.html";
      a.appendChild(el("span", "espacios-resumen__n", "Quedan " + libres + " de " + TOPE_CATEGORIA + " lugares"));
      a.appendChild(el("span", "espacios-resumen__cta", "Anunciar en esta categoría"));
      cont.appendChild(a);
    }
    cont.classList.toggle("es-tira", enEspacio.length < 6);
  }

  /* ---------- Ficha de negocio ---------- */
  var MARCA = "•••••"; // la pone publicar.py; aqui solo se reconoce para leerla en voz alta

  // Valor de la ficha. Si viene enmascarado, el lector de pantalla oye algo comprensible.
  function valorFicha(texto, enmascarado) {
    var dd = el("dd", "valor" + (enmascarado ? " dato-enmascarado" : ""), texto);
    if (enmascarado) {
      var visible = texto.replace(MARCA, "");
      dd.setAttribute("aria-label", (visible ? "Empieza con " + visible + "; " : "") +
        "el resto se muestra cuando el titular lo apruebe");
    }
    return dd;
  }

  function direccionTexto(d) {
    if (!d || typeof d === "string") return d || "";
    var calle = [d.tipo_vialidad, d.calle].filter(Boolean).join(" ");
    var num = [d.num_exterior, d.num_interior ? "int. " + d.num_interior : ""].filter(Boolean).join(" ");
    var lugar = [d.colonia, d.cp ? "C.P. " + d.cp : "", d.localidad].filter(Boolean).join(", ");
    return [[calle, num].filter(Boolean).join(" "), lugar].filter(Boolean).join(", ");
  }

  // Texto del pie cuando hay fichas reales; es el mismo _meta.fuente que escribe publicar.py.
  var FUENTE_PIE = "INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE). " +
    "Este directorio no es un producto oficial del INEGI ni está avalado por él.";

  // La ficha pide solo su archivo (/datos/fichas/<id>.json, pocos KB) y no el directorio completo
  // (casi 2 MB con el DENUE). Si no existe, prueba el alias (enlaces viejos). Si tampoco hay
  // /datos/alias.json es que el sitio no tiene /datos/: usa el directorio de ejemplo.
  // Devuelve una promesa que se cumple con true si ya resolvio la ficha.
  function cargarFichaDirecta(cont) {
    var id = parametro("id");
    if (!idValido(id)) return Promise.resolve(false);
    var cats = traer("data/categorias.json").then(function (d) {
      var porId = {};
      (d.categorias || []).forEach(function (c) { porId[c.id] = c; });
      return porId;
    });
    return traer("/datos/fichas/" + id + ".json").then(function (f) {
      if (!f || f.id !== id) throw new Error("ficha invalida");
      return cats.then(function (porId) {
        pintarFuente({ negocios: [f], fuente: FUENTE_PIE });
        pintarFichaReal(cont, f, porId);
        return true;
      });
    }, function () {
      return traer("/datos/alias.json").then(function (mapa) {
        var destino = mapa && Object.prototype.hasOwnProperty.call(mapa, id) ? mapa[id] : null;
        if (idValido(destino) && destino !== id) {
          window.location.replace("negocio.html?id=" + encodeURIComponent(destino));
        } else {
          pintarFichaNoEncontrada(cont);
        }
        return true;
      }, function () { return false; });
    });
  }

  function pintarFicha(negocios, categoriasPorId, origen) {
    var cont = document.getElementById("ficha");
    if (!cont) return;

    var id = parametro("id");
    // Con /datos/ la ficha ya se resolvio en cargarFichaDirecta; aqui solo llega un id invalido.
    if (origen === "datos") return pintarFichaNoEncontrada(cont);
    var n = negocios.filter(function (x) { return x.id === id; })[0];

    if (!n) {
      cont.innerHTML = '<p class="dir-vacio">No se encontro esa ficha. ' +
        '<a href="index.html">Volver al directorio</a>.</p>';
      return;
    }

    var cat = categoriasPorId[n.categoria];
    var nombreCat = cat ? cat.nombre : "";
    document.title = n.nombre + " — Directorio de Acámbaro";
    cont.innerHTML = "";

    var cab = el("div", "ficha-cabecera");
    cab.appendChild(el("h1", null, n.nombre));
    if (n.ficticio) cab.appendChild(el("span", "etq-ejemplo", "Negocio de ejemplo"));
    cab.appendChild(el("p", null, n.giro + (nombreCat ? " · " + nombreCat : "")));
    if (n.descripcion) cab.appendChild(el("p", null, n.descripcion));
    cont.appendChild(cab);

    var dl = el("dl", "ficha-datos");
    function fila(rot, val, claseVal) {
      var d = document.createElement("div");
      d.appendChild(el("dt", null, rot));
      d.appendChild(el("dd", "valor" + (claseVal ? " " + claseVal : ""), val));
      dl.appendChild(d);
    }
    if (n.direccion) fila("Dirección", n.direccion);
    if (n.horario) fila("Horario", n.horario);
    if (n.telefono) fila("Teléfono", n.telefono, "ficha-tel");
    if (n.web && /^https:\/\//.test(n.web)) {
      var dw = document.createElement("div");
      dw.appendChild(el("dt", null, "Sitio web"));
      var ddw = el("dd", "valor");
      var aw = el("a", null, n.web.replace(/^https:\/\//, ""));
      aw.href = n.web; aw.rel = "noopener noreferrer";
      ddw.appendChild(aw); dw.appendChild(ddw); dl.appendChild(dw);
    }
    cont.appendChild(dl);

    var acciones = el("div", "ficha-acciones");
    if (n.whatsapp) {
      var wa = botonWhatsApp(n.whatsapp, "boton");
      wa.addEventListener("click", function () { registrarClic(n.id, "whatsapp"); });
      acciones.appendChild(wa);
    }
    if (n.id === "sdda-001") acciones.appendChild(botonTelegramSDDA(n.id));
    // Perfil en Google (D6 del plan PROD). En PROD solo aparece en fichas reclamadas o verificadas.
    if (n.ficticio) {
      var gm = el("a", "boton boton--claro", "Solicitar mi ficha en Google Maps (demostración)");
      gm.href = FICHA_GOOGLE + "/solicitar?denue=" + DENUE_DEMO;
      gm.target = "_blank";
      gm.rel = "noopener";
      gm.addEventListener("click", function () { registrarClic(n.id, "ficha-google"); });
      acciones.appendChild(gm);
    }
    if (acciones.childNodes.length) cont.appendChild(acciones);

    var volver = el("p");
    var vlink = el("a", null, "Volver a " + (nombreCat || "el directorio"));
    vlink.href = cat ? "categoria.html?c=" + encodeURIComponent(cat.slug) : "index.html";
    volver.appendChild(vlink);
    cont.appendChild(volver);

    // Solo las fichas de ejemplo llevan el aviso: una ficha real no puede decir que es ficticia.
    if (n.ficticio) {
      cont.appendChild(el("p", "nota-ficticio",
        "Negocio de ejemplo. Los datos de esta ficha son ficticios y no corresponden a ningún negocio real de Acámbaro."));
    }
  }

  function pintarFichaNoEncontrada(cont) {
    cont.innerHTML = '<p class="dir-vacio">No se encontro esa ficha. ' +
      '<a href="index.html">Volver al directorio</a>.</p>';
  }

  // Ficha que viene de la base del directorio (DENUE), ya filtrada y enmascarada en la VM.
  function pintarFichaReal(cont, n, categoriasPorId) {
    var cat = categoriasPorId[n.categoria];
    var nombreCat = cat ? cat.nombre : "";
    var tapados = n.enmascarado || [];
    function tapado(campo) { return tapados.indexOf(campo) !== -1; }

    document.title = n.nombre + " — Directorio de Acámbaro";
    cont.innerHTML = "";

    var cab = el("div", "ficha-cabecera");
    var h1 = el("h1", null, n.nombre);
    if (tapado("nombre_comercial")) {
      h1.className = "dato-enmascarado";
      h1.setAttribute("aria-label", "Nombre pendiente de aprobación del titular; " + (n.giro || "negocio"));
    }
    cab.appendChild(h1);
    if (n.verificacion === "sin_verificar") {
      cab.appendChild(el("span", "etq-sin-verificar", "Datos del DENUE sin confirmar por el negocio"));
    }
    cab.appendChild(el("p", null, (n.giro || "") + (nombreCat ? " · " + nombreCat : "")));
    if (n.descripcion) cab.appendChild(el("p", null, n.descripcion));
    cont.appendChild(cab);

    (n.avisos || []).forEach(function (t) { cont.appendChild(el("p", "nota-ficticio", t)); });

    var dl = el("dl", "ficha-datos");
    function fila(rot, val, enmascarado, claseVal) {
      if (!val) return;
      var d = document.createElement("div");
      d.appendChild(el("dt", null, rot));
      var dd = valorFicha(val, enmascarado);
      if (claseVal) dd.classList.add(claseVal);
      d.appendChild(dd);
      dl.appendChild(d);
    }
    var dir = n.direccion || {};
    fila("Dirección", direccionTexto(dir), tapado("calle") || tapado("num_exterior") || tapado("num_interior"));
    fila("Horario", n.horario);
    fila("Teléfono", n.telefono, tapado("telefono"), "ficha-tel");
    fila("Correo", n.correo, tapado("correo"));
    fila("Sitio web", n.web, tapado("web"));
    fila("Razón social", n.razon_social, tapado("razon_social"));
    fila("Personas que trabajan", n.estrato);
    cont.appendChild(dl);

    var acciones = el("div", "ficha-acciones");
    if (n.whatsapp) {
      var wa = botonWhatsApp(n.whatsapp, "boton");
      wa.addEventListener("click", function () { registrarClic(n.id, "whatsapp"); });
      acciones.appendChild(wa);
    }
    // En la base, SDDA es ACA-<n> con alias sdda-001 (cargar_autorizadas.py).
    if (n.id === "sdda-001" || n.alias === "sdda-001") acciones.appendChild(botonTelegramSDDA(n.id));
    // D6: el perfil en Google. publicar.py no manda denue_id mientras el asistente no valide al titular
    // (FICHA_GOOGLE_HABILITADA, ficha-google-acambaro#1); despues, solo en fichas reclamadas o verificadas,
    // porque el asistente muestra el registro completo del DENUE a quien lo abre.
    if (/^\d{1,12}$/.test(String(n.denue_id || ""))) {
      var gm = el("a", "boton", "Solicitar mi ficha en Google Maps");
      gm.href = FICHA_GOOGLE + "/solicitar?denue=" + encodeURIComponent(n.denue_id);
      gm.target = "_blank";
      gm.rel = "noopener";
      gm.addEventListener("click", function () { registrarClic(n.id, "ficha-google"); });
      acciones.appendChild(gm);
    }
    // D6: la ubicacion no se publica. Llegara con el perfil del negocio en Google, si el dueno lo aprueba.
    var ubic = el("button", "boton boton--claro", "Ubicación (Próximamente)");
    ubic.type = "button";
    ubic.disabled = true;
    acciones.appendChild(ubic);
    cont.appendChild(acciones);

    if (n.fuente) cont.appendChild(bloqueFuente(n.fuente));

    var volver = el("p");
    var vlink = el("a", null, "Volver a " + (nombreCat || "el directorio"));
    vlink.href = cat ? "categoria.html?c=" + encodeURIComponent(cat.slug) : "index.html";
    volver.appendChild(vlink);
    cont.appendChild(volver);

    // es-tu-negocio.js pinta el formulario "Es tu negocio?" debajo de la ficha.
    document.dispatchEvent(new CustomEvent("directorio:ficha", { detail: n }));
  }

  // Textos obligatorios por los Terminos de Libre Uso del INEGI (plan, seccion g).
  function bloqueFuente(f) {
    var sec = el("section", "ficha-fuente");
    sec.setAttribute("aria-label", "Fuente de los datos");
    sec.appendChild(el("p", null, f.texto));
    var fechas = [];
    if (f.fecha_extraccion) fechas.push("Datos del DENUE extraídos el " + fechaLarga(f.fecha_extraccion) + ".");
    if (f.ultima_sincronizacion) fechas.push("Última sincronización con este sitio: " + fechaLarga(f.ultima_sincronizacion) + ".");
    if (fechas.length) sec.appendChild(el("p", null, fechas.join(" ")));
    if (f.actualizado_por_acambaro && f.actualizado_por_acambaro.length) {
      sec.appendChild(el("p", null, "Acambaro.com.mx actualizó: " + f.actualizado_por_acambaro.join(", ") + "."));
    }
    var p = el("p");
    var a = el("a", null, "Acerca del directorio");
    a.href = "acerca-del-directorio.html";
    p.appendChild(a);
    p.appendChild(document.createTextNode(": no es un producto oficial del INEGI ni está avalado por él."));
    sec.appendChild(p);
    return sec;
  }

  /* ---------- Fuente de los datos (INEGI) ---------- */
  // Los negocios reales parten de datos del DENUE (INEGI), cuyos terminos de libre uso piden citar la
  // fuente y aclarar que se transformaron. El texto viene de directorio.json ("fuente", lo escribe
  // exportar_directorio.py) y solo se muestra si hay al menos un negocio real: los de ejemplo no salen del DENUE.
  function pintarFuente(datos) {
    var hayReales = (datos.negocios || []).some(function (n) { return !n.ficticio; });
    var texto = datos.fuente || (datos._meta && datos._meta.fuente);
    var primero = document.querySelector("footer.pie .contenedor p");
    if (!hayReales || !texto || !primero) return;
    primero.parentNode.insertBefore(el("p", "pie-fuente", texto), primero.nextSibling);
  }

  /* ---------- Pagina "Acerca del directorio": edicion y fechas vigentes ---------- */
  function pintarAcerca(datos) {
    var cont = document.getElementById("acerca-vigente");
    if (!cont) return;
    var m = datos._meta;
    if (datos.origen !== "datos" || !m) {
      cont.textContent = "Por ahora el directorio muestra negocios de ejemplo: todavía no se ha cargado el DENUE.";
      return;
    }
    cont.textContent = "Edición del DENUE en uso: " + (m.edicion_denue || "sin dato") +
      ". Última sincronización con este sitio: " + (fechaLarga(m.ultima_sincronizacion) || "sin dato") +
      ". Negocios publicados: " + m.total + ".";
  }

  /* ---------- Arranque ---------- */
  document.addEventListener("DOMContentLoaded", function () {
    var esPortada = document.getElementById("rejilla-categorias");
    var esCategoria = document.getElementById("cat-directorio");
    var esFicha = document.getElementById("ficha");
    var esAcerca = document.getElementById("acerca-vigente");
    if (!esPortada && !esCategoria && !esFicha && !esAcerca) return;

    // Enlaces viejos (p. ej. ?id=estetica-de-nely, ya publicados en redes) se resuelven ahi mismo con
    // /datos/alias.json (lo genera publicar.py): se cambia al CLEE sin dejar la URL vieja en el historial.
    var directa = esFicha ? cargarFichaDirecta(esFicha) : Promise.resolve(false);
    directa.catch(function () { return false; }).then(function (lista) {
      if (!lista) arrancar();
    });

    function arrancar() {
    cargar().then(function (res) {
      var negocios = res[0].negocios || [];
      var categorias = res[1].categorias || [];
      var conteo = contarPorCategoria(negocios);
      pintarFuente(res[0]);
      pintarAcerca(res[0]);

      var mapaCat = {};        // id -> nombre
      var categoriasPorId = {}; // id -> objeto categoria
      categorias.forEach(function (c) { mapaCat[c.id] = c.nombre; categoriasPorId[c.id] = c; });

      if (esPortada) {
        pintarRejillaCategorias(categorias, conteo);
        pintarBuscador(categorias, conteo, negocios);
        pintarUltimos(negocios, mapaCat, res[0].origen);
      }

      if (esCategoria) {
        var slug = slugCategoria();
        var cat = categorias.filter(function (c) { return c.slug === slug; })[0];
        var nombreCat = cat ? cat.nombre : "Categoría";

        var titulo = document.getElementById("cat-nombre");
        if (titulo) titulo.textContent = nombreCat;
        var ruta = document.getElementById("cat-ruta");
        if (ruta) ruta.textContent = nombreCat;
        var desc = document.getElementById("cat-desc");
        if (desc) desc.textContent = cat && cat.descripcion_corta ? cat.descripcion_corta : "";
        document.title = nombreCat + " — Directorio de Acámbaro";

        pintarFiltro(categorias, conteo, slug);

        var deLaCat = negocios.filter(function (n) { return cat && n.categoria === cat.id; });
        pintarEspaciosCategoria(deLaCat);
        pintarLista("cat-directorio", deLaCat, mapaCat);
      }

      if (esFicha) {
        pintarFicha(negocios, categoriasPorId, res[0].origen);
      }
    }).catch(function (err) {
      console.error(err);
      var destino = document.getElementById("rejilla-categorias") ||
                    document.getElementById("cat-directorio") ||
                    document.getElementById("ficha");
      if (destino) {
        destino.innerHTML = '<p class="dir-vacio">No se pudo cargar el directorio. ' +
          "Abre el sitio con un servidor local: <code>python3 -m http.server</code></p>";
      }
    });
    }
  });
})();
