# Reporte de QA

**Fecha:** 10 de diciembre de 2026, 10:40–11:20 (hora del centro de México). **Rama:** `migracion/migration-manager`.
Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Solo se marca **Aprobado** lo que se ejecutó en esta fecha. Ninguna prueba envió formularios, hizo POST ni
cambió algo fuera de la carpeta local `ACAMBARO_MIGRATION_MANAGER/trabajo/`.

## Resultado por tipo de prueba

| Tipo | Cómo | Resultado | Detalle |
| :--- | :--- | :-: | :--- |
| Pruebas unitarias del directorio y el receptor | `python3 -m unittest discover -s deploy/directorio/pruebas` | **Aprobado** | 71 pruebas, 0 fallas (Python 3.8.3) |
| Pruebas unitarias del Migration Manager | `python3 -m unittest discover -s ACAMBARO_MIGRATION_MANAGER/pruebas` | **Aprobado** | 29 pruebas, 0 fallas |
| Análisis estático del repositorio | `amm.py audit` | **Aprobado** | 22 OK, 0 avisos, 0 fallas: CSP en las 20 páginas, sin scripts en línea, sin `on*`, JSON válidos, sin ficticios, sin secretos, acciones fijadas por SHA, lista blanca, encabezados en Caddy |
| Validación de enlaces internos | `amm.py audit` | **Aprobado** | 0 enlaces rotos |
| Pruebas de API (lectura) | `amm.py diagnose`, `prelaunch` | **Aprobado** | `/api/salud` 200; API pública de WordPress.com 200 |
| Seguridad (encabezados, archivos internos) | `amm.py prelaunch` y `scripts/qa-lanzamiento.sh` | **Aprobado** | HSTS, CSP, XCTO, XFO, Referrer y Permissions presentes; `/README.md`, `/docs/…`, `/scripts/…`, `/.git/config` y `/ACAMBARO_MIGRATION_MANAGER/README.md` → 404 |
| QA de lanzamiento (baterías 1, 2, 4 y 6) | `scripts/qa-lanzamiento.sh` contra el piloto | **Aprobado** | 0 fallas; 9 entradas de WordPress alcanzables (INFO) |
| DNS y correo | `amm.py prelaunch` | **Aprobado** | A del dominio en WordPress (antes del corte), piloto en la VM, MX en Proton, un SPF, DMARC con política |
| Certificados TLS | `amm.py prelaunch` | **Aprobado** | `piloto`: 77 días; `sdda`: 81 días (Let's Encrypt) |
| Disponibilidad y humo | `amm.py prelaunch` | **Aprobado** | 16 rutas 200, entre 0.41 y 0.80 s |
| Redirecciones del mapa de WordPress | `amm.py validate` contra el piloto | **Aprobado** | 26 filas, 0 diferencias |
| Respaldo e integridad | `amm.py backup --ejecutar`, `extract`, `rollback` | **Aprobado** | 29 archivos, huellas correctas; 13 elementos, 8 categorías consistentes, 2 medios respaldados |
| Migración idempotente | `amm.py migrate --ejecutar` dos veces (destino `preparacion`) | **Aprobado** | 1.ª: 9 insertadas; 2.ª: 9 sin cambio |
| Rechazo de escritura en el repositorio (D3) | `amm.py migrate --ejecutar --destino repo --confirmar` | **Aprobado** | Rechazado, `data/blog.json` intacto |
| Paso 1 del corte en WordPress.com | `amm.py prelaunch` | **Fallido (esperado)** | `jatapia99-tvcaz.wordpress.com` aún responde 301; se hace el día del corte |
| Type checking | — | **No aplicable** | JavaScript y Python sin anotaciones de tipos; no hay TypeScript ni mypy en el proyecto |
| Lint | — | **No ejecutado** | No hay linter configurado (ni ESLint ni flake8); instalarlo implica descargar paquetes |
| Pruebas de integración del receptor | Incluidas en las 71 (receptor real con datos ficticios) | **Aprobado** | `test_receptor_ficha.py` |
| End-to-end de formularios con llegada de correo | — | **No ejecutado** | Requiere un envío real; queda en la checklist (persona) |
| Rendimiento (Core Web Vitals) | — | **No ejecutado** | Lighthouse no está instalado; descargarlo requiere tu autorización |
| Accesibilidad WCAG | — | **No ejecutado** | Igual (Lighthouse o axe) |
| Compatibilidad móvil | — | **No ejecutado** hoy | Hay una verificación anterior en 380×740 (`docs/verificacion-fold.md`) |
| Carga y estrés | — | **No aplicable** | Pruebas de carga contra la VM de producción no autorizadas; sitio estático con límites por IP |
| Ensayo de vuelta atrás | — | **No ejecutado** | Plan en `PLAN_ROLLBACK.md` §4 |

## Defectos encontrados durante el QA

| Defecto | Dónde | Estado |
| :--- | :--- | :--- |
| Python local sin certificados raíz | Entorno | Mitigado en la herramienta (R-12) |
| 2 entradas de WordPress sin texto dejaban `resumen` vacío | `transformacion.py` | Corregido: resumen tomado del texto alternativo o del título, marcado para revisar |
| `/contacto/` en la verificación del corte | `deploy/CORTE-PRODUCCION.md` | Corregido (R-10) |
| `workflow_dispatch` desde cualquier rama | Workflow | Corregido (R-11) |
| El piloto no coincide con `main` | Despliegue | Cerrado: coincide desde el 9-dic (R-01) |

## Cómo repetirlo

```bash
python3 -m unittest discover -s deploy/directorio/pruebas
```

```bash
python3 -m unittest discover -s ACAMBARO_MIGRATION_MANAGER/pruebas
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py prelaunch --con-qa
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py report
```
