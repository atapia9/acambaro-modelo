# Auditoría técnica: acambaro.com.mx

**Fecha:** 10 de diciembre de 2026 · **Alcance:** todo el repositorio (`main` en `db5ec56`), el piloto, la VM
vista desde fuera y el WordPress.com actual por su API pública. Complementa (no sustituye) la auditoría del
2-dic-2026 (`docs/auditoria-lanzamiento.md`). Pruebas: `REPORTE_QA.md`. Inventario: `INVENTARIO_TECNICO.md`.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## Resumen

No se encontraron vulnerabilidades críticas. Quedan **6 riesgos altos** abiertos (R-01 se cerró el 10-dic: era
una copia local desactualizada); ninguno es un fallo de código; son de operación (respaldo, vuelta atrás, paso 1 del corte) y de cumplimiento (aviso,
DENUE). Se corrigieron 4 hallazgos de bajo riesgo en esta rama (ver `CHANGELOG.md`).

## A. Arquitectura

- **Coherente y pequeña.** Sitio estático + un receptor de formularios + (pendiente) la base del directorio,
  todo en una VM detrás de Caddy. Cada pieza tiene su guía de instalación y vuelta atrás.
- **Separación de responsabilidades:** contenido en `data/*.json` y generadores; lógica de cliente en
  `assets/js/` con `util.js` compartido; servidor solo en `deploy/`. La lista blanca de despliegue impide
  publicar documentos internos.
- **Acoplamiento:** el sitio depende de `/api/*` y `/datos/*` del mismo dominio y degrada bien si no existen
  (`Util.traerDirectorio` vuelve a `data/directorio.json`).
- **Escalabilidad:** suficiente para un directorio municipal (miles de fichas, JSON estáticos). El límite real
  es operativo: **un solo servidor sin réplica ni monitoreo** (R-08, R-09).
- **Manejo de errores:** el cliente muestra mensajes en lugar de romperse; el receptor registra y responde
  códigos claros; `denue_sync.py` valida antes de tocar fichas y trabaja en una transacción.

## B. Frontend

- Navegación: ningún enlace interno roto en las 20 páginas (`amm.py audit`). Página 404 propia.
- Responsivo y móvil: hay verificación en 380×740 (`docs/verificacion-fold.md`); **Lighthouse móvil y WCAG
  no se han medido** (R-13).
- Accesibilidad: datos enmascarados con texto para lector de pantalla; modo claro y oscuro con contraste
  revisado en campos (3:1). Sin auditoría formal.
- Formularios: validación en cliente y en servidor (JSON exacto, campo trampa).
- XSS: el DOM se construye con `Util.el` y `textContent`; los `innerHTML` que hay solo vacían contenedores o
  ponen texto fijo (`espacios.js:148`, `:186`).

## C. Backend (receptor)

- Rutas cerradas: Caddy solo deja pasar POST a cuatro rutas y GET a `/api/salud`; el resto da 404 o 405.
- `Origin` obligatorio (protege contra CSRF), cuerpo de 16 KB (Caddy: 32 KB), límites por IP y por día.
- Sin sesiones ni cuentas. Contraseña de ficha verificada contra huella, con tope de 5 fallos al día.
- Retención automática: 365 días los formularios, 91 los eventos, 12 meses las solicitudes de ficha.

## D. Base de datos (directorio)

- `esquema.sql`: restricciones `CHECK` sobre estados, SCIAN, JSON, token y WhatsApp; 10 casos inválidos
  probados.
- Consultas parametrizadas. Los nombres de columna que se arman con `%` salen de listas fijas en el código
  (`denue_sync.py:308`, `:335`; `publicar.py:251`), no de datos externos.
- Duplicados: la clave es el CLEE del DENUE.
- **Respaldo y recuperación:** `denue_sync.py` respalda antes de sincronizar, pero en la misma VM. No hay copia
  fuera de ella (R-08).

## E. Seguridad (OWASP Top 10, 2021)

| Categoría | Evidencia | Resultado |
| :--- | :--- | :--- |
| A01 Control de acceso | No hay panel ni cuentas; Caddy bloquea `.md .sh .py .env .bak .yml .jsonl` y archivos ocultos; `/datos` solo lectura | Bien |
| A02 Fallas criptográficas | HSTS 1 año, TLS de Let's Encrypt (77 y 81 días de vigencia hoy) | Bien |
| A03 Inyección | SQL parametrizado; DOM con `textContent`; sin `eval` | Bien |
| A04 Diseño inseguro | Publicación del DENUE sin solicitud del dueño (decisión D1) | **Riesgo legal (R-07)** |
| A05 Configuración | CSP estricta sin `unsafe-inline`; `X-Frame-Options DENY`; `-Server`; admin de Caddy solo en localhost | Bien |
| A06 Componentes vulnerables | Sin dependencias de terceros. Python 3.8 local ya sin soporte; versión de la VM POR VERIFICAR | R-21 |
| A07 Autenticación | No aplica (sin cuentas); despliegue con llave SSH y llave de servidor fija | Bien |
| A08 Integridad | Acciones de GitHub fijadas por SHA; `persist-credentials: false` | Bien |
| A09 Registro y monitoreo | Registro de accesos con IP recortada; **sin alertas de caída** | R-09 |
| A10 SSRF | El servidor no pide URLs que mande el usuario | Bien |

CORS: el receptor no emite `Access-Control-*`, así que solo el mismo dominio puede llamarlo. Secretos: ninguno
en el historial completo de git (búsqueda de patrones de llaves de Resend, AWS, Google, GitHub, Slack y
llaves privadas).

## F. Rendimiento y SEO técnico

- Pruebas de humo: 16 rutas del piloto entre 0.41 y 0.80 s. `encode zstd gzip` activo. Sin CDN ni fuentes
  externas.
- `?v=` manual para el caché de CSS/JS; HTML con `max-age` corto.
- SEO: canónicas a `acambaro.com.mx`, Open Graph, JSON-LD, `robots.txt`, `sitemap.xml` con todas las páginas
  indexables, `llms.txt`. `categoria.html` y `negocio.html` con `noindex` a propósito mientras no haya fichas.
- **Core Web Vitals: no medidos** (R-13).

## G. Integraciones

| Integración | Estado | Evidencia |
| :--- | :--- | :--- |
| DENUE (INEGI) | Parcial: código y 71 pruebas con API falsa; sin instalar; rutas de la API POR VERIFICAR | `deploy/directorio/`, `/datos/` → 404 |
| Google Maps / Business Profile | Simulada: botón a un asistente de demostración en Cloud Run (otro repositorio) | `assets/js/directorio.js:13` |
| MCP | Pendiente: solo el contrato; la clasificación es local | `docs/mcp-clasificacion-integracion.md` |
| AI Orchestrator | No existe | — |
| WhatsApp | Solo enlaces `wa.me` | `assets/js/util.js` |
| Meta | No existe | — |
| Telegram | Funcional (fuera del repositorio, en n8n Cloud) | Enlace en todas las páginas |
| Resend, Open-Meteo | Funcionales | Receptor, `clima.js` |
| GA4 | Parcial: instalado con consentimiento, falta configurar la propiedad | `docs/analitica.md` |

La cifra de **4,316 registros candidatos del DENUE** no aparece en el repositorio ni en la documentación; no se
pudo verificar. Ningún componente publica registros sin pasar por `publicar.py`, y el Migration Manager no los toca.

## Matriz de hallazgos

Estado: **Corregido** (en esta rama) · **Abierto** · **Aceptado** (riesgo asumido por una decisión registrada) · **Mitigado**.

| ID | Archivo o componente | Problema | Evidencia | Impacto | Criticidad | Solución propuesta | Estado |
| :-- | :--- | :--- | :--- | :--- | :-: | :--- | :-: |
| R-01 | Piloto / rama `privacidad/bot-telegram` | Durante la auditoría se creyó que el piloto estaba publicado desde una rama fuera de `main` | La copia local de `main` estaba desactualizada; los PR #17 y #18 ya estaban fusionados (8 y 9-dic) | Ninguno: el 10-dic el piloto coincide con `origin/main` (último despliegue desde `main`, 9-dic) | — | Guardia en el workflow para desplegar solo desde `main` (hecha) | Cerrado (10-dic) |
| R-02 | Corte / decisión D3 | Las 9 entradas quedan en WordPress.com con 302 | `mapa-redirecciones.csv`: 9 filas `mantener-wp` | Su posicionamiento pasa al subdominio; 404 si se cierra WordPress.com | Alto | Mantener WordPress.com ≥ 30 días; si se revoca D3, `migrate --destino repo` ya está listo | Aceptado |
| R-03 | WordPress.com | No hay respaldo completo (WXR y medios) | Solo el respaldo por API de hoy, en `trabajo/` local | Pérdida de contenido si se cierra o cambia el sitio | Alto | `amm.py backup --ejecutar --wxr`: hecho el 24-dic-2026, verificado y copiado fuera de la Mac | Corregido |
| R-04 | `deploy/CORTE-PRODUCCION.md` §4 | La vuelta atrás nunca se ha ensayado | No hay registro de ensayo | Recuperación más lenta de lo previsto (<15 min) | Alto | Ensayo con `sdda.acambaro.com.mx` (`PLAN_ROLLBACK.md` §4) | Abierto |
| R-05 | WordPress.com, paso 1 del corte | `jatapia99-tvcaz.wordpress.com` aún redirige a `acambaro.com.mx` | `amm.py prelaunch`: 301 | Si se cambia el DNS antes, hay bucle de redirecciones | Alto | Paso 1 antes del DNS; `prelaunch` lo comprueba | Abierto |
| R-06 | `aviso-de-privacidad.html`, D1, D2, D5 | Falta la revisión legal (razón social y domicilio, confirmados el 23-dic-2026) | `docs/auditoria-lanzamiento.md` | Incumplimiento de la LFPDPPP 2025 | Alto | Revisión legal antes del 30-dic | Abierto |
| R-07 | `deploy/directorio/` | Publicar fichas del DENUE sin solicitud del dueño (D1), sin instalar | `docs/plan-denue-prod.md`; `/datos/` → 404 | Reclamaciones de titulares y riesgo legal | Alto | No instalar hasta la revisión legal; publicar solo con revisión humana; aviso y fichas el mismo día | Abierto |
| R-08 | VM | Sin respaldo fuera de la VM de formularios ni de la base del directorio | `docs/decision-dueno-de-la-ficha.md` §4 «Pendiente» | Pérdida de prospectos y autorizaciones si se pierde el disco | Medio | Instantánea programada del disco en GCP o copia cifrada diaria a Cloud Storage | Abierto |
| R-09 | VM | Sin monitoreo de disponibilidad | Solo alerta de presupuesto | Caída sin aviso | Medio | Uptime check de Cloud Monitoring a `/` y `/api/salud` con correo | Abierto |
| R-10 | `deploy/CORTE-PRODUCCION.md` | Esperaba 302 a WordPress en `/contacto/`, que ya es propia | `/contacto/` → 200 en el piloto | Falsa alarma o confusión el día del corte | Medio | Probar una entrada del blog en su lugar | Corregido |
| R-11 | `.github/workflows/deploy-piloto.yml` | `workflow_dispatch` publicaba cualquier rama | `on: workflow_dispatch` sin condición | Publicar `PROD` u otra rama por error | Medio | `if: github.ref == 'refs/heads/main'` | Corregido |
| R-12 | Python local | Python 3.8 de python.org sin certificados raíz | `CERTIFICATE_VERIFY_FAILED` en `diagnose` | Herramientas que usan `urllib` fallan | Medio | El Migration Manager usa `/etc/ssl/cert.pem` sin desactivar la verificación; correr `Install Certificates.command` | Mitigado |
| R-13 | Sitio | Core Web Vitals y WCAG sin medir | Lighthouse no instalado | Problemas de rendimiento o accesibilidad sin detectar | Medio | `npx lighthouse` móvil en 6 páginas (requiere descargar la herramienta) | Abierto |
| R-14 | `assets/js/directorio.js:13` | Enlace a un servicio en `*.run.app` de otro repositorio | URL fija | Dominio ajeno y código no auditado | Medio | Mapear `ficha.acambaro.com.mx` y auditar ese repositorio | Abierto |
| R-15 | `.github/workflows/deploy-piloto.yml` | «Verificar» espera 302 en `sdda`; tras el corte será 301 | Comentario en el workflow | El primer despliegue después del corte falla | Medio | Cambiarlo en el paso 5 del corte (`CHECKLIST_PRELANZAMIENTO.md`) | Abierto |
| R-16 | VM | Un solo servidor | Arquitectura | Sitio y base caen juntos | Medio | Aceptar para el lanzamiento; vuelta atrás a WordPress los primeros 30 días | Aceptado |
| R-17 | WordPress.com | 2 entradas sin texto (solo imagen o video) | `amm.py transform` | Contenido pobre si se migraran | Bajo | Agregar texto si se revoca D3 | Abierto |
| R-18 | `README.md` | Indicaba `cd V2` | Línea 46 | Instrucción equivocada | Bajo | `cd acambaro-modelo` | Corregido |
| R-19 | `deploy/ESTADO.md` | «Pendiente 2» habla de 8 fichas ficticias ya retiradas | Purga del 2-dic | Confusión | Bajo | Actualizado el 20-dic-2026 | Corregido |
| R-20 | Repositorio | 7 ramas sin fusionar | `git branch --no-merged main` | Trabajo perdido o duplicado | Bajo | Fusionar o borrar tras revisar | Abierto |
| R-21 | Python | 3.8 sin soporte desde oct-2024 (local); VM POR VERIFICAR | `python3 --version` | Sin parches de seguridad | Bajo | Usar el Python del sistema de la VM (3.10 o más nuevo) | Abierto |

## Riesgos pendientes para el lanzamiento

R-03, R-04, R-05 y R-06 deben quedar resueltos o aceptados por escrito antes del Go/No-Go del 30-dic
(`CHECKLIST_PRELANZAMIENTO.md`). R-07 no bloquea el corte si el directorio del DENUE no se instala.
