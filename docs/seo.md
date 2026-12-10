# SEO, GEO y robots del sitio

**Preparado:** 29 de noviembre de 2026. Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## Qué hay

| Pieza | Dónde | Para qué |
| :--- | :--- | :--- |
| Títulos y descripciones con acentos ("Acámbaro") | `<head>` de cada página | Coinciden con lo que la gente escribe en Google |
| URL canónica a `https://acambaro.com.mx/...` | `<head>` | Google atribuye todo al dominio real, no al piloto |
| Open Graph y tarjeta grande | `<head>` + `assets/img/og-acambaro.png` (1200×630) | Vista previa al compartir en Facebook, WhatsApp, LinkedIn y X |
| Datos estructurados (JSON-LD de schema.org) | `<head>` | Organización, sitio web, SDDA como servicio profesional, catálogo de servicios con precios, migas de pan |
| `robots.txt` | raíz | Permite todo menos `/api/`; permite de forma explícita a los rastreadores de buscadores e IA; apunta al sitemap |
| `sitemap.xml` | raíz | Las 12 páginas indexables |
| `llms.txt` | raíz | Resumen del sitio para asistentes de IA (GEO): qué es, dónde, precios, enlaces |
| `apple-touch-icon.png` y `theme-color` | `<head>` | Ícono al guardar en la pantalla de inicio del celular |

Todo lo del `<head>` lo genera `scripts/seo-cabeceras.py` (entre `<!-- SEO: inicio -->` y `<!-- SEO: fin -->`).
Para cambiar un título, una descripción o los datos estructurados, edita el script y corre
`python3 scripts/seo-cabeceras.py .`; se puede correr varias veces.

## Aliados (3-dic-2026)

`/sdda/aliados/` y `/sdda/aliados/proton.html` llevan canónica, Open Graph (imagen general) y migas de pan; la de
Proton además `FAQPage`, generado desde `data/proton.json`. Los productos de Proton **no** se marcan como `Product`
(no son de SDDA) y los paquetes SDDA se agregan como servicios solo cuando tengan precio. Ver `docs/aliados.md`.

## Telegram (8-dic-2026)

`llms.txt` menciona la atención 24/7 por Telegram. No se agregó `contactPoint` al JSON-LD: `seo-cabeceras.py` no usa
ese campo. La entrada del blog sobre atención fuera de horario lleva canónica, Open Graph general y `BlogPosting`.

## Lo que está apagado a propósito

- **El piloto no se indexa.** Caddy manda `X-Robots-Tag: noindex, nofollow` en `piloto.acambaro.com.mx`. Así Google no
  duplica el sitio antes del corte. Todo lo de arriba empieza a contar cuando `acambaro.com.mx` apunte a esta VM
  (`deploy/CORTE-PRODUCCION.md`).
- **`categoria.html` y `negocio.html` llevan `noindex, follow`.** Hoy muestran fichas de ejemplo. Cuando haya fichas
  reales: quitar el `robots` de esas dos en el script y generar una página por categoría (o agregar sus URL al sitemap).

## Después del corte

1. En Google Search Console (la propiedad del dominio ya está verificada por DNS): enviar `https://acambaro.com.mx/sitemap.xml`.
2. Revisar con la [prueba de resultados enriquecidos](https://search.google.com/test/rich-results) la portada, `/sdda/` y `/sdda/servicios.html`.
3. Hacer lo mismo en Bing Webmaster Tools (también verificado por DNS).
4. Actualizar el `lastmod` del sitemap cuando cambie una página.
