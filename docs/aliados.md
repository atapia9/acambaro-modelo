# Sección «Aliados» de SDDA

**Preparado:** 3 de diciembre de 2026. Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por [nombre].

## Reglas

- Solo se publica un aliado con acuerdo vigente. Hoy: **Proton** (afiliado, `aff_id=17157`).
- Sin logotipos, colores de marca ni capturas de un aliado sin autorización.
- No se crean páginas vacías ni «próximamente».
- Nunca prometer anonimato total ni «100 % seguro». No usar la VPN para ver contenido bloqueado de otros países.
- Enlaces de afiliado: `rel="sponsored noopener"`. Planes para empresa: `rel="noopener"`.

## Cómo se edita

Las listas (aliados, planes, paquetes, tabla comparativa y preguntas) salen de `data/aliados.json` y
`data/proton.json`. Después de editar un JSON:

```bash
python3 scripts/aliados-generar.py .     # reescribe lo que va entre los marcadores ALIADOS del HTML
python3 scripts/seo-cabeceras.py .       # actualiza las preguntas del JSON-LD
```

El resto del texto se edita directamente en el HTML. `data/` se publica: no poner ahí notas internas.

## Cómo agregar un aliado

1. Un renglón en `data/aliados.json` con `"estado": "vigente"`.
2. Su página en `sdda/aliados/<id>.html` (copiar la de Proton) y su `data/<id>.json`.
3. Registrar la página en `scripts/aliados-generar.py` y `scripts/seo-cabeceras.py`, `sitemap.xml`, `llms.txt`,
   el paso «Verificar» del workflow y `scripts/qa-lanzamiento.sh`.
4. En `assets/js/analitica.js`, reconocer los dominios de sus enlaces.

## Opinat: borrador sin publicar

`sdda/aliados/opinat.html` y `data/opinat.json` existen solo en la rama local `sdda-aliados-opinat`.
**No subir la rama ni fusionarla sin acuerdo firmado:** el repositorio es público, y `scripts/deploy-piloto.sh`
publica por patrón todo `sdda/aliados/*.html` y `data/*.json`. Los pendientes se llevan fuera del repositorio.

Al firmar: `estado` a `vigente` en ambos JSON; definir la relación (afiliado o embajador) y los precios SDDA;
quitar `noindex` y la franja de borrador; agregar a sitemap, `llms.txt`, workflow y `qa-lanzamiento.sh`.

## Pendiente de verificar

- [ ] Precios SDDA de los tres paquetes: sin definir; la página dice «se lo decimos antes de empezar». Al fijarlos,
      ponerlos en `precio_sdda` de `data/proton.json` y agregarlos como `Offer` en `scripts/seo-cabeceras.py`.
- [ ] Precios personales y de empresa en proton.me. Pass Plus: la fuente trae US$1.99 y ≈US$2.99 al mes.
- [ ] Que el descuento del 40 % del enlace de Drive siga vigente.
- [ ] Unlimited no tiene enlace de afiliado propio: apunta al de Mail (`offer_id=7`).
- [ ] La pregunta «¿Ustedes pueden ver mis correos o contraseñas?» cita «nuestra política de manejo de información»:
      no existe ese documento en el repositorio.
- [ ] Umbral para cotización aparte en empresas: se publicó «equipos grandes» (no se confirmó «más de 50»).
