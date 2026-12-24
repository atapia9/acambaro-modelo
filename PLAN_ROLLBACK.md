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
| 6 | Se publica por error un dato que debía ir enmascarado, o una ficha que su dueño pidió retirar, y no se puede quitar | 15 minutos |

Las fichas del DENUE enmascaradas no activan el criterio 6: Armando decidió el 23 de diciembre de 2026 que salen a
producción aunque el dueño no las haya autorizado.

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
   registro A de `@` que apunta a 35.209.123.194. WordPress.com restituye sus A, según su guía oficial y su
   asistente de soporte (consulta del 24-dic-2026); en la raíz no se ha probado.
   **No empezar por «Restaurar registros A por defecto»:** la guía dice que quita los A personalizados y no aclara qué
   pasa con los subdominios, así que podría borrar `sdda` y `piloto`. Usarla solo si, al borrar el A de `@`, los de
   WordPress.com no vuelven; después, reponer lo que falte según la captura del DNS.
   No tocar `www` (ya existía y el comodín depende de él), MX, TXT, CNAME de Resend ni verificaciones.
   Comprobar con `bash deploy/dns/capturar.sh`: debe decir IGUAL.
2. **WordPress.com:** Mejoras → Dominios → «Dirección principal del sitio» → elegir `acambaro.com.mx` →
   «Establecer como principal».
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

Los pasos y el cronómetro están en `deploy/ensayo/LEEME.md`: `antes` revisa, `ida` publica el subdominio y `vuelta` lo
deshace. Aprobado si ida y vuelta suman 15 minutos o menos. Registrar el resultado en `deploy/ESTADO.md` y en
`CHECKLIST_PRELANZAMIENTO.md`.

Requiere tu autorización explícita: son cambios de DNS y de la configuración de la VM.

## 5. Después de los 30 días

Cuando se retire WordPress.com (`MAPA_MIGRACION_WORDPRESS.md` §6), la vuelta atrás deja de ser cambiar el DNS. A
partir de ahí la recuperación es: reinstalar la VM desde la instantánea del disco (R-08) y volver a desplegar
`main` (`scripts/deploy-piloto.sh`). Antes de retirar WordPress.com debe existir esa instantánea programada.
