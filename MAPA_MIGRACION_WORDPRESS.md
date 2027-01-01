# Mapa de migración: WordPress.com → sitio nuevo

**Fecha:** 10 de diciembre de 2026. **Fuente:** API pública de WordPress.com y respaldo de hoy
(`amm.py backup --ejecutar`, sin WXR). Se regenera con `amm.py extract` y `amm.py transform`; el mapa vivo
queda en `ACAMBARO_MIGRATION_MANAGER/trabajo/transformacion/mapa-redirecciones.csv`.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## 1. Cómo funciona hoy WordPress

`acambaro.com.mx` es un sitio de **WordPress.com** (no un WordPress propio): no hay acceso a la base de datos,
al servidor ni a plugins de servidor. El dominio también está registrado ahí y ahí vive su DNS. El sitio tiene
la dirección interna `jatapia99-tvcaz.wordpress.com`, que hoy redirige con 301 al dominio.

**El directorio no está en WordPress.** Las fichas nunca vivieron ahí: su dueña es la base de la VM
(`docs/decision-dueno-de-la-ficha.md`). Por eso esta migración no traslada registros de negocios.

## 2. Qué hay y qué se hace

Acciones: **Migrar** (mismo contenido en el sitio nuevo) · **Transformar** (equivalente con otra forma o ruta) ·
**Integrar mediante API** · **Mantener temporalmente en WordPress** · **Archivar** (solo en el respaldo) ·
**Descartar** (con justificación).

| Elemento | Cantidad | Acción | Destino o justificación |
| :--- | :-: | :--- | :--- |
| Portada `/` | 1 | Transformar | Portada nueva del directorio, misma ruta |
| Página `/aviso-de-privacidad/` | 1 | Transformar | 301 a `/aviso-de-privacidad.html` (ya en `sitio.caddy`) |
| Página `/contacto/` | 1 | Migrar | `/contacto/` propia, misma ruta (200) |
| Página `/preguntas-frecuentes/` | 1 | Migrar | `/preguntas-frecuentes/` propia, misma ruta (200) |
| Página `/about/` | 1 | Transformar | 301 a `/sdda/` (ya en `sitio.caddy`) |
| Entradas del blog | 9 | **Mantener temporalmente** | Decisión D3 (2-dic): no se migran; 302 a WordPress.com mientras dure la transición. El blog nuevo (`/blog/`, 5 entradas) es independiente |
| Categorías | 15 (8 en uso) | Mantener temporalmente | Archivos de categoría de esas entradas; el blog nuevo no tiene categorías |
| Etiquetas | 31 (0 en uso) | Descartar | Ninguna entrada las usa |
| Imágenes y archivos (`/wp-content/uploads/`) | 2 referidas; la biblioteca completa solo con WXR | Mantener temporalmente y archivar | 302 a WordPress.com; copia en el respaldo |
| Feed `/feed/` | 1 | Mantener temporalmente | Al retirar WordPress: 301 a `/blog/feed.xml` (`docs/blog.md`) |
| Páginas de autor `/author/*` | — | Descartar | El sitio nuevo no tiene autores; 301 a `/` |
| URLs | 14 en el sitemap | Ver tabla 3 | Las 14 tienen fila en el mapa |
| Metadatos y SEO (título, descripción, canónica) | 13 | Archivar | Guardados en el inventario; las páginas propias tienen los suyos (`scripts/seo-cabeceras.py`) |
| Usuarios y roles | POR VERIFICAR (API: 401) | Descartar | El sitio nuevo no tiene cuentas; quedan en WordPress.com |
| Comentarios | POR VERIFICAR (solo con WXR) | Archivar | El sitio nuevo no tiene comentarios |
| Formularios de WordPress | POR VERIFICAR | Transformar | Sustituidos por `/api/diagnostico` y `/api/levantamiento` (en producción desde el 28-nov) |
| Registros empresariales | 0 | No aplica | Nunca estuvieron en WordPress |
| Datos personalizados (CPT, campos) | 0 conocidos | No aplica | El CPT `anunciante` de `A-WORDPRESS.md` nunca se creó |
| Plugins | POR VERIFICAR (panel) | Descartar | Su función (SEO, formularios, estadísticas) ya la cubre el sitio nuevo |
| Redirecciones existentes | `jatapia99-tvcaz.wordpress.com` → dominio | Transformar | Se invierte en el paso 1 del corte |
| Analítica (Jetpack Stats) | 1 | Archivar | Exportar el histórico si se quiere la línea base; GA4 y eventos propios desde el corte |
| Integraciones (Jetpack, redes) | POR VERIFICAR | Mantener temporalmente | Mientras WordPress.com siga activo |
| DNS y registro del dominio | 1 | **Mantener** | Solo cambia el A de `@` (y `www`); MX, SPF, DKIM, DMARC, Resend y verificaciones no se tocan |

## 3. Mapa de URLs (generado y validado contra el piloto)

| Ruta en WordPress | Acción | Código | Destino |
| :--- | :--- | :-: | :--- |
| `/` | Migrar (equivalente) | 200 | `/` |
| `/aviso-de-privacidad/` | Transformar | 301 | `/aviso-de-privacidad.html` |
| `/about/` | Transformar | 301 | `/sdda/` |
| `/diagnostico/` | Transformar | 301 | `/sdda/diagnostico.html` |
| `/contacto/` | Migrar | 200 | `/contacto/` |
| `/preguntas-frecuentes/` | Migrar | 200 | `/preguntas-frecuentes/` |
| `/2026/11/29/vista-previa-nuevo-sitio-acambaro/` | Mantener en WP | 302 | WordPress.com, misma ruta |
| `/2026/11/25/diagnostico-expres/` | Transformar | 301 | `/diagnostico-expres/` (conserva la UTM) |
| `/2026/11/20/oferta-especial-conexion-emprendedora-unadm-2026/` | Mantener en WP | 302 | Igual |
| `/2026/09/06/directorio-negocios-enero-2027/` | Mantener en WP | 302 | Igual |
| `/2026/04/07/privacidad-digital-para-directivos-alternativa-segura-a-gmail/` | Mantener en WP | 302 | Igual |
| `/2026/02/20/impulsa-la-transformacion-digital-…-recursos-humanos/` | Mantener en WP | 302 | Igual |
| `/2025/11/25/video-explicativo-del-proyecto/` | Mantener en WP | 302 | Igual |
| `/2025/11/05/✈️-de-american-airlines-a-acambaro-com-mx-…/` | Mantener en WP | 302 | Igual |
| `/2025/07/30/vision-espacio-digital-permanente-acambaro/` | Archivar | 404 | Ya no está publicada en WordPress.com (1-ene-2027) |
| `/category/acambaro-com-mx/` y `/category/noticias-y-actualizaciones-del-proyecto/` | Mantener en WP | 302 | Igual; las demás categorías no tienen entradas: 404 |
| `/feed/` | Mantener en WP | 302 | Igual; después 301 a `/blog/feed.xml` |
| `/wp-content/uploads/*` | Mantener en WP | 302 | Igual |
| `/author/*` y cualquier otra ruta inexistente | Descartar | 404 | `404.html` propia |

**Actualizado el 1-ene-2027.** Las filas de 301 están en `deploy/caddy/sitio.caddy` (regla 4). Las de 302 son la lista
cerrada de la regla 5; lo que no está en ella da 404 (regla 5 bis). Antes del cambio, `amm.py validate` las probó contra el piloto: 26 de 26 correctas.

## 4. Si se revoca D3 (migrar las entradas)

`migrar_entradas: true` en la configuración y luego `transform` → `migrate --ejecutar --destino repo --confirmar`
→ `python3 scripts/blog-generar.py` → PR. El mapa cambia solo: cada entrada pasa a **301 a `/blog/<slug>/`** y
`redirecciones-propuestas.caddy` trae las líneas `redir` que hay que copiar en `sitio.caddy`. Ya está simulado
en `trabajo/preparacion/` (9 entradas, 2 imágenes). Hay que revisar a mano las 2 entradas sin texto y la del video.

## 5. Tipo de migración recomendado

**Híbrida y progresiva.** Total no conviene (D3, y las entradas viejas no son del producto nuevo); solo
progresiva tampoco (el dominio cambia de golpe). El sitio nuevo toma el dominio el 30-dic y WordPress.com queda
como origen de lo no migrado al menos 30 días.

## 6. Lo que impide apagar WordPress.com

1. Las 9 entradas, sus categorías, `/feed/` y `/wp-content/uploads/` dependen de él (302).
2. **El registro del dominio y su DNS están en WordPress.com.** Apagar el sitio no debe cancelar el dominio: el
   plan del dominio se mantiene aunque se cierre el sitio. Confirmar en el panel antes de cerrarlo.
3. Es la vuelta atrás de los primeros 30 días (`PLAN_ROLLBACK.md`).

Para apagarlo: decidir archivar o migrar cada entrada, quitar la regla 5 de `sitio.caddy` (sus rutas darán
404), agregar `redir /feed /blog/feed.xml 301`, y repetir `amm.py validate --base https://acambaro.com.mx`.
