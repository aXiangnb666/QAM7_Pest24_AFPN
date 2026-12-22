# 语料库语言策略（草案，2026-12-22）

依据：`QHM6706 Project-Student Handbook.pdf` p.14 §3.6 要求报告 "well written with clear English"，摘要为 English abstract + 中文译文；规范没有规定内部语料、审计表或中间产物的语言。因此**报告用英文**与**语料保留中文证据**不冲突，但不能让中英文混在同一层里互相替代。

## 原则：三层分离，一层一个语言

| 层 | 语言 | 放什么 | 规则 |
|---|---|---|---|
| **A 证据层（raw / evidence）** | 中文原文 | 核准标签全文与引文、产品名、有效成分、登记证持有人、登记靶标、剂量/施用方法原文、S1/S4 原文段落、阈值引文 | **不翻译、不改写**；逐字保留，受 `quote_sha256` / `text_sha256` 约束；报告引用时可附英文译文，但原文始终是权威 |
| **B 机器层（canonical / query）** | 英文 ASCII | 表名/列名、状态枚举（`ok/ambiguous/range/not_mentioned/parse_failed/missing_evidence`）、`crop='rice'`、检测类别（0–23 与 Pest24 英文类名）、单位代码、`metric`、`survey_method`、`comparator`（`>= > <= < == range`）、`role/evidence_level/source_type`、`review_status/threshold_usable`、靶标代码、方法代码、生育期代码 | 代码、检索、过滤、判定只认这一层；**不拿中文字符串做 join/比较** |
| **C 展示层（presentation / report）** | 英文（派生） | 报告正文、表头、附录中的数据字典、示例记录的英文名称/译文 | 由 B 层代码映射或翻译生成，标注 `derived` 与来源 ID/SHA；**不写回 A 层，不作为证据** |

一句话：**中文是证据语言，英文是系统与报告语言；译文永远是派生物，不是原件。**

## 为什么不能把整个语料库"转成英文"

1. 证据链会被破坏：引文与标签原文是逐字摘录，翻译后无法回查原页，`quote_sha256` 失效；翻译误差无法与抽取误差区分。
2. 登记名称（产品名、有效成分、登记靶标、剂型）法律含义以中文核准标签为准，英文俗名存在多对多（如 "rice leaf roller" / "rice leaf folder"、Pest24 的 "Stem borer" 是检测类名而非种名）。
3. 检索池（S1/S4/S2 段落）本就是中文，若翻成英文，模型看到的证据与最终报告引用的原文之间多一层转写。
4. 工作量与风险不成比例：2794 个产品逐个翻译不会提高任何指标，只会增加不可核对的字段。

## 当前 corpus v0.1 的语言缺口与补齐方式（不改 v0.1 数据）

现状：状态枚举、单位、`metric`、检测类名、`passages.role`、来源等级已是英文；**中文仍留在** `target_normalized`（农业靶标）、`thresholds.growth_stage / variety_type / region`、`method_raw`、`dose_raw`（含单位）、`product_name / active_ingredient / category / toxicity / formulation`。

做法（加法，不重写）：
1. 建映射表（CSV/JSON，随语料归档）：`target_glossary`（`target_raw` → `target_code`、英文名、学名、`detect_class`、`semantic_status`）、`method_glossary`（`method_raw` → `method_code`、英文名）、`stage_glossary`（生育期中文 → `stage_code`、英文名）。映射表有版本号与 SHA256。
2. 若进入 schema v2.1：给 `product_uses` 加 `target_code`、给 `thresholds` 加 `pest_code / growth_stage_code / variety_code / region_code`、给 `product_uses` 加 `method_code`；全是新增列，v0.1 行不动；校验规则 = 原中文字段必须与代码一一对应。
3. 产品展示名/成分英文：只在报告导出时按需生成（如 `active_ingredient_en` 作为派生注释），不新建"英文语料库"，不覆盖中文名。
4. 报告写作：正文与表格全英文；统计口径、字段名用 B 层英文；引用中文标签原句时给出英文译文 + 脚注 "original Chinese label text retained in the repository; translation by the author"，并在附录数据字典说明 A/B/C 三层。
5. LLM 交互：输入证据仍为中文原文（模型在中文上抽取更稳），要求模型输出的 JSON 键与枚举保持英文；不要求模型把标签译成英文。

## 判定

- 英文摘要/报告：必须，且以英文撰写。
- 语料库：**不整体翻译**；用英文代码层 + 中文证据层 + 按需英文展示层。
- 双语统一点：`target_code / method_code / stage_code / status / unit / metric` 等 B 层代码；任何中英文对照都以代码为主键。
