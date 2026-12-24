/* Una sola entrada al Diagnostico expres (A4): sdda/diagnostico.html lleva a /diagnostico-expres/
   y conserva la campana (?utm_...). En archivo aparte porque la CSP no permite scripts en linea. */
location.replace("../diagnostico-expres/" + location.search + location.hash);
