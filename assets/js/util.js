/* util.js — helpers compartidos por directorio.js, espacios.js, levantamiento.js y
   diagnostico.js: crear elementos, pedir un JSON siempre fresco, armar el boton de
   WhatsApp y enviar un formulario al receptor del sitio.
   JavaScript vanilla, sin dependencias. Se carga antes que esos scripts y expone
   su API en `window.Util` (variable global unica de todo el sitio). */

(function () {
  "use strict";

  function el(tag, clase, texto) {
    var n = document.createElement(tag);
    if (clase) n.className = clase;
    if (texto != null) n.textContent = texto;
    return n;
  }

  // Version fresca del archivo: al editar un data/*.json y recargar se ve el cambio.
  function traer(ruta) {
    return fetch(ruta, { cache: "no-store" }).then(function (r) { return r.json(); });
  }

  // Directorio: primero /datos/directorio.json (lo genera la VM desde el DENUE, rama PROD); si no
  // existe, el de ejemplo de data/. "origen" dice cual se uso: "datos" o "ejemplo".
  function traerDirectorio() {
    return traer("/datos/directorio.json").then(function (d) {
      if (!d || !Array.isArray(d.negocios)) throw new Error("sin datos");
      d.origen = "datos";
      return d;
    }).catch(function () {
      return traer("data/directorio.json").then(function (d) { d.origen = "ejemplo"; return d; });
    });
  }

  // Enlace de WhatsApp identico en la banda de destacados, los espacios de
  // categoria y la ficha de negocio; solo cambia la clase que trae el estilo.
  function botonWhatsApp(numero, clase) {
    var a = el("a", clase, "Escribir por WhatsApp");
    // El numero viene de data/*.json: solo se aceptan digitos (10 a 15), para que
    // un dato mal capturado no pueda armar otra ruta u otro destino en el enlace.
    var limpio = String(numero == null ? "" : numero).replace(/\D/g, "");
    if (!/^\d{10,15}$/.test(limpio)) { a.hidden = true; return a; }
    a.href = "https://wa.me/" + limpio;
    a.rel = "noopener noreferrer";
    a.target = "_blank";
    return a;
  }

  // Manda un formulario al receptor del propio sitio (/api/<nombre>, ver
  // deploy/formularios/formularios.py). Siempre resuelve con { ok, error }: nunca rechaza,
  // para que cada formulario solo tenga que pintar el mensaje.
  function enviarFormulario(nombre, datos) {
    return fetch("/api/" + nombre, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
      cache: "no-store"
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.ok && j.ok) {
          if (window.Analitica) window.Analitica.evento("formulario_enviado", { destino: nombre });
          // estado y mensaje: los usa /api/ficha ("baja_aplicada" o "pendiente"); los demas no los mandan.
          return { ok: true, estado: j.estado, mensaje: j.mensaje };
        }
        if (r.status === 429) return { ok: false, error: "Ya recibimos varios envios desde aqui. Intente de nuevo en unos minutos." };
        return { ok: false, error: j.error || "No se pudo enviar." };
      });
    }).catch(function () {
      return { ok: false, error: "No se pudo conectar con el sitio." };
    });
  }

  window.Util = { el: el, traer: traer, traerDirectorio: traerDirectorio, botonWhatsApp: botonWhatsApp,
                  enviarFormulario: enviarFormulario };
})();
