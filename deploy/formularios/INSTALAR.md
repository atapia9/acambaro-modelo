# Instalar el receptor de formularios en la VM

**Preparado:** 28 de noviembre de 2026. Esta carpeta (`deploy/`) no se publica en el sitio.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

> **Rama PROD:** el receptor pasa a correr con el usuario fijo `formularios` (ya no `DynamicUser`) y suma
> `POST /api/ficha`. Para instalar esa versión sigue `deploy/directorio/INSTALAR.md`, que incluye la migración
> de `/var/lib/formularios`. Esta guía describe la instalación original del piloto.

## Qué es

`formularios.py` recibe los dos formularios del sitio en el mismo dominio:

| Página | Envía a | Obligatorio |
| :--- | :--- | :--- |
| `sdda/diagnostico.html` | `POST /api/diagnostico` | nombre y teléfono |
| `anunciar.html` (levantamiento) | `POST /api/levantamiento` | negocio, quien autoriza y la casilla de autorización |

Por cada envío válido: **1)** lo agrega a `/var/lib/formularios/<formulario>.jsonl` (una línea por envío) y
**2)** manda un aviso por correo con Resend. Si el correo falla, el envío ya quedó guardado.

Protecciones: solo escucha en `127.0.0.1` (Caddy le pasa únicamente `POST /api/diagnostico`,
`POST /api/levantamiento` y `GET /api/salud`); solo acepta envíos cuyo encabezado `Origin` sea uno de los
dominios del sitio (otra página no puede usar el navegador de sus visitantes para mandar formularios); exige
`Content-Type: application/json` exacto y cuerpos de hasta 16 KB; corta las conexiones lentas a los 15 segundos;
valida y recorta cada campo, ignora campos desconocidos, descarta en silencio los envíos que llenan el campo
trampa oculto, acepta máximo 5 envíos por IP cada 10 minutos y 200 al día (si se llega al tope, manda **un**
correo de alerta). Borra solos los envíos con más de `RETENCION_DIAS` días (365 por omisión). Corre como
usuario temporal sin privilegios ni capacidades, con el sistema de archivos en solo lectura salvo su carpeta
de datos, llamadas al sistema filtradas y un límite de 64 MB de memoria y 64 hilos.

Caddy (`deploy/caddy/sitio.caddy`) agrega los encabezados de seguridad (HSTS, CSP con `frame-ancestors`,
`nosniff`, etc.), responde 404 a archivos ocultos e internos y deja el resto del sitio en solo lectura.

Las páginas no necesitan cambios en su política de seguridad: el envío va al mismo dominio (`connect-src 'self'`).

## Antes de empezar: Resend

1. En Resend, confirma que el dominio `acambaro.com.mx` aparece como **Verified**. El DNS ya tiene
   `resend._domainkey` y el registro `send`.
2. Crea una llave con permiso **Sending access** limitado a `acambaro.com.mx`. Cópiala solo en el paso 2;
   no la pegues en chats, en el repositorio ni en GitHub.

Sin llave, el receptor funciona en **modo prueba**: guarda los envíos pero no manda correo.

## Orden recomendado

Instala el receptor y Caddy **antes** de publicar los cambios del sitio, es decir, antes de hacer push a `main`.
Así los formularios nunca quedan visibles sin nadie que los reciba.

## Paso 1. Subir los archivos (desde la Mac)

```bash
cd ~/ACA-2026/acambaro-modelo/deploy && scp formularios/formularios.py formularios/formularios.service formularios/formularios.env.ejemplo caddy/sitio.caddy caddy/Caddyfile.piloto piloto-web:/tmp/
```

## Paso 2. Instalar el servicio (en la VM, desde Cloud Shell)

```bash
gcloud compute ssh piloto-web --zone=us-central1-a
```

```bash
sudo install -d -m 755 /opt/formularios
sudo install -m 644 /tmp/formularios.py /opt/formularios/formularios.py
sudo install -m 644 /tmp/formularios.service /etc/systemd/system/formularios.service
sudo install -m 600 -o root -g root /tmp/formularios.env.ejemplo /etc/formularios.env
sudo nano /etc/formularios.env
```

En `nano`, llena `RESEND_API_KEY` y `FORM_TO` (tu correo), revisa `FORM_FROM` y `RETENCION_DIAS`, y guarda con
Ctrl+O, Enter, Ctrl+X.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now formularios
curl -s http://127.0.0.1:8090/api/salud
sudo journalctl -u formularios -n 5 --no-pager
```

Debe responder `{"ok": true}`, y el registro debe decir `correo activo` (o `SIN CONFIGURAR (modo prueba)` si
dejaste la llave vacía).

## Paso 3. Actualizar Caddy (en la VM)

```bash
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.antes-formularios.bak
sudo install -m 644 /tmp/sitio.caddy /etc/caddy/sitio.caddy
sudo install -m 644 /tmp/Caddyfile.piloto /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload caddy
curl -s https://piloto.acambaro.com.mx/api/salud
```

Debe responder `{"ok": true}`. Si ya corriste `infra/endurecer-vm.sh` con esta versión, este paso ya está hecho.
`sitio.caddy` ya incluye las redirecciones hacia WordPress.com; en el piloto no
afectan nada, porque nadie enlaza ahí las rutas viejas.

## Paso 3b. Registro de visitas (desde el 29 de noviembre de 2026)

`sitio.caddy` guarda un registro de visitas en `/var/log/caddy/acceso.log`: IP recortada, sin cookies.
Lo rota `deploy/caddy/logrotate-acceso` cada semana y borra lo de más de 91 días. Crea el archivo
**antes** de validar: si `caddy validate` (que corre como root) lo crea, queda de root y Caddy no puede
recargar.

```bash
sudo install -o caddy -g caddy -m 640 /dev/null /var/log/caddy/acceso.log
sudo install -m 644 -o root -g root /tmp/logrotate-acceso /etc/logrotate.d/caddy-acceso
```

Para ver el resumen, desde la Mac: `scripts/estadisticas-visitas.sh 30`.

## Paso 4. Publicar el sitio y probar

Haz push a `main`; GitHub Actions publica las páginas nuevas. Después, en `https://piloto.acambaro.com.mx`:

1. Envía una solicitud de prueba en `/sdda/diagnostico.html` y otra en `/anunciar.html`.
2. Revisa que te lleguen los dos correos.
3. En la VM, mira lo guardado:

```bash
sudo cat /var/lib/formularios/diagnostico.jsonl /var/lib/formularios/levantamiento.jsonl
```

Para borrar las pruebas, edita los archivos con `sudo nano` o vacíalos:

```bash
sudo truncate -s 0 /var/lib/formularios/diagnostico.jsonl /var/lib/formularios/levantamiento.jsonl
```

## Operación diaria

| Para… | Comando (en la VM) |
| :--- | :--- |
| Ver solicitudes nuevas | `sudo tail -n 5 /var/lib/formularios/diagnostico.jsonl` |
| Ver si hubo fallos de correo | `sudo journalctl -u formularios --since today --no-pager` |
| Reiniciar el receptor | `sudo systemctl restart formularios` |
| Cambiar la llave o el destinatario | `sudo nano /etc/formularios.env` y luego reiniciar |
| Dejar una copia para respaldar | `sudo install -m 600 -o $USER /var/lib/formularios/*.jsonl ~/` |

Los archivos de `/var/lib/formularios/` solo los puede leer root, y la copia queda legible solo para ti. Bájala
con `gcloud compute scp` desde Cloud Shell y **bórrala de la VM** en cuanto la tengas (`rm ~/*.jsonl`): tiene
datos personales. Guarda tu copia fuera de la VM con el mismo cuidado y respeta el mismo plazo de retención.

Para actualizar `formularios.py` más adelante, repite los pasos 1 y 2 (sin volver a copiar `formularios.env`)
y reinicia con `sudo systemctl restart formularios`.

## Vuelta atrás

```bash
sudo cp /etc/caddy/Caddyfile.antes-formularios.bak /etc/caddy/Caddyfile && sudo systemctl reload caddy
sudo systemctl disable --now formularios
```

Las solicitudes guardadas se quedan en `/var/lib/formularios/`.
