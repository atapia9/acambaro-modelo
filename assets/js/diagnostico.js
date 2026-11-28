/* diagnostico.js — formulario de diagnostico Express de SDDA, en sdda/diagnostico.html.
   JavaScript vanilla, sin dependencias (usa Util.enviarFormulario de util.js).

   Al dar clic en "Enviar solicitud" arma el "lead" con la forma fija de
   docs/crm-diagnostico-integracion.md (seccion 4) y lo manda a /api/diagnostico, el
   receptor del propio sitio (deploy/formularios/formularios.py). El receptor lo guarda
   en el servidor y avisa por correo a SDDA. Si mas adelante se conecta un CRM, se hace
   del lado del receptor, sin cambiar este archivo ni la forma del lead. */

(function () {
  "use strict";

  var CODIGO_TAMANO = {
    "Menos de 5": "menos-5",
    "De 5 a 20": "5-20",
    "De 21 a 50": "21-50",
    "Mas de 50": "mas-50"
  };

  document.addEventListener("DOMContentLoaded", function () {
    var boton = document.getElementById("diag-enviar");
    var confirmacion = document.getElementById("diag-confirmacion");
    if (!boton) return;

    function avisar(texto) {
      if (!confirmacion) return;
      confirmacion.hidden = false;
      confirmacion.textContent = texto;
    }

    boton.addEventListener("click", function () {
      var tamanoTexto = document.getElementById("f-empleados").value;
      var trampa = document.getElementById("f-sitio-web");
      var lead = {
        nombre_contacto: document.getElementById("f-nombre").value.trim(),
        nombre_negocio: document.getElementById("f-negocio").value.trim(),
        telefono: document.getElementById("f-tel").value.trim(),
        tamano_equipo: CODIGO_TAMANO[tamanoTexto] || "",
        tema: document.getElementById("f-tema").value.trim(),
        origen: "sdda-diagnostico-45min",
        pagina: location.pathname,
        estado_inicial: "nuevo",
        fecha_solicitud: new Date().toISOString(),
        sitio_web: trampa ? trampa.value : ""
      };

      if (!lead.nombre_contacto || !lead.telefono) {
        avisar("Faltan nombre o telefono: sin ellos no se puede confirmar la llamada.");
        return;
      }

      boton.disabled = true;
      avisar("Enviando…");
      Util.enviarFormulario("diagnostico", lead).then(function (res) {
        if (res.ok) {
          avisar("Listo, recibimos su solicitud. Le llamamos al " + lead.telefono + " para agendar la sesion.");
          return; // el boton queda desactivado para no duplicar la solicitud
        }
        boton.disabled = false;
        avisar(res.error + " Sus datos siguen en el formulario: puede intentar de nuevo.");
      });
    });
  });
})();
