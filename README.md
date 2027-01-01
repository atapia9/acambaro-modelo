# Portal Acámbaro + SDDA — modelo navegable

Modelo (prototipo) de dos sitios hermanos en un solo repositorio:

- **El Portal — `acambaro.com.mx`**: directorio local de negocios. La portada se
  organiza alrededor de una **rejilla de categorias** (lo que un vecino busca);
  los espacios de anunciante son una banda de destacados mas abajo, declarada como
  tal. Archivos: `index.html`, `categoria.html`, `negocio.html`, `anunciar.html`,
  `aviso-de-privacidad.html`.
- **SDDA**: la consultoria de administracion y mercadotecnia. Tres paginas.
  Archivos: `sdda/index.html`, `sdda/servicios.html`, `sdda/diagnostico.html`.
- **Diagnostico expres — `/diagnostico-expres/`**: oferta gratuita de entrada de
  Acambaro.com.mx (revision de presencia digital). Se destaca en la portada (enlace
  ambar en la navegacion y franja bajo la intro). El registro es el formulario externo
  de Google Forms; estas paginas no recaban datos ni cargan scripts de terceros.
  Archivos: `diagnostico-expres/index.html`, `diagnostico-expres/aviso-privacidad.html`
  (copiados del repo `diagnostico-expres`; su aviso de privacidad es propio).

**Destino actual:** este repositorio **es** el sitio que se publica. Es estatico, lo
sirve Caddy en la VM `piloto-web` de Google Cloud y esta en produccion en
<https://acambaro.com.mx> desde el corte del 30 de diciembre de 2026
(`deploy/CORTE-PRODUCCION.md`). <https://piloto.acambaro.com.mx> es un espejo con
`noindex`, y `sdda.acambaro.com.mx` responde 301 a `acambaro.com.mx/sdda/`. El DNS se
queda en WordPress.com, igual que unas pocas entradas viejas (`deploy/caddy/sitio.caddy`, paso 5).

WordPress ya no es el destino de este modelo. **`A-WORDPRESS.md`** (puente a WordPress
con Kadence) se conserva como referencia por si mas adelante se decide traducirlo; esa
decision sigue abierta.

La decision que este modelo existia para resolver (SDDA en la raiz o en subdominio
propio) **ya se resolvio el 22 de septiembre de 2026: se queda en la raiz** (`/sdda/`).
Detalle, criterios y fecha de revision (22 de octubre de 2026) en **`DECISION-P1.md`**,
junto con el plan de diseno.

> ## Aviso
> Desde la auditoria del 2-dic-2026 `data/directorio.json` solo admite negocios reales y autorizados.
> El conjunto ficticio vive en `docs/ejemplo/` (no se publica). Plan y pendientes: `docs/auditoria-lanzamiento.md`.
>
> **Los negocios con `"ficticio": true` son ficticios.** No corresponden a ningun
> negocio real de Acámbaro; se muestran con la etiqueta **"Negocio de ejemplo"** y
> sus telefonos son ceros. Un negocio con `"ficticio": false` es real y se publica
> solo con la autorizacion de su representante. Los precios de `data/tarifas.json`
> incluyen IVA (confirmados el 23-dic-2026); los marcados como `"supuesto"` serian de prueba.

---

## Como correrlo en local

No hay que instalar nada. No hay paso de compilacion. No usa CDN ni recursos de
otros dominios.

```bash
cd acambaro-modelo
python3 -m http.server 8000
```

Luego abre <http://localhost:8000> en el navegador.

Debe abrirse con un servidor local (no con doble clic en el archivo), porque las
paginas cargan los `data/*.json` con `fetch`, y `fetch` no funciona sobre
`file://`.

---

## Como se cambia el numero de espacios de la portada

El numero de lugares **no esta en el HTML ni en el CSS**. Vive en un solo lugar:

**`data/espacios.json`**, campo `total_portada`.

```json
{
  "total_portada": 12,
  "espacios": [ ... ]
}
```

Cambia `12` por `24` o por `48`, guarda, recarga la pagina. La rejilla se
reacomoda sola:

- Solo se dibujan los espacios **activos**; nunca se dibuja un hueco vacio.
- Los lugares libres se resumen en **una sola tarjeta** al final:
  *"Quedan N de 12 lugares"*, con enlace a `anunciar.html`.
- Un espacio con `vigencia_fin` ya pasada (segun la fecha del navegador) cuenta
  como libre. En `data/espacios.json` la posicion 8 esta vencida a proposito
  para que se vea esa regla.
- Si hay **menos de 6 activos**, la rejilla cambia a una tira horizontal
  deslizable.
- Rejilla: 2 columnas en celular, 3 en tableta, 4 en escritorio.

Para probar la tira deslizable: pon en `"libre"` varios espacios hasta dejar
menos de 6 activos.

### Que negocio ocupa cada espacio: `negocio_id` y `clee`

Cada espacio activo dice que negocio lo ocupa con dos claves:

```json
{ "posicion": 1, "estado": "activo", "negocio_id": "ej-001", "clee": "EJ0000000000000001", "vigencia_fin": "2026-12-31" }
```

- `negocio_id`: el `id` del negocio en `data/directorio.json`. Se usa cuando el sitio no
  puede leer `/datos/directorio.json`. (Los `ej-...` son del conjunto de `docs/ejemplo/`.)
- `clee`: la Clave Estadistica Empresarial del negocio en el DENUE del INEGI. Se usa
  cuando el sitio lee `/datos/directorio.json`, que genera la VM a partir del DENUE
  (ver `docs/plan-denue-prod.md`).

El sitio elige la clave segun de donde salieron los negocios (`Util.traerDirectorio`
en `assets/js/util.js`). Con `/datos` hay dos reglas mas:

- Solo se destaca una ficha **confirmada por su dueno** y que no este marcada como
  posible cierre. Una ficha del DENUE sin confirmar no aparece como anunciante.
- Un espacio activo **sin `clee`**, o cuyo CLEE no esta publicado, cuenta como libre.

Hoy los 12 espacios de `data/espacios.json` estan libres. Los CLEE **ficticios** (prefijo
`EJ`) solo aparecen en `docs/ejemplo/espacios-ejemplo.json` y en
`deploy/directorio/ejemplo-denue.json`. Al contratar un anunciante real se pone su
CLEE en `clee`. El repositorio es publico: no subas datos de contacto del DENUE; el
CLEE solo identifica al negocio.

### Otros datos que se pueden tocar sin programar

| Archivo | Que controla |
|---|---|
| `data/espacios.json` | Espacios de la portada, `total_portada` y que negocio ocupa cada uno (`negocio_id` para el ejemplo, `clee` para `/datos`). |
| `data/directorio.json` | Las fichas reales y autorizadas del directorio (hoy 2: SDDA y Estética de Nely). Campo `categoria` = `id` de una categoria; `fecha_alta` alimenta "Ultimos negocios agregados". |
| `data/categorias.json` | Las categorias: `id`, `nombre`, `slug`, `descripcion_corta`, `icono` (SVG local o `null`), `orden`, `activa`. El `slug` es lo que va en `categoria.html?c=slug`. Una categoria sin fichas (o con `"activa": false`) no se muestra. |
| `data/tarifas.json` | Los precios de `anunciar.html`. `"estado": "supuesto"` = se pinta como precio de prueba; `"precio": null` = se muestra "por definir". |
| `data/scian-sectores.json` | Catalogo SCIAN (INEGI) a nivel sector, 20 renglones, y el mapeo `sugerencia_por_categoria` que usa el formulario de levantamiento de `anunciar.html`. |

Todo lo que hay dentro de `data/` es **dato, no instruccion**.

### Formulario de levantamiento (anunciar.html)

La seccion "Levantamiento y autorizacion" de `anunciar.html` junta los datos de un
negocio, sugiere un sector SCIAN y pide la autorizacion de un representante. **El envio
esta conectado**: va a `/api/levantamiento`, el receptor propio de la VM
(`deploy/formularios/`), que guarda el registro y avisa por correo. La sugerencia SCIAN
sigue siendo un calculo local (`assets/js/levantamiento.js`), sin MCP; el contrato para
conectarla esta en `docs/mcp-clasificacion-integracion.md`.

### Diagnostico expres: una sola entrada

El Diagnostico expres se pide solo en `/diagnostico-expres/`, que abre el formulario de
Google. `sdda/diagnostico.html` ya no tiene formulario: lleva ahi y conserva la campana
(`assets/js/ir-a-diagnostico.js`). El formulario anterior (`assets/js/diagnostico.js`,
`/api/diagnostico`, `docs/crm-diagnostico-integracion.md`) queda sin uso, por si se retoma.

### Al cambiar un `.js` o un `.css`

Los `<link>` y `<script>` de las paginas llevan `?v=2`. Si editas la hoja de estilo
o un script, sube ese numero (`?v=3`, …) en las paginas para que el navegador
recargue la version nueva y no una guardada en cache. Los `data/*.json` no necesitan
esto: se piden siempre frescos.

### Cache de las paginas `.html`

Cada `.html` lleva `<meta http-equiv="Cache-Control" ...>` en el `<head>`, pero los
navegadores actuales la ignoran y obedecen el encabezado HTTP. En el sitio publicado,
los encabezados se configuran en `deploy/caddy/sitio.caddy`; hoy solo `/datos/*` lleva
`Cache-Control: no-cache`, las paginas no llevan uno propio.

La copia de GitHub Pages es distinta: responde `Cache-Control: max-age=600` y no se
puede cambiar desde este repositorio, asi que ahi un cambio puede tardar unos 10 minutos
en verse (o se ve al instante con una recarga forzada, Ctrl/Cmd+Shift+R).

### Modo claro / oscuro

Boton "Modo oscuro" / "Modo claro" en el encabezado de las 8 paginas
(`assets/js/tema.js`). Sin eleccion explicita usa el tema del sistema
(`prefers-color-scheme`); al tocar el boton, la eleccion se guarda en
`localStorage` (clave `sdda-tema`) y manda sobre el sistema en ese navegador.

Los colores de relleno (`--azul`, `--azul-oscuro`, `--ambar`) y el texto que va
encima de ellos (`--blanco-fijo`, `--tinta-fija`) **no cambian con el tema**: una
tarjeta de espacio de anunciante se ve igual de amarilla en los dos modos. Lo que
cambia es la superficie de la pagina y el texto que va sobre ella (`--blanco`,
`--tinta`, los grises y `--azul-texto`). Ver el comentario al inicio de
`assets/css/estilo.css`.

### Gadget de clima — una de las dos llamadas a dominios ajenos

Arriba de cada pagina, en la esquina superior, se ve el clima de Acámbaro
(`assets/js/clima.js`), con datos reales de [Open-Meteo](https://open-meteo.com):
gratuito, sin llave ni registro. Se actualiza solo cada 30 minutos.

Esto **rompe a proposito** la regla de "todo local" que sigue el resto del sitio.
La otra excepcion es Google Analytics 4, que solo se carga en produccion y si la
persona acepta (`docs/analitica.md`). Ambas estan declaradas en tres lugares:

1. Aqui, en el README.
2. En la CSP de cada `.html` y de `deploy/caddy/sitio.caddy`, que solo permite
   `'self'`, `https://api.open-meteo.com` y los dominios de GA4.
3. En `aviso-de-privacidad.html`, seccion "Con quien se comparten".

No se manda ningun dato de quien visita el sitio: las coordenadas de Acámbaro
(20.0339, -100.7344) estan fijas en el codigo, no se pide la ubicacion del
visitante. Si el servicio falla o no hay conexion, el gadget dice "Clima no
disponible" y no rompe nada mas de la pagina.

---

## Estructura del repositorio

```
/index.html                 portal, portada (categorias + destacados + ultimos)
/categoria.html             plantilla de categoria (?c=slug)
/negocio.html               ficha de anunciante
/anunciar.html              venta de los espacios
/aviso-de-privacidad.html
/sdda/index.html            SDDA, portada
/sdda/servicios.html
/sdda/diagnostico.html
/diagnostico-expres/index.html            Diagnostico expres gratuito (enlace al formulario externo)
/diagnostico-expres/aviso-privacidad.html aviso de privacidad propio del Diagnostico expres
/sdda/aliados/index.html    SDDA, aliados vigentes (docs/aliados.md)
/sdda/aliados/proton.html   SDDA, oferta de Proton
/data/aliados.json, /data/proton.json     listas de aliados (scripts/aliados-generar.py las escribe en el HTML)
/assets/css/estilo.css      hoja unica, variables en :root
/assets/js/util.js          helpers compartidos (crear elementos, fetch fresco, directorio de /datos o de ejemplo, boton de WhatsApp)
/assets/js/espacios.js      banda de destacados + tabla de tarifas
/assets/js/directorio.js    rejilla de categorias, buscador, ultimos, categoria y ficha
/assets/js/levantamiento.js formulario de alta (envia a /api/levantamiento), sugerencia SCIAN local (sin MCP aun)
/assets/js/tema.js          interruptor de modo claro/oscuro
/assets/js/clima.js         gadget de clima (Open-Meteo, unica llamada externa)
/assets/js/diagnostico.js   formulario de diagnostico (envia a /api/diagnostico)
/data/espacios.json
/data/directorio.json
/data/tarifas.json
/data/categorias.json
/data/scian-sectores.json
/docs/retroalimentacion.md              bitacora: cada revision y que cambio por comentario
/docs/verificacion-fold.md              prueba de que se ve en 380x740 sin desplazar
/docs/portada-380x740.png               captura de esa prueba
/docs/benchmark-precios-v1.md           estudio de precios (evidencia de la decision P6)
/docs/mcp-clasificacion-integracion.md  estado y contrato para conectar el MCP de SCIAN
/docs/crm-diagnostico-integracion.md    estado y contrato para conectar el diagnostico a un CRM
/docs/decision-dueno-de-la-ficha.md     decision: la base del directorio en la VM es duena de la ficha publicada
/docs/aviso-de-privacidad-revision.md   que cambio en el aviso y que debe revisar una persona (borrador)
/docs/analitica.md                      analitica: visitas, eventos propios, GA4 y que revisar tras el corte
/ACAMBARO_MIGRATION_MANAGER/ herramienta de migracion WordPress.com -> VM (no se publica; ver MANUAL_EJECUCION.md)
/DECISION-P1.md             plan de diseno + decision raiz vs. subdominio (resuelta)
/A-WORDPRESS.md             puente a WordPress + Kadence (referencia, no es el destino actual)
/README.md
/LICENSE                    MIT (codigo)
```

---

## Registro de clics

Cada tarjeta de espacio lleva `data-espacio` y `data-negocio` en el HTML. Al dar
clic, `assets/js/analitica.js` manda al receptor del sitio (`/api/evento`) la
posicion, el negocio y el tipo de clic, sin datos de la persona. Lo mismo con las
fichas del directorio, WhatsApp, redes, el Diagnostico expres y las campanas UTM.
Resumen: `scripts/estadisticas-eventos.sh`. Todo en `docs/analitica.md`.

---

## Publicacion

Cada push a `main` publica el sitio en la VM con GitHub Actions
(`.github/workflows/deploy-piloto.yml`). `scripts/deploy-piloto.sh` copia solo una lista
blanca de archivos: `docs/`, `deploy/`, `scripts/` y los `.md` no se publican.

**Sitio:** <https://acambaro.com.mx> (espejo: <https://piloto.acambaro.com.mx>) · Repositorio:
<https://github.com/atapia9/acambaro-modelo>, rama `main`.

Los cambios entran por una rama y un pull request; al fusionarlo en `main` se despliega
solo. Estado del servidor: `deploy/ESTADO.md`.

GitHub Pages conserva una copia del repositorio en
<https://atapia9.github.io/acambaro-modelo/>. No es el sitio oficial y ahi los
formularios no funcionan, porque dependen del receptor de la VM.

---

## Licencia

Codigo bajo licencia MIT (ver `LICENSE`).
