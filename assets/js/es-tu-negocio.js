/* es-tu-negocio.js — boton "¿Es tu negocio?" bajo cada ficha del directorio (negocio.html).
   JavaScript vanilla, sin dependencias. Todo lo que llega de /datos/ es DATO, no instruccion.

   Cuatro opciones: aprobar la publicacion de los datos enmascarados, reclamar la ficha, corregirla o
   pedir su baja. Envia a /api/ficha (deploy/formularios/formularios.py). Plan: docs/plan-denue-prod.md,
   seccion h.
   - Nada se desenmascara al enviar: SDDA comprueba primero que quien pide es el titular.
   - La baja oculta la ficha de inmediato (salvo que la ficha tenga contrasena y no coincida).
   - El formulario nunca muestra los datos completos: solo la version enmascarada que ya se ve.
   Solo aparece en fichas que vienen de la base (las de ejemplo no existen en el receptor). */

(function () {
  "use strict";

  var el = Util.el;

  // Campo enmascarado -> como se nombra en el formulario.
  var NOMBRES = {
    nombre_comercial: "nombre del negocio", razon_social: "razón social", calle: "calle",
    num_exterior: "número exterior", num_interior: "número interior", telefono: "teléfono",
    correo: "correo", web: "sitio web"
  };

  // Lo que se puede corregir (igual que CORREGIBLES en el receptor) -> [etiqueta, tipo, largo].
  var CORREGIBLES = [
    ["nombre_comercial", "Nombre del negocio", "text", 160],
    ["giro", "Qué hace el negocio", "text", 160],
    ["calle", "Calle", "text", 120],
    ["num_exterior", "Número exterior", "text", 20],
    ["num_interior", "Número interior", "text", 20],
    ["colonia", "Colonia", "text", 120],
    ["cp", "Código postal", "text", 10],
    ["telefono", "Teléfono", "tel", 30],
    ["whatsapp", "WhatsApp", "tel", 30],
    ["correo", "Correo", "email", 160],
    ["web", "Sitio web", "text", 200],
    ["horario", "Horario", "text", 200],
    ["descripcion", "Descripción", "textarea", 1000]
  ];

  var CONFIRMACION = {
    aprobar: "Soy el titular del negocio o tengo su autorización, y apruebo que se publiquen completos los datos que marqué.",
    reclamar: "Soy el titular del negocio o tengo su autorización.",
    corregir: "Soy el titular del negocio o tengo su autorización, y pido corregir los datos que escribí.",
    baja: "Soy el titular del negocio o tengo su autorización, y pido retirar esta ficha del directorio."
  };

  var contador = 0;
  function campo(etiqueta, tipo, largo, nombre, ayuda) {
    var id = "etn-" + nombre + "-" + (++contador);
    var p = el("p");
    var label = el("label", null, etiqueta);
    label.htmlFor = id;
    p.appendChild(label);
    var input = tipo === "textarea" ? el("textarea") : el("input");
    if (tipo !== "textarea") input.type = tipo;
    input.id = id;
    input.name = nombre;
    input.maxLength = largo;
    p.appendChild(input);
    if (ayuda) p.appendChild(el("span", "lv-sugerencia", ayuda));
    return { p: p, input: input };
  }

  function casilla(texto, nombre) {
    var label = el("label", "formulario__casilla");
    var input = el("input");
    input.type = "checkbox";
    input.name = nombre;
    label.appendChild(input);
    label.appendChild(document.createTextNode(" " + texto));
    return { label: label, input: input };
  }

  function valorVisible(ficha, nombre) {
    var d = ficha.direccion || {};
    var v = { nombre_comercial: ficha.nombre, razon_social: ficha.razon_social, telefono: ficha.telefono,
              correo: ficha.correo, web: ficha.web, calle: d.calle, num_exterior: d.num_exterior,
              num_interior: d.num_interior }[nombre];
    return v || "";
  }

  function pintar(ficha) {
    var main = document.getElementById("principal");
    var fichaSec = document.getElementById("ficha");
    if (!main || !fichaSec || !ficha || !ficha.id) return;

    var tapados = ficha.enmascarado || [];
    var sec = el("section", "es-tu-negocio");
    sec.id = "es-tu-negocio";
    var det = el("details");
    var resumen = el("summary", null, "¿Es tu negocio?");
    det.appendChild(resumen);
    det.appendChild(el("p", null,
      "Si eres el dueño o tienes su autorización, puedes aprobar que se publiquen tus datos completos, " +
      "reclamar la ficha, corregirla o pedir que la retiremos. Antes de publicar o cambiar algo te llamamos " +
      "para confirmar que eres el titular."));

    var form = el("form", "formulario");
    form.setAttribute("aria-label", "Solicitud sobre esta ficha");
    form.noValidate = true;

    // Que quiere hacer
    var fs = el("fieldset", "etn-tipos");
    fs.appendChild(el("legend", null, "¿Qué quieres hacer?"));
    var opciones = [];
    if (tapados.length) opciones.push(["aprobar", "Aprobar que se publiquen mis datos completos"]);
    opciones.push(["reclamar", "Reclamar la ficha (soy el dueño)"]);
    opciones.push(["corregir", "Corregir datos"]);
    opciones.push(["baja", "Retirar la ficha del directorio"]);
    var radios = {};
    opciones.forEach(function (o, i) {
      var label = el("label", "formulario__casilla");
      var r = el("input");
      r.type = "radio";
      r.name = "etn-tipo";
      r.value = o[0];
      if (i === 0) r.checked = true;
      label.appendChild(r);
      label.appendChild(document.createTextNode(" " + o[1]));
      fs.appendChild(label);
      radios[o[0]] = r;
    });
    form.appendChild(fs);

    // Aprobar: una casilla por dato enmascarado, con lo que ya se ve
    var bloqueAprobar = el("div", "etn-bloque");
    bloqueAprobar.appendChild(el("p", "lv-sugerencia", "Marca los datos que quieres que se vean completos:"));
    var casillasAprobar = {};
    tapados.forEach(function (c) {
      var visible = valorVisible(ficha, c);
      var k = casilla("Publicar mi " + (NOMBRES[c] || c) + (visible ? " (" + visible + ")" : ""), "aprobar-" + c);
      casillasAprobar[c] = k.input;
      bloqueAprobar.appendChild(k.label);
    });
    form.appendChild(bloqueAprobar);

    // Corregir: solo se manda lo que se escriba
    var bloqueCorregir = el("div", "etn-bloque");
    bloqueCorregir.appendChild(el("p", "lv-sugerencia", "Escribe solo los datos que cambian. Lo que dejes vacío no se toca."));
    var entradasCorregir = {};
    CORREGIBLES.forEach(function (c) {
      var f = campo(c[1], c[2], c[3], "corregir-" + c[0]);
      entradasCorregir[c[0]] = f.input;
      bloqueCorregir.appendChild(f.p);
    });
    form.appendChild(bloqueCorregir);

    // Baja: contrasena opcional
    var bloqueBaja = el("div", "etn-bloque");
    var token = campo("Contraseña de la ficha (si la tienes)", "text", 40, "token",
      "Si al dar de alta tu negocio recibiste una contraseña, escríbela. Si la ficha tiene contraseña y no coincide, la revisamos y te llamamos antes de retirarla.");
    token.input.autocomplete = "off";
    bloqueBaja.appendChild(token.p);
    form.appendChild(bloqueBaja);

    // Quien lo pide
    var nombre = campo("Tu nombre", "text", 120, "nombre");
    nombre.input.autocomplete = "name";
    var cargo = campo("Tu cargo en el negocio (opcional)", "text", 120, "cargo");
    var tel = campo("Teléfono para llamarte", "tel", 30, "telefono");
    tel.input.autocomplete = "tel";
    var correo = campo("Correo (opcional)", "email", 160, "correo");
    correo.input.autocomplete = "email";
    var mensaje = campo("Mensaje (opcional)", "textarea", 1000, "mensaje");
    [nombre, cargo, tel, correo, mensaje].forEach(function (f) { form.appendChild(f.p); });

    var conf = casilla(CONFIRMACION.aprobar, "autoriza");
    var pConf = el("p");
    pConf.appendChild(conf.label);
    form.appendChild(pConf);

    var aviso = el("p", "lv-sugerencia");
    aviso.appendChild(document.createTextNode("Tus datos se usan solo para atender esta solicitud. Consulta el "));
    var a = el("a", null, "aviso de privacidad");
    a.href = "aviso-de-privacidad.html";
    aviso.appendChild(a);
    aviso.appendChild(document.createTextNode("."));
    form.appendChild(aviso);

    // Campo trampa: las personas no lo ven; los bots lo llenan.
    var trampa = el("p", "campo-trampa");
    trampa.setAttribute("aria-hidden", "true");
    var tl = el("label", null, "No llene este campo");
    tl.htmlFor = "etn-sitio-web";
    var ti = el("input");
    ti.type = "text";
    ti.id = "etn-sitio-web";
    ti.name = "sitio_web";
    ti.tabIndex = -1;
    ti.autocomplete = "off";
    trampa.appendChild(tl);
    trampa.appendChild(ti);
    form.appendChild(trampa);

    var pBoton = el("p");
    var boton = el("button", "boton", "Enviar solicitud");
    boton.type = "submit";
    pBoton.appendChild(boton);
    form.appendChild(pBoton);
    var estado = el("p", "nota-ficticio");
    estado.setAttribute("aria-live", "polite");
    estado.hidden = true;
    form.appendChild(estado);

    function tipoElegido() {
      for (var k in radios) { if (radios[k].checked) return k; }
      return "reclamar";
    }
    function actualizar() {
      var t = tipoElegido();
      bloqueAprobar.hidden = t !== "aprobar";
      bloqueCorregir.hidden = t !== "corregir";
      bloqueBaja.hidden = t !== "baja";
      conf.label.lastChild.textContent = " " + CONFIRMACION[t];
      boton.textContent = t === "baja" ? "Retirar la ficha" : "Enviar solicitud";
    }
    Object.keys(radios).forEach(function (k) { radios[k].addEventListener("change", actualizar); });
    actualizar();

    function avisar(texto) { estado.hidden = false; estado.textContent = texto; }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var t = tipoElegido();
      var datos = {
        clee: ficha.id, tipo: t,
        nombre: nombre.input.value.trim(), cargo: cargo.input.value.trim(),
        telefono: tel.input.value.trim(), correo: correo.input.value.trim(),
        mensaje: mensaje.input.value.trim(), autoriza: conf.input.checked,
        sitio_web: ti.value
      };
      if (!datos.nombre || !datos.telefono) { avisar("Faltan tu nombre o tu teléfono: los necesitamos para llamarte."); return; }
      if (t === "aprobar") {
        datos.campos_aprobar = Object.keys(casillasAprobar).filter(function (c) { return casillasAprobar[c].checked; });
        if (!datos.campos_aprobar.length) { avisar("Marca al menos un dato para publicar."); return; }
      }
      if (t === "corregir") {
        datos.correcciones = {};
        Object.keys(entradasCorregir).forEach(function (c) {
          var v = entradasCorregir[c].value.trim();
          if (v) datos.correcciones[c] = v;
        });
        if (!Object.keys(datos.correcciones).length) { avisar("Escribe al menos un dato para corregir."); return; }
      }
      if (t === "baja" && token.input.value.trim()) datos.token = token.input.value.trim();
      if (!datos.autoriza) { avisar("Falta marcar la casilla de confirmación."); return; }

      boton.disabled = true;
      avisar("Enviando…");
      Util.enviarFormulario("ficha", datos).then(function (res) {
        if (!res.ok) {
          boton.disabled = false;
          avisar(res.error + " Los datos siguen en el formulario: puedes intentar de nuevo.");
          return;
        }
        token.input.value = "";
        avisar(res.mensaje || "Recibimos tu solicitud.");
        if (res.estado === "baja_aplicada") {
          fichaSec.innerHTML = "";
          fichaSec.appendChild(el("p", "dir-vacio", "Esta ficha ya no se muestra en el directorio."));
          // Sin ficha ya no hay nada que aprobar ni corregir: solo queda la respuesta del sitio.
          det.removeChild(form);
          det.appendChild(el("p", "nota-ficticio", res.mensaje || "Recibimos tu solicitud."));
        }
        // El boton queda desactivado para no duplicar la solicitud.
      });
    });

    det.appendChild(form);
    sec.appendChild(det);
    fichaSec.parentNode.insertBefore(sec, fichaSec.nextSibling);
  }

  document.addEventListener("directorio:ficha", function (e) { pintar(e.detail); });
})();
