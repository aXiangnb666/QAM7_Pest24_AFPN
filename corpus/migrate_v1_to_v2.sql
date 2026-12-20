-- QAM7 Task 4 corpus schema v1 -> v2 migration (SQLite) — DRAFT FOR REVIEW
-- Usage: sqlite3 qam7_corpus.sqlite < migrate_v1_to_v2.sql
-- Keeps every v1 column name; additive ALTERs plus one table rebuild (thresholds).
-- v1 rows that never had extraction evidence get phi_status / max_uses_status =
-- 'missing_evidence' (NOT 'ok', NOT 'not_mentioned'), so empty fields can never be read
-- as "no requirement".

PRAGMA foreign_keys = OFF;
BEGIN;

-- 1. sources: provenance grading
ALTER TABLE sources ADD COLUMN source_type TEXT NOT NULL DEFAULT 'original';
ALTER TABLE sources ADD COLUMN evidence_level TEXT NOT NULL DEFAULT 'B';
ALTER TABLE sources ADD COLUMN evidence_note TEXT;
UPDATE sources SET source_type = 'repost', evidence_level = 'C'
 WHERE source_id = 'S2_JiangsuPP_2024_trend';

-- 2. products: label-level fields + evidence links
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

-- 3. product_uses: raw label usage rows (verbatim) + normalised target
CREATE TABLE IF NOT EXISTS product_uses (
    use_id            INTEGER PRIMARY KEY,
    reg_no            TEXT NOT NULL REFERENCES products(reg_no) ON UPDATE CASCADE ON DELETE CASCADE,
    crop_raw          TEXT NOT NULL,
    crop_normalized   TEXT,
    crop_status       TEXT NOT NULL
                      CHECK (crop_status IN ('exact', 'synonym', 'ambiguous', 'unmapped')),
    target_raw        TEXT NOT NULL,
    target_normalized INTEGER,
    target_status     TEXT NOT NULL
                      CHECK (target_status IN ('exact', 'synonym', 'ambiguous', 'unmapped')),
    dose_raw          TEXT NOT NULL,
    method_raw        TEXT NOT NULL,
    source_id         TEXT NOT NULL REFERENCES sources(source_id),
    source_sha256     TEXT NOT NULL,
    accessed_at       TEXT NOT NULL,
    CHECK ( (target_normalized IS NULL) OR (target_status IN ('exact', 'synonym')) ),
    UNIQUE (reg_no, crop_raw, target_raw, dose_raw, method_raw)
);
CREATE INDEX IF NOT EXISTS idx_product_uses_reg ON product_uses(reg_no);
CREATE INDEX IF NOT EXISTS idx_product_uses_target ON product_uses(target_normalized);

-- 4. thresholds: rebuild to allow range / listing-only rows and evidence fields
CREATE TABLE thresholds_v2 (
    threshold_id   INTEGER PRIMARY KEY,
    threshold_type TEXT    NOT NULL
                   CHECK (threshold_type IN ('action_threshold', 'monitoring_trigger')),
    pest_id        INTEGER,
    pest_name      TEXT    NOT NULL,
    crop           TEXT    NOT NULL,
    region         TEXT    NOT NULL,
    growth_stage   TEXT    NOT NULL,
    survey_method  TEXT    NOT NULL,
    metric         TEXT    NOT NULL,
    value          REAL,
    unit           TEXT    NOT NULL,
    year           INTEGER NOT NULL,
    source_id      TEXT    NOT NULL REFERENCES sources(source_id),
    quote          TEXT,
    note           TEXT,
    value_low      REAL,
    value_high     REAL,
    value_raw      TEXT,
    unit_raw       TEXT,
    comparator_raw TEXT,
    comparator_normalized TEXT CHECK (comparator_normalized IN ('>=', '>', '<=', '<', '==', 'range', '')),
    variety_type   TEXT,
    condition_text TEXT,
    survey_method_raw TEXT,
    page_ref       TEXT,
    quote_sha256   TEXT,
    target_status  TEXT,
    boundary_note  TEXT,
    evidence_level TEXT,
    conflict_group TEXT,
    review_status  TEXT NOT NULL DEFAULT 'needs_human_confirm'
                   CHECK (review_status IN ('needs_human_confirm', 'confirmed', 'rejected'))
);
INSERT INTO thresholds_v2 (
    threshold_id, threshold_type, pest_id, pest_name, crop, region, growth_stage,
    survey_method, metric, value, unit, year, source_id, quote, note,
    value_low, value_high, value_raw, unit_raw, comparator_raw, comparator_normalized,
    survey_method_raw, page_ref, evidence_level, review_status
)
SELECT
    threshold_id, threshold_type, pest_id, pest_name, crop, region, growth_stage,
    survey_method, metric, value, unit, year, source_id, quote, note,
    value, NULL, CAST(value AS TEXT), unit, NULL, '', survey_method, NULL, NULL, 'needs_human_confirm'
FROM thresholds;
DROP TABLE thresholds;
ALTER TABLE thresholds_v2 RENAME TO thresholds;

-- 5. passages: role + page span
ALTER TABLE passages ADD COLUMN role TEXT NOT NULL DEFAULT 'background';
ALTER TABLE passages ADD COLUMN page_start INTEGER;
ALTER TABLE passages ADD COLUMN page_end INTEGER;
ALTER TABLE passages ADD COLUMN section TEXT;

-- 6. resistance: evidence text/ref + review state
ALTER TABLE resistance ADD COLUMN evidence_text TEXT;
ALTER TABLE resistance ADD COLUMN evidence_ref TEXT;
ALTER TABLE resistance ADD COLUMN review_status TEXT NOT NULL DEFAULT 'needs_human_confirm';

COMMIT;
PRAGMA foreign_keys = ON;
