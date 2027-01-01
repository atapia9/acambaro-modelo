# Subdominio `sdda.acambaro.com.mx` (atajo, modelo B)

**Preparado:** 1 de diciembre de 2026. **Estado:** **activo desde el 2 de diciembre de 2026** (DNS, Caddy del piloto,
certificado, comprobación del workflow y prueba del formulario hechos). Desde el corte responde **301** a
`acambaro.com.mx/sdda/` (comprobado el 1 de enero de 2027: conserva la ruta y la consulta).
Esta carpeta (`deploy/`) no se publica en el sitio.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

---

## 0. Qué es y qué no es

`sdda.acambaro.com.mx` es un **atajo** para tarjetas, QR y anuncios. No sirve páginas: redirige a la página de SDDA
y conserva la ruta y la consulta (los `?utm_...` llegan intactos y los registra `assets/js/analitica.js`).

| Periodo | `sdda.acambaro.com.mx/servicios.html` lleva a | Código | Archivo |
| :--- | :--- | :--- | :--- |
| Hasta el corte | `https://piloto.acambaro.com.mx/sdda/servicios.html` | 302 | `deploy/caddy/Caddyfile.piloto` |
| Desde el corte (30-dic-2026) | `https://acambaro.com.mx/sdda/servicios.html` | 301 | `deploy/caddy/Caddyfile.produccion` |

- La decisión P1 (`DECISION-P1.md`) **no cambia**: la URL canónica de SDDA sigue siendo `acambaro.com.mx/sdda/`.
- Antes del corte va al piloto porque `acambaro.com.mx/sdda/` todavía es WordPress y daría 404.
- Es 302 antes del corte porque el destino cambiará; un 301 se queda guardado en los navegadores.
- No hace falta `noindex`: una redirección no tiene contenido que indexar. El piloto ya lleva `noindex`.
- No cambian la CSP, el receptor de formularios ni GA4: la persona termina navegando en el piloto (o en la raíz).
- Si alguien escribe `sdda.acambaro.com.mx/sdda/...`, va a `/sdda/...` (no a `/sdda/sdda/...`).

**Situación actual (comprobado el 1-dic-2026):** `sdda.acambaro.com.mx` ya resuelve por el comodín `*` hacia
WordPress, que no tiene certificado para ese nombre: quien lo escribe hoy ve un error de seguridad. El registro A de
abajo corrige eso.

**Sugerencia para los QR:** imprime la dirección con campaña, por ejemplo
`https://sdda.acambaro.com.mx/?utm_source=tarjeta&utm_medium=impreso&utm_campaign=sdda-2027`, para distinguir en
`scripts/estadisticas-eventos.sh` cuántas visitas llegan por tarjeta.

---

## 1. DNS en WordPress.com (lo haces tú)

En **Dominios → acambaro.com.mx → Registros DNS → Agregar registro**:

| Tipo | Nombre | Valor | TTL |
| :--- | :--- | :--- | :--- |
| **A** | `sdda` | `35.209.123.194` | `300` |

Es el **único** registro que hay que tocar. MX, SPF, DKIM y DMARC de Proton, `resend._domainkey`, `send`, `rsend`,
las verificaciones de Google, Bing y OpenAI, el comodín `*` y el A de `piloto` **se quedan igual**. El registro
explícito `sdda` tiene prioridad sobre el comodín, así que no hay que borrar este.

Después del corte el comodín también apuntará a la VM; el registro `sdda` sigue siendo correcto y conviene dejarlo
(no depende de que el comodín siga existiendo).

Comprobación (de 5 a 30 minutos después):

```bash
dig +short sdda.acambaro.com.mx @1.1.1.1
```

Debe responder **solo** `35.209.123.194` (hoy responde `acambaro.com.mx.` y las IP de WordPress).

---

## 2. VM: instalar el Caddyfile del piloto

Primero el DNS, después Caddy: así Caddy pide el certificado cuando el nombre ya apunta a la VM.

Desde esta Mac:

```bash
scp ~/ACA-2026/acambaro-modelo/deploy/caddy/Caddyfile.piloto piloto-web:/tmp/Caddyfile
```

En la VM (`gcloud compute ssh piloto-web --zone=us-central1-a`):

```bash
diff /etc/caddy/Caddyfile /tmp/Caddyfile
```

La única diferencia debe ser el bloque nuevo `sdda.acambaro.com.mx`. Si aparece algo más, la VM tiene cambios que el
repositorio no tiene: detente y revísalo antes de seguir.

```bash
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.antes-sdda.bak
sudo install -m 644 /tmp/Caddyfile /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload caddy
```

Si `caddy validate` marca error, no recargues: restaura con el paso 5.

Certificado emitido (debe aparecer «certificate obtained successfully» para `sdda.acambaro.com.mx`):

```bash
sudo journalctl -u caddy --since "10 min ago" --no-pager | grep -i sdda
```

**No pude validar la sintaxis en local** (no hay Caddy en la Mac). Las directivas usadas son las documentadas en
[`redir`](https://caddyserver.com/docs/caddyfile/directives/redir),
[`route`](https://caddyserver.com/docs/caddyfile/directives/route),
[`header`](https://caddyserver.com/docs/caddyfile/directives/header),
[matchers con nombre](https://caddyserver.com/docs/caddyfile/matchers#named-matchers) y el marcador
[`{uri}`](https://caddyserver.com/docs/caddyfile/concepts#placeholders); `caddy validate` en la VM es la prueba que
vale.

---

## 3. Verificaciones

```bash
for u in https://sdda.acambaro.com.mx/ https://sdda.acambaro.com.mx/servicios.html "https://sdda.acambaro.com.mx/?utm_source=prueba" https://sdda.acambaro.com.mx/sdda/diagnostico.html http://sdda.acambaro.com.mx/; do printf "%-55s " "$u"; curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" "$u"; done
```

Esperado desde el corte:

| Pide | Código | Destino |
| :--- | :--- | :--- |
| `/` | 301 | `https://acambaro.com.mx/sdda/` |
| `/servicios.html` | 301 | `https://acambaro.com.mx/sdda/servicios.html` |
| `/?utm_source=prueba` | 301 | `https://acambaro.com.mx/sdda/?utm_source=prueba` |
| `/sdda/diagnostico.html` | 301 | `https://acambaro.com.mx/sdda/diagnostico.html` |
| `http://…/` | 308 | `https://sdda.acambaro.com.mx/` (Caddy fuerza HTTPS) |

Encabezados y certificado:

```bash
curl -sI https://sdda.acambaro.com.mx/ | grep -i -E '^(HTTP|location|strict-transport|server)'
```

```bash
echo | openssl s_client -connect sdda.acambaro.com.mx:443 -servername sdda.acambaro.com.mx 2>/dev/null | openssl x509 -noout -subject -issuer -dates
```

Debe haber `strict-transport-security`, **no** debe haber `server`, y el certificado debe ser de Let's Encrypt (o
ZeroSSL) para `sdda.acambaro.com.mx`, vigente.

Que el piloto y la raíz no cambiaron:

```bash
for u in https://piloto.acambaro.com.mx/ https://piloto.acambaro.com.mx/sdda/ https://acambaro.com.mx/; do printf "%-45s " "$u"; curl -s -o /dev/null -w "%{http_code}\n" "$u"; done
```

Esperado: `200`, `200`, `200` (la raíz es el sitio nuevo desde el corte).

**Prueba del diagnóstico y del receptor:** en el celular abre `https://sdda.acambaro.com.mx/diagnostico.html` y confirma
que llegas a `/diagnostico-expres/` (el formulario es de Google). Para probar el receptor y el aviso de Resend, envía en
`piloto.acambaro.com.mx/anunciar.html` un registro con la palabra «PRUEBA», confirma que llega el correo y bórralo.

---

## 4. El workflow vigila el atajo

**Hecho el 1-dic-2026**, ya con el DNS apuntando a la VM y el certificado emitido: el paso «Verificar» de
`.github/workflows/deploy-piloto.yml` comprueba en cada despliegue que el atajo responde así:

```bash
loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --retry 3 https://sdda.acambaro.com.mx/)
echo "sdda -> $loc"; [ "$loc" = "301 https://acambaro.com.mx/sdda/" ]
```

El valor esperado cambió de 302 (piloto) a 301 con el corte del 30-dic-2026.

---

## 5. Vuelta atrás (15 minutos o menos)

Cualquiera de las dos basta:

1. **Caddy** (deja el DNS como está): en la VM,
   `sudo cp /etc/caddy/Caddyfile.antes-sdda.bak /etc/caddy/Caddyfile && sudo systemctl reload caddy`.
   El subdominio deja de responder (error de TLS, igual que hoy); el piloto no se toca.
2. **DNS:** borra el registro A `sdda`. Con TTL de 300 segundos, en minutos vuelve a resolver por el comodín hacia
   WordPress (el estado de hoy).

Con cualquiera de las dos, quita también las tres líneas del atajo en el paso «Verificar» de
`.github/workflows/deploy-piloto.yml` (§4); si no, el siguiente despliegue se marca como fallido.

---

## 6. El día del corte (30-dic-2026)

- No hay pasos extra: `deploy/caddy/Caddyfile.produccion` ya trae el bloque del subdominio con **301** a
  `https://acambaro.com.mx/sdda/{ruta}`. Se activa al instalar ese Caddyfile (paso 2 de `deploy/CORTE-PRODUCCION.md`).
- El 301 lleva `Cache-Control: max-age=86400` para que los navegadores no lo guarden para siempre: si algún día
  se elige el subdominio como URL principal, nadie queda atrapado en un bucle por una redirección vieja.
- Comprueba: `curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" https://sdda.acambaro.com.mx/` debe dar
  `301 https://acambaro.com.mx/sdda/`.
- **No hace falta quitar `noindex`** (el atajo nunca lo tuvo) **ni dar de alta el subdominio en Search Console**: no
  tiene páginas propias. Lo que se envía a Search Console es el `sitemap.xml` de `acambaro.com.mx`, que ya incluye
  `/sdda/`.

## 7. Si algún día se elige el modelo A (subdominio como URL principal)

Requiere un ADR nuevo que reemplace la decisión P1 y cambios en Caddy, `scripts/seo-cabeceras.py`, `sitemap.xml`,
`robots.txt`, `llms.txt`, `assets/js/analitica.js` (dominios de GA4, borrado de cookies, host en los eventos) y
`FORM_ORIGINS` del receptor. Riesgos conocidos:

- **Bucle de redirección** si la regla `/sdda/* → subdominio` se pone en el bloque común `sitio.caddy` (el
  subdominio reescribe a `/sdda/...` y se redirigiría a sí mismo). También `/diagnostico` (`sitio.caddy`, paso 4).
- El subdominio tendría que servir `/assets/`, `/data/` y `/api/` sin reescribir, y no mandar lo faltante a
  WordPress (`sitio.caddy`, paso 5).
- Las páginas de `sdda/` usan enlaces relativos al portal (`../`, `../aviso-de-privacidad.html`,
  `../diagnostico-expres/`): tendrían que ser absolutos.
- Analítica: el consentimiento de GA4 se guarda por origen (el aviso saldría dos veces), `borrarCookiesGA` no borra
  las cookies de `.acambaro.com.mx` desde el subdominio, y los eventos propios no distinguen el host.
- Por el 301 del corte: con el `Cache-Control` de un día, espera al menos 24 horas entre quitar el atajo y poner la
  redirección inversa.
