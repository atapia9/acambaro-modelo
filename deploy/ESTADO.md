# Estado al pausar: 28 de noviembre de 2026

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por [nombre].

Trabajo guardado en la rama `formularios-y-corte`. **No está en `main`**, para que GitHub Actions no publique los
formularios antes de que exista el receptor en la VM.

## Ya funciona (en `main` y en la VM)

- Despliegue automático a `https://piloto.acambaro.com.mx` en cada push a `main` (`.github/workflows/deploy-piloto.yml`).
- SSH desde la Mac: `ssh piloto-web` (usuario `deploy`, llave `~/.ssh/piloto_gcp`).
- IP estática `piloto-web-ip` (35.209.123.194), alerta de presupuesto de 20 MXN y `unattended-upgrades` activos.

## Hecho en esta rama, sin instalar ni publicar

- Formularios de diagnóstico y levantamiento conectados a `/api/*` (`assets/js/`, `sdda/diagnostico.html`,
  `anunciar.html`), con aviso de privacidad actualizado. Probados de punta a punta con una copia temporal en la VM.
- Receptor `deploy/formularios/` y Caddy `deploy/caddy/`.
- Guía del corte a producción: `deploy/CORTE-PRODUCCION.md`.

## Para retomar, en este orden

1. **Instalar el receptor en la VM** con `deploy/formularios/INSTALAR.md`, pasos 2 y 3. Se corren con `sudo` dentro
   de la VM (`gcloud compute ssh piloto-web ...`), no en Cloud Shell. Los archivos se subieron a `/tmp` de la VM
   el 28 de noviembre; si la VM se reinició, `/tmp` se vació y hay que repetir el paso 1.
2. Comprobar desde la Mac: `curl -s https://piloto.acambaro.com.mx/api/salud` debe responder `{"ok": true}`.
3. Fusionar la rama en `main` y hacer push. GitHub Actions publica las páginas.
4. Hacer un envío de prueba en cada formulario y confirmar que llegan los correos.
5. Antes del corte a producción: cambiar las 8 fichas ficticias por fichas reales y actualizar
   `docs/decision-dueno-de-la-ficha.md`.
