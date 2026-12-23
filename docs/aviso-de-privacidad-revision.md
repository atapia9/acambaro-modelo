# Aviso de privacidad — qué cambió y qué debe revisar una persona

**Fecha:** 21 de septiembre de 2026.
**Estado: BORRADOR.** No es asesoría legal ni un aviso listo para publicar. Lo revisa una persona
antes de que se publique el primer negocio real. Este documento existe para que esa persona vea qué se
cambió, qué hace hoy el sistema (para que pueda comprobarlo) y qué decisiones quedan abiertas.

## 1. Por qué se actualizó

El aviso solo cubría a quien pide un espacio de anunciante. Pero el formulario de `anunciar.html` ya
pide «Autorizo la publicacion de estos datos en el directorio» y enlaza a este aviso, y el conector con la
base de negocios del proyecto (privada) va a publicar fichas de negocios reales. Eso es tratamiento nuevo:
se publican datos de negocios (que en una persona física pueden identificarla) y se guardan los de quien
autoriza.

## 2. Qué cambió en `aviso-de-privacidad.html`

| Sección | Cambio | Qué del sistema lo respalda |
|---|---|---|
| Qué datos se recaban | Se agregan los de quien autoriza (nombre, cargo, medio, fecha; no se publican) y los de la ficha (sí se publican) | Tabla `publicacion` de la base; el exportador solo saca una lista fija de campos |
| De dónde vienen los datos (nueva) | Los da el representante o vienen del DENUE (INEGI) | La base parte del DENUE; el sitio cita la fuente en el pie cuando hay negocios reales |
| Para qué se usan | Se agregan publicar la ficha, guardar constancia de la autorización e invitar a negocios del DENUE | Orden `autorizar`; el contacto en frío es parte del flujo de captación |
| Qué se publica y qué no (nueva) | Aclara qué sale y que lo publicado es público y copiable | Lista blanca del exportador; representante, cargo, medio, fecha y notas nunca salen |
| Con quién se comparten | Aclara que la ficha es pública por decisión del negocio | — |
| Cómo ejercer tus derechos | Se agregan cambio de ficha, baja, borrado y no volver a contactar | `retirar` la saca del directorio y conserva la autorización; `retirar --purgar` borra también quién autorizó; el estado `no contactar` registra la negativa a ser contactado |

## 3. Lo que hace el sistema hoy (comprobable)

- Una ficha solo se exporta si alguien la dio de alta con `autorizar`, que exige quién autorizó y por qué medio.
- El teléfono y el WhatsApp solo se publican si se dieron o se pidió copiar los que ya se tenían; no se copian solos.
- El JSON público no lleva razón social, correo, tamaño, coordenadas, representante, cargo, medio ni notas.
- Retirar una ficha la quita del directorio en la siguiente exportación, pero **conserva** el registro de la autorización y de la baja.
- `retirar --purgar` borra la ficha y con ella quién autorizó. No se puede deshacer.
- El proceso es manual: la baja no es inmediata, depende de que se exporte y se suba el archivo.
- Al dar de alta, el representante recibe un token que es su contraseña para cambios y bajas. Se guarda solo su huella,
  no el token; cambiar o retirar una ficha lo exige, y si se comprobó la identidad de otra forma queda anotado. Al retirar
  la ficha el token se anula (`docs/decision-dueno-de-la-ficha.md` §9).
- Un negocio marcado `no contactar` queda fuera de las hojas de enriquecimiento y `autorizar` avisa; no desaparece
  de la base ni de los libros de trabajo.

## 4. Puntos abiertos para quien revise (no los resolví)

1. **Correo y domicilio completo del responsable.** El aviso dice «escribe al correo de contacto de SDDA» pero no
   hay un correo. Tampoco hay un domicilio más allá de la ciudad.
2. **Marco legal y autoridad vigentes.** No cité leyes ni artículos. La normativa federal de datos personales
   cambió en 2025; conviene confirmar el texto vigente y qué autoridad corresponde antes de nombrarlas.
3. **Finalidades y negativa.** Falta decidir cuáles son finalidades principales y cuáles secundarias (por ejemplo,
   «invitar a negocios a aparecer» y «mejorar el directorio»), y el mecanismo para negarse a las secundarias.
4. **Plazo de conservación.** No hay uno definido: hoy el registro de la autorización se conserva hasta que
   alguien pide su borrado. Falta fijar un plazo, y si aplica algún periodo de bloqueo antes de borrar.
5. **Aviso en el primer contacto.** Los datos que vienen del DENUE son datos obtenidos de una fuente pública, y
   se usan para escribir al negocio. Falta definir cómo se entrega el aviso en ese primer contacto (enlace en el
   primer WhatsApp, llamada o correo).
6. **Terceros que alojan los datos.** El aviso dice que no se comparte con terceros para mercadotecnia. Pero la
   base con los datos de quien autoriza vive en un repositorio privado de GitHub, y el sitio del modelo se sirve
   desde GitHub Pages. El sitio final (WordPress) tendrá otro proveedor. Falta decidir si esos proveedores deben
   nombrarse y si hace falta algún compromiso con ellos.
7. **Personas físicas y morales.** La ficha de una persona moral no son datos personales; la de una persona física
   con actividad empresarial sí puede serlo. El borrador lo dice en general; falta decidir si se distingue.
8. **Respuesta a solicitudes.** Se dejó el plazo de 20 días hábiles que ya tenía el aviso, y «la siguiente
   actualización del directorio» para retirar una ficha. Falta confirmar que ambos se pueden cumplir en la
   práctica con el proceso manual.
9. **Cómo se respalda «no se le vuelve a escribir».** El seguimiento de contactos de la base no distinguía «no me
   interesa» de «no me contacten» (una oposición), así que se agregó el estado `no contactar`. Las hojas de
   enriquecimiento lo dejan fuera y `autorizar` avisa si un negocio lo tiene. Lo que sigue abierto: no es un candado,
   porque una lista que no filtre por `pendiente` lo sigue mostrando, así que depende de que quien contacte filtre; y
   falta definir quién y cómo registra una negativa que llega por otro canal (por ejemplo, al correo de contacto).

10. **El texto de consentimiento del formulario.** En `anunciar.html`, la casilla «Autorizo la publicacion de estos
    datos…» y el párrafo que la antecede (que enumera lo que se publica y lo que no) son el consentimiento en sí, y
    los redactó Claude junto con el aviso. Deben coincidir con el aviso y revisarlos la misma persona.

## 4 bis. Revisión del 2 de diciembre de 2026: el DENUE como semilla del directorio (rama `PROD`)

**Estado: APLICADO EN LA RAMA `PROD`** (fase 8, 2 de diciembre de 2026), no publicado: `aviso-de-privacidad.html`
de `main` no cambia hasta fusionar. Armando decidió (D1 de `docs/plan-denue-prod.md`) publicar fichas tomadas del DENUE
**sin autorización previa del negocio** y modificar el aviso para decirlo. El texto sigue el de `docs/plan-denue-prod.md`
§i, con tres precisiones tomadas del código: la categoría y el código postal también se publican completos; un negocio
que falta en dos ediciones seguidas del DENUE deja de mostrarse; y de las solicitudes de «¿Es tu negocio?» solo se
conserva la constancia de la aprobación o de la baja. Debe publicarse junto con la primera ficha del DENUE
(`deploy/directorio/INSTALAR.md`, paso 9). **La revisión legal sigue pendiente** y conviene hacerla antes de fusionar `PROD`
con `main`.

**Qué cambia en el tratamiento:**

| Hoy (§2 y §3) | Con la rama `PROD` |
|---|---|
| «Nada de esto se publica sin la autorización de su representante» | Se publica una ficha por cada negocio del DENUE en Acámbaro. Completos: nombre comercial, actividad, categoría, colonia y código postal. **Enmascarados** (tres primeros caracteres y una marca de largo fijo) hasta que el titular los apruebe o los corrija: teléfono, correo, sitio web, calle y número, razón social de persona moral, y el nombre comercial si parece el de una persona. No se publican: razón social de persona física y coordenadas |
| La base vive en un repositorio privado de GitHub | La base vive en la VM de Google Cloud en Estados Unidos que ya aloja los formularios |
| El JSON público no lleva razón social, correo ni coordenadas | Lleva la razón social de persona moral y el correo **enmascarados**; sigue sin coordenadas |
| La baja depende de que alguien exporte y suba el archivo | La baja por el botón «¿Es tu negocio?» oculta la ficha de inmediato y la sincronización no la vuelve a publicar |
| Invitar a los negocios del DENUE | Uno por uno y por medio de una persona de SDDA. Teléfonos y correos del DENUE nunca para campañas masivas o automatizadas (D4) |
| — | Nuevo formulario «¿Es tu negocio?» (aprobar, reclamar, corregir, baja): nombre, cargo, teléfono, correo opcional y lo que pide. Se borra a los 12 meses, salvo la constancia de la autorización o de la baja |
| — | Cada ficha cita al INEGI como fuente, con la edición y las fechas, y aclara que el directorio no es un producto oficial ni avalado por el INEGI |

**Puntos abiertos nuevos para quien revise** (se suman a los diez de §4):

11. **Publicar sin consentimiento datos tomados de una fuente de acceso público.** El DENUE es público, pero publicar el
    nombre, la actividad y la colonia de un negocio que no lo pidió es un tratamiento propio de SDDA. Falta confirmar con
    la normativa vigente (§4, punto 2) si basta con informarlo en el aviso y ofrecer la baja inmediata.
12. **Personas físicas.** El enmascarado protege el teléfono, el correo, la calle y el nombre del dueño cuando el DENUE
    lo usa como nombre del negocio. Pero el nombre comercial, la actividad y la colonia de un negocio pequeño pueden
    bastar para identificar a una persona. ¿Es suficiente? Se relaciona con el punto 7.
13. **El consentimiento del formulario «Aprobar la publicación de mis datos».** La casilla y su texto son el
    consentimiento para publicar cada dato completo. Los redactará Claude en la fase 6; debe revisarlos la misma persona,
    igual que el punto 10.
14. **Proveedor y lugar.** La base se agrega a la VM de Google Cloud en Estados Unidos que el aviso ya menciona para los
    formularios. Falta decidir si hay que nombrar la base aparte (se relaciona con el punto 6).

## 5. Lo que este borrador no cubre

- El formulario de diagnóstico (`sdda/diagnostico.html`) y la clasificación SCIAN por MCP: hoy no envían nada. Sus
  documentos (`crm-diagnostico-integracion.md` y `mcp-clasificacion-integracion.md`, §6 y §7 en ambos) ya dicen que
  el aviso debe actualizarse **antes** de conectarlos.
- Cookies o analítica: el sitio no usa ninguna.

---
Este material se elaboró con asistencia de Claude (Anthropic).

## Asistente de Telegram (8 de diciembre de 2026)

Elaborado con asistencia de Claude (Anthropic). **Pendiente de revisión.** El apartado se redactó a partir del
flujo «Agente de Atención Inicial», que corre en n8n Cloud. El 10 de diciembre se actualizaron los encargados
(n8n, Anthropic y Google; Proton ya no interviene). Queda abierto:

1. **Plazo de 12 meses:** no hay borrado automático de la hoja de prospectos ni de los correos; hay que hacerlo a mano.
2. **Aviso en el primer contacto:** el bot pide datos sin mostrar el enlace al aviso. Falta ponerlo en su bienvenida.
3. **Correo de la cita:** enlaza la copia del aviso en `atapia9.github.io`; conviene apuntarlo al sitio.
4. **Calendario:** en cada mensaje el flujo manda al modelo el calendario completo de Armando. Revisar que el
   enlace compartido solo muestre horarios ocupados, sin títulos ni invitados.

## Odoo CRM y Notion (11 de diciembre de 2026)

Elaborado con asistencia de Claude (Anthropic). **Pendiente de revisión de Indyra Tapia; no publicar antes.**
Desde el 11 de diciembre los datos de prospectos también llegan a Odoo CRM (plan One App Free, base
`acambarocommx`): por copia del aviso del asistente de Telegram, por el nodo «Crear lead en Odoo» del flujo del
Diagnóstico exprés, por reenvío al alias `prospectos@acambarocommx.odoo.com` y por la carga de 25 negocios del
DENUE (SDDA 16 y 17 en el proyecto). Notion guarda la lista de trabajo de prospectos y las notas de cada
diagnóstico. Esta rama agrega a Odoo y a Notion como encargados en el aviso general y en el del Diagnóstico
exprés. Queda abierto:

1. **Entidad y región de Odoo.** La política de privacidad de Odoo nombra a Odoo S.A. (Chaussée de Namur 40,
   1367 Grand-Rosière, Bélgica). Para la región América indica servidores en Estados Unidos y Canadá y respaldos
   en Europa (Francia y Países Bajos) y Canadá. No se pudo confirmar en qué región quedó `acambarocommx`
   [POR VERIFICAR en odoo.com, «Mis bases de datos», o con soporte de Odoo]. Por eso el texto solo dice «fuera de
   México», que es cierto para cualquier región de Odoo. Tampoco se revisó qué acuerdo de tratamiento de datos
   aplica al plan gratuito [POR VERIFICAR].
2. **Nueva finalidad: proponer servicios de SDDA a negocios del DENUE.** Es la prospección de SDDA 17. Para que no
   se contradiga, la frase «no se usan para enviar publicidad ni campañas masivas o automatizadas» quedó como «no
   se usan para campañas masivas ni automatizadas». Es una decisión de Armando con Indyra. Mientras no se publique,
   ningún prospecto del DENUE se contacta (en Notion siguen con «Aprobado para contacto» = No).
3. **Plazos en Odoo y Notion [PROPUESTA].** Los mismos que la solicitud de origen; los negocios del DENUE, 12 meses
   sin respuesta. Odoo y Notion no borran solos: hay que hacerlo a mano. En Odoo no se puede instalar otra app
   (como Automatizaciones) sin que la base deje de ser gratuita.
4. **Registros del Exprés sin la casilla de servicios (resuelto el 11 de diciembre).** El aviso del Exprés promete
   que, sin la casilla, no se ofrecen servicios. Desde el 11 de diciembre, n8n manda esos registros al alias
   `prospectos-sin-permiso@acambarocommx.odoo.com`, que crea el lead con la etiqueta «Sin permiso de contacto»
   (SDDA 16 §2.2 y §3.2). Si la columna del formulario cambia, el registro se va a ese alias: falla del lado
   seguro. Falta probarlo con un registro real del formulario.
5. **Enriquecimiento automático de Odoo.** Odoo manda el correo del registro a su servicio
   (`iap-services.odoo.com`) y agrega datos públicos de la empresa; omite correos de proveedores como Gmail.
   Armando lo dejó en automático el 11 de diciembre. Revisar si se mantiene.
6. **Notion.** Se nombra como Notion, de Notion Labs, con servidores fuera de México [POR VERIFICAR región].
7. **Aviso del Diagnóstico exprés, sección 7.** Además de Odoo y Notion se corrigió lo que ya no coincidía con
   n8n (SDDA 15): Google AI Studio cambia por Anthropic (Claude), y se agregan n8n y Gmail. Resend se dejó
   [POR VERIFICAR si el Exprés todavía lo usa]. Se quitó «sin recibir su nombre ni sus datos de contacto» porque
   no se revisó qué datos recibe hoy el modelo; revisar el nodo «Message a model» antes de volver a decirlo.
8. **Al publicar:** poner la fecha del día en los dos avisos. El aviso del Exprés (sección 8) promete avisar por
   correo a la base de contactos activos. Su texto vive en dos repositorios (`diagnostico-expres`, publicado en
   GitHub Pages, y `acambaro-modelo/diagnostico-expres/`): los dos PR van juntos.

## Proton Calendar en las citas (20 de diciembre de 2026)

Elaborado con asistencia de Claude (Anthropic); pendiente de revisión legal. El aviso no decía quién guarda las
reservas de `/citas/`, que se hacen en la página de reservas de Proton Calendar.

**Se agregó** el dato (nombre, correo y horario), la finalidad y el apartado «Citas (Proton Calendar)». Fuentes:
[política de privacidad de Proton Calendar](https://proton.me/es-419/calendar/privacy-policy) (servidores en Suiza,
Alemania o Noruega) y [ayuda de reservas](https://proton.me/support/calendar-appointment-scheduling) (se piden nombre y
correo), consultadas el 20 de diciembre de 2026.

**Por confirmar en la revisión:**

1. **Plazo de 12 meses para las citas** [PROPUESTA]: es el mismo de los formularios. Proton no borra solo; hay que
   hacerlo a mano en la revisión mensual.
2. **Papel de Proton:** el texto lo trata como encargado que actúa por cuenta de SDDA.
3. **Directorio:** «De donde vienen los datos», «Para que se usan» y «Que se publica y que no» todavía dicen que se
   publica una ficha del DENUE aunque su dueño no la haya pedido. Armando decidió el 20 de diciembre mostrar solo
   negocios con autorización expresa. Esos apartados se ajustan cuando se ejecute la des-publicación (C16 de la lista
   de lanzamiento), no antes, para que el aviso describa lo que el sitio hace.
4. **Copias de respaldo (C7):** el aviso agrega que el servidor se respalda en copias cifradas que duran 30 días.
   El respaldo se instaló y se probó el 20 de diciembre de 2026 (PR #34), así que la frase ya es cierta.
5. **Llamada del Diagnóstico exprés:** Armando decidió el 20 de diciembre que el Diagnóstico exprés es un formulario más
   una llamada gratuita de 30 minutos (PR #39). El aviso de `/diagnostico-expres/` solo menciona el envío del
   diagnóstico por correo. Falta agregar la llamada a la finalidad necesaria y decir qué dato se usa para agendarla, en
   los dos repositorios y en el texto del formulario de Google.
