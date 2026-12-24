# Auditoría de prelanzamiento: plan de corrección (2 dic 2026 – 15 ene 2027)

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

Fuente: «Auditoría de Lanzamiento acambaro.com.mx» (2-dic-2026). Rama de trabajo: `auditoria-lanzamiento`, fusionada a `main` y publicada en el piloto el 2-dic-2026.
Comprobación automática: `scripts/qa-lanzamiento.sh [url]`.

## Hallazgos que no coinciden con lo comprobado el 2-dic-2026

| La auditoría dice | Comprobado |
| :--- | :--- |
| `piloto.acambaro.com.mx` inaccesible | Responde 200 con HSTS, CSP y `X-Robots-Tag: noindex`; `robots.txt` y `sitemap.xml` también. Fue una limitación de la herramienta del auditor. |
| Producción sin aviso de privacidad | WordPress ya tiene `/aviso-de-privacidad/` (26-nov) y `/contacto/` lo enlaza. |
| Migración a Netlify o Cloudflare Pages (`_headers`, `_redirects`) | El sitio corre en la VM con Caddy: encabezados y redirecciones van en `deploy/caddy/sitio.caddy`. |
| Responsable: «Servicios Digitales de Acámbaro, S.A.S.» | Los avisos publicados el 25 y 26-nov nombran a una persona física con actividad empresarial. **Decidido (D1, 23-dic-2026): persona física.** La página `/about/` actual sí dice S.A.S. |

## Decisiones que faltan

- **D1. Razón social: resuelta (23-dic-2026).** Persona física con actividad empresarial, con el nombre legal de Armando. El aviso ya lo dice así.
- **D2. Domicilio.** Se usó el domicilio fiscal ya publicado en el aviso del Diagnóstico exprés (Ocoyoacac). **Confirmado por Armando el 23-dic-2026.**
- **D3. Entradas del blog: resuelta (2-dic). No se migran.** Mientras exista la regla de transición de `sitio.caddy`, sus enlaces siguen yendo a WordPress.com; si se quita la regla o se cierra ese sitio, darán 404.
- **D4. Precios** de `data/tarifas.json`: siguen marcados «precio de prueba». Confirmar o dejar «por definir».
- **D5. Rama `PROD` (DENUE): resuelta (23-dic-2026).** Las fichas enmascaradas salen con el corte, sin esperar la revisión legal. Lo que decía: publica fichas sin autorización previa. La auditoría pide autorización documentada por negocio (§5 y batería 2). Resolver con la revisión legal antes de fusionar; esta rama toca los mismos archivos, así que habrá conflictos al unirlas.

## Calendario

Estado: ✅ hecho y publicado en el piloto · ⬜ pendiente. «Tú»: requiere a Armando o una persona.

### Fase 1 · 3–9 dic · Desbloqueo, limpieza y cumplimiento

| Estado | Tarea | Quién |
| :-: | :--- | :--- |
| ✅ | Acceso a piloto verificado | — |
| ✅ | Purga de fichas ficticias y espacios de ejemplo; número de WhatsApp de ejemplo y textos de «modelo» retirados | Claude |
| ✅ | Aviso: ley del 20-mar-2025, responsable, domicilio, finalidades necesarias y adicionales, ARCO, SABG | Claude |
| ✅ | Deslinde del Gobierno Municipal y enlaces legales en los pies | Claude |
| ⬜ | Revisión legal del aviso (puntos de `docs/aviso-de-privacidad-revision.md`; transferencias, art. 35) | Tú |
| ✅ | Decidir D1, D2 y D5 (23-dic-2026) | Tú |
| ✅ | Publicado en el piloto (fusionado a `main`) | Claude, autorizado |

### Fase 2 · 10–16 dic · Redirecciones, encabezados y correo

| Estado | Tarea | Quién |
| :-: | :--- | :--- |
| ✅ | Páginas `/contacto/`, `/preguntas-frecuentes/` (sin píxeles) y `404.html`; 301 de `/about/` a `/sdda/` | Claude |
| ✅ | `sitio.caddy` validado e instalado en la VM; `/about/` responde 301 a `/sdda/`. Respaldo: `/etc/caddy/sitio.caddy.antes-auditoria.bak` | Claude, autorizado |
| ✅ | Encabezados de seguridad (ya activos en la VM) | — |
| — | Redirecciones 301 propias de las 9 entradas: descartadas (D3) | — |
| ⬜ | Correo: solo existen `ceo@`, `privacidad@` y `armando.tapia@`; `contacto@` e `informacion@` no se crearán y el sitio usa `ceo@` como correo general. Corregir también `/preguntas-frecuentes/` en WordPress, que aún muestra `contacto@` | Claude (sitio) / Tú |
| ⬜ | Proton: desactivar el catch-all | Tú |
| ⬜ | DNS: quitar `include:spf.bluetie.com` del SPF (confirmar antes que nada envía por BlueTie); agregar `rua=` al DMARC | Tú |
| ⬜ | Enviar el aviso a la UAIP (borrador abajo) | Tú |
| ⬜ | Prueba real de extremo a extremo de diagnóstico y alta, con llegada del correo | Tú / Claude |

### Fase 3 · 17–23 dic · QA móvil y negocios reales

| Estado | Tarea | Quién |
| :-: | :--- | :--- |
| ⬜ | Cargar negocios reales con constancia de autorización (fecha, hora, medio) en cada categoría | Tú |
| ⬜ | Revisar pre-reservas o pagos del mural y ofrecer equivalencia o reembolso | Tú |
| ⬜ | Lighthouse móvil (LCP ≤ 2.5 s, CLS ≤ 0.1, accesibilidad ≥ 90), 360×800, áreas táctiles de 44 px | Claude |
| ⬜ | Datos estructurados `LocalBusiness` e `ItemList` y quitar `noindex` de categoría y ficha cuando haya fichas reales | Claude |
| ⬜ | Divulgación de enlaces de afiliado en la entrada de privacidad digital; vigencia de la alianza HumanD | Tú |
| ⬜ | Marca heredada: blogs `*.wordpress.com`, infoisinfo, biografías de YouTube y Facebook, prototipo `atapia9.github.io/acambaro-main/` | Tú |

### Fase 4 · 24–30 dic · Congelamiento y DNS

| Estado | Tarea | Quién |
| :-: | :--- | :--- |
| ⬜ | 28–29 dic: respaldo completo de WordPress.com (XML, medios, URLs) y TTL a 300 s sin tocar MX, SPF, DKIM, DMARC | Tú |
| ⬜ | Configurar GA4 (antes del 31-dic) | Tú |
| ⬜ | **30 dic, Go / No-Go:** QA sin fallas, cero ficticios, aviso revisado y formularios probados, 301 sobre las páginas del inventario (las entradas no se migran), sin catch-all | Tú |

### Fase 5 · 31 dic – 15 ene · Corte y seguimiento

| Estado | Tarea | Quién |
| :-: | :--- | :--- |
| ⬜ | Corte con `deploy/CORTE-PRODUCCION.md` (vuelta atrás en menos de 15 min) | Tú |
| ⬜ | Primeros 60 min: `scripts/qa-lanzamiento.sh https://acambaro.com.mx`, envío real, rebote de `contraloria@`, Search Console | Tú / Claude |
| ⬜ | Hasta el 15-ene: errores 404, redirecciones y entrega de correo. WordPress.com activo al menos 30 días | Tú |

## Borrador para uaip@acambaro.gob.mx (no enviado)

> **Asunto:** Errata de dominio de correo en formatos publicados en transparencia
>
> Buen día. En formatos publicados en abril de 2026 en transparencia.acambaro.gob.mx (concesión de mercados,
> reposición de certificado, refrendo anual y designación de beneficiario) aparece el correo
> contraloria@acambaro.com.mx. El dominio acambaro.com.mx es privado y no pertenece al Gobierno Municipal, por lo que
> los mensajes enviados a esa dirección no llegan a la Contraloría. Les sugerimos corregirlo al dominio oficial.
> Quedo atento a su acuse. — Jesús Armando Tapia Gallegos, acambaro.com.mx

Antes de enviarlo, abrir los cuatro PDF y confirmar la errata: Claude no los revisó.
