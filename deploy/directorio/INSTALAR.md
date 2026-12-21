# Instalar el directorio con el DENUE en la VM (rama PROD)

**Preparado:** 2 de diciembre de 2026, rama `PROD`. Esta carpeta (`deploy/`) no se publica en el sitio.
**Nada de esto se ha probado en la VM.** Cada paso marcado **POR VERIFICAR** se revisa al hacerlo.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Plan completo: `docs/plan-denue-prod.md`. Instalación del receptor original: `deploy/formularios/INSTALAR.md`.

## Qué se instala

| Pieza | Dónde queda en la VM | Qué hace |
| :--- | :--- | :--- |
| `denue_sync.py`, `publicar.py`, `comun.py`, `esquema.sql`, `scian-categorias.json` | `/opt/directorio/` | Sincroniza el DENUE con la base y genera los JSON públicos |
| `cargar_autorizadas.py`, `fichas-autorizadas.json`, `categorias.json` | `/opt/directorio/` | Carga las fichas ya autorizadas (Estética de Nely, SDDA) con sus datos completos y sus enlaces viejos (paso 7b) |
| `denue-sync.service` y `denue-sync.timer` | `/etc/systemd/system/` | Corren la sincronización el 20 de mayo y el 20 de noviembre a las 4:00 |
| `/etc/denue.env` | (root, 600) | Token del INEGI y parámetros. **Nunca** al repositorio |
| `formularios.py` y `formularios.service` nuevos | `/opt/formularios/`, `/etc/systemd/system/` | Suman `POST /api/ficha` y corren con el usuario fijo `formularios` |
| `sitio.caddy` nuevo | `/etc/caddy/` | Suma `/api/ficha` y sirve `/datos/*` |
| Base del directorio | `/var/lib/formularios/directorio.sqlite` | Dueño `formularios`, solo él la lee |
| JSON públicos | `/var/lib/directorio-publico/` | Dueño `formularios`, grupo `caddy`, permisos 2750 |

## Orden y cuándo se ve algo en el sitio

El sitio usa `/datos/directorio.json` **solo si existe**; si no, muestra las fichas autorizadas de `data/directorio.json`. Los
JSON se generan con la primera corrida que publica. Por la decisión D1 del plan, las fichas reales salen
**junto con** el aviso de privacidad modificado (fase 8). Por eso esta guía hace la primera corrida real con
`--sin-publicar` y deja la publicación para el paso 9.

Ojo: `POST /api/ficha` también regenera los JSON tras una baja. Antes del paso 9 nadie ve el formulario, pero
la ruta existe; si llegara una baja, se publicaría la carpeta antes de tiempo. Si eso preocupa, deja
`DIRECTORIO_DB` comentada en `formularios.service` hasta el paso 9 (sin ella la ruta no existe).

## Antes de empezar

1. **Token del INEGI** para la API del DENUE. Es personal: cópialo solo en el paso 5.
2. Clave municipal de Acámbaro: `002` (tres dígitos; comprobada con la API el 20 dic 2026).
3. **POR VERIFICAR**: la edición vigente del DENUE (por ejemplo `11/2026`) y si la API la informa.
4. **POR VERIFICAR** en la VM: `python3 --version` (3.8 o más nueva), `python3 -c 'import sqlite3; print(sqlite3.sqlite_version)'`
   (con JSON1: el esquema usa `json_valid`; probado con 3.31) y `systemctl --version` (235 o más nueva, por la zona horaria en
   `OnCalendar`).

## Paso 1. Subir los archivos (desde la Mac)

```bash
cd ~/ACA-2026/acambaro-modelo && scp deploy/directorio/denue_sync.py deploy/directorio/publicar.py deploy/directorio/comun.py deploy/directorio/esquema.sql deploy/directorio/denue.env.ejemplo deploy/directorio/denue-sync.service deploy/directorio/denue-sync.timer deploy/directorio/INSTALAR.md deploy/directorio/cargar_autorizadas.py deploy/directorio/fichas-autorizadas.json data/scian-categorias.json data/categorias.json deploy/formularios/formularios.py deploy/formularios/formularios.service deploy/caddy/sitio.caddy piloto-web:/tmp/
```

Después entra a la VM:

```bash
gcloud compute ssh piloto-web --zone=us-central1-a
```

## Paso 2. Respaldo de lo que ya existe (en la VM)

```bash
sudo systemctl stop formularios
sudo tar -czf ~/formularios-antes-prod.tar.gz -C /var/lib $(cd /var/lib && sudo ls -d formularios private/formularios 2>/dev/null)
sudo cp /etc/systemd/system/formularios.service ~/formularios.service.antes-prod
sudo cp /etc/caddy/sitio.caddy ~/sitio.caddy.antes-prod
ls -la /var/lib/formularios /var/lib/private 2>/dev/null
```

El respaldo tiene datos personales (las solicitudes): bórralo en cuanto termines y confirmes que todo funciona.

## Paso 3. Usuario fijo `formularios` y migración de los datos

Hoy el receptor corre con `DynamicUser=yes`, así que sus datos viven en `/var/lib/private/formularios` y
`/var/lib/formularios` es un enlace a esa carpeta. Con un usuario fijo la carpeta debe ser real.

```bash
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin formularios
```

**POR VERIFICAR:** systemd dice migrar solo la carpeta al quitar `DynamicUser=` en versiones recientes. Para no
depender de eso, hazlo a mano. Si el `ls` del paso 2 mostró que `/var/lib/formularios` es un enlace (`->`):

```bash
sudo rm /var/lib/formularios
sudo mv /var/lib/private/formularios /var/lib/formularios
```

En los dos casos, deja dueño y permisos correctos:

```bash
sudo chown -R formularios:formularios /var/lib/formularios
sudo chmod 700 /var/lib/formularios
```

## Paso 4. Carpeta pública, código y servicio del receptor

La carpeta pública debe existir **antes** de arrancar el receptor: su servicio la declara en `ReadWritePaths`
y systemd no lo arranca si falta.

```bash
sudo install -d -m 2750 -o formularios -g caddy /var/lib/directorio-publico
sudo install -d -m 755 /opt/directorio
sudo install -m 644 /tmp/denue_sync.py /tmp/publicar.py /tmp/comun.py /tmp/esquema.sql /tmp/scian-categorias.json /tmp/INSTALAR.md /tmp/cargar_autorizadas.py /tmp/fichas-autorizadas.json /tmp/categorias.json /opt/directorio/
sudo install -m 644 /tmp/formularios.py /opt/formularios/formularios.py
sudo install -m 644 /tmp/formularios.service /etc/systemd/system/formularios.service
sudo systemctl daemon-reload
sudo systemctl start formularios
curl -s http://127.0.0.1:8090/api/salud
sudo journalctl -u formularios -n 5 --no-pager
ls -la /var/lib/formularios
```

Debe responder `{"ok": true}` y los archivos `*.jsonl` deben seguir ahí, de `formularios`. Haz un envío de
prueba en `/sdda/diagnostico.html` para confirmar que el receptor escribe con el usuario nuevo.

## Paso 5. Configuración del DENUE

```bash
sudo install -m 600 -o root -g root /tmp/denue.env.ejemplo /etc/denue.env
sudo nano /etc/denue.env
```

Llena `INEGI_TOKEN`, `DENUE_MUNICIPIO` y `EDICION_DENUE`. Revisa `DENUE_LOTE` (máximo que acepta la API,
**POR VERIFICAR**). Guarda con Ctrl+O, Enter, Ctrl+X. No copies el token a ningún otro lado.

```bash
sudo install -m 644 /tmp/denue-sync.service /tmp/denue-sync.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemd-analyze verify /etc/systemd/system/denue-sync.service /etc/systemd/system/denue-sync.timer
systemd-analyze calendar --iterations=2 '*-05,11-20 04:00:00 America/Mexico_City'
```

`verify` no debe dar errores (POR VERIFICAR: no se pudo probar fuera de Linux) y `calendar` debe mostrar el
próximo 20 de mayo o 20 de noviembre.

## Paso 6. Simulacro

Corre todo sobre una copia de la base y solo reporta; no toca las fichas ni publica.

```bash
sudo systemd-run --wait --pipe --unit=denue-simulacro -p User=formularios -p Group=formularios -p EnvironmentFile=/etc/denue.env -p EnvironmentFile=/etc/formularios.env -p Environment=DIRECTORIO_SCIAN=/opt/directorio/scian-categorias.json -p ReadWritePaths=/var/lib/formularios -p PrivateTmp=yes /usr/bin/python3 -I /opt/directorio/denue_sync.py --simulacro
```

Para repetirlo después de una corrida fallida, primero `sudo systemctl reset-failed denue-simulacro` (si no,
`systemd-run` dice que la unidad «was already loaded»). Lo mismo vale para las demás unidades de esta guía.

Revisa el resumen: «Esperados (Cuantificar)» contra «Recibidos». Primer simulacro real (20 dic 2026, edición
11/2026, municipio `002`): 5 985 y 5 985. Si se detiene por campos inesperados, la API
cambió respecto a lo supuesto en `CAMPOS_ESPERADOS` (POR VERIFICAR): corrige `denue_sync.py` en la rama y
vuelve a subirlo. El resumen nunca muestra el token.

## Paso 7. Primera corrida real, sin publicar

```bash
sudo systemd-run --wait --pipe --unit=denue-primera -p User=formularios -p Group=formularios -p EnvironmentFile=/etc/denue.env -p EnvironmentFile=/etc/formularios.env -p Environment=DIRECTORIO_SCIAN=/opt/directorio/scian-categorias.json -p ReadWritePaths=/var/lib/formularios -p ReadWritePaths=/var/lib/directorio-publico -p PrivateTmp=yes /usr/bin/python3 -I /opt/directorio/denue_sync.py --sin-publicar
ls -la /var/lib/formularios
```

Debe quedar `directorio.sqlite` (y un respaldo) de `formularios`, con permisos 600. Te llega el resumen por
correo si Resend está configurado.

## Paso 7b. Cargar las fichas autorizadas

Sin este paso, al publicar (paso 9) Estética de Nely saldría con los datos crudos del DENUE (teléfono y calle
enmascarados, sin WhatsApp ni horario, «sin verificar»), su enlace `negocio.html?id=estetica-de-nely` dejaría
de funcionar y la ficha de SDDA desaparecería. `cargar_autorizadas.py` lee `fichas-autorizadas.json` y:

- busca la de Nely por su `denue_id` (1323833) y le escribe los datos autorizados; si la primera corrida no la
  trajo, **se detiene sin crear nada** (sale con 2);
- da de alta SDDA como ficha propia `ACA-<n>` (o la actualiza si ya existe);
- marca los campos que sobrescribe para que las sincronizaciones de mayo y noviembre no los toquen (las
  diferencias van a `revisiones`) y guarda el alias del enlace viejo. La base pasa sola a la versión 2 del
  esquema (columna `alias`), sin perder datos.

Es idempotente: correrlo de nuevo deja la base igual. No publica.

Primero el simulacro, que trabaja sobre una copia y muestra los cambios campo por campo, sin teléfonos completos:

```bash
sudo systemd-run --wait --pipe --unit=autorizadas-simulacro -p User=formularios -p Group=formularios -p Environment=DIRECTORIO_DB=/var/lib/formularios/directorio.sqlite -p Environment=DIRECTORIO_FICHAS=/opt/directorio/fichas-autorizadas.json -p Environment=DIRECTORIO_CATEGORIAS=/opt/directorio/categorias.json -p ReadWritePaths=/var/lib/formularios -p PrivateTmp=yes /usr/bin/python3 -I /opt/directorio/cargar_autorizadas.py --simulacro
```

Revisa que salgan `estetica-de-nely -> <CLEE>: ACTUALIZA` y `sdda-001 -> ACA-1: ALTA`. Si se detiene porque
falta el DENUE Id 1323833, **no sigas**: busca la estética en la base (abajo) y corrige `denue_id` en
`fichas-autorizadas.json` en la rama.

Después la corrida real (hace un respaldo antes de escribir). El nombre de quien autorizó va solo aquí, entre
comillas, y se guarda solo en la base; no lo escribas en el repositorio:

```bash
sudo systemd-run --wait --pipe --unit=autorizadas-carga -p User=formularios -p Group=formularios -p Environment=DIRECTORIO_DB=/var/lib/formularios/directorio.sqlite -p Environment=DIRECTORIO_FICHAS=/opt/directorio/fichas-autorizadas.json -p Environment=DIRECTORIO_CATEGORIAS=/opt/directorio/categorias.json -p ReadWritePaths=/var/lib/formularios -p PrivateTmp=yes /usr/bin/python3 -I /opt/directorio/cargar_autorizadas.py --representante "estetica-de-nely=NOMBRE DE QUIEN AUTORIZÓ"
```

Comprueba (requiere el paquete `sqlite3`):

```bash
sudo sqlite3 -header /var/lib/formularios/directorio.sqlite "PRAGMA user_version; SELECT clee, alias, origen, nombre_comercial, estado_verificacion, campos_aprobados, campos_modificados, autorizacion_medio, autorizacion_fecha FROM fichas WHERE alias IS NOT NULL OR denue_id = 1323833"
```

Debe dar versión `2` y dos renglones, `verificado_por_acambaro`, cada uno con su alias; ninguna otra ficha con
`denue_id = 1323833`. Para una ficha autorizada nueva: agrégala a `fichas-autorizadas.json`, súbelo y repite
este paso; si la base ya estaba publicada, corre después `publicar.py` (paso 9).

## Paso 8. Caddy

```bash
sudo install -m 644 /tmp/sitio.caddy /etc/caddy/sitio.caddy
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload caddy
curl -s -o /dev/null -w '%{http_code}\n' https://piloto.acambaro.com.mx/datos/directorio.json
```

`caddy validate` no se pudo correr fuera de la VM (POR VERIFICAR). Antes del paso 9 el último `curl` debe dar
`404`: la carpeta todavía está vacía y el sitio sigue con las fichas de `data/directorio.json`.

## Paso 9. Publicar (junto con el aviso de privacidad, fase 8)

Solo cuando `aviso-de-privacidad.html` con el texto del directorio vaya a salir al mismo tiempo:

```bash
sudo -u formularios env DIRECTORIO_DB=/var/lib/formularios/directorio.sqlite DIRECTORIO_PUBLICO=/var/lib/directorio-publico /usr/bin/python3 -I /opt/directorio/publicar.py
ls -la /var/lib/directorio-publico
curl -s https://piloto.acambaro.com.mx/datos/directorio.json | head -c 300
```

Debe existir el
enlace `actual` y el `curl` debe mostrar `_meta`. Abre una ficha y confirma que los datos sensibles se ven
enmascarados (`417•••••`).

Fichas autorizadas (paso 7b): `curl -s https://piloto.acambaro.com.mx/datos/alias.json` debe mostrar
`estetica-de-nely` y `sdda-001`. Abre en el navegador:

- `https://piloto.acambaro.com.mx/negocio.html?id=estetica-de-nely`
- `https://piloto.acambaro.com.mx/negocio.html?id=sdda-001`

En cada una confirma que la dirección cambia sola al CLEE (o a `ACA-1`), que el teléfono **no** sale enmascarado
(`417 100 7981`, `564 858 9405`), que aparece el botón «Escribir por WhatsApp» (y en SDDA el de Telegram) y que
no aparece la leyenda «Datos del DENUE sin confirmar por el negocio».

## Paso 10. Activar el temporizador

```bash
sudo systemctl enable --now denue-sync.timer
systemctl list-timers denue-sync.timer
```

## Antes de cada fecha (mayo y noviembre)

1. Revisa en el INEGI si ya salió la edición nueva del DENUE (POR VERIFICAR la fecha; el temporizador supone el día 20).
2. Cambia `EDICION_DENUE` en `/etc/denue.env`. Si no la cambias, la corrida se detiene sin tocar nada y avisa.
3. Si la edición se retrasa, corre a mano cuando salga: `sudo systemctl start denue-sync`.

## Operación

| Para… | Comando (en la VM) |
| :--- | :--- |
| Ver la última corrida | `sudo journalctl -u denue-sync -n 30 --no-pager` |
| Ver si la última falló o se detuvo | `systemctl status denue-sync` (2 = detenida por validación, 1 = error) |
| Correr ahora | `sudo systemctl start denue-sync` |
| Ver la próxima corrida | `systemctl list-timers denue-sync.timer` |
| Ver solicitudes de «¿Es tu negocio?» | `sudo sqlite3 /var/lib/formularios/directorio.sqlite "SELECT id, tipo, estado, recibida FROM solicitudes ORDER BY id DESC LIMIT 10"` (requiere el paquete `sqlite3`) |

La base y los respaldos tienen datos del DENUE y de quien envía solicitudes: no los copies fuera de la VM salvo
para respaldar, y con el mismo cuidado que las solicitudes de los formularios.

## Vuelta atrás

```bash
sudo systemctl disable --now denue-sync.timer
sudo systemctl stop formularios
sudo cp ~/formularios.service.antes-prod /etc/systemd/system/formularios.service
sudo cp ~/sitio.caddy.antes-prod /etc/caddy/sitio.caddy
sudo systemctl daemon-reload
sudo systemctl reload caddy
```

Con eso el receptor vuelve a `DynamicUser=yes`. **POR VERIFICAR** si systemd vuelve a mover sola la carpeta a
`/var/lib/private/formularios`; si `systemctl start formularios` falla, restaura desde
`~/formularios-antes-prod.tar.gz`. La base del directorio y `/var/lib/directorio-publico` se quedan donde están
y sin uso; sin la regla de Caddy, `/datos/*` ya no se sirve.
