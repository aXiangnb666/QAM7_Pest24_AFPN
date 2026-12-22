# S1 / S4 抽取结果与 Schema v2 草案（审核用）

日期：2026-12-20。范围：只做抽取与候选记录，**未写入正式 SQLite**。

## 0. 工具与限制

- `workbuddy-pdf` CLI 在本机对两份 PDF 均异常退出（0xC0000005），改用 PyMuPDF/pypdf 直接读文本层；S1 文本层是**乱码级 OCR**（如 p.8 “粘辅率/枯销率”），不能当引文来源；表 B.1 数值由页面渲染图（330–900 dpi）逐格转录，属于 **AI 读图转录，需要人工对照原页确认**。
- S4 文本层干净；该 PDF 是**六份方案的汇编**（小麦 p.2–6、水稻 **p.7–14**、玉米 p.15–19、马铃薯 p.20–23、农区蝗虫 p.24–26、草地螟 p.27–28）。本报告页码一律用 PDF 文件页序（与页眉 “— n —” 一致）。

## 1. S1（NY/T 4298—2023）结果

文件：`S1_threshold_candidates.jsonl/.csv`，12 条：10 条 Pest24 相关数值候选 + 1 条非 Pest24（稻蓟马）+ 1 条 listing_only（大螟）。

- 位置：附录 B（资料性）表 B.1，**PDF p.8 / 印刷 p.5**。
- 单位口径：全部为田间调查单位（每百丛、%、每公顷残留虫量），**没有任何灯诱单位**；不得与 `light_trap_per_night` 比较或互换。
- 候选（pest → 指标）：
  - 二化螟（9）：育秧期枯鞘率 5%–6%（常规中稻）/ 3%–5%（杂交稻）/ 二代 0.6%–1%；分蘖期枯鞘率 ≥3.5%（“达”）；穗期上代每公顷平均残留虫量 ≥7500 头/公顷，且附物候条件“当代卵孵化盛期与水稻破口期相吻合”。
  - 稻飞虱（0）：分蘖盛期 500 头/百丛；穗期常规稻 1000 头/百丛、杂交稻 1500 头/百丛。
  - 稻纵卷叶螟（1）：分蘖及圆秆拔节期 50 个束尖/百丛；穗期平均幼虫“过 10000 头”（单位未重复“每百丛”，推断为头/百丛）。
  - 稻蓟马：卷叶株率 ≥10%–15%（4–5 叶条件）——Pest24 无此类，标 `in_pest24=no`。
  - 大螟：只与二化螟并列列入“主要病虫害”，指标文字只写二化螟 → `listing_only`，不分配数值。
  - 三化螟：**表 B.1 无条目**。
- 需人工确认的边界（已写入每条 `boundary_note`）：
  1. 多数行只列数值、无比较词；是否按“达到指标即 ≥”实现，需在 cases 冻结时裁定（目前 `comparator_normalized` 留空，不替原文决定）。
  2. 稻纵卷叶螟“幼虫过 10000 头”的“过”：按字面记 `>`；若原文应为“达”则 `>=`，需核对纸质标准。
  3. 二化螟“枯鞘率”未写株/丛（S4 明确区分枯鞘丛率与枯鞘株率），两者**不可直接对齐**。
  4. 稻纵卷叶螟“50 个束尖”与 S4 的“束叶尖”是否同义，按原文分别保留，不合并措辞。

## 2. S4（2025 年水稻重大病虫害防控技术方案）结果

文件：`S4_passage_candidates.jsonl`（40 条）、`S4_rice_pages.json`（p.7–14 规范化文本）、`S4_threshold_candidates.jsonl/.csv`（11 条）。

- 段落切分：按原文有序标题（一、二、三…；（一）…；（1）…；1.…）确定性切分，无 LLM；每条含 `pdf_page_start/end`、`section`、`topic`、`role`、`text_sha256`。
- 分布：topic = chemical 21 / biology 9 / cultural 6 / physical 2 / biological 2；role = chemical_background 20 / nonchemical 10 / background 9 / resistance_background 1。
- 非化学措施（10 条，`role=nonchemical`）：选用抗（耐）性品种、生态调控、农艺措施（翻耕灌水灭蛹/健身栽培/清洁田园/稻鸭共育）、理化诱控、生物农药控害、释放赤眼蜂、物理阻隔。
- 背景/区域（9 条）：引言、防控目标、防控策略、六稻区重点。**江苏相关**：`S4-C06` 长江中下游单季稻区（含江苏，p.8）与 `S4-C08` 黄淮稻区（含江苏北部，p.8）。
- 化学背景（20 条，`role=chemical_background`，**只作背景证据**，不绕过 product registry 与 G1–G3 闸门）：种子处理、带药移栽、免疫诱抗、综合施药、各病虫分项、注意事项。
- 抗性背景（1 条，`S4-C40`，p.14）：按抗药性监测给出的暂停/限制/轮换建议（二化螟/稻飞虱/稻纵卷叶螟），可作 G2 叙述性证据候选，但非分省分年的结构化记录 —— 不能直接生成 `resistant/not_reported` 行。
- 阈值候选（11 条，全部 `chemical_background`，只作背景）：
  - 二化螟：分蘖期枯鞘丛率 8%–10%（“达到”≥）**或**枯鞘株率 3%（T01/T02，p.11）。
  - 稻飞虱：分蘖至孕穗期 1000 头/百丛、穗期 1500 头/百丛（T03/T04，p.12）。
  - 稻纵卷叶螟：分蘖期 150 个束叶尖/百丛、孕穗后 60 个束叶尖/百丛（T05/T06，p.12）。
  - 三化螟：每亩卵块数达到 40 块（“达到”≥，p.13，T07；**S1 无对应项**）。
  - 灰飞虱带毒虫量 1000/3000/6700/10000 头/亩（T08–T11，p.13）：与条纹叶枯病/黑条矮缩病挂钩，`pest_id` 留空，不归入 class 0 常规指标。

## 3. S1 vs S4 阈值冲突（未合并，未择一）

| 冲突组 | S1（2023 标准，长江中下游） | S4（2025 全国方案） | 差异 |
|---|---|---|---|
| 稻飞虱 | 分蘖盛期 500；穗期常规 1000 / 杂交 1500 头/百丛 | 分蘖至孕穗期 1000；穗期 1500 头/百丛 | S4 分蘖期高一倍；S4 不区分常规/杂交 |
| 稻纵卷叶螟 | 分蘖及圆秆拔节期 50 个束尖/百丛；穗期幼虫“过”10000 头 | 分蘖期 150 个、孕穗后 60 个束叶尖/百丛 | 单位表述不同（束尖/束叶尖）、数值不同 |
| 二化螟 | 分蘖期枯鞘率 3.5%（株/丛未注明）；穗期残留 7500 头/公顷 | 分蘖期枯鞘丛率 8%–10% **或** 枯鞘株率 3%；穗期定性 | 指标口径不同，**不可直接比大小** |
| 三化螟 | 无 | 每亩卵块 40 块 | S1 缺项 |
| 大螟 | listing_only | 无专用指标 | 无数值 |

**建议（待确认）**：pilot 的 `thresholds` 默认取 S1（行业标准）+ S2（地方情报）；S4 的化学阈值作为 `chemical_background` 保留、不进入默认判定，只在需要时做敏感性对照；`cases_v1.json` 必须显式绑定 `threshold_id/source_id`，不按虫名自动选值。请确认是否采用，或指定以 S4 为 2025 季主阈值。

## 4. Schema v2 草案（待审核）

文件：`corpus/schema_v2.sql`（全量）、`corpus/migrate_v1_to_v2.sql`（v1→v2 迁移）、`corpus/schema_v2.patch`（与 v1 的 diff）。
已在临时库验证：全新 v2 建库通过；v1 建库后执行迁移通过（integrity_check ok，foreign_key_check 空）；`phi_status='ok'` 但 `phi_days IS NULL` 被 CHECK 拒绝。

变更要点：
1. **products**：新增 `category`、`toxicity`、`max_uses`、`max_uses_status`、`phi_status`、`phi_value_raw`、`max_uses_value_raw`、`phi_evidence`、`max_uses_evidence`、`active_content`、`ingredient_scope`（默认 `single_ingredient_only`，CHECK 允许 `mixture`）、`registration_status`、`detail_sha256`、`tag_sha256`、`evidence_url`；`active_ingredient` 保持“单剂单成分”。
2. **product_uses（新表）**：`reg_no, crop_raw, crop_normalized, crop_status, target_raw, target_normalized, target_status, dose_raw, method_raw, source_id, source_sha256, accessed_at`；保留原始标签文本，归一只写规范化列；`target_normalized` 仅在 `target_status ∈ {exact, synonym}` 时允许非空；唯一约束防重复。
3. **阈值/证据语义**：`phi_status`/`max_uses_status` 词表 = `ok | ambiguous | range | not_mentioned | parse_failed | missing_evidence`。**空值不等于无要求**：`ok` 必须带值（CHECK），其余状态必须留空并保留 evidence/value_raw。v1 迁移行默认 `missing_evidence`。
4. **thresholds**：保留 v1 列；新增 `value_low/value_high/value_raw/unit_raw/comparator_raw/comparator_normalized/variety_type/condition_text/survey_method_raw/page_ref/quote_sha256/target_status/boundary_note/evidence_level/conflict_group/review_status`；`pest_id` 与 `value` 允许 NULL（非 Pest24 / 区间 / listing_only）；所有候选默认 `needs_human_confirm`。
5. **passages**：新增 `role`（background/nonchemical/chemical_background/resistance_background/threshold_context）、`page_start/page_end`、`section`；`topic` 加 CHECK 限五类。
6. **sources**：新增 `source_type`（original/compilation/repost/derived）、`evidence_level`（A/B/C）、`evidence_note`；迁移脚本自动把 `S2_JiangsuPP_2024_trend` 标为 `repost` / `C`。江阴保持 `original` / `A` 但 `region=Jiangyin` 不变。
7. **resistance**：新增 `evidence_text`、`evidence_ref`、`review_status`。

### 4.1 产品字段状态拆分（S3，2794 条，尚未改库）

把原 `not_found` 按标签文本拆开（规则：标签提到“安全间隔/收获间隔”→ `parse_failed`，完全没提 → `not_mentioned`）：

| 字段 | ok | ambiguous | range | not_mentioned | parse_failed |
|---|---:|---:|---:|---:|---:|
| phi_status | 2465 | 45 | 2 | 157 | 125 |
| max_uses_status | 2352 | 53 | 9 | 139 | 241 |

说明：这是**抽取状态**，不是正确率；`ok` 仍需人工抽样核验才可视为可用。建议核验方案：分层抽 60 条（ok 30、ambiguous 全部 45 中抽 10、range 全 2、parse_failed 8、not_mentioned 10），人工对照标签原句签字；结果写入 `review_status`。

### 4.2 靶标归一规则（待确认后写入 build）

| target_raw | target_normalized | target_status |
|---|---|---|
| 稻飞虱 / 褐飞虱 / 灰飞虱 / 白背飞虱 / 飞虱 | 0（synonym 除“稻飞虱”exact） | exact / synonym |
| 稻纵卷叶螟 | 1 | exact |
| 三化螟 | 2 | exact |
| 二化螟 | 9 | exact |
| 大螟 | 5 | exact |
| 螟虫（19 行） | NULL | ambiguous（不改写、不参与二化螟阈值与推荐） |
| 叶蝉、蓟马、稻蓟马、稻水象甲、稻苞虫、稻瘿蚊、潜叶蝇等 | NULL | unmapped |

## 5. 待你确认（审核通过后我才建正式 SQLite）

1. Schema v2 是否按草案通过（含 thresholds/passages/sources/resistance 的扩展），或只接受 products/product_uses 部分。
2. 阈值默认口径：建议 S1+S2 主用、S4 仅背景；还是 2025 季以 S4 为准。
3. 无数值比较词的行是否统一按 `>=`；S1-T10“过”是否按 `>`。
4. 靶标归一表是否通过；`螟虫` 19 行保持 ambiguous 不参与推荐。
5. `bin 2`：S2 江苏原文补充与证据等级标记（下一步做；拿不到时保留 `repost/C`）。

## 6. 审核意见落地（2026-12-20 17:52）

按审核意见完成修订（`DECISIONS.md` D9）：
1. `schema_v2.sql` / `migrate_v1_to_v2.sql` / `schema_v2.patch` 已更新：`thresholds` 增加 `unit_status`、`pest_species*`、`review_status`（needs_review/approved/rejected）、`threshold_usable`（默认 0，CHECK 强制 approved+显式比较符+单位 explicit 才可 1）；`comparator_normalized` 仅 NULL 或显式词表（无比较词保持 NULL，不再写 `''`）；`product_uses` 改为两层映射（`detect_class*` 与 `target_normalized*` 分离，含一致性 CHECK）；`passages/products/resistance` 加 `review_status`。临时库约束测试通过（5 类非法写入均被拒）。
2. 候选文件已更新：S1 12 条、S4 11 条全部 `review_status=needs_review`、`threshold_usable=0`；新增 `pest_species/pest_species_status/unit_status`。S1-T10 保持 `comparator='>'` 候选 + `unit_status=inferred`（不可用）；无比较词行 `comparator_normalized` 为空。
3. 两层靶标映射：`extraction/S3_target_mapping/target_mapping_v2.csv`（18 个 raw target）、`product_uses_v2_preview.csv`（3124 行）与计数：target_status = exact 1451 / group 1166 / ambiguous 361 / unmapped 146；detect_class_status = exact 2612 / broad 347 / ambiguous 19 / unmapped 146。
4. S1 原页供审：`S1_p8_page.png`（PDF p.8，300 dpi 整页）、`S1_p8_table.png`（表 B.1，420 dpi）。
5. 阈值来源执行 S1+S2；S4 仅背景；S1 待原页抽查前不激活，故 `thresholds` 中目前没有任何 `threshold_usable=1` 行。
6. 未冻结 corpus_v1.0，未生成 cases_v1，未建正式 SQLite。

## 7. 原页核对后修正（2026-12-20 17:56）

- 核对结果：T01–T11 数值与原页一致；T12 listing_only 通过；所有行 `transcription_status=confirmed_by_reviewer_2026-12-20`；**全部仍 `review_status=needs_review`、`threshold_usable=0`**（未批量激活）。两层靶标映射通过。
- 修正内容（已重生成 CSV/JSONL）：
  - T06–T08 备注改为“原文仅列数值，无显式比较词；comparator_normalized=NULL；threshold_usable=0；等待补充适用判定依据”；不再写“惯例 ≥”。
  - T09 同口径：保留 `value_low=50`、`个束尖/百丛`、`comparator_normalized=NULL`。
  - T10：`comparator_raw='过'`、`comparator_normalized='>'`（原页明确为“过”，取消“过/达”歧义描述）；`unit_raw='头'`、`unit=NULL`、`unit_status='unconfirmed'`、`survey_method='unconfirmed'`、`metric='larvae_count_unit_unconfirmed'`、`threshold_usable=0`。
  - T11：保留区间 10–15%（`value_low=10, value_high=15`），`comparator_normalized='>='` 仅作候选，加 `range_semantics_pending;comparator_candidate` 标记与备注：不得按 value_low=10 单边界自动判定，触发语义待裁定。
  - T05 备注明确“阈值与物候条件同时满足”，不可只判数量。
- 下一步：补 S2 原件/证据等级，再建 SQLite 与 manifest；T10 单位与 T11 区间语义须在 cases_v1 设计与激活前裁定。

## 8. 阶段 B 语义审计（2026-12-22，只读）

见 `corpus/audit/threshold_semantics/S1_threshold_semantic_audit.md` / `.csv`：12 条全部建议保持 `threshold_usable=0`；T10 单位证据不足（S1 全文无定义）、T11 区间触发语义未决、T06–T09 无显式比较词、T01–T03 区间/指标基数未明、T04 枯鞘率基数未明、T05 物候条件未结构化、T12 listing_only。数据库未改动。
