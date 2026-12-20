-- QAM7 Task 4 corpus schema v1 -> v2 migration (SQLite) — REVISED DRAFT 2026-12-20
-- Usage: sqlite3 qam7_corpus.sqlite < migrate_v1_to_v2.sql
-- Keeps every v1 column; additive ALTERs + one table rebuild (thresholds).
-- Migrated rows never claim parsed values:
--   products.phi_status / max_uses_status = 'missing_evidence'
--   products.review_status / thresholds.review_status / passages.review_status /
--   resistance.review_status = 'needs_review'
--   thresholds.threshold_usable = 0, comparator_normalized = NULL, unit_status = 'unconfirmed'

PRAGMA foreign_keys = OFF;
BEGIN;

-- 1. sources: provenance grading
ALTER TABLE sources ADD COLUMN source_type TEXT NOT NULL DEFAULT 'original';
ALTER TABLE sources ADD COLUMN evidence_level TEXT NOT NULL DEFAULT 'B';
ALTER TABLE sources ADD COLUMN evidence_note TEXT;
UPDATE sources SET source_type = 'repost', evidence_level = 'C'
 WHERE source_id = 'S2_JiangsuPP_2024_trend';

-- 2. products
ALTER TABLE products ADD COLUMN active_content TEXT;
ALTER TABLE products ADD COLUMN category TEXT;
ALTER TABLE products ADD COLUMN toxicity TEXT;
ALTER TABLE products ADD COLUMN max_uses INTEGER;
ALTER TABLE products ADD COLUMN max_uses_status TEXT NOT NULL DEFAULT 'missing_evidence';
ALTER TABLE products ADD COLUMN phi_status TEXT NOT NULL DEFAULT 'missing_evidence';
ALTER TABLE products ADD COLUMN phi_value_raw TEXT;
ALTER TABLE products ADD COLUMN max_uses_value_raw TEXT;
ALTER TABLE products ADD COLUMN phi_evidence TEXT;
ALTER TABLE products ADD COLUMN max_uses_evidence TEXT;
ALTER TABLE products ADD COLUMN ingredient_scope TEXT NOT NULL DEFAULT 'single_ingredient_only';
ALTER TABLE products ADD COLUMN registration_status TEXT NOT NULL DEFAULT 'valid_at_access';
ALTER TABLE products ADD COLUMN detail_sha256 TEXT;
ALTER TABLE products ADD COLUMN tag_sha256 TEXT;
ALTER TABLE products ADD COLUMN evidence_url TEXT;
ALTER TABLE products ADD COLUMN review_status TEXT NOT NULL DEFAULT 'needs_review';

-- 3. product_uses (two-layer mapping; raw label text preserved)
CREATE TABLE IF NOT EXISTS product_uses (
    use_id              INTEGER PRIMARY KEY,
    reg_no              TEXT NOT NULL REFERENCES products(reg_no) ON UPDATE CASCADE ON DELETE CASCADE,
    crop_raw            TEXT NOT NULL,
    crop_normalized     TEXT,
    crop_status         TEXT NOT NULL
                        CHECK (crop_status IN ('exact', 'synonym', 'ambiguous', 'unmapped')),
    target_raw          TEXT NOT NULL,
    detect_class        INTEGER,
    detect_class_status TEXT NOT NULL
                        CHECK (detect_class_status IN ('exact', 'broad', 'ambiguous', 'unmapped')),
    target_normalized   TEXT,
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

-- 4. thresholds rebuild (range values, explicit comparators only, review/usable gate)
CREATE TABLE thresholds_v2 (
    threshold_id   INTEGER PRIMARY KEY,
    threshold_type TEXT    NOT NULL
                   CHECK (threshold_type IN ('action_threshold', 'monitoring_trigger')),
    pest_id        INTEGER,
    pest_name      TEXT    NOT NULL,
    pest_species   TEXT,
    pest_species_status TEXT
                   CHECK (pest_species_status IS NULL OR pest_species_status IN ('exact', 'group', 'ambiguous', 'unmapped')),
    crop           TEXT    NOT NULL,
    region         TEXT    NOT NULL,
    growth_stage   TEXT    NOT NULL,
    survey_method  TEXT    NOT NULL,
    metric         TEXT    NOT NULL,
    value          REAL,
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
INSERT INTO thresholds_v2 (
    threshold_id, threshold_type, pest_id, pest_name, pest_species, pest_species_status,
    crop, region, growth_stage, survey_method, metric, value, unit, year,
    source_id, quote, note,
    value_low, value_high, value_raw, unit_raw, unit_status,
    comparator_raw, comparator_normalized, variety_type, condition_text,
    survey_method_raw, page_ref, quote_sha256, target_status, boundary_note,
    evidence_level, conflict_group, review_status, threshold_usable
)
SELECT
    threshold_id, threshold_type, pest_id, pest_name, NULL, NULL,
    crop, region, growth_stage, survey_method, metric, value, unit, year,
    source_id, quote, note,
    value, NULL, CAST(value AS TEXT), unit, 'unconfirmed',
    NULL, NULL, NULL, NULL,
    survey_method, NULL, NULL, NULL, NULL,
    NULL, NULL, 'needs_review', 0
FROM thresholds;
DROP TABLE thresholds;
ALTER TABLE thresholds_v2 RENAME TO thresholds;

-- 5. passages
ALTER TABLE passages ADD COLUMN role TEXT NOT NULL DEFAULT 'background';
ALTER TABLE passages ADD COLUMN page_start INTEGER;
ALTER TABLE passages ADD COLUMN page_end INTEGER;
ALTER TABLE passages ADD COLUMN section TEXT;
ALTER TABLE passages ADD COLUMN review_status TEXT NOT NULL DEFAULT 'needs_review';

-- 6. resistance
ALTER TABLE resistance ADD COLUMN evidence_text TEXT;
ALTER TABLE resistance ADD COLUMN evidence_ref TEXT;
ALTER TABLE resistance ADD COLUMN review_status TEXT NOT NULL DEFAULT 'needs_review';

COMMIT;
PRAGMA foreign_keys = ON;
