# Manual de ejecución del Migration Manager

**Para:** quien ejecute la migración, aunque no haya participado en el proyecto.
Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Referencia de comandos y opciones: `ACAMBARO_MIGRATION_MANAGER/README.md`. Qué se decide y cuándo:
`PLAN_MIGRACION.md`. Casillas: `CHECKLIST_PRELANZAMIENTO.md`.

## 0. Requisitos

- macOS o Linux con Python 3.8 o más nuevo, `git` y, de preferencia, `dig` y `curl`.
- Una copia del repositorio en la rama `main` actualizada.
- Para exportar el WXR: acceso de administrador al sitio en WordPress.com.
- No hace falta ninguna credencial para la herramienta.

Todos los comandos se corren desde la raíz del repositorio. En los ejemplos, `amm` significa
`python3 ACAMBARO_MIGRATION_MANAGER/amm.py`.

## 1. Comprobar el entorno

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py diagnose
```

Debe terminar con `0 fallas`. Si dice que no hay certificados raíz, en macOS abre
`/Applications/Python 3.x/Install Certificates.command` (la herramienta ya usa los del sistema, pero otros
scripts no).

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py audit
```

## 2. Respaldar WordPress.com

1. En WordPress.com: **Herramientas → Exportar → Exportar todo**. Llega un `.zip` por correo o se descarga;
   descomprímelo en una carpeta fuera del repositorio. Contiene un `.xml` (WXR).
2. Simulacro (no escribe el respaldo):

   ```bash
   python3 ACAMBARO_MIGRATION_MANAGER/amm.py backup --wxr /ruta/al/export.xml
   ```

3. Respaldo real:

   ```bash
   python3 ACAMBARO_MIGRATION_MANAGER/amm.py backup --ejecutar --wxr /ruta/al/export.xml
   ```

4. Verificar (también sirve días después, antes de usarlo):

   ```bash
   python3 ACAMBARO_MIGRATION_MANAGER/amm.py backup --verificar
   ```

5. Copia `ACAMBARO_MIGRATION_MANAGER/trabajo/respaldos/<fecha>/` a un segundo lugar privado. **Contiene datos
   personales** (correos de autores y comentaristas en el WXR): no lo subas al repositorio (ya está en
   `.gitignore`) ni a un lugar público.

## 3. Extraer, transformar y validar

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py extract
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py transform
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py validate
```

Revisa `trabajo/transformacion/mapa-redirecciones.csv` (se abre en Excel o Sheets): una fila por URL de
WordPress con acción, destino y código. `validate` prueba cada fila contra el piloto y escribe
`trabajo/validacion/diferencias.json`; debe quedar sin diferencias.

## 4. Migrar (solo si se revoca la decisión D3)

Con D3 vigente, `migrate` solo prepara una copia en `trabajo/preparacion/` para revisión:

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py migrate
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py migrate --ejecutar
```

Si se decide migrar las entradas: crea `ACAMBARO_MIGRATION_MANAGER/config.json` con `{"migrar_entradas": true}`,
y luego, en una rama nueva:

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py --config ACAMBARO_MIGRATION_MANAGER/config.json transform
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py --config ACAMBARO_MIGRATION_MANAGER/config.json migrate --ejecutar --destino repo --confirmar
```

```bash
python3 scripts/blog-generar.py
```

Copia las líneas de `trabajo/transformacion/redirecciones-propuestas.caddy` a la regla 4 de
`deploy/caddy/sitio.caddy`, revisa el diff y abre un PR. Si la corrida se interrumpe, repítela con `--reanudar`:
no duplica nada.

## 5. Prelanzamiento (30 de diciembre, 09:30, antes del corte)

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py prelaunch --con-qa
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py rollback
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py report
```

`prelaunch` termina con `CRITERIO AUTOMÁTICO: GO` o `NO-GO` y la lista de puntos `MANUAL`. Guarda el reporte
(`trabajo/reporte-<fecha>.md`) junto con la decisión.

## 6. Día del corte

Sigue `deploy/CORTE-PRODUCCION.md`. Después del paso 1 (WordPress.com) repite `prelaunch`: el aviso del paso 1
debe desaparecer. Después del paso 3 (DNS):

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py prelaunch --fase despues --con-qa
```

```bash
python3 ACAMBARO_MIGRATION_MANAGER/amm.py validate --base https://acambaro.com.mx
```

Si algo cumple un criterio de `PLAN_ROLLBACK.md` §1, aplica ese plan.

## 7. Qué hacer si…

| Situación | Qué hacer |
| :--- | :--- |
| `ERROR configuracion invalida` (salida 2) | Lee la lista de errores; corrige `config.json` o las variables `AMM_*` |
| `backup` con faltantes | Repite: los reintentos cubren fallas pasajeras. Si sigue, revisa la URL en el navegador |
| `extract` dice que el respaldo no pasa la verificación | Alguien modificó archivos del respaldo: usa la copia externa o haz uno nuevo |
| `validate` con diferencias | Abre `diferencias.json`: compara `esperado` contra `obtenido`; corrige `sitio.caddy` por PR |
| `prelaunch` avisa del paso 1 | Normal antes del corte; el día del corte haz el paso 1 antes del DNS |
| Bucle de redirecciones | El paso 1 no se hizo o no se propagó: aplica la vuelta atrás si pasan 15 minutos |

Bitácora de cada corrida: `ACAMBARO_MIGRATION_MANAGER/trabajo/bitacora/amm-<fecha>.log`. Resultados en JSON:
`trabajo/resultados/`.
