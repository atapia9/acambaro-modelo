# Cambios

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Formato: lo más reciente arriba. Historial anterior: `git log` y `docs/retroalimentacion.md`.

## 2026-12-20 · rama `docs/a9-fichas-ficticias`

### Corregido

- Las guías ya no dicen que el directorio publica 8 fichas ficticias: se retiraron el 2-dic-2026 y hoy hay 2 fichas reales
  y autorizadas. Afecta a `deploy/CORTE-PRODUCCION.md` §0, `deploy/ESTADO.md`, `README.md` y las guías relacionadas.
  Solo documentación; el sitio no cambia.

## 2026-12-20 · rama `precios-v0.4-iva-incluido`

### Cambiado

- **Precios de SDDA a la v0.4 del catálogo homologado** (MXN con IVA incluido, terminación 99), según la decisión
  del 10 de diciembre de 2026 en la hoja de decisiones de MDA, sujeta al visto bueno del contador (BF-1):
  Consultoría 1:1 $1,399, Diagnóstico 360° $2,899, Mapa $7,999, Ponencia $6,899, Capacitación $8,699,
  Impulso Digital $12,699, Taller $19,599, Sprint $34,699 y Acompañamiento $17,299 al mes.
- `sdda/index.html`, `sdda/servicios.html` (texto y datos estructurados: `valueAddedTaxIncluded: true`) y `llms.txt`:
  leyenda «con IVA incluido» y fecha de actualización 20 de diciembre de 2026.

## 2026-12-11 · rama `docs/aviso-privacidad-odoo-crm` (borrador, pendiente de revisión legal)

### Cambiado

- **Aviso de privacidad:** Odoo CRM (Odoo S.A.) y Notion como encargados de los datos de prospectos y
  clientes, con plazos de conservación; Odoo en el apartado del asistente de Telegram. Nueva finalidad
  adicional: proponer los servicios de SDDA, uno por uno, a negocios del DENUE. Fecha: 11 de diciembre de 2026.
- **Aviso del Diagnóstico exprés (copia en `diagnostico-expres/`), sección 7:** Google, n8n, Anthropic, Odoo,
  Notion, Resend y Proton; sale Google AI Studio.
- `docs/aviso-de-privacidad-revision.md`: puntos abiertos para la revisión.
- **20 de diciembre:** Proton Calendar (Proton AG) como encargado de las citas de `/citas/`: datos, finalidad,
  ubicación de los servidores y plazo. Fecha del aviso: 20 de diciembre de 2026.

## 2026-12-10 · rama `docs/n8n-en-lugar-de-make`

### Cambiado

- **Aviso de privacidad, apartado del asistente de Telegram:** los encargados ahora son n8n Cloud, Anthropic y
  Google (hoja de cálculo, calendario y Gmail). Se quitan Make y Proton, que ya no intervienen. Fecha del aviso:
  10 de diciembre de 2026.
- `INVENTARIO_TECNICO.md`, `AUDITORIA_TECNICA.md`, `docs/aviso-de-privacidad-revision.md` y
  `docs/crm-diagnostico-integracion.md`: el bot corre en n8n Cloud; se quitan las menciones a Make.

## 2026-12-10 · rama `migracion/migration-manager`

### Nuevo

- **`ACAMBARO_MIGRATION_MANAGER/`**: herramienta de línea de comandos en Python, solo con la biblioteca estándar,
  con los comandos `diagnose`, `audit`, `backup`, `extract`, `transform`, `migrate`, `validate`, `prelaunch`,
  `rollback` y `report`. Simulacro por omisión, `--confirmar` para escribir en el repositorio, bitácora,
  reintentos, idempotencia por id de WordPress, reanudación, configuración externa validada y 29 pruebas.
  No cambia DNS, la VM ni WordPress.com, y no publica fichas.
- Documentos de lanzamiento: `INVENTARIO_TECNICO.md`, `AUDITORIA_TECNICA.md`, `REPORTE_QA.md`,
  `MAPA_MIGRACION_WORDPRESS.md`, `PLAN_MIGRACION.md`, `PLAN_ROLLBACK.md`, `CHECKLIST_PRELANZAMIENTO.md`,
  `MANUAL_EJECUCION.md` y este archivo.

### Corregido

- `.github/workflows/deploy-piloto.yml`: el despliegue solo corre en `main`. Antes, `workflow_dispatch` lanzado
  desde otra rama (por ejemplo `PROD`) la publicaba en el piloto (R-11). **No cambia** el despliegue por push a `main`.
- `deploy/CORTE-PRODUCCION.md`: la verificación del paso 4 probaba `/contacto/` esperando un 302 a WordPress,
  pero `/contacto/` ya es una página propia; ahora prueba una entrada del blog. Se actualizaron la tabla §0 y
  la lista §2 (R-10).
- `README.md`: `cd V2` → `cd acambaro-modelo` (R-18).
- `.gitignore`: excluye `ACAMBARO_MIGRATION_MANAGER/trabajo/` (respaldos con datos personales) y `config.json`.

### Sin cambios a propósito

- No se tocaron páginas, `data/`, `assets/` ni `deploy/caddy/`: el sitio publicado no cambia con esta rama.
- No se tocó la rama `PROD` ni el directorio del DENUE.
