# Bitacora de retroalimentacion

Registro de cada revision del modelo y de que cambio por cada comentario.
Este archivo crece con cada revision. Es evidencia de metodo.

Los revisores se identifican con un numero ("revisor externo 1", etc.). No se ponen
sus nombres en este repositorio publico.

---

## Revision 01 — revisor externo 1

- **Fuente:** revisor externo, conversacion de WhatsApp.
- **Fecha:** 3 de septiembre de 2026.
- **Metodo:** respondio las tres preguntas de la nota de retroalimentacion sobre el
  primer modelo (portada anterior, con la parrilla de anunciantes arriba).

### Palabras textuales

**P1 — que entendio en 15 segundos:**
> "es una pagina que vende anuncios"

**P2 — sobre los 12 lugares:**
> "caben mas... pero depende a quien esta disenada... la mayoria accesan por telefono .. entonces .. caben menos"
> "ademas necesitas crear categorias"

**P3 — que le estorba o no entiende:**
> "desde el punto de vista de consumidor no se que voy a encontrar en esa pagina.. es decir.. es una pagina de turismo??? que espero de esa pagina??? lo que daria entendimiento seria las categorias"

### Diagnostico

El primer modelo abria con la parrilla de anunciantes. Un consumidor entendia
"vende anuncios" y no "aqui encuentro negocios de mi ciudad". Faltaban categorias,
que son lo que le diria de que trata el sitio.

### Que cambio por cada comentario

| Comentario del revisor | Cambio en el modelo |
|---|---|
| "es una pagina que vende anuncios" (no entendio que es un directorio) | Nuevo orden de la portada: primero un H1 que responde "que encuentro aqui" ("El directorio de negocios de Acámbaro"), luego una linea de apoyo que dice para quien es. La parrilla de anunciantes deja de abrir la pagina. |
| "lo que daria entendimiento seria las categorias" / "necesitas crear categorias" | La **rejilla de categorias** pasa a ser el contenido principal de la portada, arriba de todo lo demas. Nuevo `data/categorias.json` con 10 categorias en palabras de vecino ("Talleres y refacciones", no "servicios de reparacion automotriz"). Cada tarjeta dice cuantos negocios tiene. Una categoria sin negocios no se muestra. Cada categoria tiene su URL: `/categoria.html?c=slug`. |
| "es una pagina de turismo???" (no sabia que esperar) | El H1, la linea de apoyo y las categorias juntas dejan claro en la primera pantalla que es un directorio de negocios locales, no turismo. Verificado en 380x740 (ver `verificacion-fold.md`). |
| "la mayoria accesan por telefono.. entonces.. caben menos" | En celular la banda de destacados muestra 6 y un enlace "ver los demas"; en pantallas anchas se muestran todos. Los 12 lugares y `total_portada` no cambian: el ajuste es de presentacion en pantalla chica, no de inventario. |
| "es una pagina que vende anuncios" (la banda de pago se leia como todo el sitio) | La banda de destacados lleva un encabezado que la declara: "Espacio de anunciante: estos negocios pagan por aparecer aqui. El resto del directorio es gratuito." |
| (implicito) no habia por donde empezar a buscar | Se agrega un buscador simple arriba: por nombre y por categoria. |

### Pendiente para que el revisor lo corrija

- El conjunto de 10 categorias y sus nombres/descripciones son una propuesta a partir
  de los giros tipicos de una ciudad de este tamano. Falta que Armando (y en su caso
  el revisor) los ajuste a lo que de verdad hay en Acámbaro.

---

## Revision 02 — benchmark de precios v1

- **Fuente:** estudio "SDDA Pricing Benchmark: Acámbaro and Southern Guanajuato Market
  Analysis 2026", version 1.0.
- **Fecha:** 3 de septiembre de 2026.
- **Archivo completo:** `docs/benchmark-precios-v1.md` (guardado como evidencia de la
  decision P6, tal como el propio estudio marca en su seccion 10).

### Que dice el estudio

- Los precios de SDDA estan **congelados hasta P6 (31 dic 2026)** o hasta que se dispare
  la regla de ajuste por comportamiento de prospectos (Doc 04 §5). El estudio es
  **insumo de esa decision, no la decision** (§0.2, §10).
- Aun asi documenta que el prototipo esta **subvaluado**, sobre todo el Taller
  ($9,999 contra un piso de mercado de $15,000), y propone una columna de precios v2.

### Que cambio (override consciente de la regla de congelamiento)

Armando decidio de forma explicita adoptar de una vez la columna "Propuesto" de la §2
en las paginas de SDDA del prototipo (`sdda/index.html`, `sdda/servicios.html`). Queda
registrado como decision suya, no como aplicacion automatica del estudio.

| Servicio | Antes | Ahora | Fuente del rango (§2 / §7 del estudio) |
|---|---|---|---|
| Diagnostico expres 45 min | Gratis | Gratis (sin cambio) | Gancho estandar |
| Mapa de Oportunidades | $4,900 · acreditable 60 dias | **$6,900 · 100% acreditable a 30 dias** | Diagnostico PyME con reporte 10-15 pp: $8,000–$15,000 (magokoro.mx) |
| Taller | $9,999 | **$16,900** | Taller IA in-company: $15,000–$90,000; ejecutivo 3-4 h $15,000–$35,000 (100x.mx, innovaycree.com) |
| Sprint | $24,900 | **$29,900** | Automatizacion n8n PyME: $30,000–$80,000 (gabrielneuman.com) |
| Acompanamiento | $18,900/mes | **$14,900/mes** | Iguala consultoria MX $6,000–$12,000/mes; community management promedio $12,000 (praxiumconsultores.com, Shortway) |

### Lo que NO cambio

- `data/tarifas.json` (tarifas del anunciante del portal): el estudio no encontro **ni una
  sola tarifa publica** en el anillo 1. Siguen como "precio de prueba". Se desbloquean
  con la llamada 3 de la §9 del estudio (Guanajuato Sur Noticias / A La Una Noticias).
- Hosting, correo, sitio WordPress y los servicios nuevos 8-9 (pauta e intermediacion):
  no estan en las paginas del prototipo; no se tocaron.

### Aclaracion agregada a la oferta

En `sdda/servicios.html` se explico en palabras llanas como funciona el pago acreditable
del Mapa: se paga al inicio; si contrata un Sprint o un Acompanamiento dentro de 30 dias,
los $6,900 se descuentan completos de ese servicio; pasados los 30 dias, el descuento ya
no aplica. La linea de `sdda/index.html` se ajusto para decir lo mismo en corto.

### PENDIENTE — cuestionar este ajuste en P6 (revisar a mas tardar 31 dic 2026)

Este ajuste de precios es **provisional**. En P6 hay que decidir a conciencia si se
mantiene o se re-ajusta, con la regla del Doc 04 §5:

- **Mantener** los precios v2 si, tras enviar 3 propuestas, hubo hasta 2 rechazos por
  precio o el prospecto acepto negociando.
- **Bajar / re-ajustar** si hubo **3 rechazos seguidos por precio** despues de 3 propuestas.
- **Subir** si hubo **3 aceptaciones sin que el prospecto negociara** el precio.
- Si a 31 dic 2026 no se han enviado 3 propuestas, la decision se pospone hasta tenerlas:
  no se re-ajusta por falta de datos.

Registrar aqui el resultado cuando se resuelva.

---

## 2026-12-02 — Catálogo homologado v0.3 publicado en las páginas de SDDA

**Decisión de Armando (2 dic 2026):** se conservan los precios v2 ya publicados
(Mapa $6,900, Taller $16,900, Sprint $29,900, Acompañamiento $14,900 al mes) y se agregan
los servicios que faltaban en el sitio, con precios del catálogo homologado:

| Servicio | Precio (MXN + IVA) |
|---|---|
| Consultoría 1:1, 60 min | $1,200 |
| Diagnóstico Empresarial 360° | $2,490 |
| Ponencia, 45-60 min, presencial | $5,990 |
| Capacitación Ejecutiva y Empresarial, 3 h, hasta 10 personas | $7,490 |
| Impulso Digital para PyMEs | $10,990 |

Base de los precios nuevos: tarifa de MXN 1,200 por hora × horas estimadas, contrastada con
una infografía de tarifas de ponencias, talleres y consultoría ajustada al sur de Guanajuato
(factor regional 0.40, tipo de cambio de trabajo 1 USD = 19 MXN). Fuente de verdad: Notion ›
SDDA › «Catálogo homologado de servicios y tarifas (v0.3)».

Cambios en el repo: `sdda/index.html` y `sdda/servicios.html` (diez servicios y fecha de
actualización visible), `llms.txt` y `sitemap.xml` (lastmod 2026-12-02).

La revisión P6 de arriba sigue vigente y ahora incluye también los cinco precios nuevos.
