# Sección «Aliados» de SDDA

**Preparado:** 3 de diciembre de 2026. Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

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

## Pendiente de verificar

- [x] Precios SDDA de los tres paquetes (26-dic-2026, decisión de Armando: IVA incluido, terminación 99): Arranque
      seguro $2,099; Correo con el nombre de su negocio $4,199 (hasta 3 buzones); Negocio bajo llave $7,699 (hasta
      3 personas); persona o buzón adicional $699. Horas estimadas a $1,200 la hora; medir el primer caso real.
      Sujeto, como el resto de la v0.4, al visto bueno del contador (BF-1).
- [ ] Precios personales y de empresa en proton.me. Pass Plus: la fuente trae US$1.99 y ≈US$2.99 al mes.
- [ ] Que el descuento del 40 % del enlace de Drive siga vigente.
- [ ] Unlimited no tiene enlace de afiliado propio: apunta al de Mail (`offer_id=7`).
- [ ] La pregunta «¿Ustedes pueden ver mis correos o contraseñas?» cita «nuestra política de manejo de información»:
      no existe ese documento en el repositorio.
- [ ] Umbral para cotización aparte en empresas: se publicó «equipos grandes» (no se confirmó «más de 50»).
