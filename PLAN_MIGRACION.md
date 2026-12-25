# Plan de migración y lanzamiento

**Fecha:** 10 de diciembre de 2026. **Corte previsto:** 30 de diciembre de 2026, desde las 12:00 (centro de México). **Go / No-Go:** 30 de diciembre de 2026, 09:30, antes del corte. **Fecha alterna:** 8 de enero de 2027.
Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Este plan ordena lo que ya existe; no lo sustituye. Pasos técnicos del corte: `deploy/CORTE-PRODUCCION.md`.
Calendario de la auditoría anterior: `docs/auditoria-lanzamiento.md`. Herramienta: `ACAMBARO_MIGRATION_MANAGER/`.

## 1. Qué se migra

Solo el **dominio**: el registro A de `acambaro.com.mx` pasa de WordPress.com a la VM. El sitio nuevo ya está
en la VM; los formularios ya funcionan. No se trasladan datos de negocios (nunca estuvieron en WordPress) ni
entradas del blog (decisión D3). Detalle por elemento: `MAPA_MIGRACION_WORDPRESS.md`.

## 2. Arquitectura antes y después

| | Antes (hoy) | Después del corte |
| :--- | :--- | :--- |
| `acambaro.com.mx` | WordPress.com (192.0.78.24/25) | VM, Caddy (35.209.123.194) |
| `www.acambaro.com.mx` | Comodín a WordPress | 301 a `acambaro.com.mx` |
| `piloto.acambaro.com.mx` | VM, con `noindex` | Igual |
| `sdda.acambaro.com.mx` | 302 a `piloto…/sdda/` | 301 a `acambaro.com.mx/sdda/` |
| Entradas viejas, `/feed/`, `/wp-content/` | WordPress.com | 302 a `jatapia99-tvcaz.wordpress.com` |
| Correo (MX, SPF, DKIM, DMARC) | Proton | Sin cambio |

## 3. Fases

| Fase | Fechas | Qué | Quién | Herramienta |
| :--- | :--- | :--- | :--- | :--- |
| 0. Alinear | 10–13 dic | Fusionar esta rama a `main` (R-01 ya cerrado: PR #17 y #18 fusionados el 8 y 9-dic) | Tú (revisión) / Claude | PR |
| 1. Preparar | 14–23 dic | Lighthouse y accesibilidad, monitoreo de disponibilidad, respaldo fuera de la VM | Claude / Tú | `amm.py audit`, `prelaunch` |
| 2. Ensayar | 23 dic (tarde) | Ensayo de la vuelta atrás con `sdda` (`PLAN_ROLLBACK.md` §4) | Tú + Claude | `amm.py rollback` |
| 3. Decidir | antes del 30 dic | Revisión legal; D1, D2, D5; GA4 | Tú | — |
| 4. Congelar y respaldar | 27 dic, 20:00 | Congelamiento de `main`; WXR y respaldo verificado (hechos el 24 dic; repetir si se edita WordPress antes del corte); TTL 300 s | Tú (exportar) / Claude (verificar) | `amm.py backup --ejecutar --wxr` |
| 5. Go / No-Go | 30 dic, 09:30 | `CHECKLIST_PRELANZAMIENTO.md` completa | Tú | `amm.py prelaunch --con-qa`, `report` |
| 6. Corte | 30 dic, desde las 12:00 | `deploy/CORTE-PRODUCCION.md`, pasos 1 a 5 | Tú | `amm.py prelaunch --fase despues` |
| 7. Seguimiento | 30 dic – 15 ene | 404, redirecciones, correo, Search Console, GA4 | Tú / Claude | `amm.py validate --base https://acambaro.com.mx` |
| 8. Retiro de WordPress | después del 31 ene | Decidir cada entrada; quitar la regla 5; `/feed/` → `/blog/feed.xml` | Tú | `MAPA_MIGRACION_WORDPRESS.md` §6 |

Las fichas del DENUE, enmascaradas, **sí salen con este corte**, aunque el aviso de privacidad definitivo no esté
liberado (decisión de Armando, 23-dic-2026). Ya están instaladas en la VM (`deploy/directorio/INSTALAR.md`). La
revisión legal del aviso sigue pendiente y se hace en paralelo.

## 4. Antes del lanzamiento

- **Congelamiento:** desde el 27-dic a las 20:00 solo entran a `main` correcciones aprobadas para el corte.
- **Respaldo completo:** WXR exportado en WordPress.com (Herramientas → Exportar), luego
  `amm.py backup --ejecutar --wxr <archivo>` y `amm.py backup --verificar`. Copiar la carpeta a un segundo lugar
  (disco externo o Drive). En la VM: `Caddyfile.piloto.bak` lo crea el paso 2 del corte.
- **Integridad:** `amm.py extract` (se niega si el respaldo está alterado) y `amm.py validate`.
- **Aceptación:** formulario de diagnóstico y de alta enviados de verdad, con llegada del correo.
- **Seguridad:** `amm.py audit` y `prelaunch` sin fallas.
- **Prueba de recuperación:** ensayo de la vuelta atrás (`PLAN_ROLLBACK.md` §4).

## 5. Durante el lanzamiento

- **Ventana (decidida el 18-dic-2026):** 30-dic-2026, desde las 12:00 (centro de México), con la persona responsable disponible.
- **Sincronización final:** no hay base que sincronizar; confirmar que `main` es lo publicado (`git log -1` y el
  último despliegue de Actions).
- **Migraciones:** ninguna de datos. Se instala `Caddyfile.produccion`.
- **Dominio:** paso 1 (WordPress.com, dominio principal) → paso 2 (Caddyfile) → paso 3 (DNS) → paso 4 (verificar).
- **Activación:** Caddy emite los certificados solo; GA4 empieza a medir con el consentimiento.
- **Pruebas funcionales:** `amm.py prelaunch --fase despues --con-qa` y `amm.py validate --base https://acambaro.com.mx`.

## 6. Después del lanzamiento

- **Monitoreo:** cada hora las primeras 6 h, `amm.py prelaunch --fase despues`; luego diario hasta el 15-ene.
- **Errores:** `scripts/estadisticas-visitas.sh 1` (404 y redirecciones), `journalctl -u formularios`.
- **Formularios:** un envío real el día 1 y revisar la llegada en Resend.
- **SEO:** enviar el sitemap en Search Console y Bing; revisar cobertura y resultados enriquecidos.
- **Rendimiento:** Lighthouse móvil a la semana.
- **Registros:** `scripts/estadisticas-eventos.sh 7` y GA4 en tiempo real.

## 7. Criterios Go / No-Go (30 de diciembre, 09:30)

**GO solo si se cumplen todos.** Un solo NO-GO pospone el corte; la fecha alternativa propuesta es el 8 de enero de 2027.

| # | Criterio | Cómo se mide | Umbral |
| :-: | :--- | :--- | :--- |
| 1 | Pruebas automáticas | `amm.py prelaunch --con-qa` | 0 fallas |
| 2 | Pruebas unitarias | las dos suites | 0 fallas |
| 3 | Respaldo | `amm.py backup --verificar` del respaldo con WXR | Íntegro, 0 faltantes, copia fuera de la Mac |
| 4 | Mapa de URLs | `amm.py validate` contra el piloto | 0 diferencias |
| 5 | Vuelta atrás | Ensayo registrado | Hecho en 15 min o menos |
| 6 | `main` = piloto | R-01 cerrado | Sí |
| 7 | Datos | `amm.py audit` | 0 fichas ficticias, 0 secretos |
| 8 | Legal | D1, D2 (confirmadas por Armando el 23-dic-2026). La revisión del aviso no condiciona el corte (decisión de Armando, 23-dic-2026) | Firmada |
| 9 | Formularios | Envío real de punta a punta | Correo recibido |
| 10 | Seguridad | `audit` + encabezados | 0 hallazgos altos sin aceptar por escrito |

## 8. Riesgos que quedan

R-02 (entradas en otro dominio, aceptado por D3), R-08 (respaldo fuera de la VM), R-09 (monitoreo), R-13
(rendimiento sin medir), R-16 (un solo servidor). Ver `AUDITORIA_TECNICA.md`.
