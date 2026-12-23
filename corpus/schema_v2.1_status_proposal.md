# Schema v2.1 状态表达设计草案（仅提案，未实施）

日期：2026-12-23。依据 D21「将来若要入库，应先设计能够区分 `explicit` 与 `external_evidence_inferred` 的状态表达，并单独审核来源适用性」。**本文件不修改 `schema_v2.sql`、不迁移数据库、不改任何阈值行。**

## 1. 设计原则

1. `unit_status='explicit'` **只能**表示「S1 原文明确记载该单位」，不得为容纳外部旁证而放宽其含义。
2. 外部证据推定必须有独立的证据类型、证据来源、SHA256 与审核状态，构成可复核链。
3. 现状 `unit_status ∈ ('explicit','inferred','unconfirmed')` 保持不变；新语义通过新增列表达，避免破坏既有 CHECK 与历史快照。
4. 激活（`threshold_usable=1`）仍须显式审批，不能由「找到了旁证」自动触发。

## 2. 建议新增列（仅 `thresholds` 表）

| 列名 | 类型 / 约束 | 用途 |
|---|---|---|
| `unit_evidence_type` | `TEXT CHECK (unit_evidence_type IS NULL OR unit_evidence_type IN ('source_text','external_corroboration','rule_inference'))` | 区分单位来源：原文记载 / 外部旁证 / 规则推断 |
| `unit_evidence_source_id` | `TEXT` | 外部旁证文档 id（如湖南规程）或 `source_id`（原文） |
| `unit_evidence_sha256` | `TEXT CHECK (length = 64)` | 外部证据文件指纹，保证可回溯 |
| `unit_evidence_quote` | `TEXT` | 外部证据中的原句（如「穗期亩平幼虫过10000条」） |
| `unit_evidence_review_status` | `TEXT DEFAULT 'needs_review' CHECK (... IN ('needs_review','approved','rejected'))` | 对外部证据适用性的单独审核 |
| `unit_evidence_reviewer` / `unit_evidence_review_date` | `TEXT` | 签字人与日期 |

## 3. 建议修订激活 CHECK（需单独审核通过后实施）

现行：
```sql
CHECK ( threshold_usable = 0 OR (
          review_status = 'approved'
          AND comparator_normalized IS NOT NULL
          AND value_low IS NOT NULL
          AND unit_status = 'explicit'
          AND (comparator_normalized <> 'range' OR value_high IS NOT NULL)
      ) )
CHECK ( (unit_status = 'explicit') = (unit IS NOT NULL) )
```

建议（草案）：
```sql
CHECK ( threshold_usable = 0 OR (
          review_status = 'approved'
          AND comparator_normalized IS NOT NULL
          AND value_low IS NOT NULL
          AND unit IS NOT NULL
          AND (comparator_normalized <> 'range' OR value_high IS NOT NULL)
          AND (
              (unit_status = 'explicit' AND unit_evidence_type = 'source_text')
              OR
              (unit_status = 'inferred'
               AND unit_evidence_type = 'external_corroboration'
               AND unit_evidence_source_id IS NOT NULL
               AND unit_evidence_sha256 IS NOT NULL
               AND unit_evidence_quote IS NOT NULL
               AND unit_evidence_review_status = 'approved')
          )
      ) )
```

配套不变：`unit_status='explicit'` 仍严格等价于 `unit IS NOT NULL`（即 `inferred` 时 `unit` 可以非空，需改写该 CHECK 为 `unit_status='unconfirmed' => unit IS NULL` 与「其余状态须有 unit」的组合；这是草案中唯一需要同步放宽的旧约束，且**仅在外部证据审核链齐全时才允许 `unit` 非空**）。

## 4. 对 T10 的预览（不写入）

若将来批准本草案并逐项审核通过，T10 的记录形态将是：`unit_raw='头'`、`unit='头/亩'`、`unit_status='inferred'`、`unit_evidence_type='external_corroboration'`、`unit_evidence_source_id='Hunan_GreenControl_Rice_PHI_Table1'`、`unit_evidence_quote='穗期亩平幼虫过10000条'`、`unit_evidence_review_status='approved'`；同时 `survey_method`、`metric` 代码、S1 附录 B 来源适用性仍需分别批准，`threshold_usable` 不会因本草案自动变为 1。

## 5. 未实施声明

- 未改 `schema_v2.sql` / `migrate_v1_to_v2.sql` / `qam7_corpus.sqlite`。
- 未新增数据库列；本文件只供审核，是否进入 Schema v2.1 由用户决定。
