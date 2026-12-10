# Blog y feed RSS

**Preparado:** 6 de diciembre de 2026. Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## Qué hay

| Pieza | Dónde | Para qué |
| :--- | :--- | :--- |
| Entradas (fuente única) | `data/blog.json` | Título, fecha, resumen y cuerpo de cada entrada |
| Generador | `scripts/blog-generar.py` | Escribe el índice, una página por entrada, el feed y las URL del sitemap |
| Índice | `/blog/` | Lista de entradas, con enlace de suscripción |
| Entradas | `/blog/<slug>/` | Una página por entrada, con `BlogPosting` y migas en JSON-LD |
| Feed RSS 2.0 | `/blog/feed.xml` | Lo que se reparte a lectores y agregadores (texto completo en `content:encoded`) |
| Autodescubrimiento | `<link rel="alternate" type="application/rss+xml">` en todas las páginas | Los lectores encuentran el feed pegando cualquier URL del sitio |

## Cómo publicar una entrada

1. Agrega un objeto al arreglo `entradas` de `data/blog.json` (`slug` en minúsculas y guiones, `fecha` AAAA-MM-DD,
   `hora` opcional HH:MM (por omisión 12:00; el feed la usa como `pubDate`, útil si un lector solo toma entradas nuevas),
   `resumen` de una o dos frases, `cuerpo` como lista de bloques HTML). Los enlaces del cuerpo son relativos a
   `/blog/<slug>/` (por ejemplo `../../contacto/`); en el feed se vuelven absolutos solos.
2. Corre `python3 scripts/blog-generar.py` (se puede repetir; no duplica nada).
3. Revisa en local (`python3 -m http.server`) y haz commit de `data/blog.json`, `blog/` y `sitemap.xml`.
4. El push a `main` lo publica en el piloto (`scripts/deploy-piloto.sh` ya incluye `blog/`).

## Lo que conviene saber

- **`/feed/` sigue yendo a WordPress.** La regla 5 de `deploy/caddy/sitio.caddy` manda lo que no existe aquí a
  WordPress.com, y `/feed/` es el feed del blog de allá. El feed nuevo está en `/blog/feed.xml`; no lo pisé para no
  cortar a quien ya está suscrito al viejo. Cuando se apague el reenvío a WordPress, se puede agregar
  `redir /feed /blog/feed.xml 301` en esa regla.
- **Las entradas viejas de WordPress no se migraron.** Siguen viviendo en WordPress mientras dure la transición.
- **Hay una sola entrada de arranque**, redactada con lo que ya dicen `acerca-del-directorio.html` y las preguntas
  frecuentes. Es un borrador para revisar y reemplazar.
- Después del corte: validar el feed en <https://validator.w3.org/feed/> y volver a enviar el sitemap en Search Console.
