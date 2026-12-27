# Cambios

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Formato: lo más reciente arriba. Historial anterior: `git log` y `docs/retroalimentacion.md`.

## 2026-12-26 · rama `precios-paquetes-proton`

### Cambiado

- **Precios SDDA de los paquetes de Proton** (decisión de Armando del 26 de diciembre de 2026: IVA incluido,
  terminación 99, como la v0.4 del catálogo y sujeto al visto bueno del contador, BF-1): Arranque seguro $2,099;
  Correo con el nombre de su negocio $4,199, hasta 3 buzones; Negocio bajo llave $7,699, hasta 3 personas; $699 por
  buzón o persona adicional. Cambia `data/proton.json`, `sdda/aliados/proton.html` y su JSON-LD (`OfferCatalog` con
  IVA incluido en `scripts/seo-cabeceras.py`). Las licencias de Proton se siguen pagando aparte a Proton.

## 2026-12-25 · rama `docs/fechas-congelamiento-go-no-go`

### Cambiado

- Fechas movidas por Armando: el congelamiento de `main` pasa del 28 al 27 de diciembre, 20:00, y el Go / No-Go, del 29
  al 30 de diciembre, 09:30. El corte sigue el 30 desde las 12:00. La exportación
  del WXR consta como hecha y verificada el 24 de diciembre (R-03). Solo documentación; el sitio no cambia.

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
