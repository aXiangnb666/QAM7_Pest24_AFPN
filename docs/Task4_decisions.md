# Task 4 决策记录

日期：2026-12-20

## D1. LLM 部署：路线 A 定案（本地、离线）

**决定**：Task 4 正式评测采用本地部署的开源 LLM，经 OpenAI 兼容接口调用；推理与评测在离线环境执行，不向外部服务传输图像或请求文本。模型版本、提示词、参数与生成结果全部留档，正式案例首次生成后缓存，消融复用相同输入与缓存结果。

**依据**（Specification Report 原文）：

- Tools and environment：「a local hybrid index for retrieval, and an LLM called through an interface or served locally … **Inference and evaluation run offline.**」
- Ethics / Data privacy：「an uploaded image is processed on the same machine to produce the requested answer and **is not stored or transmitted**.」

| 项 | 设定 |
|---|---|
| 接口 | OpenAI 兼容协议（`LLMClient`，`base_url` 指向本地服务）|
| 部署 | Ollama 或 vLLM（24 GB 4090 可跑 7B 级）|
| 起始模型 | Qwen2.5-7B-Instruct（固定具体快照号，不写别名）|
| 后续候选 | 14B，仅在 7B 10 条试跑不达标、调提示与结构化输出后仍不行时再评估 |
| 温度 | 0 |
| Editor / Single-agent | 同一模型快照 |
| 输出约束 | JSON Schema（Structured Outputs），仍由本地 Validator 校验 |
| 日志 | `llm_log.jsonl`：`client_version`、`model`、`prompt_version`、`prompt_sha256`、`generation_config`、`passage_ids`、`request_key`、`cache_hit`、`latency_ms`、`raw_response`、`response_sha256`、`timestamp` |

注意：OpenAI 兼容只代表接口兼容，不代表输出天然符合 JSON Schema；Ollama 与 vLLM 的结构化输出支持不同，需分别测试。

**本地 LLM 验收（10 条试跑，先于任何三智能体开发）**：
1. JSON Schema 通过率；
2. `passage_id` 遵循率；
3. 无依据陈述比例；
4. 中文建议可读性与准确性；
5. 本地显存峰值与推理时间；
6. 完全断网时仍能完成推理。

## D2. 语料与判定：v2 已确认的三项架构约束

1. **两阶段分离**：灯诱计数（`light_trap_per_night`）只能与同单位 `monitoring_trigger` 比较；田间调查数据（每百丛/每百穴等）才与 `action_threshold` 比较。
2. **抗性三态**：`resistant` / `not_reported` / `unknown`。`not_reported` 只表示指定地区、年份的资料中无报告，不代表科学上证明无抗性。
3. **G3 按计划施药日期**：`harvest_date - planned_application_date >= phi_days`。

## D3. 实现前补充的三个约束

1. **日期与有效期**：`planned_application_date`、`harvest_date`、`valid_until` 统一 ISO `YYYY-MM-DD`；若登记有效期早于计划施药日期，G1 不通过。
2. **抗性数据时间范围**：`not_reported` 不能由“数据库查不到记录”自动生成，必须有明确的地区、年份与资料覆盖依据；否则记 `unknown`。
3. **阈值边界**：明确 `value >= threshold` 还是 `value > threshold` 为达到防治指标，**按来源原文措辞**实现，由代码执行，不能由模型决定。

## D4. 执行顺序（不先写完整三智能体）

1. 本地 LLM 验收（固定快照 → 本地服务 → 断网验证 → 10 条结构化输出试跑）
2. 来源文件归档（四类来源进 `corpus/sources/`，SHA256，登记 `sources` 表；江苏植保站转载件与原始发布件区分）
3. 构建语料（`build_corpus.py` → thresholds / products / resistance / passages + `manifest.json`）
4. 冻结案例模板（`cases_v1.json`：预期判定、拒答条件、边界条件）
5. 接入 Retriever → Editor → Validator（先查表与检索，再生成，最后合规闸门）

## D5. Schema v2 正式确认（2026-12-20）

**决定**：语料库 schema 升级到 v2；保留 v1 兼容性，提供迁移脚本（`migrate_v1_to_v2.sql`）；迁移完成、审核通过前不批量写入正式 SQLite。

| 项 | 设定 |
|---|---|
| 新表 | `product_uses(reg_no, crop_raw, crop_normalized, crop_status, target_raw, target_normalized, target_status, dose_raw, method_raw, source_id, source_sha256, accessed_at)`，保留原文并另存归一化结果 |
| `products` 新增 | `category`、`toxicity`、`max_uses`、`max_uses_status`、`phi_status`、`phi_value_raw`、`max_uses_value_raw`、`phi_evidence`、`max_uses_evidence`、`active_content`、`ingredient_scope`、`registration_status`、`detail_sha256`、`tag_sha256`、`evidence_url` |
| 单成分语义 | `active_ingredient` 只存单一有效成分；v1 仅抓单剂，`ingredient_scope` 默认 `single_ingredient_only`，不得暗示覆盖全部登记产品 |
| 空值语义 | 任何空字段都不表示“无限制/无要求”：`phi_status`/`max_uses_status` ∈ `ok / ambiguous / range / not_mentioned / parse_failed / missing_evidence`，`ok` 必须带值（CHECK），其余状态保留原句与 raw，v1 迁移行默认 `missing_evidence` |
| 阈值扩展 | `thresholds` 增加区间、比较词、页码、条件、复核状态等字段（S1 表 B.1 存在区间与无数值比较词；`pest_id`/`value` 允许 NULL） |
| 来源分级 | `sources.source_type`（original/compilation/repost/derived）与 `evidence_level`（A 官方原件/正式标准；B 官方汇编或官方存档复制件；C 非官方转载） |

## D6. 泛称“螟虫”的靶标归一规则（2026-12-20）

**决定**：`target_raw = 螟虫` 不自动归入二化螟，写入 `product_uses` 时 `target_normalized = NULL, target_status = ambiguous`；仅当原始材料明确指向二化螟时才归一为 class 9。`ambiguous` / `unmapped` 行不参与具体虫种的阈值判定与产品推荐。

## D7. 抽取边界与证据口径（2026-12-20）

1. **S1**：只取附录 B（表 B.1）的田间调查单位、方法、指标、比较符号与适用生育期；每条保留原文、页码、原始单位。灯诱量不得转换为田间行动阈值。
2. **S4**：优先非化学措施、虫种识别与综合防治建议；化学防治段只作背景证据（`role=chemical_background`），不得绕过产品登记目录与三道化学闸门；S4 中的药剂名不进 `products`。
3. **S2**：原件未取得前保留转载页，`source_type=repost`、`evidence_level=C`，不得伪装为省站原件；江阴保持 `region=Jiangyin`，不得当作江苏全省证据。
4. **质量口径**：抽取成功率（S3 PHI 88.2%、max_uses 84.2%）不是字段正确率；建库前须分层抽样人工核验，并把 `not_mentioned / parse_failed / missing_evidence` 与 `ambiguous / range` 分开记录。

## D8. 执行顺序（2026-12-20 确认）

1. 抽取 S1/S4 → 候选记录 + 页码 + 原文（已完成，待审）；
2. 提交 Schema v2 diff → 审核通过后建库；
3. 补 S2 来源与证据等级标记；
4. 建 SQLite + `manifest.json`；
5. 核验产品字段与靶标映射（人工抽样）；
6. 冻结 `cases_v1.json`，再开发 Retriever/Editor/Validator。

约束：不启动 GPU 服务器；不改动已封存的检测实验。

## D9. 审核意见落地（2026-12-20 17:52，替代 D6 的靶标映射部分并收紧 D5 阈值部分）

**审核结论**：Schema v2 原则通过、按约束冻结；阈值来源 S1 + S2，S4 仅背景；比较符号不得统一填 `>=`；靶标采用两层映射；S1 转录待原页抽查。在语义审核通过前**不冻结 corpus_v1.0、不生成 50 个正式案例、不建正式 SQLite**。

1. **Schema 约束**
   - `thresholds.review_status` ∈ `needs_review | approved | rejected`，默认 `needs_review`；新增 `threshold_usable INTEGER DEFAULT 0`。CHECK 强制：`usable=1` 必须 `approved` 且 `comparator_normalized` 非空（`>=,>,<=,<,==,range`）、`value_low` 非空、`unit_status='explicit'`（range 还要 `value_high`）。未审核行不可用于自动判定。
   - `thresholds.comparator_normalized` 只允许 NULL 或显式词表，**无比较词保持 NULL**，不允许 `''` 或猜 `>=`。新增 `unit_status`（`explicit | inferred | unconfirmed`）、`pest_species / pest_species_status`。
   - `products`：`reg_no` 主键唯一；`active_ingredient` 单剂单成分；`phi_status='ok' <=> phi_days NOT NULL` 等 CHECK 不放宽；v1 迁移行默认 `missing_evidence`。
   - `product_uses`：`reg_no` 外键；保留 raw 字段；`source_id + source_sha256`；两层映射列（见第 4 条）与一致性 CHECK。
   - `passages`：稳定 `passage_id` + `text_sha256`（长度 64）+ 页码区间 + `review_status`；`sources` 的 `file_sha256`/`source_type`/`evidence_level` 可追溯。
   - `not_mentioned` / `parse_failed` / `missing_evidence` 三个状态语义独立，不互相替代。
2. **阈值口径**
   - S1（NY/T 4298—2023）与 S2 江苏/江阴作为正式阈值来源（江阴仅限江阴；S2 转载页暂缓激活）；
   - S4 全部 11 条阈值候选仅进背景候选表，**不进入 thresholds 自动查询**；
   - 案例必须显式绑定 `threshold_id`（不是 `pest_id`）；同一害虫允许存在多生育期/多调查方法/多品种阈值；
   - S1（2023）与 S2（2024）不能按年份自动覆盖，须逐条比较地区、口径、生育期与指标语义。
3. **比较符号**
   - 达/达到 → `>=`；超过/大于 → `>`；低于 → `<`；不超过 → `<=`；区间（5%–6%）→ `range` 保留上下界；
   - 仅列数值（如 S1 稻飞虱 500 头/百丛）→ `comparator=NULL`、`review_status=needs_review`、`threshold_usable=0`，待人工依据原文裁定。
   - S1-T10“过 10000 头”：`comparator='>'` 仅作候选，`unit_status='inferred'`，`threshold_usable=0`，单位未由原文证实前不得用于判定。
4. **两层靶标映射（替代 D6）**
   - 第一层 `detect_class`（Pest24 检测类别）：稻飞虱→0（exact）、褐飞虱/灰飞虱/白背飞虱/飞虱→0（broad）、稻纵卷叶螟→1、三化螟→2、大螟→5、二化螟→9；螟虫→NULL/ambiguous；叶蝉等→unmapped。**仅用于检测类别关联**。
   - 第二层 `target_normalized`（农业靶标）：褐飞虱/灰飞虱/白背飞虱/稻纵卷叶螟/三化螟/大螟/二化螟 为 exact；稻飞虱保留群体名 `稻飞虱`（group）；飞虱、螟虫为 ambiguous（NULL）；其余 unmapped（NULL）。
   - 检测类 0 不意味着可用任一具体飞虱种的阈值、产品或抗性结论；抗性记录只能按具体种。
5. **S1 转录待抽查**：原页已导出 `extraction/S1_S4/S1_p8_page.png`、`S1_p8_table.png` 供逐项对照；确认前 S1 候选全部 `needs_review / threshold_usable=0`。

## D10. S1 原页核对结果（2026-12-20 17:56）

**决定**：S1 表 B.1 数值转录核对**通过**（T01–T11 数值一致；T12 listing_only 处理正确）；`transcription_status=confirmed_by_reviewer_2026-12-20`。但 12 条均**不批准为可用阈值**：`review_status=needs_review`、`threshold_usable=0` 全部保留，禁止批量改为 1。两层靶标映射审核通过。

| ID | 比较符（结构化） | 说明 |
|---|---|---|
| T01–T03 | NULL | 原文为区间（5%–6% / 3%–5% / 0.6%–1%），保留上下界，不推导比较符 |
| T04 | `>=` | 原文“达 3.5%”；枯鞘率未注明株/丛 |
| T05 | `>=` | 原文“7500 头以上”，**必须同时满足**物候条件“当代卵孵化盛期与水稻破口期相吻合” |
| T06–T08 | NULL | 仅列数值（500 / 1000 / 1500 头/百丛），无显式比较词；不写“惯例 ≥” |
| T09 | NULL | 原文“有 50 个束尖”，不推导 ≥ |
| T10 | `>` | 原文明确为“过”（非“达”，不是转录歧义，也不是“过/达”歧义）；但同句未重复“每百丛”：`unit_raw='头'`、`unit=NULL`、`unit_status='unconfirmed'`、`survey_method='unconfirmed'`、`threshold_usable=0` |
| T11 | `>=` 候选 | 原文“达 10%～15%”：保留区间 10–15，不得按 value_low=10 单边界自动判定；触发语义待裁定；非 Pest24 类 |
| T12 | NULL | 大螟仅列名，无独立数值阈值 |

实现要求（已写入 D9/映射表）：即使 `target_status=group`（稻飞虱），也不能自动匹配褐飞虱/灰飞虱/白背飞虱的专属登记用途；检测类 0 只作调查提示，不能直接触发具体虫种阈值判断。

## D11. Corpus v0.1 建库与产品字段核验（2026-12-20 18:06）

1. **S2 来源**：2024 江苏趋势原件在省农业农村厅等官方域名检索未获（记录见 `corpus/extraction/S2/S2_source_review.md`），保留 `repost/C`，不升级；江阴第 11 期为官方原件 `original/A`，`region=Jiangyin` 仅限江阴。两份 S2 均无数值防治指标 → `thresholds` 中 S2 行数 = 0；S2 转载页的 2023 年抗性表述仅作候选，不写入 `resistance`（v0.1 为空）。
2. **建库**：`build_corpus.py` 生成 `corpus/qam7_corpus.sqlite`、`manifest.json`、`build_log.txt`、`build_validation_report.md`；`validate_corpus.py` 交叉校验写入 `crosscheck_v0.1.txt`，全部通过（integrity ok、外键 0、计数/关键字段与 CSV/JSONL 一致）。
   - 行数：sources 5、products 2794、product_uses 3121（源 CSV 3124，去掉 3 行完全相同的重复：PD20085477/PD20085783/PD20230677）、thresholds 12（仅 S1，全部 `needs_review`、`usable=0`）、passages 40（仅 S4）、resistance 0。
   - S4 的 11 条阈值候选只在提取文件/背景 passages，**不在 thresholds 表**；`螟虫` 19 行保持 `detect_class=NULL, target_normalized=NULL, ambiguous`；`group` 仅 `稻飞虱`。
3. **产品核验（60 条分层，AI 对照原始页面，非人工 GT）**：见 `corpus/audit/products_sample60_audit_report.md`。抽样驱动规则迭代 extract7→extract12 并全量重算：PHI ok 2542/2794（旧 2465 作废）、max_uses ok 2404/2794（旧 2352 作废）。最终样本自动核验：PHI 57/60、max_uses 53/60、剂量 72/73（1 条登记页原文为 `/`）、靶标 73/73、有效成分 60/60、登记状态 60/60；flagged 行复核后无错值，但 4 个字段实例的证据句经中文数字/同义表述归一，记为 `evidence_normalized_not_verbatim` 规则待办；`dose_raw='/'` 全库 41/3121 原样保留。
4. **未变更闸门**：T10（单位未确认）、T11（区间语义）、T06–T09（比较符缺失）继续阻塞案例冻结；未冻结 corpus_v1.0、未生成 cases_v1、未启动三智能体；检测侧封存不变。

## D12. Corpus v0.1 验收记录与阶段边界（2026-12-20 18:09）

**验收结论（原文口径）**：`Corpus v0.1 technical build validation: PASS. Product-field sample audit: AI-assisted review completed, pending human sign-off. Not frozen as corpus_v1.0.`
记录文件：`corpus/ACCEPTANCE_v0.1.md`。

1. **版本概念分离**：`schema_v2`（结构版本，已冻结用于 v0.1）／`corpus_v0.1`（已构建、技术校验通过）／`corpus_v1.0`（人工审核 + 阈值语义裁定后的正式语料，**未冻结**）。SQLite 可查询不等于可标 v1.0。
2. **产品抽样证据分层**：自动抽取结果 → AI 辅助页面核对（57/60、53/60 为**自动核验通过数**，不是最终准确率）→ 人工最终签字（未完成）。人工签字表 `corpus/audit/products_sample60_human_signoff_sheet.csv`。**“AI 复核 0 错值”不等于准确率 100%。**
3. **G2 规则**：`resistance` 为空 ⇒ Validator 对 G2 输出 `unknown`；不得转成 `not_resistant` 或 `not_reported`；不得以“无记录/无抗性”为由允许推荐具体农药产品。`not_reported` 仍须地区+年份覆盖依据（D2/D3）。
4. **S4 化学背景隔离**：`passages.role` 中 `chemical_background`（20 条）只解释政策/策略背景，**不得充当正式阈值、产品登记依据或施药剂量依据**；Retriever 必须按 role 过滤，`nonchemical/background/resistance_background` 各自隔离。
5. **去重追溯**：`manifest.json → product_uses.dedup` 记录规则（完整字段全部相同才去重，不是仅 reg_no）、保留记录（csv_line/use_id/row）、被排除记录（duplicate_of）、源文件及 SHA256；3124→3121 可确定性复现。
6. **阶段顺序**：阶段 A 收尾（人工签字 + manifest 去重复核）→ 阶段 B 阈值语义裁定（T10 单位、T11 区间语义、T06–T09 比较符、复核 T01–T05 条件完整性）→ 阶段 C 50 案例设计（显式绑定 `threshold_id`、拒答案例）→ 冻结 `cases_v1.json` → 三智能体。**当前不启动阶段 C/三智能体，检测侧继续封存。**

## D13. 本地 Qwen 第二遍独立重读与 extract13 重建（2026-12-22）

**做法**：Ollama + `qwen2.5-7b-instruct-local`（Q4_K_M，temperature 0，离线），对固定 60 条样本只给原始核准标签原文 + 产品名 + 水稻登记靶标，不给数据库值/规则中间结果；输出 `second_read_qwen.jsonl`、`second_read_qwen_compare.csv`、`second_read_qwen_adjudication.csv`、`second_read_qwen_report.md`（脚本 `code/corpus_build/second_read_qwen.py`、`compare_second_read.py`）。

**性质**：第二个 AI 的独立复核，**不是人工 GT**；用于召回审计（找规则盲点），不计算总体准确率。60/60 JSON 解析成功；引文可在原文逐字找到 PHI 42/60、max_uses 40/60；模型多读的 20 个字段实例经逐条回看原文：13 条凭空给值、4 条他作物、2 条误把施药间隔/灌水当 PHI、1 条语义待裁定（PD20084969）。DB 有值行上：PHI 一致 43/45、max_uses 45/45。

**由第二读触发并经回看原文确认的规则修订（extract12 → extract13，全量重算，不手工改行）**：
1. 单字作物名（如薤）原来不进入"其他作物"，导致他作物值串入水稻 → `_other_crop_in` 不再要求长度≥2；修复 7 个产品（PD20151931/PD20142196/PD20101924/PD20140304/PD20132660/PD20093778/PD20142502）。
2. "安全期/安全期间隔期"作"安全间隔期"同义识别（不再改写原句）→ PD20095151（14）、PD20085578（30）、PD20110155（7）、PD20092293（30）。
3. "最后1次…收获前/采收前 X 天 / 不少于…收获前 X 天"作为 PHI；明确排除"收获前 X 天禁止使用"禁令句 → PD20060113、PD20060112（30）、PD20091187（15）、PD20090277（30）。
4. evidence 改为从原文回填逐字句，消除证据归一化。

**修订后**（值/状态变化 15 个产品、19 个字段行；另 133 个产品仅 evidence 逐字化；差异清单 `corpus/audit/extract12_vs_extract13_diff.csv`；旧库归档 `corpus/build_history/`）：PHI `ok 2556 / ambiguous 58 / range 2 / not_mentioned 177 / parse_failed 1`；max_uses `ok 2407 / ambiguous 37 / range 9 / not_mentioned 288 / parse_failed 53`；SQLite 重建 + `validate_corpus.py` 全通过；60 条 AI 审计 59/60、59/60（唯一未过为原文空白，parse_failed 正确）；人工签字表更新为 `products_sample60_human_signoff_sheet_v2.csv`。未冻结 corpus_v1.0、未生成 cases_v1、未启动三智能体；阈值闸门不变（usable 全 0）。

## D14. 语料语言策略：中文证据 + 英文系统/报告（2026-12-22）

依据手册 p.14 §3.6：报告用英文（摘要 English abstract + 中文译文）；未规定内部语料/审计表语言。决定**三层分离，不整体翻译语料库**：
- **A 证据层（中文原文，不译不改写）**：标签全文/引文、产品名、成分、登记靶标、剂量/方法原文、S1/S4 原文、阈值引文；受 SHA/quote_sha256 约束。
- **B 机器层（英文 ASCII）**：表/列名、状态枚举、crop='rice'、检测类别、单位/metric/survey_method/comparator/role/evidence_level，以及待补的 target_code/method_code/stage_code；代码、检索、判定只认这一层，不用中文字符串做 join。
- **C 展示层（英文派生）**：报告正文、表头、附录数据字典、示例的英文名称/译文；由 B 层映射或翻译生成，不写回 A 层、不作为证据；引用中文原句时附英文译文并注明原文存于仓库。
- 实施：当前 v0.1 不重写；按需建 `target_glossary` / `method_glossary` / `stage_glossary`（带版本与 SHA）；若进入 schema v2.1 仅新增代码列（target_code/method_code/growth_stage_code/region_code 等）。详见 `corpus/LANGUAGE_POLICY.md`（草案）。

## D15. 三张映射表 v1.0 与校验（2026-12-22）

**决定**：按 D14 三层语言策略，先做 CSV 层版本化受控词表，**暂不改 Schema v2.1、不改数据库**。生成脚本 `code/corpus_build/make_mappings_v1.py`，校验 `validate_mappings.py`。

| 映射表 | 行 | 状态分布 |
|---|---:|---|
| `corpus/mappings/target_mapping_v1.csv` | 18 | exact 7（含 group 1：`稻飞虱→rice_planthopper_group`）、ambiguous 2（飞虱 342 行、螟虫 19 行，NULL）、unmapped 9（146 行，NULL） |
| `corpus/mappings/method_mapping_v1.csv` | 18 | exact 9 个代码（spray/dusting/broadcast/seed_dressing/ultra_low_volume_spray/seed_coating/foliar_spray/seed_soaking/toxic_soil_method）、synonym 4（喷雾法/啧雾//喷雾→spray；撒施（苗床）→broadcast）、ambiguous 4（喷雾、泼浇 / 喷雾,泼浇 / 撒滴 / 洒滴，NULL，共 11 行） |
| `corpus/mappings/growth_stage_mapping_v1.csv` | 6 | exact 4（seedling_nursery_stage / tillering_stage / peak_tillering_stage / panicle_stage）、composite 2（分蘖及圆秆拔节期、分蘖-拔节期 暂共 `tillering_to_jointing_stage`，待审核是否等价） |

全部行 `mapping_version=v1.0`、`review_status=pending_review`，带 `evidence_source` 与 `notes`。`validate_mappings.py` **29/29 PASS**（报告 `corpus/mappings/mapping_validation_report.md`）：
1. 完整性：覆盖 DB 全部 raw（target 18/18、method 18/18、stage 6/6；行数 3121/3121/12 一致）；
2. 可逆追溯：每个非空代码至少一个 raw，代码不跨状态混用；
3. 歧义不消除：ambiguous/unmapped 代码为空，unmapped 无 detect_class；
4. 查询隔离：`rice_planthopper_group` 1166 条与具体种 1448 条用途行交集 0；`detect_class=0` 跨多个 target_code 且含 NULL，不能作农业靶标 JOIN；
5. 锚点：每个 method 代码有 exact 锚点；stage composite 在 notes 说明。

**历史版本保留**：旧库（extract12）归档于 `corpus/build_history/qam7_corpus_v0.1_rev1_extract12.sqlite`（SHA256 `4ae066284eea…`，manifest `manifest_v0.1_rev1_extract12.json`）；新库 SHA256 `97bf547e609f…`；`extract12.py`、`extract13.py` 均保留；值/状态差异清单 `corpus/audit/extract12_vs_extract13_diff.csv`（**15 个产品、19 个字段行**；另 133 个产品仅 evidence 改为逐字句）。注：修正后确认 PD20092293「安全期间隔期30天」属同义类、PD20110155「安全期为7天」属同义类。

**当前项目状态**：extract13 接受；第二遍 Qwen 审查完成；产品字段人工签字仍待完成（`products_sample60_human_signoff_sheet_v2.csv`）；D14 接受；三张映射表已制作待人工审核；Schema v2.1 暂缓；corpus_v1.0 未冻结；50 案例未生成；三智能体未启动。

## D16. 映射表 v1.1 修订（2026-12-22，按审核意见）

**范围**：只改 CSV 层映射表与校验，不改数据库/Schema v2.1；全部行仍 `pending_review`。

1. **大螟**：`target_code=sesamia_inferens`、`scientific_name=Sesamia inferens`、`english_name=Pink stem borer`；新增 `pest24_detect_label=Meadow borer` 单独保留 Pest24 class 5 原始英文标签，不主张其为标准同义词；notes 记录物种依据（大螟=Sesamia inferens；EPPO SESAIN / ICAR-NBAIR pink stem borer 等）；行保持 pending_review。其余检测类别行同步补 `pest24_detect_label`。
2. **方法**：`喷雾、泼浇`/`喷雾,泼浇`/`撒滴`/`洒滴` 维持 ambiguous、code 与 parent 为空，不进入精确匹配；`超低容量喷雾` 独立 `ultra_low_volume_spray`；`兑水喷雾` 从 synonym(spray) 改为独立 exact 代码 `water_diluted_spray`；`茎叶喷雾`=`foliar_spray`；新增 `parent_method_code` 列（ULV/water_diluted/foliar 的 parent=spray，仅分类统计，不用于精确匹配）。`喷雾法`/`啧雾`/`/喷雾` 作为 spray 的书写变体同义。
3. **生育期**：拆分 `分蘖及圆秆拔节期→tillering_to_round_stem_jointing_stage`（composite，T09）与 `分蘖-拔节期→tillering_to_jointing_stage`（composite，T12）；新增 `usage_scope`（`threshold_context` / `non_threshold_context`）与 `linked_threshold_ids`；T12 行 `non_threshold_context`，从有效阈值生育期映射集合排除。
4. **校验**：`validate_mappings.py` 保留原 29 项并新增 T6/T7/T8 共 16 项，**45/45 PASS**；新增精确匹配隔离测试：有效阈值 stage 映射覆盖 11 条有数值阈值（id 1–11），T12 仅 1 条无值；`tillering_to_jointing_stage` 在有效集合中返回 0 条，`tillering_to_round_stem_jointing_stage` 仅返回 T09；两代码不共用。
5. 映射表 `mapping_version=v1.1`，文件仍为 `corpus/mappings/{target,method,growth_stage}_mapping_v1.csv`；报告 `mapping_validation_report.md`、说明 `README.md` 同步更新。未改数据库，未冻结 corpus_v1.0。

## D17. 人工签字与映射表批准（2026-12-22 14:45）

1. **产品字段抽样 v2 人工签字完成**：王文杰 2026-12-22 签字；`corpus/audit/products_sample60_human_signoff_sheet_v2.csv` 60 行六个人工字段均为 Y；`SIGNOFF_RECORD.md` 记录签字性质（认可 AI 辅助核验 + 重点行确认，非逐行人工重算）。重点：sample 43 标签原文空白、库值空且 parse_failed 正确；**sample 48 维持 not_mentioned**（“视虫情可用药1-2次”不算每季最多使用次数）；**sample 53 维持 not_mentioned**（不将其他作物的安全间隔期迁移至水稻）；39/47/55/59 修订值认可；sample 4 剂量 `/` 按原文保留认可。
2. **三张映射表 v1.1 审核通过**：42 行 `review_status` 全改为 `approved`（mapping_version=v1.1）；`validate_mappings.py` 45/45 PASS（报告同步更新）。未改数据库/Schema v2.1。
3. **记录更新**：`ACCEPTANCE_v0.1.md` 产品字段抽样状态改为“已人工签字（2026-12-22）”；`products_sample60_audit_report.md` 与 `second_read_qwen_report.md` 的 48/53 待裁定项改为已裁定、维持 `not_mentioned`。
4. **未变**：数据库 qam7_corpus.sqlite 未重建（SHA256 `97bf547e…`）；`thresholds` 12 条仍全部 `usable=0`；corpus_v1.0 未冻结；cases_v1 未生成；三智能体未启动；下一步仍是 T10/T11/T06–T09 阈值语义裁定。

## D18. 阶段 B：S1 阈值语义审查（2026-12-22，只读）

**范围**：按 D17 推进阶段 B，只做 S1 原文证据审查，不改数据库；产物 `corpus/audit/threshold_semantics/S1_threshold_semantic_audit.{csv,md}`，生成脚本 `code/corpus_build/make_s1_semantic_audit.py`。**12 条均不建议置 usable=1，DB 保持全 0（未改动，SHA256 `97bf547e…`）。**

| 优先项 | 原文/问题 | 裁定 |
|---|---|---|
| T10 | 『穗期平均幼虫过 10 000 头』：『过』= > 确认；但本句只写『头』，无『每百丛』；S1 全文 9 页检索：百丛/束尖仅 p.8，正文无调查方法/单位定义，附录 B 为资料性且无脚注 | `unit_raw=头`、`unit=NULL`、`unit_status=unconfirmed`、`threshold_usable=0`；不得继承前句每百丛，不得按常见用法补全；找不到官方单位证据则永久不可用 |
| T11 | 『当秧苗4叶～5叶，卷叶株率达10%～15%』：『达』后接区间；三种解释（≥10%/落入区间/随条件取值）原文均未支持；另稻蓟马非 Pest24 类 | 保留区间 10–15 与叶龄条件；不得按 value_low=10 单边界；`threshold_usable=0`；仅作非 24 类候选 |
| T06–T09 | T06–T08 每百丛 500/1000/1500 头；T09 每百丛有 50 个束尖；表头『防治指标』但单元格均无显式比较词（『有』也是描述） | 全部保持 `comparator_normalized=NULL`、`threshold_usable=0`、`needs_review`；不得按惯例补 ≥；T06–T08 为群体稻飞虱阈值，不得下推具体种 |
| T01–T03 | 区间无显式比较词；『枯鞘率』未注明株率/丛率（S4 明显区分枯鞘丛率/枯鞘株率）；T03 另有『二代』条件 | 不可用：比较词、区间语义、指标基数（+T03 世代条件）未决 |
| T04 | 『枯鞘率达3.5%』：达→≥、单位 % 清楚；但枯鞘率株/丛基数未注明 | 不可用（唯一阻塞：指标基数口径） |
| T05 | 『上代每公顷平均残留虫量7 500头以上，当代卵孵化盛期与水稻破口期相吻合』：≥、头/公顷清楚；物候条件必须 AND，但仅有文本未结构化 | 不可用（阻塞：条件结构化+联合判定；残留虫量调查口径未说明） |
| T12 | 大螟仅列名，无数值 | listing_only，非阈值；生育期映射已标 non_threshold_context；排除 |

**通用结论**：附录 B 是『资料性』附录，不是规范性条款；任何未显式写出的比较关系、单位、区间语义均不补全。激活前置：来源与原文复核 approved + comparator 显式且词表内 + unit explicit + 指标口径明确 + 条件可机器判定。未生成 cases_v1、未冻结 corpus_v1.0、未启动三智能体。

## D19. S2 来源证据整理与 T10/T11 外部证据检索（2026-12-22，只读）

**A. S2 来源证据**（产物 `corpus/audit/S2_provenance/S2_provenance_audit.md` + `S2_provenance_chain.csv` + `jsppa_12309_2026-12-22.html`）：
- 江苏 2024 中后期趋势：原件仍未取得（省农业农村厅官网复查无原始页）；C1 农资与市场官网（enongzi，第三方行业媒体，页面署名江苏省植保植检站，2024-07-30 9:26，sha `210b50d0…`）与 C2 农药资讯网（jsppa，主办江苏省农药协会，第三方网站，标注作者江苏省植保植检站 + 江苏现代农业（水稻）产业技术体系绿色防控创新团队，2024-07-30，快照 sha `74e7cead…`）为两处转载，正文核心比对 32 段中 27 段逐字一致；连云港市农业农村局有市级版本（403 未归档）仅作传播链旁证。**维持 repost / C，不升级**；署名与内容一致不等于原件。
- 江阴第 11 期：江阴市政府门户网站市农业农村局栏目官方原件，2024-08-09 15:20，sha `c4961c87…`，维持 original / A 且 region=Jiangyin。
- 两份 S2 阈值候选仍为 0；DB 未改。

**B. T10/T11 外部证据检索**（产物 `corpus/audit/threshold_semantics/T10_T11_external_evidence_search.md`）：
- **T10**：多篇官方/植保技术文件对同一平行句式明确写「穗期亩平/亩/每667m² 有幼虫10000头以上」（遵义市农业农村局 2015、湖南省植保植检站 2024 方案、湖南绿色防控技术规程表1「穗期亩平幼虫过10000条」、娄底市 2022、茂名市 2024「10000头/亩以上」；非官方书摘每667m²为旁证），无一把 10000 头写为每百丛。→ 强外部旁证指向 **头/亩**，但不是对 NY/T 4298 的直接释义；按规则不自动改库：`unit_raw=头、unit=NULL、unit_status=unconfirmed、threshold_usable=0` 保持不变，提交人工裁定；若人工接受，规范单位只可为头/亩（不可为头/百丛），且需外部证据状态记录方式。
- **T11**：多地材料把秧田稻蓟马「卷叶率10%～15%」与「百株虫量100～200头」并列，但操作口径不一致（信阳同文既写「达10%预警」又写区间10–15%；部分地区用10%–20%；阳新写初卷叶尖株率10%）；未找到对 S1 的直接释义。→ 维持区间 10–15、叶龄 4～5 叶、threshold_usable=0；非 Pest24 类，24 类试点继续排除。
- NY/T 4298 公开渠道未找到编制说明/官方释义/勘误；DB 未改（sha `97bf547e…`），阈值仍全 0，未生成案例，未启动三智能体。

## D20. S2 收口与 T10 待人工裁定（2026-12-22）

1. **S2 来源等级裁定通过（收口）**：江苏 2024 趋势维持 `repost / C`（原件未取得；C1/C2 27/32 长段落一致只支持内容一致性，不改变来源等级）；江阴第 11 期维持 `original / A`、`region=Jiangyin`；连云港市级版本仅传播链旁证。S2 阈值候选 0。
2. **T11 继续关闭**：外部材料口径不一致（10% / 10–15% / 10–20%；信阳同文预警与防治指标不同），无法推出 S1「达10%～15%」触发语义；保留叶龄 4～5 叶、区间 10–15%、不生成比较符、`threshold_usable=0`、不进 Pest24 24 类试点。
3. **T10 状态调整**：`external_evidence_found / pending_human_adjudication`（见 `corpus/audit/threshold_semantics/T10_adjudication_packet.md`、`T10_adjudication_status.csv`；`S1_threshold_semantic_audit.{md,csv}` 已同步更新）。原文事实仍 `unit_raw=头、unit=NULL、unit_status=unconfirmed`；外部旁证强指向候选单位 `头/亩`（非头/百丛，非 S1 直接释义）。DB 未改、`threshold_usable=0`；若人工接受，先在审计记录增加候选标准化单位并保留原文与证据来源，不自动改库/不自动激活；激活仍需 `review_status=approved` 及单独评估。

## D21. T10 人工裁定 A（2026-12-22，只读）

**裁定（王文杰）**：A——接受外部旁证，将 `头/亩` 纳入 T10 的候选标准化单位。严格边界：仅作为有外部证据支持的**推定单位**（审计层 `external_evidence_inferred`），不认定为 S1 原文明确记载的单位。

| 字段 | 裁定/状态 |
|---|---|
| `unit_raw` | `头`，不变 |
| `unit`（DB） | 暂不写入数据库；审计记录候选值 `头/亩`（`candidate_unit`），`candidate_unit_status=external_evidence_inferred` |
| `unit_status`（DB） | 保持 `unconfirmed`；审计层标外部证据推定，不冒充 `explicit` |
| `comparator` | `>`，维持已确认结果 |
| `review_status` | 保持 `needs_review` |
| `threshold_usable` | `0` |

**采纳理由**：① 湖南《水稻病虫害绿色防控技术规程》平行句式与 S1 最接近且明确「穗期亩平」；② 其他官方/植保技术材料同向旁证；③ 无证据支持「每百丛」，不能继承前句单位。
**三个限制**：① 不修改 SQLite、不改现有字段；② 不因单位候选得到支持就批准 T10 或激活阈值；③ 将来若入库，先设计能区分 `explicit` 与 `external_evidence_inferred` 的状态表达，并单独审核来源适用性。
**最终审计结论**：外部证据支持将「头/亩」作为候选标准化单位，但 S1 原文未明确记载该单位，故保留原始单位「头」，候选单位仅用于审计记录，不据此激活阈值。

记录文件更新：`T10_adjudication_packet.md`、`T10_adjudication_status.csv`、`S1_threshold_semantic_audit.{md,csv}`、`T10_T11_external_evidence_search.md` 第5节。DB 未改（SHA256 `97bf547e…`），阈值仍全 `usable=0`；T11 维持关闭。

## D22. 阶段 B 收口与 T10 激活条件评估（2026-12-23，只读）

1. **T10 激活条件评估**（`corpus/audit/threshold_semantics/T10_activation_assessment.md`）：按 D21 裁定 A 逐项核验后，**T10 不满足激活条件**。已满足：原文比较符「过」→ `>`、数值 10000、稻纵卷叶螟 exact、crop=rice、穗期映射 exact、引文与 quote_sha256 可回溯。未满足：① 单位候选 `头/亩` 仅为审计层 `external_evidence_inferred`，DB `unit=NULL/unit_status=unconfirmed`；② `survey_method=unconfirmed`（S1 无取样计数规程）；③ `metric='larvae_count_unit_unconfirmed'` 待受控代码；④ `review_status=needs_review` 且 S1 附录 B 资料性来源适用性未单独批准；⑤ `schema_v2.sql` 硬约束要求 `unit_status='explicit'`，按 D21 不得冒充，故现行 schema 下不可能合法激活；⑥ 机器层代码未迁移；⑦ `CG_1_RiceLeafRoller` 含 T09（束尖/百丛）与 T10（幼虫/亩），检索须绑定 `threshold_id`。
2. **Schema v2.1 状态表达草案**（`corpus/schema_v2.1_status_proposal.md`，仅提案未实施）：保持 `unit_status='explicit'` 的原义不变，新增 `unit_evidence_type ∈ {source_text, external_corroboration, rule_inference}`、`unit_evidence_source_id`、`unit_evidence_sha256`、`unit_evidence_quote`、`unit_evidence_review_status` 与签字列；激活 CHECK 仅在「原文 explicit + source_text」或「外部旁证 inferred + 完整证据链 + 单独 approved」下允许 `unit` 非空。是否进入 Schema v2.1 待用户决定。
3. **阶段 C 决策闸门**（`corpus/STAGE_B_CLOSURE.md`）：当前 `threshold_usable=1` 行数 = 0，案例设计前须用户裁定三选一：P1 保持 D9、50 案例全部为拒答/安全闸门案例（无正向推荐）；P2 重开 D9、另立 S4 pilot 阈值子集（需独立审核与角色标记）；P3 继续外部取证。裁定前不生成 50 案例、不冻结 cases_v1、不启动三智能体、不改 DB。
