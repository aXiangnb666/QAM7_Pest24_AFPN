-- Task 4 corpus schema (SQLite). Four source types feed these tables.
-- Everything that can be checked in code lives here; the LLM never computes it.

-- S1/S2: action thresholds and monitoring triggers, looked up by code.
-- Unit rule: an action_threshold is compared only with a field count of the SAME
-- survey_method (per_100_hills / per_100_holes / per_100_plants). A monitoring_trigger
-- may use light_trap_per_night. Never compare a light-trap count with a field threshold.
CREATE TABLE IF NOT EXISTS thresholds (
    threshold_id   INTEGER PRIMARY KEY,
    threshold_type TEXT    NOT NULL,          -- action_threshold | monitoring_trigger
    pest_id        INTEGER NOT NULL,          -- 0..23, matches configs/data.yaml
    pest_name      TEXT    NOT NULL,
    crop           TEXT    NOT NULL,          -- e.g. rice
    region         TEXT    NOT NULL,          -- e.g. Jiangsu / Jiangyin
    growth_stage   TEXT    NOT NULL,          -- seedling / tillering / ...
    survey_method  TEXT    NOT NULL,          -- per_100_hills | per_100_holes | per_100_plants | per_trap_per_night
    metric         TEXT    NOT NULL,          -- same vocabulary as survey_method
    value          REAL    NOT NULL,
    unit           TEXT    NOT NULL,          -- must equal survey_method
    year           INTEGER NOT NULL,
    source_id      TEXT    NOT NULL,          -- -> sources.source_id
    quote          TEXT,                      -- original sentence for audit
    note           TEXT
);

-- S3: pesticide registration catalogue (the only source of product names)
CREATE TABLE IF NOT EXISTS products (
    reg_no             TEXT PRIMARY KEY,
    product_name       TEXT NOT NULL,
    active_ingredient  TEXT NOT NULL,
    formulation        TEXT,
    crop               TEXT NOT NULL,
    region             TEXT NOT NULL,
    phi_days           INTEGER,               -- pre-harvest interval; check harvest_date - planned_application_date >= phi_days
    registrant         TEXT,
    valid_until        TEXT,
    source_id          TEXT NOT NULL,
    accessed_at        TEXT NOT NULL
);

-- S2/S3: resistance records
CREATE TABLE IF NOT EXISTS resistance (
    resistance_id      INTEGER PRIMARY KEY,
    pest               TEXT NOT NULL,
    active_ingredient  TEXT NOT NULL,
    region             TEXT NOT NULL,
    year               INTEGER NOT NULL,
    status             TEXT NOT NULL,         -- resistant | not_reported | unknown (not_reported != proven susceptible)
    source_id          TEXT NOT NULL
);

-- S4 (+ S1/S2 where applicable): retrievable text passages, one claim per passage
CREATE TABLE IF NOT EXISTS passages (
    passage_id     TEXT PRIMARY KEY,          -- stable id, e.g. P_000123
    source_id      TEXT NOT NULL,
    doc_title      TEXT NOT NULL,
    issuer         TEXT NOT NULL,
    doc_type       TEXT NOT NULL,             -- standard / bulletin / catalogue / manual
    crop           TEXT,
    region         TEXT,
    year           INTEGER,
    page_or_section TEXT,
    text           TEXT NOT NULL,
    text_sha256    TEXT NOT NULL,             -- checked by Validator assertion A1
    topic          TEXT NOT NULL              -- cultural / physical / biological / chemical / biology
);

-- provenance for every source document
CREATE TABLE IF NOT EXISTS sources (
    source_id      TEXT PRIMARY KEY,
    doc_title      TEXT NOT NULL,
    issuer         TEXT NOT NULL,
    doc_type       TEXT NOT NULL,
    url_or_isbn    TEXT,
    published_at   TEXT,
    accessed_at    TEXT NOT NULL,
    license_note   TEXT,
    file_sha256    TEXT
);
