# Estado del sitio: 1 de enero de 2027

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Todo está en `main` y publicado en `https://acambaro.com.mx`, en producción desde el corte del **30 de diciembre de 2026**
(guía: `deploy/CORTE-PRODUCCION.md`). `https://piloto.acambaro.com.mx` sigue como espejo con `noindex`. Cada punto de abajo
lleva su fecha; los anteriores al corte describen lo que había entonces.

## Ya funciona (en `main` y en la VM)

- **Despliegue** automático a producción y al piloto (la misma carpeta de la VM) en cada push a `main` (`.github/workflows/deploy-piloto.yml`).
- **VM** `piloto-web` (GCP, proyecto `piloto-web-armando-2026`, zona `us-central1-a`): IP estática `piloto-web-ip`
  (35.209.123.194), alerta de presupuesto de 40 MXN al mes y `unattended-upgrades` activos. Administración con
  `gcloud compute ssh piloto-web` (si pide llave: `ssh-add --apple-load-keychain`).
- **Formularios** (desde el 28-nov-2026): diagnóstico y alta de negocio envían a `/api/*`; el receptor
  `deploy/formularios/formularios.py` los guarda en la VM y avisa por correo con Resend. Conserva los envíos
  **12 meses** (`RETENCION_DIAS=365`, igual que el aviso de privacidad). Instalación: `deploy/formularios/INSTALAR.md`.
- **Registro de visitas** (desde el 29-nov-2026): Caddy escribe `/var/log/caddy/acceso.log` con la IP recortada y sin
  cookies; se borra a los 91 días. Resumen: `scripts/estadisticas-visitas.sh [dias]`.
- **Analítica** (desde el 1-dic-2026), detalle en `docs/analitica.md`:
  - *Eventos propios:* `assets/js/analitica.js` manda a `/api/evento` los clics a WhatsApp, teléfono, correo y redes,
    la reserva de cita (`/citas/`), el botón y el formulario del Diagnóstico exprés, los formularios enviados, las
    campañas UTM y los clics por negocio y por espacio de anunciante. Se guardan en
    `/var/lib/formularios/eventos.jsonl`, sin IP ni navegador, 91 días. Resumen: `scripts/estadisticas-eventos.sh [dias]`.
  - *Google Analytics 4:* contenedor de Tag Manager `GTM-MBGVB82N` (dispara la propiedad `G-6RDBKMVB2J`). Se carga
    **solo en `acambaro.com.mx` y solo si la persona acepta el aviso**, así que en el piloto no mide: empieza con el corte.
  - Receptor y `/etc/caddy/sitio.caddy` actualizados en la VM el 1-dic-2026; respaldos `*.antes-eventos.bak`.
- **Atajo `sdda.acambaro.com.mx`** (desde el 2-dic-2026), detalle en `deploy/SUBDOMINIO-SDDA.md`: para tarjetas, QR
  y anuncios. No sirve páginas: desde el corte responde **301** a `https://acambaro.com.mx/sdda/<ruta>` y conserva la
  consulta (`?utm_...`); antes era 302 al piloto. Registro A `sdda` → 35.209.123.194 (TTL 300) en WordPress.com; certificado de Let's Encrypt emitido
  por Caddy (lo renueva solo). El workflow comprueba el 301 en cada despliegue. Probado de punta a punta con un
  formulario de diagnóstico (guardado, aviso de Resend entregado y registro de prueba borrado). La decisión P1 no
  cambia: la URL canónica de SDDA sigue siendo `/sdda/`. Respaldo en la VM: `/etc/caddy/Caddyfile.antes-sdda.bak`.
- **Modo oscuro en los formularios** (corregido el 2-dic-2026): lo que se escribe en los campos del diagnóstico de
  SDDA y del alta de negocio ya se ve (antes salía negro sobre fondo oscuro). `assets/css/estilo.css` declara
  `color-scheme` por tema y usa `--borde-campo` (contraste de 3:1 o más) en los campos; hoja `estilo.css?v=15`.
  Revisado en local y en el celular, también con el modo oscuro del sistema.
- **Página 404 propia** (instalada el 1-ene-2027): una ruta inexistente muestra `404.html` con estado 404; solo una lista
  cerrada de rutas viejas va con 302 a WordPress.com. Detalle: `deploy/CORRECCION-404-SDDA.md`. Respaldo en la VM:
  `/etc/caddy/sitio.caddy.antes-404.bak`.
- **Seguridad:** el receptor exige el `Origin` del sitio y JSON exacto, limita envíos y eventos por IP (por separado,
  para que los eventos no gasten el tope de los formularios); Caddy con HSTS, CSP y demás encabezados en
  `deploy/caddy/sitio.caddy`. La CSP permite solo el propio sitio, Open-Meteo (clima) y los dominios de GA4.

- **Sección «Aliados» de SDDA** (3-dic-2026, publicada al fusionar su PR): `/sdda/aliados/` y
  `/sdda/aliados/proton.html`, detalle en `docs/aliados.md`. Los precios SDDA de los paquetes siguen sin definir
  (la página dice «se lo decimos antes de empezar»). Clics a Proton: evento `aliado_clic` (`analitica.js?v=4`); hoja `estilo.css?v=17`.

- **Respaldo diario fuera de la VM** (C7, instalado el 20-dic-2026, 20:32): copia cifrada a las 03:00 (centro de
  México) en el bucket privado `respaldo-piloto-web-armando-2026`, 30 días de conservación. La VM usa la cuenta
  `respaldo-piloto`, que solo puede crear copias. **Restauración probada ese día en Cloud Shell:** sumas correctas,
  base íntegra con 5,986 fichas y configuración de Caddy incluida. Guía: `deploy/respaldo/INSTALAR.md`.
- **Redirección de la entrada vieja del Diagnóstico exprés** (C6, instalada el 20-dic-2026):
  `/2026/11/25/diagnostico-expres/` responde 301 a `/diagnostico-expres/` y conserva la UTM. Respaldo en la VM:
  `/etc/caddy/sitio.caddy.antes-c6.bak`.

- **Monitoreo externo** (C8, instalado el 20-dic-2026): Google Cloud revisa la portada y `/api/salud` del piloto cada
  5 minutos y avisa a dos correos fuera del dominio. La alerta de prueba llegó a los dos. Guía: `deploy/monitoreo/LEEME.md`.
- **Validación del corte** (C10, 20-dic-2026): `deploy/validar-corte.sh` terminó en «C10 CORRECTO». Abiertos a internet solo
  22, 80 y 443; la regla `default-allow-rdp` (3389) quedó desactivada.
- **DNS** (C9): base de 26 registros en `deploy/dns/`, igual a la captura del 20-dic-2026 a las 22:01. Se repite el día del ensayo.

## Atención 24/7 por Telegram (8-dic-2026, se publica al fusionar su PR)

- Bot `@AcambaroAtencionBot`: enlace en el pie de todas las páginas públicas (menos `404.html`), bloque con QR
  (`assets/img/telegram-acambaro-qr.png`, oculto en celular) en `/citas/`, `/diagnostico-expres/` y `/sdda/`, muestra
  de servicio en `/sdda/` y el artículo `/blog/cliente-escribe-de-noche-atencion-24-7/`. Hoja `estilo.css?v=19`,
  `analitica.js?v=5`. No hay cambios en la VM.
- Avisos de privacidad: apartado «El asistente en Telegram» (`aviso-de-privacidad.html#telegram-bot`); pendientes en
  `docs/aviso-de-privacidad-revision.md`.
- Falta: decidir si la portada del directorio lleva el
  bloque y si habrá botón flotante; definir alcance y precio de la muestra de servicio.

## Pendiente, en este orden

1. **Configurar la propiedad GA4** (antes del 31-dic-2026): conservación 14 meses (lo dice el aviso de privacidad),
   Google Signals apagado, «medición mejorada» de clics salientes y formularios apagada, contenedor publicado.
   Tarea en Notion: «Configurar la propiedad GA4 (G-6RDBKMVB2J)».
2. **Antes del corte:** dejar publicadas en `/datos/` solo las fichas autorizadas (SDDA y Estética de Nely). Decidido por
   Armando el 20-dic-2026; se aplica cuando él lo indique. Lo que antes decía este punto ya está hecho: las 8 fichas
   ficticias se retiraron de `data/directorio.json` el 2-dic-2026 y `docs/decision-dueno-de-la-ficha.md` se revisó ese día.
3. ~~**Corte a producción**~~ **Hecho el 30-dic-2026.** El atajo `sdda` ya responde 301 a `acambaro.com.mx/sdda/` y el
   paso «Verificar» del workflow ya lo espera.
4. **Después del corte (30-dic-2026):** lista «Después del corte» de `docs/analitica.md`: aceptar el aviso en
   `acambaro.com.mx` y ver la visita en GA4 → Tiempo real, revisar `scripts/estadisticas-eventos.sh 1`, enviar el
   sitemap a Search Console y guardar el histórico de Jetpack Stats si se quiere la línea base. Tarea en Notion:
   «Revisar GA4 y analítica tras el corte»; hay un recordatorio de Claude programado para ese día a las 10:00.

## Rama PROD (DENUE como semilla del directorio)

**Estado al 20-dic-2026: la rama ya está fusionada con `main` (PR #4) y el directorio está instalado en la VM**, con la
base del DENUE publicada en `/datos/` del piloto. No hay que instalarlo de nuevo: lo que falta es dejar publicadas solo
las fichas autorizadas («Pendiente», punto 2) y la revisión legal del aviso. Lo que sigue es el historial de las fases.

Rama `PROD`, creada el 2-dic-2026 desde `6f55bfa`.

- **Plan:** `docs/plan-denue-prod.md`. La revisión 1 (indicación de
  Armando) muestra el nombre comercial completo y enmascara los datos sensibles (teléfono, correo, web, calle y número,
  razón social) dejando sus tres primeros caracteres, hasta que el titular apruebe su publicación o los corrija. El
  enmascarado se hace en la VM al generar los JSON públicos; la base guarda los datos completos.
- **Decidido por Armando (revisión 2 del plan, 2-dic-2026):** D1 se publican fichas del DENUE y se modifica el aviso de
  privacidad (debe salir junto con las fichas); D2 la base de la VM es dueña de la ficha; D3 teléfono enmascarado; D4 la
  invitación uno a uno sigue permitida, nada de campañas con datos del DENUE; D5 un nombre comercial que parece de persona
  se enmascara; D6 sin coordenadas: botón «Ubicación (Próximamente)» y, en un desarrollo aparte, el perfil en Google con
  aprobación expresa del dueño.
- **Fase 1 hecha (2-dic-2026):** `docs/decision-dueno-de-la-ficha.md` reescrito (la base de la VM es dueña de la
  ficha; la decisión de WordPress queda en «Historial»), nota al inicio de `A-WORDPRESS.md` y sección «4 bis» en
  `docs/aviso-de-privacidad-revision.md` con los cambios al tratamiento y los puntos abiertos 11 a 14 para la revisión
  legal. `aviso-de-privacidad.html` no se tocó (fase 8). El esquema suma la columna `giro`.
- **Fase 2 hecha (2-dic-2026):** `deploy/directorio/esquema.sql` (tablas `fichas`, `solicitudes`, `sync_log`,
  `revisiones`, `scian_categoria`, con restricciones que rechazan estados, SCIAN, JSON, token y WhatsApp inválidos),
  `deploy/directorio/denue.env.ejemplo`, `deploy/directorio/ejemplo-denue.json` (7 registros ficticios que cubren los
  casos de las fases 3 y 4, más 2 inválidos) y `data/scian-categorias.json` (propuesta, 23 reglas; los códigos están POR
  VERIFICAR). `.gitignore` ignora ahora `*.env` (salvo `*.env.ejemplo`), `*.sqlite`, `*.db` y `denue-extraccion*.json`.
  Probado en local con Python 3.8 y SQLite 3.31: el esquema se aplica, carga los 7 registros, asigna categoría por el
  prefijo más largo y rechaza los 10 casos inválidos probados.
- **Fase 3 hecha (2-dic-2026):** `deploy/directorio/denue_sync.py` (sincronización: respaldo, `Cuantificar`,
  `BuscarAreaAct` por lotes con pausa y 3 reintentos, validación que detiene sin tocar fichas y avisa, aplicación en una
  transacción, modo `--simulacro`, candado contra corridas simultáneas) y `deploy/directorio/comun.py` (conexión,
  registro que sustituye el token por `***`, regla de persona moral, categoría por SCIAN, correo por Resend). 27
  pruebas con una API falsa local: `python3 -m unittest discover -s deploy/directorio/pruebas`. Todas pasan con
  Python 3.8 / SQLite 3.31. Las rutas y campos de la API siguen POR VERIFICAR (aislados en `ruta_*` y
  `CAMPOS_ESPERADOS`).
- **Fase 4 hecha (2-dic-2026):** `deploy/directorio/publicar.py` genera `directorio.json` (resumen) y
  `fichas/<clee>.json` por lista blanca, con el enmascarado aplicado en la VM (tres primeros caracteres sin contar
  espacios y `•••••` de largo fijo), sin coordenadas, sin razón social de persona física, con nombre enmascarado si
  parece de persona (D5), cita del INEGI, edición, fecha de extracción, última sincronización y campos que actualizó
  Acambaro.com.mx. Oculta bajas y fichas con 2 ausencias seguidas del DENUE. Escribe cada versión aparte y cambia el
  enlace `actual` de golpe. La sincronización lo llama al terminar; si falla, la base queda sincronizada y avisa.
  49 pruebas en total (22 nuevas), entre ellas una que recorre todos los JSON buscando datos sensibles completos.
- **Fase 5 hecha (2-dic-2026):** el receptor (`deploy/formularios/formularios.py`) suma `POST /api/ficha` con las
  mismas protecciones (Origin, JSON exacto, campo trampa, 5 envíos por IP cada 10 min y tope diario compartido):
  aprobar, reclamar y corregir quedan pendientes; la baja oculta la ficha y regenera los JSON al momento, salvo que la
  ficha tenga contraseña y no coincida (5 fallos por ficha al día). La contraseña nunca se guarda. Los avisos por
  correo no llevan datos completos. Las solicitudes se borran a los 12 meses. La ruta solo existe si `DIRECTORIO_DB`
  está definida. `formularios.service` pasa de `DynamicUser` a un usuario fijo `formularios` (migración POR VERIFICAR
  en la VM). `sitio.caddy` suma `/api/ficha` y sirve `/datos/*` desde `/var/lib/directorio-publico/actual`
  (`caddy validate` POR VERIFICAR). 67 pruebas en total (18 nuevas del receptor, incluida una de que el diagnóstico
  sigue funcionando).
- **Fase 6 hecha (2-dic-2026):** el sitio lee `/datos/directorio.json` y, si no existe (piloto actual), vuelve a
  `data/directorio.json` de ejemplo. La ficha (`negocio.html`) pide `/datos/fichas/<id>.json` y muestra la etiqueta
  «Datos del DENUE sin confirmar por el negocio», los avisos, los datos enmascarados (gris, con texto para lector de
  pantalla), el botón desactivado «Ubicación (Próximamente)» y al final la fuente: edición del DENUE, fecha de
  extracción, última sincronización, qué actualizó Acambaro.com.mx y que no es producto oficial del INEGI.
  `assets/js/es-tu-negocio.js` agrega el formulario «¿Es tu negocio?» (aprobar por dato, reclamar, corregir, baja) que
  manda a `/api/ficha`; tras una baja aplicada quita la ficha y el formulario. «Últimos negocios agregados» solo
  muestra fichas verificadas. Página nueva `acerca-del-directorio.html` (en el sitemap, `llms.txt` y
  `scripts/seo-cabeceras.py`), enlazada desde el pie de las páginas del directorio y desde cada ficha. CSS v16,
  `util.js` v5, `directorio.js` v8. Probado en el navegador con un servidor local, la API falsa y el receptor real
  (aprobación y baja con datos ficticios, sin errores en consola). 67 pruebas OK.
- **Fase 7 hecha (2-dic-2026):** `deploy/directorio/denue-sync.service` (oneshot, usuario `formularios`, mismo
  endurecimiento que el receptor, `MemoryMax=256M`, tope de 2 h; carga `/etc/denue.env` y `/etc/formularios.env`
  para Resend) y `denue-sync.timer` (`*-05,11-20 04:00:00 America/Mexico_City`, `Persistent`, hasta 1 h al azar).
  `deploy/directorio/INSTALAR.md`: respaldo, usuario fijo y migración de `/var/lib/private/formularios`, carpeta
  pública 2750 `formularios:caddy` (antes de arrancar el receptor), simulacro y primera corrida con
  `systemd-run`, **primera corrida real con `--sin-publicar`** para que las fichas salgan solo junto con el aviso
  (D1), Caddy, publicación, temporizador, operación y vuelta atrás. `deploy/formularios/INSTALAR.md` apunta a la
  guía nueva. No se pudieron validar las unidades fuera de Linux.
- **Fase 8 hecha (2-dic-2026):** `aviso-de-privacidad.html` con el texto del §i del plan: las fichas parten del
  DENUE y se publican sin que el dueño las pida, con contacto y domicilio enmascarados; qué se publica completo y
  qué no; invitación uno por uno sin campañas masivas (D4); datos del formulario «¿Es tu negocio?» y su
  retención; la base del directorio en la misma VM; baja inmediata que la sincronización respeta. Tres
  precisiones tomadas del código (categoría y CP completos, oculta tras dos ediciones sin aparecer, constancia
  de aprobación o baja). `docs/aviso-de-privacidad-revision.md` §4 bis marcado como aplicado en PROD.
- **Qué falta:** revisión legal del aviso (puntos 11 a 14 de `docs/aviso-de-privacidad-revision.md`). La fusión de la
  rama y la instalación en la VM ya se hicieron. Regla con la que se planeó: **el aviso nuevo y la primera publicación de
  fichas (paso 9) deben salir el mismo día**: si se fusiona `PROD` con `main` antes, el aviso describiría fichas
  que todavía no existen; si se publican fichas antes, saldrían sin aviso. Además: los destacados de la portada
  (`espacios.js`) ya leen `/datos` (2-dic-2026, con `Util.traerDirectorio`, compartida con `directorio.js`): con
  datos del DENUE solo se destaca una ficha confirmada por su dueño y sin posible cierre, y `directorio.json` lleva
  el WhatsApp para la tarjeta. Cada espacio de `data/espacios.json` lleva `negocio_id` (para el
  respaldo) y `clee` (para `/datos`); hoy los 12 espacios están libres. **Al contratar un anunciante real se
  pone su CLEE**; un espacio sin `clee` cuenta como libre con `/datos`. el enlace «Acerca del directorio» ya está
  en los pies de todas las páginas, incluidos SDDA, citas y diagnóstico exprés (2-dic-2026). Antes de cada fecha del
  temporizador hay que poner la edición nueva en `EDICION_DENUE` de `/etc/denue.env`.
- **Nota:** `data/scian-categorias.json` se desplegaría con el sitio (el despliegue publica `data/*.json`). No tiene
  datos personales. Quedan como propuestas, sin respuesta
  explícita: razón social de persona física oculta del todo, y colonia y CP visibles.
- **POR VERIFICAR:** clave municipal de Acámbaro, campos y límites de `BuscarAreaAct` y `Cuantificar`, edición y fechas
  de publicación del DENUE, formato del CLEE, número de unidades, Términos de Libre Uso vigentes (y su dirección,
  enlazada en `acerca-del-directorio.html`), versiones en la VM y
  revisión legal; en la VM: `systemd-analyze verify` de las unidades, versión de systemd (zona horaria en
  `OnCalendar`), migración automática de `DynamicUser`, consumo de memoria de la sincronización y
  `caddy validate`. Lista completa al final del plan.

## Si algo cambia, cambiar también

| Si cambias... | Actualiza además |
| :--- | :--- |
| Retención de formularios (`RETENCION_DIAS`) | Aviso de privacidad, «Cuanto tiempo se guardan» |
| Retención de visitas (`deploy/caddy/logrotate-acceso`) o de eventos (`EVENTOS_RETENCION_DIAS`) | Aviso de privacidad, «Registro de visitas y de clics» |
| Conservación de datos en GA4 o quitar GA4 | Aviso de privacidad, «Google Analytics (opcional)», y la CSP (páginas y `sitio.caddy`) |
| Quitar o cambiar el destino del atajo `sdda` | Paso «Verificar» de `.github/workflows/deploy-piloto.yml` y `deploy/SUBDOMINIO-SDDA.md` |
| `assets/css/estilo.css` | Subir `?v=` en las 11 páginas (si no, los navegadores siguen con la hoja vieja en caché) |
| Agregar otro servicio externo | CSP de cada página y de `sitio.caddy`, aviso de privacidad y `README.md` |
