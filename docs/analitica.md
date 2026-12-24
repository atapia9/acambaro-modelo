# Analítica del sitio

**Preparado:** 1 de diciembre de 2026. Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Hoy `acambaro.com.mx` vive en WordPress.com y solo mide con **Jetpack Stats**, que deja de contar el día del corte
(30 de diciembre de 2026, `deploy/CORTE-PRODUCCION.md`). Lo de abajo vive en este repositorio y en la VM, así que sigue
funcionando después del corte sin cambios.

## Las cuatro capas

| Capa | Qué mide | Dónde vive | Cookies | ¿Sobrevive al corte? |
| :--- | :--- | :--- | :--- | :--- |
| **Registro de visitas** (Caddy) | Páginas vistas, de dónde llegan, 404 | `/var/log/caddy/acceso.log`, 91 días | No | Sí: `sitio.caddy` lo usan el piloto y producción |
| **Analítica propia** (eventos) | Clics a WhatsApp, teléfono, correo y redes; reserva de cita; botón y formulario del Diagnóstico exprés; formularios enviados; campañas UTM; clics por negocio y por espacio de anunciante | `/var/lib/formularios/eventos.jsonl`, 91 días, sin IP ni navegador | No | Sí: rutas relativas (`/api/evento`) y receptor en la misma VM |
| **Google Analytics 4** | Visitas, usuarios, páginas y los mismos eventos, en el panel de Google | Google | Sí (`_ga`), **solo si la persona acepta** | Sí: se enciende solo en `acambaro.com.mx`, o sea, a partir del corte |
| **Search Console y Bing Webmaster** | Búsquedas, indexación | Google y Microsoft | — | Sí: verificados por DNS, el corte no toca esos registros |

## Eventos que manda `assets/js/analitica.js`

| `tipo` | Cuándo | Campos extra |
| :--- | :--- | :--- |
| `llegada_campana` | Se entra con `?utm_source=...` | `destino` = sitio de origen |
| `cta_diagnostico` | Clic hacia `/diagnostico-expres/` o `/sdda/diagnostico.html` | `destino` |
| `diagnostico_formulario` | Clic al formulario de Google Forms del Diagnóstico exprés | `destino` = `google-forms` |
| `cita_reserva` | Clic a la página de reservas de Proton Calendar (`/citas/`) | `destino` = `proton-calendar` |
| `formulario_enviado` | Envío correcto a `/api/diagnostico` o `/api/levantamiento` | `destino` = formulario |
| `whatsapp`, `telefono`, `correo` | Clic en `wa.me`, `tel:`, `mailto:` | — |
| `red_social` | Clic a YouTube, Facebook, LinkedIn o Instagram | `destino` = red |
| `aliado_clic` | Clic a un enlace de Proton (`go.getproton.me` o `proton.me`) | `destino` = `proton/<producto>`, `accion` = `afiliado` / `empresa`; GA4 recibe además `aliado` y `producto` |
| `telegram_clic` | Clic en un enlace con `data-telegram` (bot de Telegram) | `destino` = ubicación: `pie`, `bloque-citas`, `bloque-diagnostico-expres`, `bloque-sdda`, `articulo`; GA4 recibe además `ubicacion` |
| `salida` | Clic a cualquier otro sitio | `destino` = dominio |
| `directorio` | Clic en una ficha del directorio | `negocio`, `accion` |
| `espacio` | Clic en un espacio de anunciante | `negocio`, `accion`, `destino` = `posicion-N` |
| `consentimiento_ga4` | Acepta o rechaza GA4 | `accion` = `si` / `no` |

Todos llevan `pagina` y, si la visita llegó con UTM, la campaña (se guarda en `sessionStorage` mientras dure la pestaña).
Para medir otro enlace: `data-evento="nombre"` (y opcional `data-evento-destino`). Desde otro script:
`window.Analitica.evento("nombre", { destino: "..." })`.

Fuera de `*.acambaro.com.mx` (por ejemplo `localhost`) no se manda nada: el evento solo aparece en la consola.

**Para medir las campañas de YouTube y Facebook**, los enlaces deben llevar UTM, por ejemplo:
`https://acambaro.com.mx/diagnostico-expres/?utm_source=youtube&utm_medium=video&utm_campaign=d10`.

## Ver las cifras

```bash
scripts/estadisticas-visitas.sh 30          # páginas vistas en producción (Caddy)
scripts/estadisticas-visitas.sh 30 piloto   # lo mismo del piloto (también: ensayo, todos)
scripts/estadisticas-eventos.sh 30     # clics, conversiones y campañas
```

## Activar Google Analytics 4 (una sola vez)

**Estado (1-dic-2026):** activo con el contenedor de Tag Manager `GTM-MBGVB82N` (código «instalar manualmente» de
Google), que dispara la propiedad GA4 `G-6RDBKMVB2J`. `analitica.js` lo carga solo en `acambaro.com.mx` y solo tras
aceptar el aviso. Empieza a medir en el corte. Es la única etiqueta de Google: no pegar otra en el HTML.
La CSP no permite scripts en línea: una etiqueta «HTML personalizado» de Tag Manager no correrá; para eso habría que
abrir la CSP (y revisar el aviso de privacidad).

1. En [analytics.google.com](https://analytics.google.com): crear la propiedad **acambaro.com.mx**, zona horaria México,
   moneda MXN, y un flujo de datos web con la URL `https://acambaro.com.mx`.
2. En la propiedad: **Administrar → Recopilación y conservación de datos**: conservación **14 meses** (el aviso de privacidad
   lo dice así); **Google Signals desactivado**; en el flujo, desactivar la «medición mejorada» de clics de salida y de
   formularios (ya los manda `analitica.js`; si no, se cuentan doble).
3. Copiar el ID del contenedor (`GTM-XXXXXXX`) en `GTM_ID`, al principio de `assets/js/analitica.js`, subir el número de
   versión `analitica.js?v=` en las páginas, y hacer push a `main`.
4. Antes del corte GA4 no se ve en el piloto. Para probar el aviso ahí, en la consola del navegador:
   `localStorage.setItem("analitica-prueba", "1")` y recargar (quitarlo después con `removeItem`).

La política de seguridad (CSP) del `<meta>` de cada página y de `deploy/caddy/sitio.caddy` ya permite los dominios de
Google que usa GA4. Mientras `GTM_ID` esté vacío no se carga nada de Google.

Si algún día se quita GA4: vaciar `GTM_ID`, quitar los dominios de Google de la CSP (páginas y `sitio.caddy`) y quitar
el párrafo «Google Analytics (opcional)» del aviso de privacidad.

## Instalar en la VM (receptor y Caddy)

El navegador ya manda los eventos en cuanto se publica `main`; hasta que el receptor y Caddy se actualicen, `/api/evento`
responde 404 y los eventos se pierden sin afectar al sitio. Pasos (ver también `deploy/formularios/INSTALAR.md`):

```bash
ssh-add --apple-load-keychain
gcloud compute scp deploy/formularios/formularios.py deploy/caddy/sitio.caddy piloto-web:~/subida/
gcloud compute ssh piloto-web
```

En la VM:

```bash
sudo cp /opt/formularios/formularios.py /opt/formularios/formularios.py.antes-eventos.bak
sudo cp /etc/caddy/sitio.caddy /etc/caddy/sitio.caddy.antes-eventos.bak
sudo install -m 644 ~/subida/formularios.py /opt/formularios/formularios.py
sudo install -m 644 ~/subida/sitio.caddy /etc/caddy/sitio.caddy
sudo systemctl restart formularios
sudo -u caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
curl -s https://piloto.acambaro.com.mx/api/salud
```

(Validar como `caddy`, no como root: si no, el registro de visitas queda con dueño root y el reload falla.)

## Después del corte (30 de diciembre)

- [ ] `scripts/estadisticas-eventos.sh 1` muestra eventos de páginas de `acambaro.com.mx`.
- [ ] En `acambaro.com.mx` aparece el aviso; al aceptar, GA4 → **Tiempo real** muestra la visita.
- [ ] Search Console: enviar `https://acambaro.com.mx/sitemap.xml` (ver `docs/seo.md`).
- [ ] Descargar de WordPress.com el histórico de Jetpack Stats si se quiere conservar la línea base (no se migra).
