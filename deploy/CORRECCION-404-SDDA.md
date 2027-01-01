# Corrección: página 404 propia y redirecciones (1 de enero de 2027)

**Estado:** **instalado en la VM y verificado el 1 de enero de 2027** en producción y piloto (0 fallas). No hay que repetirlo.
Los pasos quedan como registro. Esta carpeta (`deploy/`) no se publica en el sitio.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## Qué cambia

- Una ruta inexistente muestra `404.html` con estado 404. Antes iba con 302 a WordPress.com.
- Conservan su 302 solo 7 entradas, 2 categorías, `/feed/` y `/wp-content/uploads/*` (`sitio.caddy`, paso 5).
- **SDDA no cambia:** `sdda.acambaro.com.mx` ya responde 301 desde el corte y conserva la ruta y la UTM.
- En la VM se reemplaza **un solo archivo**: `/etc/caddy/sitio.caddy`. Lo usan producción y piloto; el piloto conserva su `noindex`.

**Regla de esta semana: recargar, nunca reiniciar Caddy** (límite de certificados de Let's Encrypt). Si la recarga falla,
Caddy sigue con la configuración anterior: ve a la sección de emergencia, al final.

## 1. Publicar la página (primero)

Fusiona el PR. GitHub Actions publica `404.html`. En la Mac, cuando termine:

```bash
curl -s https://acambaro.com.mx/404.html | grep -c 'No encontramos esta página'
```

Debe dar `2`. Si da `0`, no sigas.

## 2. Subir los archivos (en la Mac)

```bash
cd ~/ACA-2026/acambaro-modelo && git switch main && git pull --ff-only
```

```bash
scp deploy/caddy/sitio.caddy piloto-web:/tmp/sitio.caddy.nuevo
```

La versión del repositorio anterior a esta corrección y el `Caddyfile`, para comparar:

```bash
git show 1925527:deploy/caddy/sitio.caddy > /tmp/sitio.caddy.anterior && scp /tmp/sitio.caddy.anterior deploy/caddy/Caddyfile.produccion piloto-web:/tmp/
```

## 3. Respaldar y comparar (en la VM)

```bash
gcloud compute ssh piloto-web --zone=us-central1-a --project=piloto-web-armando-2026
```

```bash
sudo cp -p /etc/caddy/sitio.caddy /etc/caddy/sitio.caddy.antes-404.bak
```

```bash
sudo diff /etc/caddy/sitio.caddy /tmp/sitio.caddy.anterior && echo "IGUAL sitio.caddy"
```

```bash
sudo diff /etc/caddy/Caddyfile /tmp/Caddyfile.produccion && echo "IGUAL Caddyfile"
```

Las dos deben decir `IGUAL`. **Si aparece alguna diferencia, detente:** la VM tiene cambios que no están en el repositorio.

## 4. Validar sin activar (en la VM)

```bash
sudo sed 's|/etc/caddy/sitio.caddy|/tmp/sitio.caddy.nuevo|' /etc/caddy/Caddyfile | sudo tee /tmp/Caddyfile.prueba >/dev/null && sudo caddy validate --config /tmp/Caddyfile.prueba --adapter caddyfile
```

Debe terminar en `Valid configuration`. Si no, no instales nada.

## 5. Instalar y recargar (en la VM)

```bash
sudo install -m 644 -o root -g root /tmp/sitio.caddy.nuevo /etc/caddy/sitio.caddy
```

```bash
sudo systemctl reload caddy && systemctl is-active caddy
```

Debe decir `active`. Si la recarga da error, **no reinicies**: ve a la sección de emergencia, al final.

## 6. Verificar (en la Mac; sal de la VM con `exit`)

```bash
curl -sI https://acambaro.com.mx/ | head -1
```

```bash
curl -sI https://acambaro.com.mx/ruta-inventada-prueba | head -1
```

```bash
curl -sI https://sdda.acambaro.com.mx/ | grep -iE '^(HTTP|location)'
```

```bash
curl -sI "https://sdda.acambaro.com.mx/?utm_source=prueba" | grep -i '^location'
```

```bash
curl -s https://acambaro.com.mx/acerca-del-directorio.html | grep -c 'POR VERIFICAR'
```

```bash
curl -sI https://piloto.acambaro.com.mx/ruta-inventada-prueba | grep -iE '^(HTTP|x-robots)'
```

Esperado, en orden: `200`; `404`; `301` a `https://acambaro.com.mx/sdda/`; `https://acambaro.com.mx/sdda/?utm_source=prueba`;
`0`; `404` con `noindex, nofollow`.

Todo junto, con las rutas de WordPress y los encabezados (**en la Mac**; el script no está en la VM):

```bash
bash scripts/qa-lanzamiento.sh https://acambaro.com.mx
```

Debe terminar en `Fallas: 0`. **Con eso la instalación está completa.**

Al terminar, borra los temporales en la VM:

```bash
sudo rm -f /tmp/sitio.caddy.anterior /tmp/sitio.caddy.nuevo /tmp/Caddyfile.produccion /tmp/Caddyfile.prueba
```

## Prueba local

Sin tocar la VM (requiere Caddy; con `CADDY=/ruta/caddy` si no está instalado): `bash deploy/caddy/pruebas/probar.sh`.

---

## SOLO EN EMERGENCIA: vuelta atrás (en la VM)

> **No es un paso de la instalación.** Estos comandos la deshacen. Úsalos solo si la recarga falló o el sitio se
> comporta mal. Si el paso 6 salió bien, no los ejecutes.

```bash
sudo cp -p /etc/caddy/sitio.caddy.antes-404.bak /etc/caddy/sitio.caddy
```

```bash
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy && systemctl is-active caddy
```

Las rutas inexistentes vuelven a ir a WordPress.com. `404.html` puede quedarse publicada.
