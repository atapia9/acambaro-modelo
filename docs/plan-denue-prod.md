# Plan: el DENUE como semilla del directorio (rama `PROD`)

**Fecha:** 2 de diciembre de 2026.
**Estado: PROPUESTA, en espera de aprobación de Armando.** No se ha escrito código. Nada de esto toca `main` ni la VM.
**Rama:** `PROD`, creada desde `6f55bfa` («Estado: correccion del modo oscuro en los formularios»).

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por [nombre].

Lo marcado **POR VERIFICAR** no lo pude comprobar desde aquí (no consulté la API del INEGI ni entré a la VM). No es un dato:
es lo que hay que confirmar antes de construir esa parte.

---

## 0. Lo que tienes que decidir antes de que construya

Hay cuatro puntos en los que este plan **contradice algo que ya está decidido o publicado**. Los marco aquí para que no
queden enterrados en las secciones:

| # | Choque | Dónde está lo que dice hoy | Mi recomendación |
|---|---|---|---|
| D1 | Publicar fichas del DENUE **sin autorización** del negocio (estado `sin_verificar`) | Aviso de privacidad, «De dónde vienen los datos»: *«Nada de esto se publica sin la autorización de su representante»*. `decision-dueno-de-la-ficha.md` §6: el teléfono *«no se copia del DENUE»* | Publicar, pero solo con lo que el INEGI ya hace público y con las reglas de §f. **No antes** de cambiar el aviso (§i) y de que la revisión legal lo vea |
| D2 | Quién es dueño de la ficha publicada | `decision-dueno-de-la-ficha.md` §2: WordPress | La base de la VM (ver §a) |
| D3 | Teléfono del DENUE en fichas `sin_verificar` | El mismo §6 | Mostrarlo solo si el negocio **no** parece persona física (§f) |
| D4 | «Nunca usar teléfonos ni correos del DENUE para campañas» | Aviso, «Para qué se usan»: *«Invitar a los negocios del DENUE a aparecer en el directorio»* | Definir «campaña» como envío masivo o automatizado. La invitación uno a uno, hecha por una persona, ¿sigue permitida? Necesito tu respuesta |

Y un aviso operativo: `.github/workflows/deploy-piloto.yml` se dispara **solo** con `push` a `main` (comprobado), pero
también tiene `workflow_dispatch`, y desde la pestaña Actions se puede lanzar sobre cualquier rama. Si alguien lo lanza
sobre `PROD`, publica esta rama en el piloto. Lo mismo pasa con `scripts/deploy-piloto.sh` si se corre estando en `PROD`.
No lo modifico (lo pediste así); solo lo anoto.

---

## a) Conflicto con `docs/decision-dueno-de-la-ficha.md`

**Qué dice hoy.** WordPress (CPT `anunciante`) es dueño de la ficha publicada, de la autorización y de cambios y bajas.
`acambaro-db` (privado) es dueño del DENUE, del enriquecimiento y del seguimiento. La alternativa (que la base fuera la
dueña) se descartó en §4 por tres razones.

**Por qué esas razones ya no aplican:**

1. *«La base es un SQLite en un repositorio privado: no recibe escrituras desde la web… habría que montar una API».*
   Desde el 28-nov-2026 hay un receptor en la VM que recibe escrituras con Origin, límite por IP y aviso por Resend. La base
   viviría junto a él.
2. *«El plan de WordPress ya modela la ficha».* WordPress no está en línea y su hosting sigue sin verificarse (§8.3 del
   mismo documento). El directorio con el DENUE necesita miles de fichas, sincronización semestral y la distinción entre
   lo que viene del INEGI y lo que se edita: eso no lo modela el CPT.
3. *«Los datos personales quedan en un solo sistema».* Con la base en la VM siguen en un solo sistema: la VM.

**Propuesta: «la base del directorio en la VM es dueña de la ficha publicada».**

| Dónde | Es dueño de |
|---|---|
| **Base del directorio en la VM** (`directorio.sqlite`) | La copia del DENUE de Acámbaro; la ficha publicada y sus ediciones; el estado de verificación; las solicitudes (reclamar, corregir, baja); la autorización y la huella del token (§9 del documento actual, sin cambios); el registro de sincronizaciones |
| **`acambaro-db`** (privado) | El enriquecimiento, el seguimiento de contactos y `no contactar`. **Deja de ser dueño de la extracción del DENUE**: la toma de la VM con una exportación privada (sin teléfonos ni correos del DENUE si D4 queda como «nunca») |
| **WordPress** | El blog y las páginas de contenido, si se usa. Ya no la ficha |
| **Este repositorio** | El código, el esquema y datos de ejemplo `"ficticio": true`. **Nunca** datos extraídos del DENUE |

**Qué cambiaría en el documento** (cuando lo apruebes; hoy no lo toco):

- Estado: «DECIDIDA el 21-sep-2026; **revisada el <fecha>**», y §2 reescrito con la tabla de arriba.
- §4 pasa a «Por qué se revirtió», con los tres puntos anteriores. Se conserva el texto original como historial.
- §5: `exportar_directorio.py` y la tabla `publicacion` dejan de ser el puente; las autorizaciones ya registradas (y sus
  huellas de token) se migran a la tabla `fichas` de la VM, no a WordPress.
- §6: la tabla de campos del formulario de alta se mapea a columnas de `fichas`, no a metas del CPT. Se reemplaza la frase
  sobre el teléfono por la regla de §f.
- §7: el flujo de alta, cambio y baja pasa por el receptor (§h).
- §8: los puntos 3 y 4 (hosting de WordPress, token en WordPress) se cierran o se mueven; se agregan los POR VERIFICAR de
  este plan.
- `A-WORDPRESS.md` necesita una nota al inicio que remita a este cambio.

---

## b) Motor: SQLite

**Recomiendo SQLite**, como sugeriste.

| | SQLite | MariaDB |
|---|---|---|
| Dependencias | `sqlite3` está en la biblioteca estándar de Python | Hay que instalar el servidor **y** un conector de Python (no viene en la biblioteca estándar): rompe la regla de «sin dependencias» |
| Memoria (e2-micro, 1 GB) | Ninguna aparte: vive dentro del proceso que la abre. El receptor ya tiene `MemoryMax=64M` | Un servicio más, residente; en 1 GB compite con Caddy y el receptor |
| Concurrencia | Un escritor a la vez. Aquí escriben el receptor (pocas solicitudes al día) y la sincronización (dos veces al año). Con modo WAL y `busy_timeout` basta | Muchos escritores. No hace falta |
| Superficie de ataque | Un archivo, sin puerto | Un puerto más (aunque sea local), usuarios y contraseñas que administrar |
| Respaldo | Copiar el archivo con la API de respaldo de `sqlite3` | `mysqldump` y su programación |
| Cuándo cambiaría | Si un día hay varios servidores o un panel con muchos editores a la vez | — |

**POR VERIFICAR en la VM:** versión de Python y de SQLite (espero Debian 12: Python 3.11, SQLite 3.40, que tienen WAL y
`json_*`), y espacio libre en disco.

---

## c) Esquema

Un archivo `deploy/directorio/esquema.sql`, aplicado al crear la base. `PRAGMA journal_mode=WAL; foreign_keys=ON`.

### `fichas`

Separa las columnas en tres grupos. La sincronización **solo escribe** el grupo 1, y nunca una columna que esté en
`campos_modificados`.

| Columna | Tipo | Grupo | Nota |
|---|---|---|---|
| `clee` | TEXT PRIMARY KEY | llave | Clave Única del Establecimiento del DENUE. Altas propias sin DENUE: `ACA-<n>`. Formato del CLEE: **POR VERIFICAR** |
| `denue_id` | INTEGER UNIQUE | 1 DENUE | `Id` de la API. NULL en altas propias |
| `nombre_comercial` | TEXT | 1 | |
| `razon_social` | TEXT | 1 | Nunca se publica si parece persona física (§f) |
| `scian_clase` | TEXT | 1 | 6 dígitos. Nombre del campo en la API: **POR VERIFICAR** |
| `actividad` | TEXT | 1 | Texto de la clase de actividad |
| `estrato` | TEXT | 1 | «0 a 5 personas», etc. |
| `tipo_vialidad`, `calle`, `num_exterior`, `num_interior`, `colonia`, `cp`, `localidad` | TEXT | 1 | El domicilio va en columnas para poder editar solo una |
| `lat`, `lon` | REAL | 1 | |
| `telefono`, `correo`, `web` | TEXT | 1 | Del DENUE. Se publican según §f |
| `tipo_unidad` | TEXT | 1 | Fija / semifija. **POR VERIFICAR** que la API lo dé |
| `denue_crudo` | TEXT (JSON) | 1 | El último registro tal como llegó: sirve para comparar y para auditar |
| `edicion_denue` | TEXT | 1 | p. ej. `11/2026`. Cómo obtenerla: §d |
| `fecha_extraccion` | TEXT | 1 | ISO 8601 |
| `estado_denue` | TEXT CHECK in (`presente`,`posible_cierre`) | 1 | `posible_cierre` si no vino en la última extracción |
| `ausencias` | INTEGER DEFAULT 0 | 1 | Extracciones seguidas sin aparecer |
| `categoria` | TEXT | 2 agregado | `id` de `data/categorias.json`, sugerido desde el SCIAN (tabla `scian_categoria`) y editable |
| `descripcion`, `horario`, `whatsapp` | TEXT | 2 | Solo los da el dueño o SDDA |
| `correo_confirmado` | INTEGER 0/1 | 2 | El correo solo se publica con 1 (§f) |
| `persona_fisica_probable` | INTEGER 0/1 | 2 | Calculado al sincronizar; SDDA lo puede corregir |
| `estado_verificacion` | TEXT CHECK in (`sin_verificar`,`verificado_por_acambaro`,`reclamado_por_dueno`) | 3 control | |
| `campos_modificados` | TEXT (JSON, lista) | 3 | Columnas del grupo 1 que SDDA o el dueño cambiaron. Alimenta la leyenda de §g |
| `baja_solicitada` | INTEGER 0/1 | 3 | Oculta la ficha y la sincronización la salta |
| `fecha_baja` | TEXT | 3 | |
| `representante_nombre`, `representante_cargo`, `autorizacion_medio`, `autorizacion_fecha` | TEXT | 3 | Igual que hoy: no se publican |
| `token_hash` | TEXT | 3 | SHA-256, §9 de la decisión actual. Nunca se exporta |
| `creada`, `actualizada` | TEXT | 3 | |

Índices: `categoria`, `estado_verificacion`, `baja_solicitada`, `scian_clase`.

### `revisiones`

Las diferencias que la sincronización encontró en campos editados, para que una persona decida.
`id`, `clee` → fichas, `campo`, `valor_actual`, `valor_denue`, `sync_id` → sync_log, `estado` (`pendiente`, `aceptada`,
`rechazada`), `resuelta`.

### `solicitudes`

`id`, `clee` → fichas, `tipo` (`reclamar`, `corregir`, `baja`), `nombre`, `cargo`, `telefono`, `correo`,
`detalle` (JSON: campos y valores propuestos, mensaje), `autoriza` (0/1), `estado` (`pendiente`, `aplicada`,
`rechazada`), `recibida`, `resuelta`, `nota_interna`. Se borran a los 12 meses, como los demás formularios
(`RETENCION_DIAS`). La baja se aplica al recibirla (§h); las otras, al revisarlas.

### `sync_log`

`id`, `inicio`, `fin`, `edicion_denue`, `esperado` (Cuantificar), `recibido`, `altas`, `actualizadas`, `a_revision`,
`posibles_cierres`, `omitidas_por_baja`, `estado` (`ok`, `detenido`, `error`, `simulacro`), `mensaje`. **Nunca** la URL.

### `scian_categoria`

`prefijo_scian` (2 a 6 dígitos) → `categoria`. Gana el prefijo más largo. Se versiona en el repositorio como
`data/scian-categorias.json` (no tiene datos personales). La propuesta inicial la armo yo y **la corriges tú**, igual que
`data/categorias.json`.

---

## d) Sincronización semestral

**Programa:** `deploy/directorio/denue_sync.py`, solo biblioteca estándar (`urllib`, `json`, `sqlite3`).
**Cuándo:** `denue-sync.timer` con `OnCalendar=*-05,11-20 04:00 America/Mexico_City`, `Persistent=true`,
`RandomizedDelaySec=1h`. El día 20 es un supuesto: **POR VERIFICAR** en qué fecha publica el INEGI cada edición.
También se puede correr a mano.

**Configuración:** `/etc/denue.env` (root, 600), plantilla `deploy/directorio/denue.env.ejemplo`:

```
INEGI_TOKEN=
DENUE_ENTIDAD=11
DENUE_MUNICIPIO=        # Acámbaro: creo que es 002, POR VERIFICAR en el Marco Geoestadístico
EDICION_DENUE=          # p. ej. 11/2026; ver «Edición» abajo
DENUE_LOTE=             # registros por llamada, POR VERIFICAR el máximo
DENUE_PAUSA_S=2
DENUE_TOLERANCIA=0      # diferencia permitida contra Cuantificar, en %
```

**`.gitignore`:** hoy ignora `.env` y `.env.*`, pero **no** `denue.env`. Agrego `*.env` y `!*.env.ejemplo`.

**Pasos de una corrida:**

1. **Respaldo** de la base con la API de respaldo de `sqlite3` (se guardan las 2 últimas).
2. **Conteo esperado** con `Cuantificar` (entidad 11, municipio, todas las actividades, todos los estratos). Forma de la
   ruta y de la respuesta: **POR VERIFICAR**.
3. **Extracción** con `BuscarAreaAct` por lotes (`registro inicial`/`registro final`), con pausa entre lotes, 3 reintentos
   con espera creciente (5, 20, 60 s), tiempo máximo de 30 s por llamada. Lista exacta de parámetros (localidad, AGEB,
   manzana, sector… en «0» para «todos») y nombres de los campos de respuesta: **POR VERIFICAR** contra la documentación
   vigente del INEGI.
4. **Validación**, antes de escribir nada:
   - cada registro trae exactamente el juego de campos esperado (lista fija en el código, salida de la verificación del
     paso 3);
   - todos son de la entidad 11 y del municipio configurado;
   - no hay CLEE repetidos;
   - `recibido` = `esperado` (± tolerancia). **POR VERIFICAR** que `Cuantificar` y `BuscarAreaAct` cuenten lo mismo;
   - freno extra: si `recibido` cae más de 10 % contra la última corrida buena, se detiene (evita marcar cientos de
     «posible cierre» por una falla del servicio).
   Si algo falla: `sync_log.estado = detenido`, **no se toca `fichas`** y se avisa por Resend con el motivo.
5. **Aplicación**, en **una sola transacción**:
   - ficha con `baja_solicitada = 1` → se salta (cuenta en `omitidas_por_baja`);
   - CLEE nuevo → alta con `estado_verificacion = sin_verificar` y categoría sugerida por SCIAN;
   - CLEE existente → se actualizan las columnas del grupo 1 que **no** estén en `campos_modificados`; si una columna
     editada cambió en el DENUE, va a `revisiones`;
   - CLEE que ya no viene → `estado_denue = posible_cierre`, `ausencias + 1`. **No se borra.** Qué pasa con su
     publicación: ver §f.
6. **Publicación:** regenera los JSON públicos (§e) y manda un resumen por correo.

**Modo simulacro** (`--simulacro`): hace todo sobre una copia de la base y solo reporta. La primera corrida real debe ir
precedida de uno.

**El token nunca se registra.** La URL se arma en una sola función; los errores se registran con el nombre de la
operación, el lote y el código HTTP, nunca con la URL ni con el texto de la excepción sin limpiar (algunos errores de
`urllib` la incluyen). Además, antes de escribir cualquier mensaje se reemplaza el token por `***`. Hay una prueba que
lo comprueba.

**Edición.** **POR VERIFICAR** si la API dice a qué edición pertenece la respuesta. Si no, se toma de `EDICION_DENUE`, y
si es igual a la de la última corrida buena el programa se detiene y pregunta («¿ya se publicó la nueva edición?»).

**Servicio:** `denue-sync.service` con el mismo endurecimiento que `formularios.service`. Comparte usuario con el
receptor para escribir la misma base (con `DynamicUser` dos unidades con el mismo `User=` comparten UID mientras
corren; **POR VERIFICAR** en la VM, y si no funciona, un usuario de sistema fijo `directorio`).

---

## e) Cómo llegan las fichas al sitio

**Recomiendo archivos JSON generados desde la base**, servidos por Caddy, en lugar de un endpoint `/api/directorio`.

- **Dónde:** `/var/lib/directorio-publico/` (legible por Caddy), servido en `https://…/datos/`. **No** en
  `/var/www/piloto`: `scripts/deploy-piloto.sh` borra en el servidor todo archivo que no venga en el paquete, así que un
  JSON generado ahí desaparecería en el siguiente despliegue.
- **Qué:** `datos/directorio.json` (resumen ligero para portada, categorías y buscador: `id`, nombre visible, categoría,
  giro, colonia, `fecha_alta`) y `datos/fichas/<clee>.json` (la ficha completa ya filtrada por §f). Con miles de fichas
  (**POR VERIFICAR** cuántas tiene Acámbaro en el DENUE), cargar todo en cada página sería pesado en celular.
- **Cuándo se regeneran:** al terminar una sincronización, al aplicar una baja, al aprobar una corrección. Se escriben en
  una carpeta temporal y se cambian de golpe con `rename`, así nunca se sirve un archivo a medias.
- **Por qué no el endpoint:** los archivos estáticos no gastan el receptor (64 MB de memoria) ni abren una ruta de
  lectura nueva a la base; Caddy los comprime y cachea. La baja sigue siendo inmediata porque regenera al momento.
- **CSP:** sin cambios. Mismo origen, `connect-src 'self'`.
- **Caddy:** `handle_path /datos/*` con `root` en la carpeta pública y `file_server`, antes de la regla de WordPress.
- **Front:** `assets/js/directorio.js` intenta `/datos/directorio.json`; si no existe (en local o en GitHub Pages), usa
  `data/directorio.json` con las fichas ficticias. `data/directorio.json` se queda en el repositorio como ejemplo.

---

## f) Reglas de publicación

Las aplica **un solo lugar** (`publicar.py`), al generar los JSON. Lo que no pasa las reglas nunca sale de la VM.

| Dato | Regla |
|---|---|
| Ficha con `baja_solicitada = 1` | No se publica |
| Ficha en `posible_cierre` | Se publica con la nota «Puede haber cerrado: no apareció en la última actualización del DENUE». Tras 2 ausencias seguidas se oculta (propuesta, decídelo tú) |
| Razón social | Solo si parece persona moral: coincide con un régimen societario (`S.A.`, `S. de R.L.`, `S.C.`, `A.C.`, `S.A.P.I.`, `S.P.R.`, `S.A.S.`… con y sin puntos y en cualquier orden de `de C.V.`). En cualquier otro caso se oculta. La lista de regímenes la reviso contigo |
| `persona_fisica_probable` | 1 si la razón social está vacía o no coincide con un régimen. SDDA lo puede corregir |
| Nombre visible | El nombre comercial. Si es igual a la razón social de una persona física (en el DENUE pasa: el «nombre» es el del dueño), se muestra «<actividad> en <colonia>» hasta que el dueño reclame la ficha |
| Teléfono del DENUE | Decisión D3. Propuesta: se publica si **no** es persona física probable, o si el dueño lo confirma. Con la etiqueta «Teléfono registrado en el DENUE» |
| Correo | **Solo** con `correo_confirmado = 1` |
| WhatsApp | Solo si el dueño lo da. Nunca se deduce del teléfono del DENUE |
| Coordenadas | Se publican (lo hace el INEGI). Sin mapa externo: la CSP no lo permite; enlace a mapas al hacer clic, como ya se hace con otros enlaces externos (**POR VERIFICAR** el patrón actual) |
| Uso para campañas | Teléfono y correo del DENUE **nunca** se exportan para envíos. La exportación privada a `acambaro-db` los excluye. Decisión D4 para la invitación uno a uno |
| Buscadores | Propuesta: `sitemap.xml` incluye solo fichas verificadas o reclamadas, para no publicar miles de páginas delgadas |

---

## g) Textos obligatorios por los Términos de Libre Uso del INEGI

**En cada ficha con origen DENUE** (sección nueva al final de `negocio.html`):

> Fuente: INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE), edición `<edicion_denue>`.

Si `campos_modificados` no está vacío, debajo:

> Acambaro.com.mx actualizó: `<lista en palabras>` (por ejemplo «teléfono, horario, domicilio»).

Las altas propias (sin DENUE) no llevan la leyenda del INEGI.

**Página nueva `acerca-del-directorio.html`**, enlazada desde el pie de todas las páginas y desde cada ficha:

- De dónde vienen los datos (DENUE, edición, fecha de extracción) y cada cuánto se actualizan.
- Que **no es un producto oficial del INEGI ni está avalado por el INEGI**.
- Qué cambia Acambaro.com.mx (y que esos cambios son responsabilidad de Acambaro.com.mx, no del INEGI).
- Cómo reclamar, corregir o dar de baja una ficha.
- Enlace a los Términos de Libre Uso del INEGI.

**POR VERIFICAR:** el texto vigente de los Términos de Libre Uso (si piden una forma exacta de cita o la fecha de
consulta). Los textos de arriba son los que tú indicaste.

---

## h) Botón «¿Es tu negocio?» en `negocio.html`

**Front:** un botón bajo la ficha abre una sección en la misma página (sin ventanas emergentes) con tres opciones:
**Reclamar**, **Corregir**, **Pedir baja**. Script propio `assets/js/es-tu-negocio.js`, con el mismo patrón que
`levantamiento.js`: `fetch` al mismo dominio, campo trampa `sitio_web`, mensajes de éxito y error.

| Opción | Pide | Qué pasa al recibirla |
|---|---|---|
| Reclamar | Nombre, cargo, teléfono, correo (opcional), casilla «Soy el dueño o tengo su autorización» | Queda `pendiente`. SDDA comprueba la identidad (p. ej. llamando al teléfono de la ficha), pasa la ficha a `reclamado_por_dueno` y emite el token (§9 de la decisión) |
| Corregir | Lo mismo + los campos a cambiar | `pendiente`. Al aprobarla se escriben los campos, se agregan a `campos_modificados` y se regenera |
| Pedir baja | Nombre, teléfono, motivo (opcional) | **Se oculta de inmediato**: `baja_solicitada = 1`, se regeneran los JSON y se avisa. Si la ficha tiene token, la baja lo pide |

**Receptor:** nueva ruta `POST /api/ficha` en `formularios.py` con las mismas protecciones: `Origin`, JSON exacto, campos
con largo máximo, límite por IP (5 cada 10 min) y tope diario compartido con los formularios, aviso por Resend. Guarda en
`solicitudes` (SQLite) en lugar de un `.jsonl`. Caddy agrega la ruta a `@formulario`.

**Riesgo de la baja inmediata:** cualquiera puede ocultar la ficha de otro. Lo acepto porque ocultar es reversible
(nada se borra), el límite por IP frena el abuso masivo y cada baja llega por correo. Si la ficha ya tiene token, sin
token no hay baja inmediata: queda pendiente.

---

## i) Cambios al aviso de privacidad (solo propuesta; falta la revisión legal)

Sustituir en `aviso-de-privacidad.html`:

**«De dónde vienen los datos»:**

> Las fichas del directorio parten del Directorio Estadístico Nacional de Unidades Económicas (DENUE) del INEGI, que es
> público y publica el nombre, la actividad, el domicilio, la ubicación y, cuando el negocio los registró, el teléfono, el
> correo y el sitio web. Acambaro.com.mx copia esos datos dos veces al año y publica una ficha por negocio **aunque su
> dueño no la haya pedido**, con las reglas de la sección siguiente. El dueño puede reclamarla, corregirla o pedir que se
> retire en cualquier momento con el botón «¿Es tu negocio?» de la ficha. Los datos que da el dueño o su representante
> se agregan a la ficha solo con su autorización.

**«Qué se publica y qué no»** (agregar al inicio):

> De las fichas que vienen del DENUE no se publican la razón social cuando parece el nombre de una persona, ni el correo
> electrónico salvo que el dueño lo confirme. El teléfono [según D3]. Cada ficha indica que su fuente es el DENUE y qué
> datos cambió Acambaro.com.mx.

**«Para qué se usan»** (sustituir la viñeta de invitación, según D4):

> Los teléfonos y correos que vienen del DENUE no se usan para enviar publicidad ni campañas.

**«Cómo ejercer tus derechos»** (sustituir la primera viñeta):

> Para cambiar los datos de tu ficha o retirarla, usa el botón «¿Es tu negocio?» de la ficha o escribe al correo de
> contacto. La baja oculta la ficha de inmediato; si después el negocio vuelve a aparecer en el DENUE, no se vuelve a
> publicar.

**«Qué datos se recaban»** (agregar):

> De quien usa el botón «¿Es tu negocio?»: nombre, cargo, teléfono, correo (si lo da) y lo que pide cambiar. Se borran a
> los 12 meses, salvo la constancia de la autorización o de la baja.

Para quien revise: la base vive en la misma VM de Google Cloud en Estados Unidos que ya declara el aviso; ¿basta con eso o
hay que mencionar la base aparte? También queda abierto si publicar sin consentimiento datos de personas físicas tomados de
una fuente de acceso público requiere algo más que este aviso. Agrego ambos a `docs/aviso-de-privacidad-revision.md` §4.

---

## j) Archivos y orden de los commits

Cada fase termina con `deploy/ESTADO.md` actualizado (sección «Rama PROD») y un commit en `PROD`.

| # | Commit | Archivos |
|---|---|---|
| 0 | Plan (este) | `docs/plan-denue-prod.md`, `deploy/ESTADO.md` |
| 1 | Decisión revisada y propuesta del aviso | `docs/decision-dueno-de-la-ficha.md`, `A-WORDPRESS.md` (nota), `docs/aviso-de-privacidad-revision.md` |
| 2 | Esquema, configuración y datos de ejemplo | `.gitignore`, `deploy/directorio/esquema.sql`, `deploy/directorio/denue.env.ejemplo`, `deploy/directorio/ejemplo-denue.json` (registros inventados, `"ficticio": true`, teléfonos en ceros), `data/scian-categorias.json` |
| 3 | Sincronización | `deploy/directorio/denue_sync.py`, `deploy/directorio/pruebas/` (`unittest` con un servidor falso de la API: conteo que no cuadra, campo faltante, baja respetada, campo editado → revisión, ausente → posible cierre, el token no aparece en ningún registro) |
| 4 | Reglas de publicación y JSON públicos | `deploy/directorio/publicar.py`, pruebas (persona física, correo sin confirmar, baja) |
| 5 | Receptor: «¿Es tu negocio?» | `deploy/formularios/formularios.py`, `deploy/formularios/formularios.service` (`ReadWritePaths`), `deploy/caddy/sitio.caddy` (`/api/ficha`, `/datos/*`) |
| 6 | Sitio | `negocio.html` (fuente, leyenda, botón), `assets/js/es-tu-negocio.js`, `assets/js/directorio.js` (lee `/datos/` con respaldo), `acerca-del-directorio.html`, pie de las páginas, `assets/css/estilo.css` (`?v=16` en las 11 páginas), `sitemap.xml`, `llms.txt` |
| 7 | Servicio y guía de instalación | `deploy/directorio/denue-sync.service`, `deploy/directorio/denue-sync.timer`, `deploy/directorio/INSTALAR.md` |
| 8 | Aviso de privacidad (solo si la revisión legal lo aprueba) | `aviso-de-privacidad.html` |

**Cómo lo pruebo sin la VM ni el token:** las pruebas usan un servidor HTTP local que imita la API con
`ejemplo-denue.json`; el receptor corre en local con `DATA_DIR` temporal y sin `RESEND_API_KEY` (modo prueba); el sitio,
con `python3 -m http.server` y el navegador integrado.

---

## Lista de POR VERIFICAR

1. Clave municipal de Acámbaro en el Marco Geoestadístico (creo que `002`; no lo comprobé).
2. Ruta exacta, parámetros y nombres de campos de `BuscarAreaAct` y de `Cuantificar` en la documentación vigente del INEGI.
3. Máximo de registros por llamada y límites de uso del token.
4. Si `Cuantificar` y `BuscarAreaAct` cuentan el mismo universo (unidades fijas y semifijas).
5. Si la API informa la edición del DENUE; y en qué fechas de mayo y noviembre se publica cada una.
6. Formato del CLEE.
7. Cuántas unidades tiene Acámbaro en el DENUE (dimensiona los JSON).
8. Texto vigente de los Términos de Libre Uso del INEGI.
9. En la VM: versiones de Python y SQLite, espacio en disco, y si dos unidades con `DynamicUser` y el mismo `User=` comparten
   la base.
10. Revisión legal del aviso (§i) y de publicar sin consentimiento (D1).
