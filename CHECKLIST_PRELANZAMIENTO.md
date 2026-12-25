# Checklist de prelanzamiento

**Corte:** 30 de diciembre de 2026, desde las 12:00 · **Go / No-Go:** 30 de diciembre de 2026, 09:30, antes del corte.
Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Marcar con fecha y quién. **A** = lo comprueba `amm.py` · **M** = manual. Criterios y umbrales: `PLAN_MIGRACION.md` §7.

## Antes del 23 de diciembre

- [x] **M** Fusionar `privacidad/bot-telegram` a `main` y comprobar que el piloto coincide con `main` (R-01: PR #17 y #18, comprobado el 10-dic)
- [ ] **M** Fusionar esta rama (`migracion/migration-manager`) a `main`
- [ ] **A** `amm.py diagnose` sin fallas
- [ ] **A** `amm.py audit` sin fallas
- [ ] **M** Lighthouse móvil en portada, `/sdda/`, `/anunciar.html`, `/blog/`, `/contacto/` y `/citas/`: LCP ≤ 2.5 s, CLS ≤ 0.1, accesibilidad ≥ 90 (R-13)
- [x] **M** Uptime check en Cloud Monitoring a `/` y `/api/salud`, con correo (R-09): 20-dic-2026, Armando (`deploy/monitoreo/LEEME.md`)
- [x] **M** Instantánea programada del disco de la VM, o copia diaria de `/var/lib/formularios` fuera de la VM (R-08): copia diaria, 20-dic-2026, Armando
- [ ] **M** Ensayo de la vuelta atrás con `ensayo.acambaro.com.mx` en 15 minutos o menos (`PLAN_ROLLBACK.md` §4)

## Antes del Go / No-Go (30 de diciembre, 09:30)

- [ ] **M** Revisión legal del aviso de privacidad (puntos de `docs/aviso-de-privacidad-revision.md`). No condiciona el corte: decisión de Armando, 23-dic-2026
- [x] **M** Decisiones D1 (razón social: persona física con actividad empresarial), D2 (domicilio fiscal de Ocoyoacac) y D5 (las fichas del DENUE enmascaradas salen con el corte): 23-dic-2026, Armando
- [ ] **M** GA4: conservación 14 meses, Google Signals apagado, medición mejorada de clics y formularios apagada, contenedor publicado
- [ ] **M** Formulario de diagnóstico y de alta enviados de verdad; correo de Resend recibido; registro de prueba borrado
- [ ] **M** Proton: catch-all desactivado; correo a `contraloria@acambaro.com.mx` rebota
- [ ] **M** 27-dic, 20:00: declarar el congelamiento de `main`
- [x] **M** Exportar el WXR (WordPress.com → Herramientas → Exportar → todo el contenido): 24-dic-2026, Armando; repetir si se edita WordPress antes del corte
- [ ] **A** `amm.py backup --ejecutar --wxr <archivo.xml>`: 0 faltantes
- [ ] **A** `amm.py backup --verificar`: integridad correcta
- [ ] **M** Copiar la carpeta del respaldo fuera de la Mac (disco externo o Drive privado)
- [ ] **A** `amm.py extract` y `amm.py transform` sin fallas
- [ ] **A** `amm.py validate`: 0 diferencias
- [x] **M** TTL del A de `@` en 300 s (al menos 24 h antes): ya estaba en 300, leído el 20-dic-2026
- [ ] **A** `amm.py prelaunch --con-qa`: CRITERIO AUTOMÁTICO GO
- [ ] **A** `amm.py rollback`: WordPress.com en línea, respaldo íntegro
- [ ] **A** `amm.py report` guardado con la decisión
- [ ] **M** **Go / No-Go firmado** (fecha, hora, quién)

## 30 de diciembre (corte, `deploy/CORTE-PRODUCCION.md`)

- [ ] **M** Paso 1: `jatapia99-tvcaz.wordpress.com` como dominio principal en WordPress.com
- [ ] **A** `amm.py prelaunch` ya no avisa del paso 1 (`/contacto/` del subdominio responde 200)
- [ ] **M** Paso 2: `Caddyfile.produccion` instalado, `caddy validate` correcto, `Caddyfile.piloto.bak` creado
- [ ] **M** Paso 3: A de `@` → 35.209.123.194 (TTL 300); `www` no se toca
- [ ] **A** `amm.py prelaunch --fase despues --con-qa`: GO
- [ ] **A** `amm.py validate --base https://acambaro.com.mx`: 0 diferencias
- [ ] **M** Correo de prueba a una dirección `@acambaro.com.mx` recibido
- [ ] **M** Paso 5: workflow «Verificar» apuntando a producción y `sdda` esperando `301 https://acambaro.com.mx/sdda/` (R-15)
- [ ] **M** Search Console y Bing: sitemap enviado
- [ ] **M** GA4 en tiempo real muestra la visita tras aceptar el aviso

## Del 2 al 15 de enero

- [ ] **A** `amm.py prelaunch --fase despues` diario
- [ ] **M** `scripts/estadisticas-visitas.sh 1`: revisar 404 y redirecciones
- [ ] **M** Cobertura en Search Console sin errores nuevos
- [ ] **M** Lighthouse móvil en producción
- [x] **M** Actualizar `deploy/ESTADO.md` (R-19) · 20-dic-2026
