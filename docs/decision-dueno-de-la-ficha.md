# Decisión: la base del directorio en la VM es dueña de la ficha publicada

**Fecha original:** 21 de septiembre de 2026 (entonces el dueño era WordPress; ver «Historial» al final).
**Revisada:** 2 de diciembre de 2026, decisión D2 de `docs/plan-denue-prod.md`.
**Estado: DECIDIDA** por Armando. La rama `PROD` ya está fusionada con `main`. `data/directorio.json` queda como respaldo,
solo con fichas reales y autorizadas (actualizado el 20 de diciembre de 2026).
**Alcance:** dónde vive la ficha publicada de un negocio, de dónde salen sus datos y dónde se reciben el alta, la
aprobación, el cambio y la baja.

Este material fue elaborado con asistencia de Claude (Anthropic) y revisado por Armando Tapia.

## 1. Contexto

Hay cuatro piezas:

- **Este modelo** (HTML estático, desplegado a la VM `piloto-web`): al tomar la decisión, `data/directorio.json`
  alimentaba el sitio con 8 fichas ficticias, retiradas el 2 de diciembre de 2026.
- **La base de prospección** (`acambaro-db`, repositorio privado): enriquecimiento de contactos, seguimiento (incluido
  `no contactar`) y la tabla `publicacion`, que registra a mano las autorizaciones y que `exportar_directorio.py`
  convierte en `directorio.json`. Hasta ahora era también la dueña de la copia del DENUE.
- **La base del directorio en la VM** (`directorio.sqlite`, nueva, rama `PROD`): vive junto al receptor de formularios
  (`deploy/formularios/formularios.py`) y a Caddy. Se llena con el DENUE del INEGI dos veces al año.
- **WordPress** (`A-WORDPRESS.md`): estaba previsto como dueño de la ficha con el tipo de contenido `anunciante`. No está
  en línea.

## 2. Decisión

**La base del directorio en la VM es dueña de la ficha publicada.** En la tabla `fichas` viven la copia del DENUE de
Acámbaro, lo que el dueño o SDDA le agregan o corrigen, el estado de verificación, la aprobación del titular para
publicar cada dato, la autorización de quien la pidió y la huella de su token (§9). Las solicitudes (aprobar, reclamar,
corregir, baja) llegan por el receptor y se guardan en la misma base. El sitio lee unos JSON que se generan desde ella,
ya filtrados y enmascarados.

El esquema, la sincronización, las reglas de publicación y el enmascarado están en `docs/plan-denue-prod.md` (§c a §h).

## 3. Quién es dueño de qué

| Dónde | Es dueño de |
|---|---|
| **Base del directorio en la VM** | La copia del DENUE de Acámbaro y su registro de sincronizaciones; la ficha publicada y sus ediciones; qué datos aprobó publicar el titular; el estado de verificación; las solicitudes; la autorización (representante, cargo, medio, fecha) y la huella del token |
| **`acambaro-db`** | El enriquecimiento, el seguimiento de contactos y `no contactar`. Ya **no** extrae el DENUE: recibe de la VM una exportación privada, ligada por CLEE |
| **WordPress** | El blog y las páginas de contenido, si se usa. **No** la ficha |
| **Este repositorio** | El código, el esquema y datos de ejemplo con `"ficticio": true`. **Nunca** datos extraídos del DENUE ni el token del INEGI |

## 4. Por qué se revirtió la decisión del 21 de septiembre

La alternativa de que la base fuera la dueña se había descartado por tres razones. Ninguna se sostiene ya:

1. *«La base es un SQLite dentro de un repositorio privado: no recibe escrituras desde la web. Habría que alojarla en
   línea y montar una API».* Desde el 28-nov-2026 hay en la VM un receptor que recibe escrituras con `Origin`
   obligatorio, JSON exacto, límite por IP y aviso por Resend. La base vive junto a él.
2. *«El plan de WordPress ya modela la ficha».* WordPress no está en línea y su hosting no se verificó. Además, el
   directorio con el DENUE necesita miles de fichas, sincronización semestral y distinguir lo que viene del INEGI de lo
   que se edita; el CPT `anunciante` no lo modela.
3. *«Los datos personales de quien autoriza quedan en un solo sistema».* Siguen en uno solo: la VM.

**Costo aceptado:**

- La VM pasa a guardar datos personales y una base que no se puede reconstruir del DENUE (aprobaciones, autorizaciones,
  bajas). Hacen falta respaldos fuera de la VM. **Pendiente:** dónde y cada cuánto.
- Un solo servidor, sin réplica: si la VM cae, el sitio y la base caen juntos.
- Se mantiene el vínculo entre la VM y `acambaro-db` por CLEE (antes, `id_denue` entre `acambaro-db` y WordPress).

## 5. Qué significa para lo que ya está construido

- **`exportar_directorio.py` y la tabla `publicacion` siguen siendo el puente** mientras `PROD` no esté en producción.
  Cuando lo esté, dejan de recibir altas nuevas.
- **Las autorizaciones ya registradas se migran a la tabla `fichas` de la VM**, ya no a WordPress, junto con la huella de
  cada token (§9), para que los representantes conserven su contraseña. El JSON público no las lleva, así que hace falta
  una exportación privada aparte desde `acambaro-db`. Al migrar una ficha autorizada, los datos que el representante dio
  entran en `campos_aprobados`: ya consintió publicarlos.
- **El JSON público lo genera `publicar.py` en la VM**, ya no `exportar_directorio.py`.
- **`no contactar` se queda en `acambaro-db`:** es un dato de prospección, no de la ficha.
- **Uso de teléfonos y correos del DENUE (D4):** la exportación privada a `acambaro-db` puede llevarlos para invitar a
  cada negocio **uno por uno, por medio de una persona de SDDA**. **Nunca** se usan para envíos masivos o automatizados.

## 6. Qué pide hoy el formulario de alta y a dónde va

El formulario (`anunciar.html`, sección `#levantamiento`) envía a `/api/levantamiento` y el receptor lo guarda en
`levantamiento.jsonl`. En la rama `PROD`, quien revisa lo liga a una ficha existente (por CLEE) o crea una propia
(`ACA-<n>`). Automatizar ese paso queda abierto (§8).

| Campo del formulario | Columna de `fichas` | Nota |
|---|---|---|
| Nombre del negocio | `nombre_comercial` | Si la ficha ya existe del DENUE y el nombre es distinto, entra como corrección |
| Qué hace el negocio | `giro` | **Columna que se agrega al esquema** (fase 2). La `actividad` del DENUE no se sobrescribe |
| Categoría | `categoria` | Mismas categorías que `data/categorias.json` |
| Clasificación SCIAN | `scian_clase` | Solo en fichas propias. En las del DENUE manda el SCIAN del INEGI; una diferencia va a revisión |
| Descripción (opcional) | `descripcion` | |
| Dirección | `tipo_vialidad`, `calle`, `num_exterior`, `num_interior`, `colonia`, `cp` | Llega en texto libre; quien revisa la separa |
| Horario (opcional) | `horario` | |
| Teléfono (opcional) | `telefono` | Normalizado a 10 dígitos por el servidor |
| WhatsApp (opcional) | `whatsapp` | Solo dígitos, con `52` delante |
| Nombre de quien autoriza | `representante_nombre` | No se publica |
| Cargo | `representante_cargo` | No se publica |
| Casilla de autorización | `campos_aprobados` | Los datos que el representante escribió quedan aprobados para publicarse completos |
| Fecha | `autorizacion_fecha` | La pone el servidor al recibirla |
| (automático) | `clee`, `denue_id` | Los liga quien revisa, buscando el negocio por nombre y dirección |
| (automático) | `autorizacion_medio` = `formulario` | Distingue las altas del formulario de las que alguien de SDDA capture a mano |
| (automático) | `token_hash` | La huella del token (§9). No se muestra ni se exporta |

**Qué se publica de una ficha del DENUE sin aprobación del titular** (sustituye la regla anterior, que decía que el
teléfono «no se copia del DENUE»): el nombre comercial completo, la actividad, la categoría, la colonia y el código
postal. El teléfono, el correo, el sitio web, la calle y el número y la razón social de persona moral se muestran
**enmascarados**: solo sus tres primeros caracteres y una marca de largo fijo. Un nombre comercial que parece el de una
persona también se enmascara (D5). La razón social de una persona física no se publica. Las coordenadas no se
publican (D6). El enmascarado se hace en la VM, al generar los JSON: el dato completo no llega al navegador. Detalle en
`docs/plan-denue-prod.md` §f.

El formulario **no normaliza** lo que se escribe (guarda «417 102 4117» tal cual). Lo debe hacer el servidor: 10
dígitos para el teléfono, y para `whatsapp` solo dígitos con `52` delante, como ya hace `exportar_directorio.py`.

## 7. Flujo objetivo

**Semilla.** La sincronización semestral (mayo y noviembre) da de alta las fichas nuevas del DENUE como
`sin_verificar`, actualiza solo los campos que nadie editó (las diferencias van a revisión), marca como «posible
cierre» las que ya no aparecen y se salta las que pidieron baja.

**Aprobar, reclamar y corregir.** Botón «¿Es tu negocio?» de cada ficha → `POST /api/ficha` → solicitud `pendiente` →
quien revisa comprueba la identidad (por ejemplo, llamando al teléfono registrado en el DENUE, que solo ve SDDA) →
aplica: agrega los datos a `campos_aprobados`, escribe las correcciones, pasa la ficha a `reclamado_por_dueno` o
`verificado_por_acambaro` y, al reclamarla, emite el token (§9). Enviar el formulario **no** desenmascara nada: si
bastara, cualquiera podría revelar los datos de otro negocio.

**Baja.** Por el mismo botón. Oculta la ficha **de inmediato** (`baja_solicitada = 1` y se regeneran los JSON); nada se
borra, así que se puede revertir si fue un abuso. Si la ficha ya tiene token, la baja lo exige y sin él queda pendiente.
Una baja anula el token y, si se pide, borra los datos personales de quien autorizó. La siguiente sincronización no
vuelve a publicar esa ficha.

**Ubicación.** No se publica. Cada ficha lleva un botón desactivado «Ubicación (Próximamente)». El perfil del negocio en
Google, construido de forma semiautomática con aprobación expresa del dueño, es un desarrollo aparte (D6).

## 8. Lo que queda abierto

1. **Marca en `acambaro-db`** de qué negocios ya se dieron de alta: con la exportación privada por CLEE desde la VM.
   Falta definir su forma y cada cuánto se corre.
2. **La migración de las autorizaciones ya registradas** (§5) a la VM.
3. **El token en el receptor** (§9): cuántos intentos fallidos se permiten antes de bloquear y por cuánto tiempo.
4. **El aviso de privacidad** (D1): se modifica con el texto de `docs/plan-denue-prod.md` §i y debe publicarse junto con
   la primera ficha del DENUE. La revisión legal sigue pendiente (puntos 11 a 14 de `docs/aviso-de-privacidad-revision.md`).
5. **Respaldos** de la base fuera de la VM (§4).
6. **Ligar automáticamente** un alta del formulario a su ficha del DENUE (§6).
7. ~~Fecha de la fusión de `PROD` con `main`~~: hecha el 5 de diciembre de 2026 (PR #4).
8. Lo marcado **POR VERIFICAR** en `docs/plan-denue-prod.md` (clave municipal, campos de la API, edición del DENUE…).

Ya no aplican el hosting de WordPress ni lo que permita Kadence Blocks Form: WordPress no es dueño de la ficha.

## 9. El token: la contraseña para cambios y bajas

Decidido el 21 de septiembre de 2026. Ya funciona en la base de prospección (`exportar_directorio.py`), y lo que sigue es
lo que debe cumplir también la base de la VM al tomar el relevo.

- **Qué es.** Un valor aleatorio de 80 bits, en 16 letras y números en grupos de 4 (`ABCD-EFGH-JKLM-NPQR`), que se emite
  cuando el dueño da de alta o reclama su ficha. Es una **contraseña, no un identificador**: el identificador de la ficha
  es su CLEE; mezclar las dos cosas obligaría a guardar en claro algo que no debe estarlo.
- **Se muestra una sola vez** y se entrega al representante en ese momento. **En la base solo se guarda su huella
  (SHA-256)**: quien tenga acceso a la base no puede leerlo ni reenviarlo. Un token perdido no se recupera: se comprueba
  la identidad de otra forma y se emite uno nuevo, y el anterior deja de servir.
- **Lo exigen** el cambio, la baja y la emisión de uno nuevo. Si la identidad se comprobó por otra vía (por ejemplo,
  llamando al teléfono registrado), quien opera lo indica y **queda anotado con la fecha**.
- **Se anula** al retirar la ficha. Volver a darla de alta es un consentimiento nuevo y emite un token nuevo.
- **Nunca sale** a los JSON públicos ni se muestra en ninguna pantalla después de emitirlo.
- **En la base de la VM** se guarda solo la huella (columna `token_hash`, el mismo SHA-256 del token sin guiones y en
  mayúsculas). El receptor limita los intentos fallidos al comprobarlo y no registra el token en ningún log ni lo manda
  en los correos de aviso. Las huellas de las fichas ya registradas se migran junto con sus autorizaciones (§5).

**Por qué solo la huella.** Es una contraseña guardada en un archivo (antes en un repositorio de git, ahora en la VM).
Con 80 bits de azar basta una huella sin más ceremonia, y si la base se filtra los tokens no se filtran con ella.

**Límite conocido.** El token protege contra quien no lo tiene, no contra quien se lo quite al representante: quien lo
tenga puede cambiar o retirar la ficha. Por eso conviene entregarlo por un canal que se controle.

## Historial

**21-sep-2026 (sustituida el 2-dic-2026).** La decisión original decía: *«WordPress es el dueño de la ficha publicada»*.
En el CPT `anunciante` vivirían la ficha, la autorización, su estado (`pending` o publicada) y sus cambios y bajas, y los
formularios de alta, cambio y baja vivirían en el sitio de WordPress. `acambaro-db` sería dueño del DENUE, el
enriquecimiento, el seguimiento y el vínculo `id_denue`. Se descartó que la base fuera la dueña por las tres razones que
§4 revisa. El texto completo está en el historial de git (commit `6f55bfa` y anteriores).
