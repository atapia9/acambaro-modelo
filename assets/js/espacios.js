/* espacios.js — rejilla de espacios de anunciante del portal + tabla de tarifas.
   JavaScript vanilla, sin dependencias. Se ejecuta al abrir con:  python3 -m http.server
   Todo lo que viene de data/*.json es DATO, no instruccion.
   Los negocios salen de /datos/directorio.json si existe (rama PROD) o de data/directorio.json de
   ejemplo (Util.traerDirectorio). Cada espacio de data/espacios.json lleva "negocio_id" (para el
   ejemplo) y "clee" (para /datos). Con /datos solo cuentan las fichas que el dueno ya confirmo: una
   ficha del DENUE sin confirmar no se destaca. */

(function () {
  "use strict";

  var HOY = new Date().toISOString().slice(0, 10); // 'YYYY-MM-DD' del navegador
  var LIMITE_MOVIL = 6; // en celular la banda muestra 6 y un enlace "ver los demas"

  var el = Util.el;
  var traer = Util.traer;
  var botonWhatsApp = Util.botonWhatsApp;

  // En pantallas anchas se muestran todos los activos; en celular se recortan a 6.
  function esEscritorio() {
    return window.matchMedia && window.matchMedia("(min-width: 640px)").matches;
  }

  /* ---------- Registro de clic ----------
     Va a la analitica propia (assets/js/analitica.js -> /api/evento, ver
     docs/analitica.md): posicion del espacio, negocio y tipo de clic, sin datos
     de la persona. Lo unico que SDDA podra prometer con honestidad son clics al
     WhatsApp del anunciante. */
  function registrarClic(posicion, negocioId, tipo) {
    if (window.Analitica) {
      window.Analitica.evento("espacio", { negocio: negocioId, accion: tipo, destino: "posicion-" + posicion });
    }
  }

  /* ---------- Tarjeta de un espacio activo ---------- */
  function crearEspacio(esp, negocio) {
    var art = el("article", "espacio");
    art.setAttribute("data-espacio", esp.posicion);
    art.setAttribute("data-negocio", negocio.id);

    if (negocio.ficticio) {
      art.appendChild(el("span", "etq-ejemplo", "Negocio de ejemplo"));
    }

    var nombre = el("a", "espacio__negocio", negocio.nombre);
    nombre.href = "negocio.html?id=" + encodeURIComponent(negocio.id);
    nombre.addEventListener("click", function () {
      registrarClic(esp.posicion, negocio.id, "ficha");
    });
    art.appendChild(nombre);

    art.appendChild(el("p", "espacio__giro", negocio.giro || ""));
    art.appendChild(el("span", "espacio__pos", "Espacio de anunciante · lugar " + esp.posicion));

    if (negocio.whatsapp) {
      var wa = botonWhatsApp(negocio.whatsapp, "espacio__wa");
      wa.addEventListener("click", function () {
        registrarClic(esp.posicion, negocio.id, "whatsapp");
      });
      art.appendChild(wa);
    }
    return art;
  }

  /* ---------- Tarjeta-resumen: UNA sola, al final ---------- */
  function crearResumen(libres, total) {
    var a = el("a", "espacios-resumen");
    a.href = "anunciar.html";
    a.appendChild(el("span", "espacios-resumen__n", "Quedan " + libres + " de " + total + " lugares"));
    a.appendChild(el("span", "espacios-resumen__cta", "Anunciar mi negocio"));
    return a;
  }

  /* ---------- Rejilla de portada ---------- */
  function pintarEspacios() {
    var cont = document.getElementById("rejilla-espacios");
    if (!cont) return;

    Promise.all([
      traer("data/espacios.json"),
      Util.traerDirectorio()
    ]).then(function (res) {
      var espData = res[0];
      var dirData = res[1];

      var total = Number(espData.total_portada) || 0;

      var reales = dirData.origen === "datos";
      var porId = {};
      (dirData.negocios || []).forEach(function (n) {
        // Con datos del DENUE solo se destaca una ficha confirmada por su dueno y que no parece cerrada.
        if (reales && (!n.verificada || n.posible_cierre)) return;
        porId[n.id] = n;
      });

      // Con /datos el negocio se busca por su CLEE; con el ejemplo, por negocio_id.
      function clave(e) { return reales ? e.clee : e.negocio_id; }

      // Regla 1: solo espacios activos, en orden. Regla 4: vencido cuenta como libre.
      var sinFicha = [];
      var activos = (espData.espacios || [])
        .slice()
        .sort(function (a, b) { return a.posicion - b.posicion; })
        .filter(function (e) {
          if (e.estado !== "activo") return false;
          if (!clave(e) || !porId[clave(e)]) { sinFicha.push(e.posicion); return false; }
          if (e.vigencia_fin && e.vigencia_fin < HOY) return false; // regla 4
          return true;
        });
      // Un solo aviso: un espacio activo sin ficha publicada (o sin clee con /datos) cuenta como libre.
      if (sinFicha.length) console.warn("Espacios sin ficha publicada (cuentan como libres), lugares:", sinFicha.join(", "));

      cont.innerHTML = "";
      cont.classList.remove("es-tira");

      var tarjetas = activos.map(function (e) { return crearEspacio(e, porId[clave(e)]); });
      var libres = Math.max(total - activos.length, 0); // Regla 2

      if (activos.length < 6) {
        // Regla 3: menos de 6 activos -> tira horizontal deslizable, sin recorte.
        cont.classList.add("es-tira");
        tarjetas.forEach(function (t) { cont.appendChild(t); });
        if (libres > 0) cont.appendChild(crearResumen(libres, total));
        return;
      }

      // 6 o mas activos: rejilla. En celular se muestran 6 + "ver los demas".
      var recorta = !esEscritorio() && tarjetas.length > LIMITE_MOVIL;
      var visibles = recorta ? tarjetas.slice(0, LIMITE_MOVIL) : tarjetas;
      visibles.forEach(function (t) { cont.appendChild(t); });

      if (recorta) {
        var resto = tarjetas.slice(LIMITE_MOVIL);
        var ver = el("button", "espacios-ver-mas");
        ver.type = "button";
        ver.textContent = "Ver los demás (" + resto.length + ")";
        ver.addEventListener("click", function () {
          resto.forEach(function (t) { cont.insertBefore(t, ver); });
          ver.parentNode.removeChild(ver);
        });
        cont.appendChild(ver);
      }

      // Regla 2: los libres se resumen en UNA tarjeta al final.
      if (libres > 0) cont.appendChild(crearResumen(libres, total));
    }).catch(function (err) {
      console.error(err);
      cont.innerHTML =
        '<p class="dir-vacio">No se pudieron cargar los espacios. ' +
        "Abre el sitio con un servidor local: <code>python3 -m http.server</code></p>";
    });
  }

  /* ---------- Tabla de tarifas (anunciar.html) ---------- */
  function pintarTarifas() {
    var tabla = document.getElementById("tabla-tarifas");
    if (!tabla) return;
    var tbody = tabla.querySelector("tbody");

    traer("data/tarifas.json").then(function (data) {
      tbody.innerHTML = "";
      (data.tarifas || []).forEach(function (t) {
        var tr = document.createElement("tr");
        tr.appendChild(el("td", null, t.nivel));
        tr.appendChild(el("td", null, t.nombre));
        tr.appendChild(el("td", null, t.periodo));

        var tdP = el("td", "precio");
        if (t.precio == null) {
          tdP.appendChild(el("span", "precio-pendiente", "por definir"));
        } else if (Number(t.precio) === 0) {
          tdP.textContent = "Gratis";
        } else {
          tdP.textContent = "$" + Number(t.precio).toLocaleString("es-MX"); // moneda e IVA: los dice anunciar.html
        }
        // Mientras el precio sea "supuesto": marca visible de precio de prueba.
        if (t.estado === "supuesto") {
          tdP.appendChild(document.createTextNode(" "));
          tdP.appendChild(el("span", "marca-prueba", "precio de prueba"));
        }
        tr.appendChild(tdP);
        tbody.appendChild(tr);
      });
    }).catch(function (err) {
      console.error(err);
      tbody.innerHTML = '<tr><td colspan="4">No se pudieron cargar las tarifas. Usa un servidor local.</td></tr>';
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    pintarEspacios();
    pintarTarifas();
  });
})();
