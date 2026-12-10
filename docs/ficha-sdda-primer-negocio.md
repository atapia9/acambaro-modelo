# Ficha de datos: SDDA como primer negocio del directorio

**Preparada:** 8 de diciembre de 2026. Estado: **escrita en el repositorio el 8-dic-2026 (opción A, categoría nueva), sin fusionar ni desplegar**. Pendientes en §2, §3 y §5.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## 1. Qué es esto

La ficha de SDDA con el mismo formato que `docs/ejemplo/directorio-ejemplo.json`, usando **solo datos que ya están
publicados en este repositorio**. Lo que no está publicado queda en blanco y marcado, no se inventa. Sirve para
mostrar en la oferta de `anunciar.html` cómo se ve una ficha real, la primera del directorio.

Hoy `data/directorio.json` está vacío (`"negocios": []`) y su regla es «solo negocios reales con autorización
documentada». La autorización de SDDA es la de su titular, Armando (ver §5).

## 2. Datos disponibles y de dónde salen

| Campo de la ficha | Valor | Fuente en el repositorio | Estado |
|---|---|---|---|
| `id` | `sdda-001` | Propuesto (los reales de la rama PROD usan CLEE o `ACA-<n>`) | Propuesto |
| `nombre` | SDDA — Servicios Digitales de Acámbaro | `scripts/seo-cabeceras.py` (JSON-LD) | Publicado |
| `giro` | Consultoría de administración y mercadotecnia | `sdda/index.html`, `llms.txt` | Publicado |
| `descripcion` | Consultoría para dueños de negocios de 5 a 50 personas: administración y cómo conseguir clientela. Primer paso: Diagnóstico Exprés gratuito de 30 minutos, por llamada o en persona. | `sdda/index.html`, `sdda/diagnostico.html` | Publicado |
| `whatsapp` | `525648589405` (+52 564 858 9405) | `contacto/index.html`, `anunciar.html` | Publicado. Lada de fuera de Acámbaro, y la propia página lo aclara |
| `telefono` | 56 4858 9405 | `citas/index.html` | Publicado (es el mismo número) |
| `correo` | ceo@acambaro.com.mx | JSON-LD, `llms.txt`, `contacto/` | Publicado |
| `web` | https://acambaro.com.mx/sdda/ | `llms.txt` | Publicado |
| `telegram` | https://t.me/AcambaroAtencionBot (atención 24/7) | `llms.txt`, `sdda/index.html` | Publicado |
| `redes` | YouTube @AcambaroComMX, Facebook, LinkedIn, Instagram @acambarocommx | `llms.txt` | Publicado |
| Localidad | Acámbaro, Guanajuato, México | JSON-LD | Publicado |
| `fecha_alta` | 2026-12-08 | Fecha de esta ficha | Propuesto |

### Lo que NO hay y no se inventó

| Campo | Situación |
|---|---|
| `direccion` (calle, número, colonia, CP) | **No existe en el repositorio.** Solo «Acámbaro, Guanajuato». Armando decide si SDDA tiene domicilio público o atiende por llamada y en persona a convenir |
| `horario` | **No está publicado.** El agendado dice «elija en el calendario» y la agenda se confirma «en un plazo de 2 días hábiles». El asistente de Telegram es 24/7, pero eso no es horario de atención humana |
| `categoria` | **Ninguna de las 10 categorías de `data/categorias.json` le queda.** Ver §4 |
| `scian_clase` | Pendiente. Los prefijos de `data/scian-categorias.json` están marcados POR VERIFICAR y no incluyen consultoría |
| `espacio_portada` | Ninguno. Los 12 espacios están `libre` y sin precio confirmado (`data/tarifas.json`) |

## 3. Dos puntos que conviene resolver antes de publicar

1. **Dos correos distintos en el sitio.** `ceo@acambaro.com.mx` (JSON-LD, `llms.txt`, contacto) y
   `armando.tapia@acambaro.com.mx` (`citas/index.html`). La ficha usa el primero porque es el que declara el sitio como
   canal oficial. Confirmar cuál va.
2. **Teléfono con lada de fuera de Acámbaro.** `anunciar.html` ya lo aclara. En una ficha de «negocio de Acámbaro» un
   vecino puede dudar. Sugerencia: poner en la descripción «Atención por WhatsApp y Telegram».

## 4. Categoría: falta una

Las 10 categorías existentes son de comercio y servicios de barrio. SDDA no cabe en ninguna. Opciones:

- **A (elegida por Armando, aplicada):** agregar una categoría «Servicios profesionales» (consultoría, contadores, abogados, diseño).
  Regla del modelo: una categoría sin fichas no se muestra, así que aparecería con 1 ficha. Está dentro de las 8 a 12
  permitidas (pasaría de 10 a 11).
- **B:** meterla en «Para la casa y servicios». No encaja con «agua, gas, plomeros…» y confunde.
- **C:** dejarla **sin categoría**. El modelo lo permite: aparece en el buscador y en su ficha, no en la rejilla.
  No requiere cambiar nada.

## 5. Autorización

Para que `data/directorio.json` la acepte hacen falta los datos de la tabla `publicacion` / `fichas`:

| Dato | Valor |
|---|---|
| Representante | Armando Tapia (titular de SDDA). **Confirmar nombre completo y cargo tal como se registran** |
| Medio | **Por definir.** Armando pidió esta ficha por chat con Claude Code; el esquema solo admite `en_persona`, `whatsapp`, `correo`, `formulario` o `telefono`. Elegir el que corresponda |
| Fecha | 2026-12-08 (la de la petición) |
| Campos aprobados | Todos los de §2 marcados «Publicado» |
| Token | Se emite al reclamar la ficha; se entrega una vez y solo se guarda su huella. No va en este documento |

Esto se registra en la base de la VM o en `acambaro-db`, **no** en este repositorio (`docs/decision-dueno-de-la-ficha.md`
§3): aquí solo va la ficha pública.

## 6. Ficha lista para `data/directorio.json`

Con la opción A: `categoria` = `servicios-profesionales`. Los campos vacíos se omiten, no se rellenan. Ya está en
`data/directorio.json`.

```json
{
  "id": "sdda-001",
  "nombre": "SDDA — Servicios Digitales de Acámbaro",
  "giro": "Consultoría de administración y mercadotecnia",
  "categoria": "servicios-profesionales",
  "descripcion": "Consultoría para dueños de negocios de 5 a 50 personas: cómo se administra el negocio y cómo se consigue clientela. El primer paso es un Diagnóstico Exprés gratuito de 30 minutos, por llamada o en persona. Atención por WhatsApp y por Telegram, a cualquier hora.",
  "telefono": "564 858 9405",
  "whatsapp": "525648589405",
  "web": "https://acambaro.com.mx/sdda/",
  "espacio_portada": null,
  "fecha_alta": "2026-12-08"
}
```

Notas sobre el formato:

- El ejemplo trae `ficticio: true`. Esta **no** lleva ese campo porque es un negocio real.
- `direccion`, `horario` y `categoria` se omiten hasta que existan. `assets/js/directorio.js` solo pinta la fila si el
  campo viene (líneas 337-338). **Falta probarlo en el navegador** con una ficha real sin categoría.
- `web` no está en el ejemplo, pero `directorio.js:418` sí tiene la fila «Sitio web» (en el formato de la rama PROD).
  Confirmar que también la pinta con `data/directorio.json`.

## 7. Cómo entra a la oferta

La oferta del directorio es `anunciar.html` (tres niveles: portada, categoría y ficha básica). SDDA entra como **ficha
básica, que es gratis** (`data/tarifas.json`, `ficha-basica`, `firme`). Texto propuesto para el bloque de ejemplo:

> **Así se ve una ficha.** SDDA es el primer negocio del directorio. La ficha básica no cuesta: nombre, a qué se
> dedica, descripción, WhatsApp y teléfono. El lugar en portada o en categoría es aparte.

Con esto SDDA **no** ocupa espacio de portada ni de categoría, así que no cambia los 12 lugares ni sus precios.

## 8. Qué sigue

1. Armando confirma: correo (§3.1), categoría (§4), si hay dirección y horario públicos, y nombre y cargo (§5).
2. Se escribe la ficha en `data/directorio.json` y se agrega el bloque a `anunciar.html`.
3. Se prueba en local una ficha sin dirección ni horario, y se revisa la portada en celular.
4. Al fusionar, se regenera `sitemap.xml` y se actualiza `deploy/ESTADO.md`.
