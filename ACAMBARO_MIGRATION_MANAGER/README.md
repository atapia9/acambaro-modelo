# ACAMBARO MIGRATION MANAGER

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Herramienta de línea de comandos para preparar, ejecutar y verificar el paso de `acambaro.com.mx` de
WordPress.com a la VM de GCP. Python 3.8 o más nuevo, **solo biblioteca estándar** (igual que
`deploy/directorio/denue_sync.py`). No se publica: `scripts/deploy-piloto.sh` usa lista blanca y Caddy
responde 404 a `*.md`, `*.py` y `*.sh`.

Procedimiento completo: [`MANUAL_EJECUCION.md`](../MANUAL_EJECUCION.md). Contexto: [`PLAN_MIGRACION.md`](../PLAN_MIGRACION.md).

## Qué hace y qué no

| Hace | No hace nunca |
| :--- | :--- |
| Lee la API pública de WordPress.com, el sitemap y cada URL pública | POST, PUT ni DELETE a ningún sitio |
| Respalda en `trabajo/` con manifiesto SHA-256 y lo verifica | Cambiar DNS, la VM, Caddy ni WordPress.com |
| Extrae, transforma y genera el mapa de redirecciones | Publicar fichas del DENUE ni datos de negocios |
| Prepara entradas en `trabajo/preparacion/` | Hacer commit, push ni desplegar |
| Prueba DNS, certificados, encabezados, redirecciones y humo | Guardar credenciales |

## Comandos

Desde la raíz del repositorio (`python3 ACAMBARO_MIGRATION_MANAGER/amm.py <comando>`). Las opciones
globales (`--config`, `--silencioso`) van **antes** del comando.

| Comando | Módulo | Escribe | Notas |
| :--- | :--- | :--- | :--- |
| `diagnose` | 1. Diagnóstico | solo `trabajo/` | Python, git, dig, certificados raíz, variables, espacio, conectividad |
| `audit` | — | nada | CSP, scripts en línea, enlaces, sitemap, datos, secretos, workflow, Caddy |
| `backup [--ejecutar] [--wxr X.xml]` | 2. Respaldo | `trabajo/respaldos/<fecha>/` | Simulacro sin `--ejecutar` |
| `backup --verificar [DIR]` | 2. Respaldo | nada | Recalcula cada huella |
| `extract [--respaldo DIR]` | 3. Extracción | `trabajo/extraccion/` | WXR si lo hay; si no, API. Se niega si el respaldo no pasa la verificación |
| `transform` | 4. Transformación | `trabajo/transformacion/` | Entradas, mapa (JSON/CSV), propuesta de `redir` para Caddy, mapa de medios |
| `migrate [--ejecutar] [--destino preparacion\|repo] [--confirmar] [--reanudar]` | 5. Migración | `trabajo/preparacion/` o `data/blog.json` | Idempotente por `wp_id`; `repo` exige `--confirmar` y `migrar_entradas: true` |
| `validate [--base URL] [--sin-red]` | 6. Validación | `trabajo/validacion/` | Cuentas, integridad, medios, relaciones y cada URL del mapa |
| `prelaunch [--fase antes\|despues] [--base URL] [--con-qa]` | 7. Lanzamiento | `trabajo/resultados/` | Criterio automático GO/NO-GO + puntos MANUAL |
| `rollback [--solo-procedimiento]` | 8. Reversión | `trabajo/resultados/` | Criterios, pasos y estado; no ejecuta nada |
| `report` | — | `trabajo/reporte-<fecha>.md` | Último resultado de cada comando |

Salida: `0` sin fallas, `1` con fallas, `2` configuración inválida.

## Configuración

Valores por omisión en `gestor/config.py`. Para cambiarlos: copiar `config.ejemplo.json` a `config.json`
(ignorado por git) y pasar `--config ACAMBARO_MIGRATION_MANAGER/config.json`, o usar `AMM_CONFIG`.

| Variable | Uso |
| :--- | :--- |
| `AMM_CONFIG` | Ruta del archivo de configuración |
| `AMM_SITIO_NUEVO`, `AMM_SITIO_ACTUAL` | Cambian `sitio_nuevo` / `sitio_actual` (por ejemplo, para el día del corte) |
| `AMM_DIR_TRABAJO` | Otra carpeta de trabajo |
| `AMM_WPCOM_TOKEN` | Opcional. Solo lectura de la API de WordPress.com. Nunca se escribe en la bitácora (se sustituye por `***`) |

La configuración se valida al arrancar (claves desconocidas, URLs `https://` sin ruta, IPs, enteros,
acciones permitidas). `migrar_entradas` es `false` por la **decisión D3** (las entradas no se migran).

## Seguridad

- TLS siempre verificado. Si el Python instalado no trae certificados raíz (instalador de python.org en
  macOS), usa los del sistema (`/etc/ssl/cert.pem`); nunca desactiva la verificación.
- Solo descarga medios de los dominios de `hosts_medios`.
- Rechaza un WXR con `DOCTYPE` o `ENTITY` (XXE y expansión de entidades).
- El inventario no copia correos de autores ni de comentaristas: solo cuántos hay.
- `trabajo/` está en `.gitignore`: el WXR trae datos personales.

## Pruebas

```bash
python3 -m unittest discover -s ACAMBARO_MIGRATION_MANAGER/pruebas -v
```

29 pruebas contra un servidor local que imita WordPress.com y el sitio nuevo, con un WXR ficticio
(`pruebas/fixtures/wxr-ejemplo.xml`). No usan internet.
