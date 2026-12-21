-- Esquema de la base del directorio (directorio.sqlite), rama PROD.
-- Plan: docs/plan-denue-prod.md, seccion c. Decision: docs/decision-dueno-de-la-ficha.md.
--
-- La base vive SOLO en la VM. Guarda los datos completos (hacen falta para comparar con cada
-- edicion del DENUE y para comprobar la identidad de quien reclama una ficha). Lo que se
-- publica sale filtrado y enmascarado por publicar.py (seccion f del plan): nada de esta base
-- llega tal cual al navegador.
--
-- Se aplica una sola vez al crear la base:  sqlite3 directorio.sqlite < esquema.sql
-- Los PRAGMA de conexion (foreign_keys, busy_timeout) los pone cada programa al abrirla.
--
-- Este archivo crea la VERSION 1. Las siguientes (p. ej. la 2: columna `alias` de `fichas`) estan en
-- comun.MIGRACIONES y se aplican solas, sin perder datos, al abrir la base con cualquiera de los programas.
--
-- Columnas de `fichas` en tres grupos:
--   1 DENUE     las escribe solo la sincronizacion, y nunca una que este en campos_modificados
--   2 agregado  lo que dan el dueno o SDDA
--   3 control   estado, aprobaciones, autorizacion, baja

PRAGMA journal_mode = WAL;
PRAGMA user_version = 1;

CREATE TABLE fichas (
    -- Llave. CLEE del DENUE; altas propias sin DENUE: 'ACA-<n>'. Formato del CLEE: POR VERIFICAR.
    clee                    TEXT PRIMARY KEY,
    origen                  TEXT NOT NULL DEFAULT 'denue' CHECK (origen IN ('denue', 'propia')),

    -- Grupo 1: DENUE ---------------------------------------------------------------------
    denue_id                INTEGER UNIQUE,
    nombre_comercial        TEXT NOT NULL,
    razon_social            TEXT,
    scian_clase             TEXT CHECK (scian_clase IS NULL OR scian_clase GLOB '[0-9][0-9][0-9][0-9][0-9][0-9]'),
    actividad               TEXT,
    estrato                 TEXT,
    tipo_vialidad           TEXT,
    calle                   TEXT,
    num_exterior            TEXT,
    num_interior            TEXT,
    colonia                 TEXT,
    cp                      TEXT,
    localidad               TEXT,
    lat                     REAL CHECK (lat IS NULL OR lat BETWEEN -90 AND 90),
    lon                     REAL CHECK (lon IS NULL OR lon BETWEEN -180 AND 180),
    telefono                TEXT,
    correo                  TEXT,
    web                     TEXT,
    tipo_unidad             TEXT,                        -- fija / semifija: POR VERIFICAR que la API lo de
    denue_crudo             TEXT CHECK (denue_crudo IS NULL OR json_valid(denue_crudo)),
    edicion_denue           TEXT,                        -- p. ej. '11/2026'
    fecha_extraccion        TEXT,                        -- ISO 8601
    estado_denue            TEXT NOT NULL DEFAULT 'presente'
                                CHECK (estado_denue IN ('presente', 'posible_cierre')),
    ausencias               INTEGER NOT NULL DEFAULT 0 CHECK (ausencias >= 0),

    -- Grupo 2: agregado -------------------------------------------------------------------
    categoria               TEXT,                        -- id de data/categorias.json; NULL = sin categoria
    giro                    TEXT,                        -- "que hace el negocio" en palabras del dueno
    descripcion             TEXT,
    horario                 TEXT,
    whatsapp                TEXT CHECK (whatsapp IS NULL OR whatsapp GLOB '52[0-9]*'),
    persona_fisica_probable INTEGER NOT NULL DEFAULT 1 CHECK (persona_fisica_probable IN (0, 1)),
    -- Campos sensibles que el titular aprobo publicar completos. Vacio = todo enmascarado.
    campos_aprobados        TEXT NOT NULL DEFAULT '[]'
                                CHECK (json_valid(campos_aprobados) AND json_type(campos_aprobados) = 'array'),
    aprobacion_fecha        TEXT,
    aprobacion_solicitud    INTEGER REFERENCES solicitudes (id),

    -- Grupo 3: control --------------------------------------------------------------------
    estado_verificacion     TEXT NOT NULL DEFAULT 'sin_verificar'
                                CHECK (estado_verificacion IN
                                       ('sin_verificar', 'verificado_por_acambaro', 'reclamado_por_dueno')),
    -- Columnas del grupo 1 que SDDA o el dueno cambiaron: la sincronizacion ya no las toca
    -- y la ficha lo dice ("Acambaro.com.mx actualizo: ...").
    campos_modificados      TEXT NOT NULL DEFAULT '[]'
                                CHECK (json_valid(campos_modificados) AND json_type(campos_modificados) = 'array'),
    baja_solicitada         INTEGER NOT NULL DEFAULT 0 CHECK (baja_solicitada IN (0, 1)),
    fecha_baja              TEXT,
    -- Autorizacion (no se publica). Igual que la tabla `publicacion` de acambaro-db.
    representante_nombre    TEXT,
    representante_cargo     TEXT,
    autorizacion_medio      TEXT CHECK (autorizacion_medio IS NULL OR autorizacion_medio IN
                                        ('en_persona', 'whatsapp', 'correo', 'formulario', 'telefono')),
    autorizacion_fecha      TEXT,
    -- Huella SHA-256 del token (decision-dueno-de-la-ficha.md, seccion 9). Nunca el token. Nunca se exporta.
    token_hash              TEXT CHECK (token_hash IS NULL OR (length(token_hash) = 64 AND token_hash NOT GLOB '*[^0-9a-f]*')),

    creada                  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    actualizada             TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),

    CHECK (origen = 'propia' OR denue_id IS NOT NULL),
    CHECK (baja_solicitada = 0 OR fecha_baja IS NOT NULL)
);

CREATE INDEX fichas_categoria    ON fichas (categoria);
CREATE INDEX fichas_verificacion ON fichas (estado_verificacion);
CREATE INDEX fichas_baja         ON fichas (baja_solicitada);
CREATE INDEX fichas_scian        ON fichas (scian_clase);

CREATE TRIGGER fichas_actualizada AFTER UPDATE ON fichas
WHEN NEW.actualizada = OLD.actualizada
BEGIN
    UPDATE fichas SET actualizada = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE clee = NEW.clee;
END;

-- Solicitudes del boton "Es tu negocio?" (seccion h). Se borran a los 12 meses (RETENCION_DIAS),
-- salvo la constancia que queda en `fichas` (autorizacion, aprobacion, baja).
CREATE TABLE solicitudes (
    id            INTEGER PRIMARY KEY,
    clee          TEXT NOT NULL REFERENCES fichas (clee),
    tipo          TEXT NOT NULL CHECK (tipo IN ('aprobar', 'reclamar', 'corregir', 'baja')),
    nombre        TEXT NOT NULL,
    cargo         TEXT,
    telefono      TEXT,
    correo        TEXT,
    -- Campos y valores propuestos, campos a aprobar, mensaje. Lo valida el receptor.
    detalle       TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(detalle) AND json_type(detalle) = 'object'),
    autoriza      INTEGER NOT NULL DEFAULT 0 CHECK (autoriza IN (0, 1)),
    estado        TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'aplicada', 'rechazada')),
    recibida      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    resuelta      TEXT,
    nota_interna  TEXT,
    CHECK (estado = 'pendiente' OR resuelta IS NOT NULL)
);

CREATE INDEX solicitudes_clee   ON solicitudes (clee);
CREATE INDEX solicitudes_estado ON solicitudes (estado);

-- Registro de cada corrida de la sincronizacion (seccion d). NUNCA la URL: lleva el token.
CREATE TABLE sync_log (
    id                 INTEGER PRIMARY KEY,
    inicio             TEXT NOT NULL,
    fin                TEXT,
    edicion_denue      TEXT,
    esperado           INTEGER,      -- Cuantificar
    recibido           INTEGER,
    altas              INTEGER NOT NULL DEFAULT 0,
    actualizadas       INTEGER NOT NULL DEFAULT 0,
    a_revision         INTEGER NOT NULL DEFAULT 0,
    posibles_cierres   INTEGER NOT NULL DEFAULT 0,
    omitidas_por_baja  INTEGER NOT NULL DEFAULT 0,
    estado             TEXT NOT NULL DEFAULT 'en_curso'
                           CHECK (estado IN ('en_curso', 'ok', 'detenido', 'error', 'simulacro')),
    mensaje            TEXT
);

-- Diferencias que la sincronizacion encontro en campos editados o aprobados: decide una persona.
CREATE TABLE revisiones (
    id            INTEGER PRIMARY KEY,
    clee          TEXT NOT NULL REFERENCES fichas (clee),
    campo         TEXT NOT NULL,
    valor_actual  TEXT,
    valor_denue   TEXT,
    sync_id       INTEGER NOT NULL REFERENCES sync_log (id),
    estado        TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'aceptada', 'rechazada')),
    resuelta      TEXT,
    CHECK (estado = 'pendiente' OR resuelta IS NOT NULL)
);

CREATE INDEX revisiones_pendientes ON revisiones (estado, clee);

-- Prefijo SCIAN -> categoria del sitio. Gana el prefijo mas largo. Se carga desde
-- data/scian-categorias.json (versionado en el repositorio, sin datos personales).
CREATE TABLE scian_categoria (
    prefijo_scian  TEXT PRIMARY KEY CHECK (length(prefijo_scian) BETWEEN 2 AND 6
                                           AND prefijo_scian NOT GLOB '*[^0-9]*'),
    categoria      TEXT NOT NULL
);
