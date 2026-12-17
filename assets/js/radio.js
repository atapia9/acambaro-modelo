/* radio.js — cuenta la primera reproduccion de cada episodio por visita (analitica propia,
   sin datos personales) y detiene un episodio cuando empieza otro. Ver docs/radio.md. */
(function () {
  "use strict";
  var contados = {};
  document.addEventListener("play", function (ev) {
    var a = ev.target, ep = a.dataset && a.dataset.episodio;
    if (!ep) return;
    Array.prototype.forEach.call(document.querySelectorAll("audio[data-episodio]"), function (o) {
      if (o !== a) o.pause();
    });
    if (contados[ep]) return;
    contados[ep] = true;
    if (window.Analitica) window.Analitica.evento("radio_reproduccion", { destino: ep });
  }, true);
})();
