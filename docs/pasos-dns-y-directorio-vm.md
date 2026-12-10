# Pasos pendientes del piloto: DNS de correo y directorio en la VM

Estado al 6 de diciembre de 2026 (actualizado la noche del 6 al 7), después de fusionar el PR 4 (`PROD` en `main`)
y correr `scripts/qa-lanzamiento.sh` contra `https://piloto.acambaro.com.mx`.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

La sección A (DNS) **ya se ejecutó** el 6 de diciembre de 2026; queda registrada abajo, con los valores
anteriores para volver atrás. La sección B (VM) sigue pendiente: la VM la cambia una persona.

| Qué | Origen | Dónde se hace |
|---|---|---|
| A. SPF aún autoriza a `bluetie.com` | `FALLA` de `qa-lanzamiento.sh` | **Hecho** (6-dic-2026) |
| A. DMARC sin `rua` | `FALLA` de `qa-lanzamiento.sh` | **Hecho** (6-dic-2026) |
| A. `www` sin registro (el comodín `*` se apuntaba a sí mismo) | Aviso del panel de WordPress.com | **Hecho** (6-dic-2026) |
| A. CNAME suelto `ghs.googlehosted.com` | Revisión de la zona | **Hecho**: borrado (6-dic-2026) |
| B. `/datos/*` responde 302 a WordPress | Comprobación extra posterior al QA | VM de GCP (Caddy y directorio) |

---

## A. DNS: SPF y DMARC (hecho)

### Lo que se hizo (6 de diciembre de 2026)

El DNS del dominio lo sirve WordPress.com (`ns1/2/3.wordpress.com`). Los cambios se hicieron desde el conector de
WordPress.com de Claude, con la confirmación de Armando, y se comprobaron con `dig` y con `scripts/qa-lanzamiento.sh`
(0 fallas).

| Registro | Antes | Después |
|---|---|---|
| TXT `acambaro.com.mx` (SPF) | `v=spf1 include:_spf.protonmail.ch include:spf.bluetie.com ~all` | `v=spf1 include:_spf.protonmail.ch ~all` |
| TXT `_dmarc` | `v=DMARC1; p=quarantine` | `v=DMARC1; p=quarantine; rua=mailto:privacidad@acambaro.com.mx` |
| CNAME `www` | no existía | `acambaro.com.mx.` (TTL 3600) |
| CNAME `ghs.googlehosted.com` | `wordpress.com.` (TTL 3600) | borrado |

- **`www`:** el comodín `*` apunta a `www.acambaro.com.mx.` y `www` no tenía registro, así que se apuntaban en círculo y
  `www` daba SERVFAIL. El CNAME explícito es el mismo que restaura «Restaurar registro CNAME por defecto» en el panel
  y el que recomienda `deploy/CORTE-PRODUCCION.md`. Tras el cambio, `https://www.acambaro.com.mx` termina en
  `https://acambaro.com.mx/` (200).
- **`ghs.googlehosted.com`:** era un CNAME mal capturado (el destino de Google Sites/Blogger escrito en el campo
  «nombre»). Creaba `ghs.googlehosted.com.acambaro.com.mx`, que nada usaba ni el repositorio referencia.
- **Vuelta atrás:** para deshacer, vuelve a poner los valores de la columna «Antes».

**Verificaciones manuales (6-dic-2026, desde Gmail):**

- `contraloria@acambaro.com.mx`: **rebotó**, como se esperaba (sin catch-all). Respuesta de `mail.protonmail.ch`:
  `550 5.1.1 Recipient address rejected: Address does not exist`.
- `privacidad@acambaro.com.mx`: **sin rebote**; Proton aceptó el mensaje, así que el buzón existe y recibirá los reportes
  DMARC. Es una deducción por la ausencia de rebote: conviene ver que el mensaje de prueba esté en el buzón.

- Correo desde `ceo@acambaro.com.mx` a mail-tester.com (7-dic-2026, 02:41 UTC): **10/10**, con los tres controles en `PASS`.
  - SPF: `PASS` (IP 185.70.43.18, de Proton).
  - DKIM: `PASS`, clave de 2048 bits, selector `protonmail2`, `header.d=acambaro.com.mx`.
  - DMARC: `PASS` (`p=quarantine`).

  Una prueba anterior, de `ceo@` a un Gmail que se reenvía a Proton, no sirvió: el correo quedó dentro de Proton (salto
  interno, cifrado de extremo a extremo) y Gmail no lo evaluó. Para estas pruebas conviene un destino externo que no
  se reenvíe a Proton.

**Con esto, la sección A queda cerrada.** No hay verificaciones pendientes del DNS de correo.

### Procedimiento original (referencia)

Registros al momento de la revisión (consulta con `dig`):

```
acambaro.com.mx        TXT  "v=spf1 include:_spf.protonmail.ch include:spf.bluetie.com ~all"
_dmarc.acambaro.com.mx TXT  "v=DMARC1; p=quarantine"
```

### Antes de empezar

- Confirma que nada envía correo del dominio por BlueTie (punto ya previsto en `docs/auditoria-lanzamiento.md`).
  Si algo sigue enviando por ahí, esos correos fallarían el SPF y, con `p=quarantine`, irían a spam.
- Los envíos de los formularios (Resend) usan sus propios registros (`resend._domainkey`, `send`, `rsend`;
  ver `deploy/SUBDOMINIO-SDDA.md`). No se tocan.

### Pasos

1. **Respaldo.** Copia los dos valores actuales (los de arriba) a un archivo.
2. **SPF.** Edita el TXT de `acambaro.com.mx` que empieza con `v=spf1`. Debe quedar un solo registro SPF
   (dos registros invalidan ambos):

   ```
   v=spf1 include:_spf.protonmail.ch ~all
   ```

3. **DMARC.** Edita el TXT de `_dmarc` y agrega `rua` con un buzón que exista (`privacidad@` o `ceo@`):

   ```
   v=DMARC1; p=quarantine; rua=mailto:privacidad@acambaro.com.mx
   ```

   Llegarán reportes XML diarios; conviene filtrarlos a una carpeta.
4. **Verificar** (puede tardar según el TTL):

   ```bash
   dig +short TXT acambaro.com.mx | grep spf
   dig +short TXT _dmarc.acambaro.com.mx
   ```

5. **Prueba de correo.** Envía un mensaje desde `ceo@` a una cuenta de Gmail y, en «Mostrar original»,
   comprueba que SPF y DKIM digan `PASS`.
6. **Vuelta atrás.** Restaura los valores respaldados en el paso 1.

No se tocan MX, DKIM de Proton ni `resend._domainkey`.

Después, vuelve a correr `scripts/qa-lanzamiento.sh`: las dos fallas de la batería «Correo del dominio (DNS)»
deben pasar a `OK` (así pasó el 6-dic-2026). La verificación manual de `contraloria@` sigue pendiente.

---

## B. `/datos/*` redirige a WordPress (302)

### Qué se observó

```
GET https://piloto.acambaro.com.mx/datos/directorio.json  ->  302
Location: https://jatapia99-tvcaz.wordpress.com/datos/directorio.json
```

Cualquier otra ruta `/datos/*` hace lo mismo. Causa probable (no se pudo verificar desde fuera de la VM):
el Caddyfile instalado en la VM es anterior a `PROD`, y su regla de respaldo manda lo desconocido a WordPress.
`deploy/caddy/sitio.caddy` del repositorio ya define `/datos/*`; falta instalarlo.

Tampoco basta instalar solo `sitio.caddy`. `/datos/*` sirve archivos que genera `publicar.py` desde la base del
directorio (`/var/lib/directorio-publico/actual`), y `/api/ficha` necesita el `formularios.py` nuevo.
Por eso el procedimiento completo es `deploy/directorio/INSTALAR.md`.

Mientras `/datos/directorio.json` no exista, el sitio sigue con `data/directorio.json` (hoy vacío), sin negocios
ni anunciantes ficticios. No hay exposición de datos.

### Orden resumido

Los comandos exactos están en `deploy/directorio/INSTALAR.md`; aquí solo el orden y los puntos de control.

1. **Antes de empezar.** Reúne el token del INEGI (personal; solo se escribe en el paso 5). Verifica en la VM
   `python3 --version` (3.8 o más nueva) y la versión de SQLite. Confirma la clave municipal de Acámbaro
   (se cree `002`; **POR VERIFICAR** en el Marco Geoestadístico del INEGI) y la edición vigente del DENUE.
2. **Pasos 1 y 2.** Sube los archivos desde la Mac y haz respaldo en la VM (`Caddyfile.antes-prod`,
   `sitio.caddy.antes-prod`).
3. **Pasos 3 y 4.** Crea el usuario fijo `formularios`, migra los datos existentes y arranca el receptor nuevo.
4. **Pasos 5 a 7.** Configura `/etc/denue.env` (dueño root, permisos 600), corre el simulacro y la primera
   corrida real **sin publicar**.
5. **Paso 8: Caddy.** Instala `sitio.caddy`, corre `caddy validate` y recarga Caddy. Punto de control:

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' https://piloto.acambaro.com.mx/datos/directorio.json
   ```

   Debe dar **404** (la carpeta aún está vacía), ya no 302.
6. **Paso 9: publicar.** Solo cuando `aviso-de-privacidad.html` con el texto del directorio salga al mismo tiempo.
   Este paso hace visible el directorio.
7. **Paso 10.** Activa el temporizador (20 de mayo y 20 de noviembre, 4:00).

### Vuelta atrás

Procedimiento completo, tomado de la sección «Vuelta atrás» de `deploy/directorio/INSTALAR.md`
(deshace los pasos 3 a 10: temporizador, receptor y Caddy; requiere los respaldos del paso 2):

```bash
sudo systemctl disable --now denue-sync.timer
sudo systemctl stop formularios
sudo cp ~/formularios.service.antes-prod /etc/systemd/system/formularios.service
sudo cp ~/sitio.caddy.antes-prod /etc/caddy/sitio.caddy
sudo systemctl daemon-reload
sudo systemctl reload caddy
sudo systemctl start formularios
```

Notas:

- La última línea (`start formularios`) no está en el bloque de la guía, pero la guía da por hecho que el receptor
  se vuelve a arrancar (su aviso habla de que `systemctl start formularios` puede fallar).
- El receptor vuelve a `DynamicUser=yes`. **POR VERIFICAR** si systemd vuelve a mover sola la carpeta a
  `/var/lib/private/formularios`; si `start formularios` falla, la guía indica restaurar desde
  `~/formularios-antes-prod.tar.gz`.
- La base del directorio y `/var/lib/directorio-publico` se quedan donde están y sin uso. Sin la regla de Caddy,
  `/datos/*` ya no se sirve.
- Si solo hay que deshacer Caddy (por ejemplo, tras el paso 8 y antes de publicar), bastan las dos líneas
  `sudo cp ~/sitio.caddy.antes-prod /etc/caddy/sitio.caddy` y `sudo systemctl reload caddy`. Después del paso 10
  usa el procedimiento completo de arriba.

### Bloqueantes antes del paso 9 (publicar)

- Revisión legal del aviso de privacidad: el texto sigue marcado «pendiente de revisión legal».
- Issue [ficha-google-acambaro#1](https://github.com/atapia9/ficha-google-acambaro/issues/1): el asistente
  muestra el registro completo del DENUE a quien abre el enlace, sin validar al titular. Revisión de Codex del PR 4,
  P1, `assets/js/directorio.js`, botón «Solicitar mi ficha en Google Maps». **Mitigado:** `publicar.py` ya no
  manda `denue_id` (`FICHA_GOOGLE_HABILITADA = False`), así que el botón no aparece en ninguna ficha y esto deja
  de bloquear la publicación. Encender la bandera solo cuando se cierre el issue.
- Clave municipal y edición del DENUE confirmadas.

Los pasos 1 a 8 no publican nada y se pueden hacer antes.

---

## Qué no se pudo verificar

- La causa exacta del 302 (qué Caddyfile corre hoy en la VM): no se entró a la VM.
- `caddy validate` sobre el `sitio.caddy` nuevo: no se corrió fuera de la VM.
- Si algo seguía enviando correo del dominio por BlueTie al quitarlo del SPF (6-dic-2026). El DNS se administra en
  WordPress.com: eso ya se verificó y se usó en la sección A.
- El comportamiento de `/api/ficha` en el piloto (`/api/salud` responde 200, pero eso no lo demuestra).
