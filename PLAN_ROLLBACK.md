# Plan de vuelta atrás (rollback)

**Fecha:** 10 de diciembre de 2026. Amplía `deploy/CORTE-PRODUCCION.md` §4; si los dos difieren, manda el de
`deploy/` y hay que corregir este.
Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

**Principio:** la vuelta atrás es volver a apuntar el dominio a WordPress.com, que no se apaga en al menos 30
días después del corte. No se borra nada en el corte, así que no hay que restaurar datos para volver.
El Migration Manager **no ejecuta** ningún paso de este plan: solo comprueba el estado (`amm.py rollback`).

## 1. Criterios de activación (basta uno)

| # | Situación | Tiempo máximo antes de decidir |
| :-: | :--- | :--- |
| 1 | La portada de `acambaro.com.mx` no responde 200 | 10 minutos seguidos |
| 2 | Caddy no emite el certificado de `acambaro.com.mx` o `www` | 30 minutos después de que el DNS apunta a la VM |
| 3 | Bucle de redirecciones entre el sitio nuevo y WordPress.com | 15 minutos |
| 4 | Los formularios fallan (sin guardar o sin aviso por correo) | 30 minutos |
| 5 | El correo `@acambaro.com.mx` deja de llegar | Inmediato |
| 6 | Se publica por error un dato personal o una ficha sin autorización y no se puede retirar | 15 minutos |

Quién decide: la persona responsable del corte. Si no está, cualquiera con acceso a WordPress.com aplica el
paso 1 de §3, que basta por sí solo.

## 2. Qué se necesita tener a mano

| Recurso | Dónde | Lo comprueba |
| :--- | :--- | :--- |
| Acceso a WordPress.com (Dominios y Registros DNS) | Cuenta del propietario | Persona |
| Sitio de WordPress.com intacto | `jatapia99-tvcaz.wordpress.com` | `amm.py rollback` |
| Respaldo verificado de WordPress (con WXR) | `ACAMBARO_MIGRATION_MANAGER/trabajo/respaldos/` + copia externa | `amm.py backup --verificar` |
| `/etc/caddy/Caddyfile.piloto.bak` | VM (lo crea el paso 2 del corte) | `ls -l` en la VM |
| TTL de 300 s en el A de `@` | DNS | `dig acambaro.com.mx` (segunda columna) |
| Acceso a la VM | `gcloud compute ssh piloto-web --zone=us-central1-a` | Persona |

## 3. Procedimiento (meta: 15 minutos)

1. **DNS (lo que de verdad revierte):** WordPress.com → Dominios → `acambaro.com.mx` → Registros DNS: borrar el
   registro A de `@` que apunta a 35.209.123.194. WordPress.com restituye sus A (por comprobar).
   No tocar `www` (ya existía y el comodín depende de él), MX, TXT, CNAME de Resend ni verificaciones.
   Comprobar con `bash deploy/dns/capturar.sh`: debe decir IGUAL.
2. **WordPress.com:** Dominios → volver a marcar `acambaro.com.mx` como dominio principal del sitio.
3. **VM (opcional):** dejar el Caddyfile del piloto:

   ```bash
   sudo cp /etc/caddy/Caddyfile.piloto.bak /etc/caddy/Caddyfile
   ```

   ```bash
   sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
   ```

4. **Workflow:** si ya se cambió el paso «Verificar» a producción (paso 5 del corte), revertir ese commit con un PR.
5. **Comprobar** (5 a 30 minutos después):

   ```bash
   python3 ACAMBARO_MIGRATION_MANAGER/amm.py rollback
   ```

   Debe decir «apunta a WordPress.com». Además `scripts/qa-lanzamiento.sh` (piloto) sin fallas y un correo de prueba recibido.
6. **Registrar** en `deploy/ESTADO.md`: hora de inicio y fin, criterio que se activó, causa y siguiente fecha.

## 4. Ensayo (23 de diciembre, antes del Go / No-Go del 29)

El ensayo prueba los mismos movimientos sin tocar el dominio principal ni el atajo `sdda` (que ya está en
tarjetas y QR). Usa un subdominio desechable, `ensayo.acambaro.com.mx`.

1. En la VM, agregar al `Caddyfile` un bloque `ensayo.acambaro.com.mx { import sitio \n header X-Robots-Tag "noindex, nofollow" }`
   (con respaldo previo del archivo) y recargar Caddy.
2. En WordPress.com, agregar A `ensayo` → 35.209.123.194, TTL 300. **Iniciar el cronómetro.**
3. Verificar: `curl -sI https://ensayo.acambaro.com.mx/` responde 200 y el certificado se emite.
4. **Vuelta atrás:** borrar el A `ensayo` y restaurar el `Caddyfile` respaldado; recargar.
5. Verificar que `ensayo.acambaro.com.mx` deja de resolver y que `piloto` y `sdda` siguen igual
   (`amm.py prelaunch`). **Detener el cronómetro.** Aprobado si son 15 minutos o menos.
6. Registrar el resultado en `deploy/ESTADO.md` y en `CHECKLIST_PRELANZAMIENTO.md`.

Requiere tu autorización explícita: son cambios de DNS y de la configuración de la VM.

## 5. Después de los 30 días

Cuando se retire WordPress.com (`MAPA_MIGRACION_WORDPRESS.md` §6), la vuelta atrás deja de ser cambiar el DNS. A
partir de ahí la recuperación es: reinstalar la VM desde la instantánea del disco (R-08) y volver a desplegar
`main` (`scripts/deploy-piloto.sh`). Antes de retirar WordPress.com debe existir esa instantánea programada.
