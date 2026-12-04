# Estado del piloto: 2 de diciembre de 2026

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por [nombre].

Todo está en `main` y publicado en `https://piloto.acambaro.com.mx`. El corte a producción (`acambaro.com.mx`) está
previsto para el **1 de enero de 2027** y **no se ha ejecutado**: guía en `deploy/CORTE-PRODUCCION.md`.

## Ya funciona (en `main` y en la VM)

- **Despliegue** automático a `https://piloto.acambaro.com.mx` en cada push a `main` (`.github/workflows/deploy-piloto.yml`).
- **VM** `piloto-web` (GCP, proyecto `piloto-web-armando-2026`, zona `us-central1-a`): IP estática `piloto-web-ip`
  (35.209.123.194), alerta de presupuesto de 20 MXN y `unattended-upgrades` activos. Administración con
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
  y anuncios. No sirve páginas: responde **302** a `https://piloto.acambaro.com.mx/sdda/<ruta>` y conserva la consulta
  (`?utm_...`). Registro A `sdda` → 35.209.123.194 (TTL 300) en WordPress.com; certificado de Let's Encrypt emitido
  por Caddy (lo renueva solo). El workflow comprueba el 302 en cada despliegue. Probado de punta a punta con un
  formulario de diagnóstico (guardado, aviso de Resend entregado y registro de prueba borrado). La decisión P1 no
  cambia: la URL canónica de SDDA sigue siendo `/sdda/`. Respaldo en la VM: `/etc/caddy/Caddyfile.antes-sdda.bak`.
- **Modo oscuro en los formularios** (corregido el 2-dic-2026): lo que se escribe en los campos del diagnóstico de
  SDDA y del alta de negocio ya se ve (antes salía negro sobre fondo oscuro). `assets/css/estilo.css` declara
  `color-scheme` por tema y usa `--borde-campo` (contraste de 3:1 o más) en los campos; hoja `estilo.css?v=15`.
  Revisado en local y en el celular, también con el modo oscuro del sistema.
- **Seguridad:** el receptor exige el `Origin` del sitio y JSON exacto, limita envíos y eventos por IP (por separado,
  para que los eventos no gasten el tope de los formularios); Caddy con HSTS, CSP y demás encabezados en
  `deploy/caddy/sitio.caddy`. La CSP permite solo el propio sitio, Open-Meteo (clima) y los dominios de GA4.

- **Sección «Aliados» de SDDA** (3-dic-2026, publicada al fusionar su PR): `/sdda/aliados/` y
  `/sdda/aliados/proton.html`, detalle en `docs/aliados.md`. Los precios SDDA de los paquetes siguen sin definir
  (la página dice «se lo decimos antes de empezar»). Clics a Proton: evento `aliado_clic` (`analitica.js?v=4`); hoja `estilo.css?v=17`.

## Pendiente, en este orden

1. **Configurar la propiedad GA4** (antes del 31-dic-2026): conservación 14 meses (lo dice el aviso de privacidad),
   Google Signals apagado, «medición mejorada» de clics salientes y formularios apagada, contenedor publicado.
   Tarea en Notion: «Configurar la propiedad GA4 (G-6RDBKMVB2J)».
2. **Antes del corte:** cambiar las 8 fichas ficticias de `data/directorio.json` por fichas reales y actualizar
   `docs/decision-dueno-de-la-ficha.md` (hoy dice que WordPress es dueño de la ficha y de los formularios).
3. **Corte a producción** con `deploy/CORTE-PRODUCCION.md`. Incluye el atajo: al instalar `Caddyfile.produccion`
   pasa solo a **301** a `acambaro.com.mx/sdda/`, pero hay que cambiar lo esperado en el paso «Verificar» del
   workflow a `301 https://acambaro.com.mx/sdda/` (paso 5 de la guía) o el siguiente despliegue falla.
4. **Después del corte (1-ene-2027):** lista «Después del corte» de `docs/analitica.md`: aceptar el aviso en
   `acambaro.com.mx` y ver la visita en GA4 → Tiempo real, revisar `scripts/estadisticas-eventos.sh 1`, enviar el
   sitemap a Search Console y guardar el histórico de Jetpack Stats si se quiere la línea base. Tarea en Notion:
   «Revisar GA4 y analítica tras el corte»; hay un recordatorio de Claude programado para ese día a las 10:00.

## Si algo cambia, cambiar también

| Si cambias... | Actualiza además |
| :--- | :--- |
| Retención de formularios (`RETENCION_DIAS`) | Aviso de privacidad, «Cuanto tiempo se guardan» |
| Retención de visitas (`deploy/caddy/logrotate-acceso`) o de eventos (`EVENTOS_RETENCION_DIAS`) | Aviso de privacidad, «Registro de visitas y de clics» |
| Conservación de datos en GA4 o quitar GA4 | Aviso de privacidad, «Google Analytics (opcional)», y la CSP (páginas y `sitio.caddy`) |
| Quitar o cambiar el destino del atajo `sdda` | Paso «Verificar» de `.github/workflows/deploy-piloto.yml` y `deploy/SUBDOMINIO-SDDA.md` |
| `assets/css/estilo.css` | Subir `?v=` en las 11 páginas (si no, los navegadores siguen con la hoja vieja en caché) |
| Agregar otro servicio externo | CSP de cada página y de `sitio.caddy`, aviso de privacidad y `README.md` |
