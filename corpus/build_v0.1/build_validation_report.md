# Corpus v0.1 建库校验报告

- 构建时间：2026-12-20T18:09:28+08:00
- Schema：v2（`schema_v2.sql`，sha256 `e773ecca22a42d70e66bcda3721d75cd2c64b81fca92bec6a557fdc3152b0142`）
- SQLite：`qam7_corpus.sqlite`（sha256 `4ae066284eea8c58636dcafd506b15e08cda409b0fef3e57f39dd9306197a151`，3010560 B）
- 校验：`integrity_check=ok`，`foreign_key_check=ok`，v1→v2 迁移测试 `ok`

## 记录数量

| 表 | 行数 | 说明 |
|---|---:|---|
| sources | 5 | S1/S2(×2)/S3/S4 |
| products | 2794 | 水稻、有效期内、单剂 2794；全部 `single_ingredient_only` |
| product_uses | 3121 | 水稻用途行（源 CSV 3124 行，去掉完全相同的重复 3 行：['PD20085477|稻纵卷叶螟|20-40克/亩|喷雾', 'PD20085783|稻纵卷叶螟|30-40毫升/亩|喷雾', 'PD20230677|稻纵卷叶螟|5-7毫升/亩|喷雾']）；保留 raw + 两层映射 |
| thresholds | 12 | 仅 S1 12 条；全部 `needs_review`、`usable=0`；S2=0、S4=0 |
| passages | 40 | 仅 S4 p.7–14 的 40 条；role 分布 {'background': 9, 'chemical_background': 20, 'nonchemical': 10, 'resistance_background': 1} |
| resistance | 0 | v0.1 为空（S4 C40 与 S2 抗性仅候选，不激活） |

## Products 状态拆分（空值均带状态，不代表“无要求”）

| phi_status | 行数 |
|---|---:|
| ok | 2542 |
| ambiguous | 64 |
| range | 2 |
| not_mentioned | 185 |
| parse_failed | 1 |

| max_uses_status | 行数 |
|---|---:|
| ok | 2404 |
| ambiguous | 41 |
| range | 9 |
| not_mentioned | 287 |
| parse_failed | 53 |

## 两层靶标映射检查

- target_status：`{'ambiguous': 361, 'exact': 1448, 'group': 1166, 'unmapped': 146}`
- detect_class_status：`{'ambiguous': 19, 'broad': 347, 'exact': 2609, 'unmapped': 146}`
- `螟虫` 19 行：`detect_class=NULL, target_normalized=NULL, target_status=ambiguous`（CHECK 强制，已查询确认 0 违规）
- `target_status=group` 仅 `稻飞虱` 一个取值（不向褐飞虱/灰飞虱/白背飞虱扩散）

## 阈值审核闸门

- `thresholds` 12 行全部 `review_status=needs_review`、`threshold_usable=0`；`threshold_usable=1` 行数 = 0。
- `comparator_normalized` 不含空串：T01–T03/T06–T09 为 NULL；T04/T05/T11 为 `>=` 候选；T10 为 `>`。
- S4 11 条阈值候选只存在于 `corpus/extraction/S1_S4/S4_threshold_candidates.jsonl`，**不在 thresholds 表**。
- S2（江苏趋势、江阴第11期）均无数值防治指标 → thresholds 中 S2 行数 = 0。

## 来源与证据等级

| source_id | source_type | evidence_level | file_sha256 (前16位) |
|---|---|---|---|
| S1_NYT4298_2023 | original | B | `64da040fe0a6df03…` |
| S2_JiangsuPP_2024_trend | repost | C | `210b50d012e66da2…` |
| S2_Jiangyin_2024_11 | original | A | `c4961c879ee957c7…` |
| S3_ICAMA_registry | original | A | `3d35fa6a7c7bd030…` |
| S4_NATESC_2025_rice | compilation | A | `7ed61242c6da5b2f…` |

## 待决与限制

- T10：比较符 `>` 已确认；单位未确认（`unit=NULL, unit_status=unconfirmed`），不可用。
- T11：区间 10%–15% 已确认；触发语义待裁定，不得按 value_low=10 单边界使用。
- T06–T09：无显式比较词，`comparator NULL`，等待判定依据。
- S2 江苏趋势仍为 `repost/C`（省站原件未取得）；江阴为 `original/A` 但 `region=Jiangyin`。
- Products 60 条分层抽样核验见 `audit/` 报告（AI 对照原始页面，待人工签字）。
- **未冻结 corpus_v1.0，未生成 cases_v1.json，未启动三智能体。**
