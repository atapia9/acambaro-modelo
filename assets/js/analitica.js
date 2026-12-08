/* analitica.js — medicion del sitio, en dos capas (ver docs/analitica.md).

   1) Analitica propia (siempre activa, sin cookies ni terceros): manda al receptor del
      propio sitio (/api/evento) los clics que importan: WhatsApp, telefono, correo, redes,
      el formulario del Diagnostico expres, los envios de formularios y las llegadas con
      UTM (campanas de YouTube, Facebook, etc.). No manda nada que identifique a la persona:
      ni IP (la ve Caddy, recortada), ni navegador, ni identificadores.

   2) Google Analytics 4 (opcional), mediante la etiqueta de Google de Tag Manager
      (contenedor GTM_ID, que dispara la propiedad G-6RDBKMVB2J): solo si GTM_ID tiene
      valor, solo en el dominio de produccion (GA4_DOMINIOS) y solo si la persona lo acepta
      en el aviso. Sin aceptacion no se descarga nada de Google. Es el mismo codigo que da
      Google para "instalar manualmente", pero activado aqui: la CSP del sitio no permite
      scripts en linea y el aviso de privacidad promete pedir permiso antes.

   JavaScript vanilla, sin dependencias. Se carga con "defer" en <head> de todas las paginas.
   API publica: window.Analitica.evento(tipo, datos) y window.Analitica.preferencias(). */

(function () {
  "use strict";

  // ---- Configuracion -------------------------------------------------------------------
  // Contenedor de Google Tag Manager ("GTM-XXXXXXX"). Vacio = GA4 apagado (solo analitica
  // propia). Debe ser la UNICA etiqueta de Google del sitio (no agregar otra en el HTML).
  var GTM_ID = "GTM-MBGVB82N";
  // GA4 solo corre en produccion: el piloto no ensucia las cifras. Funciona solo a
  // partir del corte del 1 de enero, cuando acambaro.com.mx apunte a la VM.
  var GA4_DOMINIOS = ["acambaro.com.mx", "www.acambaro.com.mx"];
  // La analitica propia corre donde exista el receptor (piloto y produccion).
  var SITIO = /(^|\.)acambaro\.com\.mx$/;
  // ---------------------------------------------------------------------------------------

  var CLAVE_CONSENTIMIENTO = "analitica-ga4";   // "si" | "no" (localStorage, no es cookie)
  var CLAVE_UTM = "analitica-utm";              // campana de llegada (sessionStorage)
  var CLAVE_PRUEBA = "analitica-prueba";        // "1" = mostrar GA4 tambien fuera de produccion
  var CAMPOS_UTM = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"];
  var host = location.hostname;

  function leer(almacen, clave) {
    try { return window[almacen].getItem(clave); } catch (e) { return null; }
  }
  function escribir(almacen, clave, valor) {
    try { window[almacen].setItem(clave, valor); } catch (e) { /* modo privado, etc. */ }
  }

  // ---- Campana de llegada (UTM) ---------------------------------------------------------
  function utmGuardada() {
    try { return JSON.parse(leer("sessionStorage", CLAVE_UTM) || "{}"); } catch (e) { return {}; }
  }

  function capturarUtm() {
    var p = new URLSearchParams(location.search), utm = {}, hay = false;
    CAMPOS_UTM.forEach(function (k) {
      var v = p.get(k);
      if (v) { utm[k] = v.slice(0, 100); hay = true; }
    });
    if (!hay) return null;
    escribir("sessionStorage", CLAVE_UTM, JSON.stringify(utm));
    return utm;
  }

  // ---- Envio de eventos -----------------------------------------------------------------
  function evento(tipo, datos) {
    var e = { tipo: tipo, pagina: location.pathname };
    var utm = utmGuardada();
    Object.keys(utm).forEach(function (k) { e[k] = utm[k]; });
    Object.keys(datos || {}).forEach(function (k) {
      if (datos[k] != null && datos[k] !== "") e[k] = String(datos[k]);
    });

    if (SITIO.test(host)) {
      // keepalive: el evento llega aunque el clic abra otra pagina en esta pestana.
      try {
        fetch("/api/evento", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(e),
          keepalive: true,
          credentials: "same-origin"
        }).catch(function () { /* la analitica nunca estorba a la navegacion */ });
      } catch (err) { /* navegador sin fetch */ }
    } else {
      console.debug("[analitica]", e);   // copia local: solo se ve en la consola
    }

    if (typeof window.gtag === "function") {
      var g = {};
      Object.keys(e).forEach(function (k) { if (k !== "tipo" && k.indexOf("utm_") !== 0) g[k] = e[k]; });
      window.gtag("event", tipo, g);
    }
  }

  // ---- Clics que se miden solos ---------------------------------------------------------
  var REDES = {
    "youtube.com": "youtube", "youtu.be": "youtube", "facebook.com": "facebook",
    "linkedin.com": "linkedin", "instagram.com": "instagram"
  };

  function red(hostname) {
    var h = hostname.replace(/^(www|m)\./, "");
    for (var d in REDES) if (h === d || h.slice(-d.length - 1) === "." + d) return REDES[d];
    return null;
  }

  function clasificar(a) {
    // Bot de Telegram: la ubicacion viaja en destino (el receptor ya lo guarda) y a GA4 como ubicacion.
    if (a.dataset.telegram) {
      return { tipo: "telegram_clic", destino: a.dataset.telegram, extra: { ubicacion: a.dataset.telegram } };
    }
    if (a.dataset.evento) return { tipo: a.dataset.evento, destino: a.dataset.eventoDestino };
    var href = a.getAttribute("href") || "";
    if (/^tel:/i.test(href)) return { tipo: "telefono" };
    if (/^mailto:/i.test(href)) return { tipo: "correo" };
    var u;
    try { u = new URL(href, location.href); } catch (e) { return null; }
    if (!/^https?:$/.test(u.protocol)) return null;

    if (u.hostname === "wa.me" || u.hostname === "api.whatsapp.com") return { tipo: "whatsapp" };
    if (u.hostname === "docs.google.com" && u.pathname.indexOf("/forms/") === 0) {
      return { tipo: "diagnostico_formulario", destino: "google-forms" };
    }
    if (u.hostname === "calendar.proton.me" && u.pathname.indexOf("/bookings") === 0) {
      return { tipo: "cita_reserva", destino: "proton-calendar" };
    }
    if (u.hostname === "go.getproton.me" || u.hostname === "proton.me") {
      // destino y accion los guarda el receptor tal como esta; aliado y producto llegan a GA4.
      var producto = a.dataset.producto || "otro";
      return {
        tipo: "aliado_clic", destino: "proton/" + producto,
        extra: {
          accion: u.hostname === "go.getproton.me" ? "afiliado" : "empresa",
          aliado: "proton", producto: producto
        }
      };
    }
    var r = red(u.hostname);
    if (r) return { tipo: "red_social", destino: r };
    if (u.hostname !== host) return { tipo: "salida", destino: u.hostname };

    // Llamados internos hacia el Diagnostico expres (franjas y botones).
    if (/\/diagnostico-expres\/(index\.html)?$/.test(u.pathname) || /\/sdda\/diagnostico\.html$/.test(u.pathname)) {
      if (u.pathname !== location.pathname) return { tipo: "cta_diagnostico", destino: u.pathname };
    }
    return null;
  }

  function alClic(ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null;
    if (!a) return;
    var c = clasificar(a);
    if (!c) return;
    var datos = { destino: c.destino };
    Object.keys(c.extra || {}).forEach(function (k) { datos[k] = c.extra[k]; });
    evento(c.tipo, datos);
  }

  // ---- Google Analytics 4 con consentimiento --------------------------------------------
  function ga4Disponible() {
    return !!GTM_ID && (GA4_DOMINIOS.indexOf(host) >= 0 || leer("localStorage", CLAVE_PRUEBA) === "1");
  }

  var gaCargado = false;
  function cargarGA4() {
    if (gaCargado) return;
    gaCargado = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    // Modo de consentimiento: solo medicion; nada de publicidad ni personalizacion.
    window.gtag("consent", "default", {
      analytics_storage: "granted", ad_storage: "denied",
      ad_user_data: "denied", ad_personalization: "denied"
    });
    // Equivalente exacto del codigo "instalar manualmente" de Google:
    //   <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-..."></script>
    //   window.dataLayer = window.dataLayer || []; function gtag(){...} gtag('js', new Date());
    // La configuracion de GA4 (G-6RDBKMVB2J) vive en el contenedor, no aqui.
    window.gtag("js", new Date());
    var s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtm.js?id=" + encodeURIComponent(GTM_ID);
    document.head.appendChild(s);
  }

  function borrarCookiesGA() {
    var dominios = ["", host, "." + host.replace(/^www\./, "")];
    document.cookie.split(";").forEach(function (c) {
      var nombre = c.split("=")[0].trim();
      if (nombre.indexOf("_ga") !== 0) return;
      dominios.forEach(function (d) {
        document.cookie = nombre + "=; Max-Age=0; path=/" + (d ? "; domain=" + d : "");
      });
    });
  }

  var aviso = null;
  function cerrarAviso() { if (aviso) { aviso.remove(); aviso = null; } }

  function decidir(valor) {
    escribir("localStorage", CLAVE_CONSENTIMIENTO, valor);
    cerrarAviso();
    if (valor === "si") {
      cargarGA4();
    } else {
      borrarCookiesGA();
      if (gaCargado) location.reload();   // descarga gtag de la pagina en curso
    }
    evento("consentimiento_ga4", { accion: valor });
  }

  function mostrarAviso() {
    if (aviso || !document.body) return;
    aviso = document.createElement("div");
    aviso.className = "aviso-cookies";
    aviso.setAttribute("role", "dialog");
    aviso.setAttribute("aria-live", "polite");
    aviso.setAttribute("aria-label", "Preferencias de medicion");

    var p = document.createElement("p");
    p.textContent = "¿Nos permites medir tu visita con Google Analytics? Usa cookies de Google para " +
      "saber cuántas personas nos visitan y qué páginas sirven más. No se usa para publicidad. ";
    var enlace = document.createElement("a");
    enlace.href = "../".repeat(Math.max(0, location.pathname.split("/").length - 2)) + "aviso-de-privacidad.html#medicion";
    enlace.textContent = "Más información";
    p.appendChild(enlace);

    var botones = document.createElement("div");
    botones.className = "aviso-cookies__botones";
    [["Aceptar", "si", "boton"], ["Rechazar", "no", "boton boton--claro"]].forEach(function (b) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = b[2];
      btn.textContent = b[0];
      btn.addEventListener("click", function () { decidir(b[1]); });
      botones.appendChild(btn);
    });

    aviso.appendChild(p);
    aviso.appendChild(botones);
    document.body.appendChild(aviso);
  }

  function preferencias() {
    if (!ga4Disponible()) return false;
    mostrarAviso();
    return true;
  }

  // ---- Arranque -------------------------------------------------------------------------
  function iniciar() {
    document.addEventListener("click", alClic, true);

    // Cualquier elemento con data-analitica-preferencias reabre el aviso (aviso de privacidad).
    Array.prototype.forEach.call(document.querySelectorAll("[data-analitica-preferencias]"), function (b) {
      if (!ga4Disponible()) { b.hidden = true; return; }
      b.addEventListener("click", function (ev) { ev.preventDefault(); preferencias(); });
    });

    if (ga4Disponible()) {
      var decision = leer("localStorage", CLAVE_CONSENTIMIENTO);
      if (decision === "si") cargarGA4();
      else if (decision !== "no") mostrarAviso();
    }

    var utm = capturarUtm();
    if (utm) {
      var origen = "";
      try { origen = document.referrer ? new URL(document.referrer).hostname : ""; } catch (e) { /* sin origen */ }
      evento("llegada_campana", { destino: origen });
    }
  }

  window.Analitica = { evento: evento, preferencias: preferencias };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
