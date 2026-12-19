# Task 4 — Retriever-Editor-Validator 架构与语料方案（v1）

日期：2026-12-20
依据：Specification Report（outline 三段设计 + 实验段）、Early-term v6、口述稿 06–10 屏、Gantt（Task 4：2/16–3/15 语料，3/1–3/31 三智能体与 50 条案例）。

---

## 0. 边界

Task 4 只做「从检测结果到可核验建议」这半段。检测侧已封存（P2-1280-b8 总体候选 / P2-960-b16 小目标召回候选），不再改动；Task 4 直接消费它的输出：类别 + 置信度 + 框数。

Task 4 要交付三样东西：

1. 一份**冻结、带版本**的本地语料（四类来源），每条内容带 `source_id` 与四字段元数据；
2. 一条 **Retriever → Editor → Validator** 的可运行链路，每条建议能解析到语料里的具体片段；
3. 一次 **50 条案例**的端到端评测 + 四组消融 + 单智能体基线，按规格书的五个指标报告。

---

## 1. 系统总览

```
图像 ──► [检测+计数]  ──► 每晚每陷阱头数 ──┐
                                          ├─► [代码查表] 阈值 (value, unit, source_id) ──► 判定 超标/未超标/无表项
表单：作物 / 生长期 / 地区 / 布灯夜数 / 采收日期 ┘                                                    │
                                                                                                     ▼
                                          [Retriever] 取措施类片段（BM25+向量，元数据过滤）──► 候选片段集
                                                                                                     │
                                                                                                     ▼
                                          [Editor] 只依据片段写四层建议，每句挂 passage_id
                                                                                                     │
                                                                                                     ▼
                                          [Validator] 代码断言 A1–A3 + 合规闸门 G1–G3 ──► 通过/降级/拒答
                                                                                                     │
                                                                                                     ▼
                                          建议（农艺 / 物理 / 生物 / 化学四层，逐句带引用）
```

两条硬规则贯穿全系统：

- **能算的不交给模型**：阈值比较、单位检查、计数、合规判断都在代码里做；模型只负责「把片段组织成话」。
- **阈值/药剂名不写死在 prompt 里**：阈值每次由查表返回；药剂名只从农药登记目录取，不从手册取。

### 六个步骤（与口述稿一致）

| 步 | 名称 | 归属 | 输入 → 输出 |
|---|---|---|---|
| 1 | detect | Task 3 | 图像 → 框 + 类别 + 置信度（低于置信闸门的框不计、不出虫名）|
| 2 | count | 接缝 | 框 × 布灯夜数 → 每陷阱每夜头数（按类）|
| 3 | context | Task 4 | 用户表单：作物、生长期、地区、布灯夜数、采收日期（可选）|
| 4 | retrieve | Task 4 | 四字段键（虫、作物、生长期、地区）→ 阈值表项 + 措施片段 |
| 5 | compose | Task 4 | Editor 写四层，每句挂 `passage_id`；挂不上的句子留空 |
| 6 | verify | Task 4 | Validator 断言 + 闸门；通过 / 降级为仅药剂类别 / 拒答 |

---

## 2. 交互与数据契约

### 2.1 两次交互

- 第一次：上传图像 + 作物/生长期/地区/布灯夜数 → 返回计数与阈值判定；若达到阈值，给采样规程并要求田间核查。
- 第二次：用户填田间计数 → 返回带引用的建议（四层）。
- 单位不匹配（如每陷阱每夜 vs 每丛/每百株）：**不换算**，说明缺什么，让用户补田间计数。

### 2.2 输入（`request.json`）

```json
{
  "request_id": "case_001",
  "image": "path/or/id",
  "crop": "rice",
  "growth_stage": "seedling",
  "region": "Jiangsu",
  "trap_nights": 4,
  "harvest_date": "2027-09-25",
  "field_count": {"unit": "per_hill", "value": 3},
  "detections": [{"class_id": 0, "conf": 0.41, "bbox": [x1,y1,x2,y2]}],
  "corpus_version": "v1.0",
  "model_version": "phase2_p2_1280_b8"
}
```

### 2.3 输出（`advice.json`）

```json
{
  "request_id": "case_001",
  "decision": {
    "metric": "individuals_per_trap_per_night",
    "value": 4.0,
    "threshold": {"value": 5.0, "unit": "per_trap_per_night",
                  "applicable_crop": "rice", "applicable_region": "Jiangsu",
                  "year": 2024, "source_id": "NYT_XXXX_2017#p3"},
    "status": "below_threshold"
  },
  "layers": {
    "cultural":  [{"text": "...", "passage_id": "P_00123"}],
    "physical":  [{"text": "...", "passage_id": "P_00124"}],
    "biological":[{"text": "...", "passage_id": "P_00125"}],
    "chemical":  []
  },
  "refusals": [],
  "verification": {
    "citation_resolution": {"checked": 3, "resolved": 3},
    "numeric_agreement": {"checked": 1, "agreed": 1},
    "compliance": {"status": "not_applicable", "checks": []},
    "unsupported": 0,
    "flags": []
  }
}
```

### 2.4 拒答与降级

| 条件 | 行为 |
|---|---|
| 阈值表无该 (虫, 作物, 生长期, 地区) 组合 | 拒答，列出缺失字段；不估算、不外推 |
| 单位不匹配 | 拒答（或只要求补数据），**不换算** |
| 未达阈值 | 不给化学层；给农艺/物理等 |
| 达阈值但药剂不过闸门 | 只给到药剂类别，不点名具体产品 |
| 任一句挂不上片段 | 该句不出现，计入 `unsupported` |
| 检测置信度低 | 不命名物种，不进入建议 |

---

## 3. 三智能体设计

### 3.1 Retriever

两种操作分开，不混在一个检索里：

| 类型 | 数据 | 方式 |
|---|---|---|
| 阈值 | `thresholds.csv`（结构化表） | 代码精确查表：`(pest, crop, region, growth_stage)`，返回 value/unit/source_id/year；命中方式写入日志 |
| 措施 | 文本片段库 | 混合检索：BM25 + 向量（中文 embedding），先按 crop/region/year 元数据过滤，再排序 |

- 查询构造：把「虫 + 作物 + 生长期 + 地区 + 措施类型（农艺/物理/生物/化学）」拼成查询；化学类查询额外带「登记/安全间隔期」意图。
- 返回：`top_k` 片段，每条含 `passage_id / source_id / issuer / crop / region / year / page / text`。
- 拒答线：无命中或最高分低于阈值 → 返回空并标记 `no_evidence`，不给模型编的空间。
- 索引与语料版本绑定：`index_v1.0` 由 `corpus_v1.0` 构建，manifest 里记录两者哈希。

### 3.2 Editor

- 输入：检索片段（带 id）+ 代码给出的判定结果（超标/未超标/无表项）。阈值由表项作为带 id 的检索结果进入上下文，**不写死在系统提示里**。
- 约束：
  - 只能使用所给片段中的事实；每条陈述必须带 `passage_id`；
  - 四层结构：农艺 → 物理 → 生物 → 化学；某层无依据就留空；
  - 化学层只允许出现登记目录中的产品名（或按闸门降级为类别）；
  - 不写「通常」「一般」「建议咨询当地」这类无来源的填充句；
  - 输出严格 JSON（schema 校验，失败重试 ≤2 次，再失败判为 `compose_failed`）。
- 不做：不算阈值比较、不改单位、不判断登记/抗性/安全间隔期。

### 3.3 Validator（代码断言，不是让模型自查）

| 编号 | 断言 | 实现 |
|---|---|---|
| A1 | 引用可解析 | 每个 `passage_id` 在冻结语料中能查到，且返回的 `text` 与语料 sha256 一致 |
| A2 | 数值一致 | 建议中出现的每个数字，必须能在其引用片段/表项中找到同值同单位（正则抽取 + 数值比对；百分比、天数、倍数为独立类型）|
| A3 | 陈述有依据 | 每个句子至少挂一个 `passage_id`；挂不上 → `unsupported` |
| G1 | 登记 | 产品登记的作物/地区覆盖本案例（`registered_for_crop_region`）|
| G2 | 抗性 | 该有效成分不在本地区抗性名单（按 `resistance` 表与年份）|
| G3 | 安全间隔期 | `harvest_date - today ≥ PHI_days`（采收日期未知则标注需人工确认）|
| H1 | 人工项 | 措施是否适合这块地：**留给农户/农技员**，系统不假装能自动判 |

- 化学层闸门 G1–G3 全过才保留具体产品；否则降级为药剂类别并写明未过哪条。
- Validator 独立于 Editor：只看 `advice.json` + 语料，不回看 Editor 的推理过程。
- 输出校验报告，写进 `advice.json.verification`，评测时直接汇总。

---

## 4. 语料设计（四类来源）

### 4.1 来源与用途

| 编号 | 类型 | 用途 | 备注 |
|---|---|---|---|
| S1 | 行业/地方标准（NY/T、DB 系列等） | 防治指标/行动阈值 | 首选权威来源；记录标准号、条款号、年份 |
| S2 | 省级病虫情报/植保站发布 | 地方阈值、发生动态、抗性提示 | 记录发布机构、期号、日期、适用区域 |
| S3 | 农药登记目录（中国农药信息网/ICAMA） | 登记状态、登记作物、安全间隔期、剂型 | **产品名的唯一来源** |
| S4 | 公开植保手册/专著/推广资料 | 虫种档案、非化学措施（农艺/物理/生物） | 只用于措施，不用于产品名 |

规则：`产品名 ∈ S3`；阈值只能来自 S1/S2 且有明确数值与单位；S4 不能作为阈值或登记依据。

### 4.2 数据表（结构）

```sql
-- 阈值表（代码查表）
thresholds(pest_id, pest_name, crop, region, growth_stage,
           metric, value, unit, year, source_id, quote, note)

-- 登记表
products(reg_no, product_name, active_ingredient, formulation,
         crop, region, phi_days, registrant, valid_until,
         source_id, accessed_at)

-- 抗性表
resistance(pest, active_ingredient, region, year, status, source_id)

-- 片段表（文本检索）
passages(passage_id, source_id, doc_title, issuer, doc_type,
         crop, region, year, page_or_section, text, text_sha256,
         topic)            -- topic ∈ cultural|physical|biological|chemical|biology

-- 来源登记
sources(source_id, doc_title, issuer, doc_type, url_or_isbn,
        published_at, accessed_at, license_note, file_sha256)
```

- `passage_id` 用稳定编号（如 `P_000123`），与 `text_sha256` 绑定；重切片段就换版本号。
- 每条片段只放一个可独立核验的陈述（一句话/一条措施），避免「一段话里三个数字」。
- 元数据四字段必填：发布机构 `issuer`、适用作物 `crop`、适用地区 `region`、年份 `year`。

### 4.3 冻结与版本

- 建库脚本 `build_corpus.py`：解析 → 结构化 → 校验必填 → 去重 → 生成 `passages.jsonl` + 四张表 + `manifest.json`。
- `manifest.json`：`corpus_version`、构建日期、每个源文件的 sha256、条目数、覆盖的虫/作物/地区清单、构建命令。
- 语料冻结后不改；要改就升版本（`v1.0 → v1.1`），评测结果里必须写 `corpus_version`。
- 首次范围（**pilot**）：水稻 3–4 个主要虫（Rice planthopper、Rice Leaf Roller、Striped rice borer、Stem borer）+ 江苏/湖南/广东（先做江苏，和案例一致）；四个来源各至少 1 份；目标 pilot 规模 60–120 条片段 + 10–20 条阈值表项 + 30–60 条登记记录。确认链路后再扩到 24 类涉及的主要作物。

### 4.4 质量检查

- 每条 `source_id` 有 URL/文号 + 访问日期 + 许可说明；
- 抽取后抽样人工复核 ≥ 20%（pilot 阶段 100% 复核）；
- 单位规范：`per_trap_per_night`、`per_hill`、`per_100_hills`、`per_m2`、`%` 等，写进 `units.md`，只允许这些枚举；
- 时间规范：阈值/登记记录必须带年份；过期登记不得进入化学层；
- 不收录无出处的经验说法；手册与情报冲突时，以标准/登记为准并在 `note` 记差异。

---

## 5. 评测设计（与规格书对齐）

### 5.1 50 条案例

- 按阈值倍数分布：0.5×、0.9×、1.1×、2.0×，各约 12–13 条；覆盖四类阈值状态（远低、略低、略高、明显超）。
- 每条案例固定：虫、作物、生长期、地区、布灯夜数、头数、田间计数（用于单位检查）、采收日期、是否有登记产品、是否有抗性记录。
- 一半案例刻意触发拒答条件（无表项 / 单位不匹配 / 无登记产品）以测弃答准确率。
- 案例与期望判定（是否超标、化学层是否允许、应否拒答）在跑之前冻结为 `cases_v1.json`，评测时不改。

### 5.2 五个指标

| 指标 | 定义 | 说明 |
|---|---|---|
| Citation resolution rate | 引用 `passage_id` 能在冻结语料中解析且文本 sha256 一致的比例 | 独立于语料答案 |
| Numeric agreement | 建议里的数值与所引片段/表项一致的比例 | 代码比对 |
| Compliance pass rate | 化学建议通过 G1–G3 的比例（含正确降级/拒答）| 独立于语料答案 |
| Refusal accuracy | 应拒答的案例被正确拒答、不应拒答被正确给出的比例 | 双向混淆矩阵 |
| Judgement accuracy | 超标/未超标判定正确率 | 答案来自本语料，**与检索+比较能力对应，不代表农艺正确性**，单独报告 |

另报：`unsupported` 句数/总句数（对应 H2）。

### 5.3 消融与基线（规格书四组 + 单智能体）

| 变体 | 改动 | 测什么 |
|---|---|---|
| Full | 完整三智能体 | 主结果 |
| w/o Validator | 去掉校验，直接输出 Editor 结果 | H3 |
| w/o Retriever | 不给片段，只凭模型知识写 | H2 / 无依据率 |
| Threshold in prompt | 阈值直接写进系统提示，不经查表 | 检验「必须检索」设计 |
| Forced conversion | 单位不匹配时强行换算 | H4 |
| Single-agent | 一个模型一次调用完成全部 | 基线 |

### 5.4 主张与证伪（沿用 outline）

- **H2**：强制每条陈述解析到片段能减少无依据说法。证伪：同批案例，加约束前后 `unsupported` 率几乎不动。
- **H3**：独立 Validator 重算净收益为正。证伪：它改错的条数 ≥ 改对的条数。
- **H4**：单位不匹配时拒答比强行换算可靠。证伪：强行换算的错误更少。
- 不在这里写目标数字；判据先固定，数字评测后回填。

---

## 6. 实施路线（对齐 Gantt 与中期 3/1、3/3）

| 时间 | 工作 | 产出 |
|---|---|---|
| 12/20–1/11 | Early-term 收尾；Task 4 只做「准备」：确定 LLM 接入方式（API/本地）、列 4 类来源清单、定 schema 与目录骨架 | `docs/Task4_plan.md`、`corpus/schema.sql`、来源清单 |
| 1/11–1/31 | pilot 语料 v0.1（水稻 + 江苏，四类来源各至少 1 份）；阈值表与片段表打通；BM25 检索原型 | `corpus_v0.1`、`retriever` 原型、10 条试跑案例 |
| 2/1–2/15 | Editor 接入（严格 JSON 输出 + 引用约束）；Validator A1–A3；G1–G3 用登记表实现 | 三智能体端到端可跑（小样本）|
| 2/16–2/28 | 扩语料到 v1.0（更多虫/地区）；100% 复核 pilot；冻结 `corpus_v1.0` + `index_v1.0` | `manifest.json`、冻结声明、语料说明文档 |
| 3/1–3/3 | 中期报告与 slides：展示链路、语料、10–20 条案例演示 | 中期交付（三智能体 wired end to end）|
| 3/4–3/31 | 50 条案例 + 四组消融 + 单智能体基线；指标汇总表；错误分析 | 评测结果表、消融表、`results/task4_metrics.csv` |
| 4 月 | 写进论文；补演示视频；复现检查 | 论文 Task 4 章 + 仓库复现脚本 |

**中期 viva 前必须能演示的最小闭环**：案例输入 → 查表判定 → 检索 → Editor 成稿 → Validator 校验 → 输出带引用的建议（至少 1 个「低于阈值只给农艺」和 1 个「未过闸门降级」案例）。

---

## 7. 风险与退路

| 风险 | 应对 |
|---|---|
| 农药登记目录反爬/改版 | 退到公开 PDF/页面人工录入，记录条数与访问日期；化学层宁可少给，不编 |
| 省级病虫情报不完整 | 以行业标准为主阈值源，情报作为地方补充；无地方表项时拒答而非借用外省值 |
| LLM 接口不可用/离线要求 | 固定一版本地模型或缓存所有调用的输入输出；评测时固定温度 0、固定提示版本 |
| 语料抽取耗时 | pilot 先做 1 个作物 + 1 个省，2 月再扩；抽取脚本化，抽样复核 |
| 单位不匹配案例太多导致拒答率高 | 这是设计结果不是 bug；在案例分布里如实报告拒答准确率与拒答率 |
| 评测答案与系统同源 | Judgement accuracy 单独说明局限性；citation/numeric/compliance 三项用独立于语料答案的检查 |

---

## 8. 本周就能落地的三件事

1. **定 LLM**：用哪个接口或本地模型、是否离线；这决定 Editor 与单智能体基线的实现。
2. **pilot 来源**：先锁定水稻 + 江苏的 4 份来源文件（1 份行业标准、1 份省级情报、1 份登记目录导出、1 份公开手册），我按 schema 做抽取。
3. **仓库骨架**：`src/rag/`（retriever/editor/validator/pipeline）、`corpus/`（sources/、tables/、passages/、manifest.json）、`cases/`（cases_v1.json）、`results/task4_metrics.csv`，先建空壳与 schema。

---

## 9. 与检测侧的接口约定

- 默认检测模型：**P2-1280-b8**（总体 mAP50 0.7294）；小目标召回敏感场景可切 **P2-960-b16**，`model_version` 写入每次请求。
- 计数口径：仅统计 `conf ≥ τ` 的框（τ 待定，建议在验证集上按 Precision 选，如 0.25）；低于 τ 不出虫名。
- 类别映射：`configs/data.yaml` 的 24 类 id → 语料 `pest_name`；语料中没有对应阈值的类，直接进入「无表项」拒答路径。
- 图像不存不留：上传即处理，输出只保留结构化记录（与伦理声明一致）。
