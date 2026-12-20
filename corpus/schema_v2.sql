-- QAM7 Task 4 corpus schema v2 (SQLite) — DRAFT FOR REVIEW (2026-12-20)
-- Supersedes v1 (schema.sql). v1 columns are preserved; changes are additive except
-- thresholds (rebuilt so value may be NULL for range / listing-only rows).
--
-- Global semantics (apply to every table):
--   * NULL never means "no requirement". A NULL phi_days / max_uses is only allowed when
--     the sibling status column records why (ambiguous | range | not_mentioned |
--     parse_failed | missing_evidence). "not_mentioned" = the source text does not state it;
--     it is NOT evidence that no interval/limit applies.
--   * Every evidence-bearing row points to a source_id and (where applicable) a sha256 of
--     the exact archived evidence (page snapshot / API response / quote).
--   * Sources are graded: A = official original release / official standard text;
--     B = official compilation or official archive copy; C = unofficial repost / secondary.

PRAGMA foreign_keys = ON;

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
    -- v2 additions
    source_type   TEXT NOT NULL DEFAULT 'original'
                  CHECK (source_type IN ('original', 'compilation', 'repost', 'derived')),
    evidence_level TEXT NOT NULL DEFAULT 'B'
                  CHECK (evidence_level IN ('A', 'B', 'C')),
    evidence_note TEXT
);

-- ---------------------------------------------------------------------------
-- products  (pilot scope: single_active_only; see ingredient_scope)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    reg_no             TEXT PRIMARY KEY,
    product_name       TEXT NOT NULL,
    active_ingredient  TEXT NOT NULL,          -- v2: always ONE active ingredient here
    formulation        TEXT,
    crop               TEXT NOT NULL,
    region             TEXT NOT NULL,
    phi_days           INTEGER,                -- NULL only per phi_status; never "unlimited"
    registrant         TEXT,
    valid_until        TEXT,                   -- ISO YYYY-MM-DD
    source_id          TEXT NOT NULL REFERENCES sources(source_id),
    accessed_at        TEXT NOT NULL,
    -- v2 additions
    active_content     TEXT,                   -- printed content of the single active, e.g. '70%'
    category           TEXT,
    toxicity           TEXT,
    max_uses           INTEGER,                -- per season/crop-cycle; NULL only per max_uses_status
    max_uses_status    TEXT NOT NULL DEFAULT 'missing_evidence'
                       CHECK (max_uses_status IN ('ok', 'ambiguous', 'range',
                                                  'not_mentioned', 'parse_failed', 'missing_evidence')),
    phi_status         TEXT NOT NULL DEFAULT 'missing_evidence'
                       CHECK (phi_status IN ('ok', 'ambiguous', 'range',
                                             'not_mentioned', 'parse_failed', 'missing_evidence')),
    phi_value_raw      TEXT,                   -- e.g. '14-21' or '南方14、北方25' when ambiguous/range
    max_uses_value_raw TEXT,
    phi_evidence       TEXT,                   -- verbatim sentence(s) from the approved label
    max_uses_evidence  TEXT,
    ingredient_scope   TEXT NOT NULL DEFAULT 'single_ingredient_only'
                       CHECK (ingredient_scope IN ('single_ingredient_only', 'mixture')),
    registration_status TEXT NOT NULL DEFAULT 'valid_at_access'
                       CHECK (registration_status IN ('valid_at_access', 'expired_at_access', 'unknown')),
    detail_sha256      TEXT,                   -- sha256(raw detail page)  -> product_uses.source_sha256
    tag_sha256         TEXT,                   -- sha256(raw approved-label page) -> phi/max_uses evidence
    evidence_url       TEXT,
    CHECK ( (phi_status = 'ok') = (phi_days IS NOT NULL) ),
    CHECK ( (max_uses_status = 'ok') = (max_uses IS NOT NULL) )
);

-- ---------------------------------------------------------------------------
-- product_uses  (raw label usage rows preserved verbatim + normalised target)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS product_uses (
    use_id            INTEGER PRIMARY KEY,
    reg_no            TEXT NOT NULL REFERENCES products(reg_no) ON UPDATE CASCADE ON DELETE CASCADE,
    crop_raw          TEXT NOT NULL,           -- label text, e.g. '水稻'
    crop_normalized   TEXT,                    -- 'rice' or NULL
    crop_status       TEXT NOT NULL
                      CHECK (crop_status IN ('exact', 'synonym', 'ambiguous', 'unmapped')),
    target_raw        TEXT NOT NULL,           -- label text, e.g. '稻飞虱' / '螟虫'
    target_normalized INTEGER,                 -- Pest24 class id 0..23; NULL unless status is exact/synonym
    target_status     TEXT NOT NULL
                      CHECK (target_status IN ('exact', 'synonym', 'ambiguous', 'unmapped')),
    dose_raw          TEXT NOT NULL,           -- e.g. '3-4克/亩'
    method_raw        TEXT NOT NULL,           -- e.g. '喷雾'
    source_id         TEXT NOT NULL REFERENCES sources(source_id),
    source_sha256     TEXT NOT NULL,           -- sha256 of the raw detail page this row came from
    accessed_at       TEXT NOT NULL,
    CHECK ( (target_normalized IS NULL) OR (target_status IN ('exact', 'synonym')) ),
    UNIQUE (reg_no, crop_raw, target_raw, dose_raw, method_raw)
);

-- ---------------------------------------------------------------------------
-- thresholds  (v2 rebuild: ranges, comparators, page refs, review state)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS thresholds (
    threshold_id   INTEGER PRIMARY KEY,
    threshold_type TEXT    NOT NULL
                   CHECK (threshold_type IN ('action_threshold', 'monitoring_trigger')),
    pest_id        INTEGER,                    -- v2: NULL when the source pest is not a Pest24 class
    pest_name      TEXT    NOT NULL,
    crop           TEXT    NOT NULL,
    region         TEXT    NOT NULL,
    growth_stage   TEXT    NOT NULL,
    survey_method  TEXT    NOT NULL,           -- normalised: per_100_hills | per_100_holes | per_100_plants | per_trap_per_night | per_hectare | per_mu | percent | percent_hills | percent_plants | ...
    metric         TEXT    NOT NULL,
    value          REAL,                       -- v1 column kept; for ranges value_low holds the low bound
    unit           TEXT    NOT NULL,
    year           INTEGER NOT NULL,
    source_id      TEXT    NOT NULL REFERENCES sources(source_id),
    quote          TEXT,
    note           TEXT,
    -- v2 additions
    value_low      REAL,
    value_high     REAL,                       -- NULL for point thresholds
    value_raw      TEXT,                       -- verbatim numeric token, e.g. '5%～6%'
    unit_raw       TEXT,                       -- unit exactly as printed
    comparator_raw TEXT,                       -- e.g. '达', '以上', '过', '' (implicit)
    comparator_normalized TEXT CHECK (comparator_normalized IN ('>=', '>', '<=', '<', '==', 'range', '')),
    variety_type   TEXT,                       -- e.g. '常规稻' / '杂交稻'
    condition_text TEXT,                       -- e.g. phenology condition that must co-hold
    survey_method_raw TEXT,
    page_ref       TEXT,                       -- 'PDF p.8 / printed p.5, 附录B 表B.1' or 'PDF p.11, 四(二)4(1)'
    quote_sha256   TEXT,
    target_status  TEXT,                       -- exact | synonym | ambiguous | listing_only | unmapped
    boundary_note  TEXT,
    evidence_level TEXT,
    conflict_group TEXT,                       -- thresholds in the same group conflict across sources
    review_status  TEXT NOT NULL DEFAULT 'needs_human_confirm'
                   CHECK (review_status IN ('needs_human_confirm', 'confirmed', 'rejected'))
);

-- ---------------------------------------------------------------------------
-- resistance  (three states: resistant | not_reported | unknown)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resistance (
    resistance_id      INTEGER PRIMARY KEY,
    pest               TEXT NOT NULL,
    active_ingredient  TEXT NOT NULL,
    region             TEXT NOT NULL,
    year               INTEGER NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('resistant', 'not_reported', 'unknown')),
    source_id          TEXT NOT NULL REFERENCES sources(source_id),
    -- v2 additions
    evidence_text      TEXT,
    evidence_ref       TEXT,
    review_status      TEXT NOT NULL DEFAULT 'needs_human_confirm'
                       CHECK (review_status IN ('needs_human_confirm', 'confirmed', 'rejected'))
);

-- ---------------------------------------------------------------------------
-- passages  (one claim per passage, verbatim)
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
    -- v2 additions
    role           TEXT NOT NULL DEFAULT 'background'
                   CHECK (role IN ('background', 'nonchemical', 'chemical_background',
                                   'resistance_background', 'threshold_context')),
    page_start     INTEGER,
    page_end       INTEGER,
    section        TEXT
);
