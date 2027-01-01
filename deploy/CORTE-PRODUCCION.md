# Corte a producción: acambaro.com.mx de WordPress.com a la VM de GCP

**Preparado:** 28 de noviembre de 2026 (§0 actualizada el 23 de diciembre). **Estado:** **ejecutado el 30 de diciembre de 2026**.
Esta carpeta (`deploy/`) no se publica en el sitio.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

> **El corte ya se hizo: no repitas los pasos de DNS ni de Caddy (§3).** Quedan como registro y escritos como se
> prepararon: donde dicen «hoy», se refieren a antes del corte. Siguen vigentes la vuelta atrás (§4), solo para una
> emergencia, y lo que falte de «Después del corte» (§3, paso 5). Estado actual del sitio: `deploy/ESTADO.md`.

---

## 0. Antes de decidir la fecha: lo que el sitio nuevo todavía no tiene

El corte reemplaza la portada pública de WordPress por este modelo estático. Hoy el modelo:

| Bloqueo | Detalle | Qué pasaría en producción |
| :--- | :--- | :--- |
| ~~Directorio de ejemplo~~ **Resuelto** | Las 8 fichas ficticias se retiraron el 2-dic-2026. `data/directorio.json` tiene 2 fichas reales y autorizadas: SDDA y Estética de Nely. El conjunto de ejemplo vive en `docs/ejemplo/` y no se publica. | Nada: ya no hay negocios de ejemplo. |
| ~~Fichas del DENUE sin autorización~~ **Decidido** | La VM publica en `/datos/` las fichas del DENUE con los datos de contacto y el domicilio enmascarados. El 23-dic-2026 Armando decidió que se quedan y que también salen a producción (reemplaza su decisión del 20-dic). **La revisión legal del aviso de privacidad sigue pendiente y no condiciona el corte.** | Se ven en `acambaro.com.mx` desde el corte, enmascaradas, hasta que el dueño apruebe sus datos, los corrija o pida retirar la ficha. |
| ~~Formularios sin envío~~ **Resuelto en código** | Diagnóstico y levantamiento envían a `/api/*`, al receptor `deploy/formularios/`. | Nada: el receptor está instalado en la VM desde el 28-nov-2026. |
| ~~Decisión registrada distinta~~ **Resuelto** | `docs/decision-dueno-de-la-ficha.md` se revisó el 2-dic-2026: la base del directorio en la VM es dueña de la ficha, no WordPress. | Nada: el corte ya no la contradice. |
| ~~Sin `sitemap.xml`~~ **Entradas del blog en WordPress** | Ya hay `sitemap.xml`, `/contacto/` y `/preguntas-frecuentes/` propios y `/about/` va con 301 a `/sdda/` (actualizado 10-dic-2026). Las 9 entradas viejas no se migran (D3). | El Caddyfile las manda a WordPress.com (ver §2) para no romperlas, pero Google las verá en otro dominio. |

Con el receptor instalado ya no se pierden prospectos. De esta tabla solo sigue abierta la revisión legal del
aviso de privacidad, que describe cómo se publican las fichas del DENUE.

---

## 1. Qué se mueve y qué no

| Registro | Hoy | Después del corte |
| :--- | :--- | :--- |
| `@` A | 192.0.78.24 / .25 (WordPress, protegido) | **35.209.123.194** (registro propio que reemplaza a los de WordPress) |
| `www` | CNAME a `acambaro.com.mx` (ya existe) | **Sin cambio**: sigue a la raíz |
| `piloto` A | 35.209.123.194 | Sin cambio |
| MX, SPF, DKIM de Proton, DMARC | Proton Mail | **Sin cambio**: el correo no se interrumpe |
| `resend._domainkey`, `send`, `rsend` | Resend | Sin cambio |
| Verificaciones de Google, Bing y OpenAI | TXT y CNAME | Sin cambio |
| Comodín `*` → `www.acambaro.com.mx` | Apunta a WordPress | Apuntará a la VM. Caddy solo responde a los nombres configurados. |

El dominio sigue registrado en WordPress.com con sus mismos servidores DNS. Solo cambia a dónde apunta la raíz.

---

## 2. Qué hace el nuevo Caddyfile (`deploy/caddy/Caddyfile.produccion` + `deploy/caddy/sitio.caddy`)

Ya se validó y se probó en la VM con una copia temporal:

- `acambaro.com.mx` sirve `/var/www/piloto`, la misma carpeta que ya publica GitHub Actions.
- `/api/*` va al receptor de formularios. El bloque común vive en `/etc/caddy/sitio.caddy`, que se instala con
  `deploy/formularios/INSTALAR.md` (paso 3). Si ya hiciste esa instalación, el corte solo cambia el `Caddyfile`.
- `www.acambaro.com.mx` redirige con 301 a `acambaro.com.mx`.
- `piloto.acambaro.com.mx` sigue funcionando igual.
- `sdda.acambaro.com.mx` (atajo de tarjetas y QR) pasa de 302 al piloto a **301 a `acambaro.com.mx/sdda/`**. No requiere
  pasos extra: ver `deploy/SUBDOMINIO-SDDA.md` §6.
- `/aviso-de-privacidad/` va con 301 a `/aviso-de-privacidad.html`, y `/diagnostico/` a `/sdda/diagnostico.html`.
- `/2026/11/25/diagnostico-expres/` (enlace de YouTube de diciembre) va con 301 a `/diagnostico-expres/` y conserva la
  consulta `?utm_...`.
- Cualquier ruta que no exista en el sitio nuevo (entradas del blog, `/feed/`, `/category/...`, `/wp-content/...`) va con
  **302** a `https://jatapia99-tvcaz.wordpress.com` con la misma ruta. Es temporal: cuando el contenido se migre o se
  descarte, ese bloque se cambia por un 404. **Desde el 1-ene-2027 solo va allá una lista cerrada de
  rutas; lo demás muestra `404.html`.** Instalado en la VM: `deploy/CORRECCION-404-SDDA.md`.

Caddy emite solo los certificados de `acambaro.com.mx` y `www`, en cuanto el DNS apunta a la VM (el de `sdda` ya lo
tiene si se instaló el atajo antes del corte).

---

## 3. Pasos del corte (ya ejecutados el 30-dic-2026; no repetir)

Antes de empezar, en Cloud Shell: `bash deploy/validar-corte.sh` debe terminar en «C10 CORRECTO».

### Paso 1. WordPress.com: cambiar el dominio principal (obligatorio y primero)

En WordPress.com → **Mejoras → Dominios** del sitio, marca `jatapia99-tvcaz.wordpress.com` como **dominio principal**.

> **Por qué primero:** hoy `jatapia99-tvcaz.wordpress.com` redirige a `acambaro.com.mx` (comprobado: 301). Si el DNS
> cambia antes, el sitio nuevo mandaría lo faltante a WordPress, y WordPress lo devolvería al sitio nuevo: un bucle.

Comprobación: `curl -sI https://jatapia99-tvcaz.wordpress.com/contacto/` debe dar `200`, no `301`.

### Paso 2. VM: instalar el Caddyfile (desde Cloud Shell, con `sudo`)

Desde esta Mac, sube el archivo:

```bash
scp ~/ACA-2026/acambaro-modelo/deploy/caddy/Caddyfile.produccion piloto-web:/tmp/Caddyfile
```

En la VM (`gcloud compute ssh piloto-web --zone=us-central1-a`):

```bash
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.piloto.bak
sudo install -m 644 /tmp/Caddyfile /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload caddy
```

Mientras el DNS siga apuntando a WordPress, Caddy reintentará los certificados nuevos sin afectar al piloto.

### Paso 3. DNS en WordPress.com: apuntar la raíz

En **Dominios → acambaro.com.mx → Registros DNS → Agregar registro**:

1. Tipo **A**, nombre vacío (`@`), valor `35.209.123.194`, TTL `300`. Reemplaza automáticamente los A de WordPress.
2. No agregues nada para `www`: su CNAME ya existe y sigue a la raíz.

No borres ni edites ningún otro registro.

En cuanto `dig +short acambaro.com.mx @ns1.wordpress.com` responda 35.209.123.194, reinicia Caddy en la VM con
`sudo systemctl restart caddy`. Caddy ya habrá intentado los certificados sin éxito y espacia los reintentos; al reiniciar
los pide de inmediato.

### Paso 4. Verificar (después de 5 a 30 minutos)

```bash
dig +short acambaro.com.mx @1.1.1.1
```

Debe responder solo `35.209.123.194`.

```bash
for u in https://acambaro.com.mx/ https://www.acambaro.com.mx/ https://acambaro.com.mx/sdda/ https://acambaro.com.mx/2026/11/25/diagnostico-expres/ https://piloto.acambaro.com.mx/ https://sdda.acambaro.com.mx/; do printf "%-40s " "$u"; curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" "$u"; done
```

Esperado: `200`, `301 → acambaro.com.mx`, `200`, `301 → acambaro.com.mx/diagnostico-expres/`, `200`, `301 → acambaro.com.mx/sdda/`.

También prueba que el correo sigue llegando: envía un mensaje a tu dirección `@acambaro.com.mx` desde otra cuenta.

Compara el DNS completo con la captura base; solo deben cambiar los A de la raíz: `bash deploy/dns/capturar.sh`.

### Paso 5. Después del corte

- Suma el sitio al monitoreo, en Cloud Shell: `bash deploy/monitoreo/monitoreo.sh corte`.
- ~~Cambiar la verificación del workflow~~ **Hecho (PR #53):** `.github/workflows/deploy-piloto.yml` ya prueba
  `https://acambaro.com.mx` y espera `301 https://acambaro.com.mx/sdda/` del atajo `sdda.acambaro.com.mx`. No hay que editarlo.
- En Google Search Console, sube un `sitemap.xml` del sitio nuevo cuando exista.
- Revisa la analítica con la lista «Después del corte» de `docs/analitica.md` (eventos propios y GA4). Jetpack Stats
  deja de contar en este momento.
- Cuando el contenido de WordPress se haya migrado o descartado, quita el bloque `@wordpress` (paso 5 de `sitio.caddy`) y decide
  qué hacer con el sitio de WordPress.com.

---

## 4. Vuelta atrás (15 minutos o menos)

1. En los registros DNS de WordPress.com, **borra el A de `@`** que agregaste. **No borres `www`**: ya existía.
   Vuelven solos los A de WordPress.
2. Vuelve a marcar `acambaro.com.mx` como dominio principal del sitio de WordPress.com.
3. La VM puede quedarse con el Caddyfile nuevo sin causar daño. Para dejarla como antes:
   `sudo cp /etc/caddy/Caddyfile.piloto.bak /etc/caddy/Caddyfile && sudo systemctl reload caddy`.

El TTL de la raíz es de 300 segundos, así que la vuelta atrás se propaga en minutos.
