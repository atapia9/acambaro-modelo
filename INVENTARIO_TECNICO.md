# Inventario técnico: acambaro.com.mx y piloto

**Fecha:** 10 de diciembre de 2026 · **Rama:** `migracion/migration-manager` (desde `main`, `db5ec56`).
Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Todo lo de este documento se comprobó en el repositorio o con peticiones de solo lectura. Lo que no se
pudo comprobar dice **POR VERIFICAR**. No se transcriben valores de archivos `.env`.

## 1. Qué hay realmente

| Pieza | Tecnología | Dónde corre | Estado |
| :--- | :--- | :--- | :--- |
| Portal (directorio, anunciar, blog, avisos) | HTML + CSS + JS sin compilación ni dependencias | VM `piloto-web` (GCP, `us-central1-a`, IP 35.209.123.194) | En línea en `piloto.acambaro.com.mx` |
| SDDA (`/sdda/`, servicios, diagnóstico, aliados) | Igual | Igual | En línea |
| Receptor de formularios y eventos | Python 3, biblioteca estándar (`deploy/formularios/formularios.py`), systemd | VM, `127.0.0.1:8090` detrás de Caddy | En producción desde 28-nov-2026 |
| Directorio del DENUE | Python + SQLite (`deploy/directorio/`) | Previsto en la VM | Código y pruebas en `main`; **no instalado** (`/datos/` da 404) |
| Servidor web | Caddy (`deploy/caddy/`) con TLS de Let's Encrypt | VM | En línea |
| Despliegue | GitHub Actions (`.github/workflows/deploy-piloto.yml`) + `scripts/deploy-piloto.sh` (tar por SSH, lista blanca) | GitHub | Activo en cada push a `main` |
| Sitio actual `acambaro.com.mx` | WordPress.com (alojado; sin acceso a base de datos ni servidor) | Automattic | En línea; DNS A → 192.0.78.24/25 |
| Migration Manager | Python 3, biblioteca estándar (`ACAMBARO_MIGRATION_MANAGER/`) | Local | Nuevo (este cambio) |

No hay `package.json`, `requirements.txt`, `Dockerfile` ni `docker-compose`: no hay dependencias de terceros
que auditar. Python local: 3.8.3. **POR VERIFICAR:** versión de Python, SQLite y systemd en la VM.

## 2. Estructura del repositorio

| Carpeta / archivo | Contenido | Se publica |
| :--- | :--- | :-: |
| `*.html` (raíz), `sdda/`, `diagnostico-expres/`, `citas/`, `contacto/`, `preguntas-frecuentes/`, `blog/` | 20 páginas | Sí |
| `assets/css/estilo.css`, `assets/js/*.js` (9), `assets/img/` | Hoja única y scripts | Sí |
| `data/*.json` (9) | Categorías, directorio, espacios, tarifas, SCIAN, blog, aliados | Sí |
| `robots.txt`, `sitemap.xml`, `llms.txt`, `blog/feed.xml` | SEO y GEO | Sí |
| `deploy/` | Caddy, receptor, directorio DENUE, guías de instalación y corte | No |
| `scripts/` | Despliegue, generadores (SEO, blog, aliados), estadísticas, QA | No |
| `docs/` | Decisiones, planes, auditoría previa, integraciones | No |
| `infra/endurecer-vm.sh` | Endurecimiento de la VM | No |
| `ACAMBARO_MIGRATION_MANAGER/` | Herramienta de migración | No |

## 3. Datos y modelos

| Fuente | Modelo | Notas |
| :--- | :--- | :--- |
| `data/directorio.json` | `{negocios: [{id, nombre, categoria, giro, descripcion, telefono, whatsapp, web, fecha_alta}]}` | 1 ficha (`sdda-001`), igual en `main` y en el piloto |
| `data/categorias.json` | `id, nombre, slug, descripcion_corta, icono, orden, activa` | |
| `data/espacios.json` | `total_portada`, espacios con `negocio_id` y `clee` | Los 12 espacios están libres; los CLEE de ejemplo (`EJ`) viven en `docs/ejemplo/` |
| `data/blog.json` | `{entradas: [{slug, titulo, fecha, hora?, resumen, cuerpo[]}]}` | Fuente de `scripts/blog-generar.py` |
| `deploy/directorio/esquema.sql` | Tablas `fichas`, `solicitudes`, `sync_log`, `revisiones`, `scian_categoria` con restricciones `CHECK` | SQLite en la VM; no se versiona la base (`.gitignore`) |
| Receptor | `*.jsonl` en `/var/lib/formularios` (diagnóstico, levantamiento, eventos) | Retención: 365 días los formularios y 91 los eventos |

## 4. APIs propias

| Ruta | Método | Protección |
| :--- | :--- | :--- |
| `/api/diagnostico`, `/api/levantamiento` | POST | `Origin` obligatorio, JSON exacto, campo trampa, 16 KB, 5 por IP cada 10 min, 200 al día |
| `/api/evento` | POST | 2 KB, 60 por IP cada 10 min, 20 000 al día; sin IP ni navegador |
| `/api/ficha` | POST | Solo si `DIRECTORIO_DB` está definida; 5 fallos de contraseña por ficha al día |
| `/api/salud` | GET/HEAD | Estado del receptor |
| `/datos/*` | GET | JSON públicos ya enmascarados que genera `publicar.py` |

Caddy limita el cuerpo a 32 KB, responde 404 al resto de `/api/*` y 405 a cualquier método que no sea
GET/HEAD fuera de `/api`.

## 5. Servicios externos

| Servicio | Uso | Estado |
| :--- | :--- | :--- |
| WordPress.com | Sitio actual, DNS y registro del dominio | Funcional |
| Proton Mail | MX, SPF, DKIM y DMARC del dominio | Funcional; no se toca en el corte |
| Resend | Aviso por correo de cada formulario | Funcional (`RESEND_API_KEY` en `/etc/formularios.env`) |
| Open-Meteo | Clima de la cabecera (sin datos del visitante) | Funcional |
| Google Tag Manager / GA4 (`GTM-MBGVB82N`, `G-6RDBKMVB2J`) | Analítica con consentimiento, solo en `acambaro.com.mx` | Parcial: falta configurar la propiedad |
| API del DENUE (INEGI) | Semilla del directorio | Pendiente: rutas y campos POR VERIFICAR |
| Asistente «Su ficha en Google Maps» | Botón en fichas reclamadas; Cloud Run (`run.app`), repositorio aparte | Demostración; no auditado aquí |
| Bot de Telegram `@AcambaroAtencionBot` | Atención 24/7; flujo «Agente de Atención Inicial» en n8n Cloud | Funcional; fuera de este repositorio |
| WhatsApp | Enlaces `wa.me` | Solo enlaces; **no hay integración con la API** |
| MCP de clasificación SCIAN | Contrato en `docs/mcp-clasificacion-integracion.md` | Simulado: cálculo local en `levantamiento.js` |
| AI Orchestrator, Meta | — | **No existen en el repositorio** |

## 6. Autenticación y autorización

No hay cuentas de usuario ni sesiones. El sitio es de solo lectura; los formularios están protegidos por
`Origin` y límites. La baja de una ficha con contraseña compara contra una huella (no guarda la contraseña).
El despliegue entra por SSH con llave dedicada (`PILOTO_SSH_KEY`) y llave de servidor fija. La administración
de la VM es por `gcloud compute ssh`.

## 7. Configuración y variables (solo nombres)

- `deploy/formularios/formularios.env.ejemplo`: `RESEND_API_KEY`, `FORM_FROM`, `FORM_TO`, `RETENCION_DIAS`.
- `deploy/directorio/denue.env.ejemplo`: `INEGI_TOKEN`, `DENUE_ENTIDAD`, `DENUE_MUNICIPIO`, `EDICION_DENUE`,
  `DENUE_LOTE`, `DENUE_PAUSA_S`, `DENUE_TOLERANCIA`, `DENUE_CAIDA_MAX`, `DIRECTORIO_DB`, `DIRECTORIO_PUBLICO`.
- Migration Manager: `AMM_CONFIG`, `AMM_SITIO_NUEVO`, `AMM_SITIO_ACTUAL`, `AMM_DIR_TRABAJO`, `AMM_WPCOM_TOKEN`.
- `.gitignore` excluye `.env*`, `*.env` (salvo plantillas), `*.sqlite`, `*.db`, `*.key`, `*.pem`, extracciones
  del DENUE y `ACAMBARO_MIGRATION_MANAGER/trabajo/`.

## 8. WordPress.com hoy (API pública, 10-dic-2026)

9 entradas, 4 páginas (`/about/`, `/contacto/`, `/preguntas-frecuentes/`, `/aviso-de-privacidad/`),
15 categorías (8 con contenido), 31 etiquetas (ninguna en uso), 2 imágenes referidas, sitemap con 14 URLs.
La biblioteca de medios no es pública (401). Usuarios, comentarios, menús, plugins y formularios: solo con el
WXR o el panel (**POR VERIFICAR**). Detalle: `MAPA_MIGRACION_WORDPRESS.md`.

## 9. Funcionalidades por estado

| Terminada | Incompleta | Experimental o simulada |
| :--- | :--- | :--- |
| Portal, SDDA, aliados, blog nativo con RSS, contacto, preguntas frecuentes, citas, Diagnóstico exprés, 404 | Directorio del DENUE y «¿Es tu negocio?» (sin instalar) | Clasificación SCIAN (local) |
| Formularios y aviso por Resend | GA4 (falta la propiedad) | Asistente de Google Maps (demostración) |
| Analítica propia, registro de visitas | Fichas reales (1, solo en el piloto) | Tarifas con precio de prueba |
| Encabezados, CSP, despliegue con verificación | Revisión legal del aviso | |
| Atajo `sdda.acambaro.com.mx`, enlace a Telegram | | |

## 10. Duplicado, obsoleto o sin usar

- `A-WORDPRESS.md` y el CPT `anunciante`: referencia histórica (la ficha ya no va a WordPress).
- `DECISION-P1.md`: decisión resuelta el 22-sep-2026; se conserva como registro.
- `deploy/ESTADO.md`, «Pendiente 2» (cambiar 8 fichas ficticias): se hizo el 2-dic y la guía se corrigió el 20-dic.
- 7 ramas locales sin fusionar con `main`. `privacidad/bot-telegram` ya está fusionada (PR #17 y #18).
- `docs/prompt-gemini-estado.md` y `.claude/` sin versionar.
