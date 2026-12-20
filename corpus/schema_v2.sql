-- QAM7 Task 4 corpus schema v2 (SQLite) — REVISED DRAFT (2026-12-20, after review)
-- Supersedes v1 (schema.sql). v1 column names preserved; changes additive except
-- thresholds (rebuilt so value may be NULL for range / listing-only / pending rows).

PRAGMA foreign_keys = ON;

-- ===========================================================================
-- Global semantics
-- ===========================================================================
-- 1. Status vocabulary (products.phi_status / max_uses_status) — NOT interchangeable:
--      ok               : value parsed and confirmed (value MUST be non-NULL)
--      ambiguous        : source states several values (region/crop/...); see *_value_raw
--      range            : source states an interval; see *_value_raw
--      not_mentioned    : the source text does not mention the item at all
--      parse_failed     : the source text mentions it, but the parser could not extract it
--      missing_evidence : no evidence archived for this record (e.g. migrated v1 rows)
--    NULL never means "no requirement" and MUST be read together with the status column.
--    CHECKs enforce: (status='ok') = (value IS NOT NULL). Constraints are NOT relaxed
--    to let legacy rows pass — legacy rows get 'missing_evidence'.
--
-- 2. Thresholds — no automatic boundary invention (review 2026-12-20):
--      comparator_normalized is NULL unless the source states a comparison
--      (达/达到 ->>=; 超过/大于 ->>; 低于 -><; 不超过 -><=; explicit interval -> range).
--      A bare figure ("每百丛 500 头") stays comparator NULL.
--      review_status='needs_review' by default; threshold_usable defaults to 0 and a row
--      may only be usable=1 when approved AND comparator is explicit AND a value exists.
--      Unreviewed rows are never eligible for automatic case decisions.
--      unit_status: explicit | inferred | unconfirmed. inferred units cannot be usable.
--
-- 3. Two-layer target mapping (product_uses and thresholds):
--      detect_class*        : Pest24 class linkage ONLY (0 Rice planthopper, 1 Rice Leaf
--                             Roller, 2 Striped rice borer, 5 Meadow borer, 9 Stem borer ...)
--      target_normalized /  : agricultural target actually stated on the label
--      pest_species*          (group name e.g. 稻飞虱, or a species). Species-level labels
--                             (褐飞虱/灰飞虱/白背飞虱/二化螟/三化螟/大螟) are kept distinct;
--                             generic words (飞虱/螟虫) stay ambiguous. Detection class 0
--                             never implies one species' thresholds, products or resistance.
--
-- 4. Sources are graded: A = official original release / official standard text;
--    B = official compilation or official archive copy; C = unofficial repost.

-- ---------------------------------------------------------------------------
-- sources
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sources (
    source_id     TEXT PRIMARY KEY,
    doc_title     TEXT NOT NULL,
    issuer        TEXT NOT NULL,
    doc_type      TEXT NOT NULL,
    url_or_isbn   TEXT,
    published_at  TEXT,
    accessed_at   TEXT NOT NULL,
    license_note  TEXT,
    file_sha256   TEXT,
    source_type   TEXT NOT NULL DEFAULT 'original'
                  CHECK (source_type IN ('original', 'compilation', 'repost', 'derived')),
    evidence_level TEXT NOT NULL DEFAULT 'B'
                  CHECK (evidence_level IN ('A', 'B', 'C')),
    evidence_note TEXT,
    CHECK (file_sha256 IS NULL OR length(file_sha256) = 64)
);

-- ---------------------------------------------------------------------------
-- products  (pilot scope: single_ingredient_only)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    reg_no             TEXT PRIMARY KEY,          -- reg_no unique
    product_name       TEXT NOT NULL,
    active_ingredient  TEXT NOT NULL,             -- always ONE active ingredient
    formulation        TEXT,
    crop               TEXT NOT NULL,
    region             TEXT NOT NULL,
    phi_days           INTEGER,                   -- NULL only per phi_status; never "unlimited"
    registrant         TEXT,
    valid_until        TEXT,                      -- ISO YYYY-MM-DD
    source_id          TEXT NOT NULL REFERENCES sources(source_id),
    accessed_at        TEXT NOT NULL,
    active_content     TEXT,
    category           TEXT,
    toxicity           TEXT,
    max_uses           INTEGER,                   -- NULL only per max_uses_status
    max_uses_status    TEXT NOT NULL DEFAULT 'missing_evidence'
                       CHECK (max_uses_status IN ('ok', 'ambiguous', 'range',
                                                  'not_mentioned', 'parse_failed', 'missing_evidence')),
    phi_status         TEXT NOT NULL DEFAULT 'missing_evidence'
                       CHECK (phi_status IN ('ok', 'ambiguous', 'range',
                                             'not_mentioned', 'parse_failed', 'missing_evidence')),
    phi_value_raw      TEXT,
    max_uses_value_raw TEXT,
    phi_evidence       TEXT,
    max_uses_evidence  TEXT,
    ingredient_scope   TEXT NOT NULL DEFAULT 'single_ingredient_only'
                       CHECK (ingredient_scope IN ('single_ingredient_only', 'mixture')),
    registration_status TEXT NOT NULL DEFAULT 'valid_at_access'
                       CHECK (registration_status IN ('valid_at_access', 'expired_at_access', 'unknown')),
    detail_sha256      TEXT,
    tag_sha256         TEXT,
    evidence_url       TEXT,
    review_status      TEXT NOT NULL DEFAULT 'needs_review'
                       CHECK (review_status IN ('needs_review', 'approved', 'rejected')),
    CHECK ( (phi_status = 'ok') = (phi_days IS NOT NULL) ),
    CHECK ( (max_uses_status = 'ok') = (max_uses IS NOT NULL) ),
    CHECK ( (phi_status IN ('ambiguous', 'range')) = (phi_value_raw IS NOT NULL) ),
    CHECK ( (max_uses_status IN ('ambiguous', 'range')) = (max_uses_value_raw IS NOT NULL) ),
    CHECK ( detail_sha256 IS NULL OR length(detail_sha256) = 64 ),
    CHECK ( tag_sha256 IS NULL OR length(tag_sha256) = 64 )
);

-- ---------------------------------------------------------------------------
-- product_uses  (raw label usage rows preserved; two-layer normalisation)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS product_uses (
    use_id              INTEGER PRIMARY KEY,
    reg_no              TEXT NOT NULL REFERENCES products(reg_no) ON UPDATE CASCADE ON DELETE CASCADE,
    crop_raw            TEXT NOT NULL,             -- label text, e.g. '水稻'
    crop_normalized     TEXT,                      -- 'rice' or NULL
    crop_status         TEXT NOT NULL
                        CHECK (crop_status IN ('exact', 'synonym', 'ambiguous', 'unmapped')),
    target_raw          TEXT NOT NULL,             -- label text, e.g. '稻飞虱' / '螟虫'
    detect_class        INTEGER,                   -- Pest24 detection class id or NULL
    detect_class_status TEXT NOT NULL
                        CHECK (detect_class_status IN ('exact', 'broad', 'ambiguous', 'unmapped')),
    target_normalized   TEXT,                      -- agricultural target (group name or species)
    target_status       TEXT NOT NULL
                        CHECK (target_status IN ('exact', 'group', 'ambiguous', 'unmapped')),
    dose_raw            TEXT NOT NULL,
    method_raw          TEXT NOT NULL,
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    source_sha256       TEXT NOT NULL,
    accessed_at         TEXT NOT NULL,
    CHECK ( (detect_class_status IN ('exact', 'broad')) = (detect_class IS NOT NULL) ),
    CHECK ( (target_status IN ('exact', 'group')) = (target_normalized IS NOT NULL) ),
    CHECK ( length(source_sha256) = 64 ),
    UNIQUE (reg_no, crop_raw, target_raw, dose_raw, method_raw)
);
CREATE INDEX IF NOT EXISTS idx_product_uses_reg ON product_uses(reg_no);
CREATE INDEX IF NOT EXISTS idx_product_uses_target ON product_uses(target_normalized);

-- ---------------------------------------------------------------------------
-- thresholds  (rebuild: ranges, explicit comparators only, review gate)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS thresholds (
    threshold_id   INTEGER PRIMARY KEY,
    threshold_type TEXT    NOT NULL
                   CHECK (threshold_type IN ('action_threshold', 'monitoring_trigger')),
    pest_id        INTEGER,                    -- Pest24 detection class id; NULL if none
    pest_name      TEXT    NOT NULL,
    pest_species   TEXT,                       -- agricultural target (group or species)
    pest_species_status TEXT
                   CHECK (pest_species_status IS NULL OR pest_species_status IN ('exact', 'group', 'ambiguous', 'unmapped')),
    crop           TEXT    NOT NULL,
    region         TEXT    NOT NULL,
    growth_stage   TEXT    NOT NULL,
    survey_method  TEXT    NOT NULL,
    metric         TEXT    NOT NULL,
    value          REAL,                       -- v1 column kept; ranges use value_low/value_high
    unit           TEXT,                       -- NULL when unit_status != 'explicit'
    year           INTEGER NOT NULL,
    source_id      TEXT    NOT NULL REFERENCES sources(source_id),
    quote          TEXT,
    note           TEXT,
    value_low      REAL,
    value_high     REAL,
    value_raw      TEXT,
    unit_raw       TEXT,
    unit_status    TEXT NOT NULL DEFAULT 'unconfirmed'
                   CHECK (unit_status IN ('explicit', 'inferred', 'unconfirmed')),
    comparator_raw TEXT,
    comparator_normalized TEXT
                   CHECK (comparator_normalized IS NULL OR
                          comparator_normalized IN ('>=', '>', '<=', '<', '==', 'range')),
    variety_type   TEXT,
    condition_text TEXT,
    survey_method_raw TEXT,
    page_ref       TEXT,
    quote_sha256   TEXT,
    target_status  TEXT,
    boundary_note  TEXT,
    evidence_level TEXT,
    conflict_group TEXT,
    review_status  TEXT NOT NULL DEFAULT 'needs_review'
                   CHECK (review_status IN ('needs_review', 'approved', 'rejected')),
    threshold_usable INTEGER NOT NULL DEFAULT 0 CHECK (threshold_usable IN (0, 1)),
    CHECK ( threshold_usable = 0 OR (
              review_status = 'approved'
              AND comparator_normalized IS NOT NULL
              AND value_low IS NOT NULL
              AND unit_status = 'explicit'
              AND (comparator_normalized <> 'range' OR value_high IS NOT NULL)
          ) ),
    CHECK ( quote_sha256 IS NULL OR length(quote_sha256) = 64 ),
    CHECK ( (unit_status = 'explicit') = (unit IS NOT NULL) )
);

-- ---------------------------------------------------------------------------
-- resistance  (three states: resistant | not_reported | unknown)
-- NOTE: resistance rows must name the agricultural species (never a broad detection
-- class such as "Rice planthopper"); see product_uses.target_normalized.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resistance (
    resistance_id      INTEGER PRIMARY KEY,
    pest               TEXT NOT NULL,
    active_ingredient  TEXT NOT NULL,
    region             TEXT NOT NULL,
    year               INTEGER NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('resistant', 'not_reported', 'unknown')),
    source_id          TEXT NOT NULL REFERENCES sources(source_id),
    evidence_text      TEXT,
    evidence_ref       TEXT,
    review_status      TEXT NOT NULL DEFAULT 'needs_review'
                       CHECK (review_status IN ('needs_review', 'approved', 'rejected'))
);

-- ---------------------------------------------------------------------------
-- passages  (one claim per passage, verbatim, stable ID + sha256 + page)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS passages (
    passage_id     TEXT PRIMARY KEY,
    source_id      TEXT NOT NULL REFERENCES sources(source_id),
    doc_title      TEXT NOT NULL,
    issuer         TEXT NOT NULL,
    doc_type       TEXT NOT NULL,
    crop           TEXT,
    region         TEXT,
    year           INTEGER,
    page_or_section TEXT,
    text           TEXT NOT NULL,
    text_sha256    TEXT NOT NULL,
    topic          TEXT NOT NULL CHECK (topic IN ('cultural', 'physical', 'biological', 'chemical', 'biology')),
    role           TEXT NOT NULL DEFAULT 'background'
                   CHECK (role IN ('background', 'nonchemical', 'chemical_background',
                                   'resistance_background', 'threshold_context')),
    page_start     INTEGER,
    page_end       INTEGER,
    section        TEXT,
    review_status  TEXT NOT NULL DEFAULT 'needs_review'
                   CHECK (review_status IN ('needs_review', 'approved', 'rejected')),
    CHECK ( length(text_sha256) = 64 ),
    CHECK ( page_start IS NULL OR page_end IS NULL OR page_end >= page_start )
);
