# Task 4 — Retriever-Editor-Validator 架构与语料方案（v2）

日期：2026-12-20
依据：Specification Report、Early-term v6、口述稿 06–10 屏、Gantt；v2 吸收 12-20 复核意见（单位接口、LLM 部署与调用记录、pilot 来源清单）。

**v1 → v2 变更**

1. 明确两阶段交互：**灯诱计数只是监测信号**，不能直接与田间阈值比较；阈值比较发生在第二次交互（用户提交每百丛/每百穴调查数据）。
2. `thresholds` 增加 `threshold_type` 与 `survey_method`，单位枚举拆开（`light_trap_per_night` / `per_100_hills` / `per_100_holes`）。
3. LLM 接入加 `LLMClient` 统一接口与调用留档（模型快照、提示词哈希、参数、缓存）；并说明规格书「离线推理」与外部 API 的冲突。
4. G2 抗性改三态（`resistant` / `not_reported` / `unknown`）；G3 按**计划施药日期**计算安全间隔期。
5. Pilot 四类来源落到具体文件（NY/T 4298—2023、江苏植保站 2024 趋势、中国农药信息网、全国农技中心 2025 方案），并排除已废止的 DB32/T 3784—2020。

---

## 0. 边界与关键决策

Task 4 只做「从检测结果到可核验建议」这半段。检测侧已封存（P2-1280-b8 总体候选 / P2-960-b16 小目标召回候选），不再改动。

### 0.1 已定决策

| 项 | 决定 |
|---|---|
| Pilot 作物 | 水稻 |
| Pilot 地区 | 江苏（元数据保留到市县，如江阴标 `Jiangyin`）|
| S1 | NY/T 4298—2023《气候智慧型农业 小麦-水稻生产技术规范》附录 B |
| S2 | 江苏省植保植检站《2024 年水稻中后期主要病虫发生趋势及防治意见》；冻结前补原始发布件 |
| S3 | 中国农药信息网（ICAMA）农药登记数据 |
| S4 | 全国农技中心《2025 年水稻重大病虫害防控技术方案》（只取非化学措施与虫种档案）|
| 排除 | DB32/T 3784—2020（已废止，不用）|
| LLM 接口 | 统一 `LLMClient`，业务代码不绑定厂商 |
| 输出约束 | JSON Schema / Structured Outputs，随后仍由本地 Validator 校验 |
| 温度 | 0；并记录提示词哈希与模型快照 |
| 评测缓存 | 50 个正式案例缓存首次生成结果，消融共用 |

### 0.2 LLM 部署：规格书要求「离线推理」，外部 API 有冲突，需要选一条

规格书 Tools and environment 写的是「an LLM called through an interface or served locally. … Inference and evaluation run offline」；伦理声明写「an uploaded image is processed on the same machine … and is not stored or transmitted」。外部 API 与这两句存在张力（图片不外发，但请求文本会外发）。

两条可行路线：

- **路线 A（推荐，符合规格书原文）**：本地 OpenAI 兼容服务（如 Ollama / vLLM 起一个开源中文模型，24GB 卡可跑 7B–14B 级），`LLMClient` 走 `http://localhost`。完全离线，评测可复现，伦理声明不用改。模型选型以「中文农业技术文本 + JSON Schema 约束输出」为准，10 条试跑再定。
- **路线 B（备选）**：外部 API（OpenAI 等），在论文与规格书中明确写"LLM 经接口调用"，并把「offline」解释为「不联网检索、语料冻结」。需导师认可这处口径变化；开发阶段可用 API，正式评测缓存或换本地模型对照。

`LLMClient` 采用 OpenAI 兼容协议，**同一套代码两种路线都能跑**（只改 `base_url`），所以先写接口、后定路线不阻塞开发。建议：**默认路线 A；若 1 月 10 日前本地模型试跑不达标，再和导师确认转路线 B**。

---

## 1. 系统总览

```
阶段一（监测信号，不做阈值比较）
图像 ──► [检测+计数] ──► 每陷阱每夜头数（仅 conf ≥ τ 的框）
                              │
                              ▼
                     若有同单位「监测触发条件」(light_trap_per_night) 且命中 → 提示做田间调查
                     若没有同单位触发条件 → 只报计数，提示调查，不判超标
                              │
阶段二（阈值判定，同单位比较）
用户提交田间计数（每百丛 / 每百穴） + 作物 / 生长期 / 地区 / 计划施药日期
                              │
                              ▼
             [代码查表] thresholds(survey_method 与单位完全一致)
                              │
              有表项 ──► 判定 超标 / 未超标 ──► [Retriever] 措施片段
              无表项 ──► 拒答，列缺失字段（不估算、不换算）
                              │
                              ▼
             [Editor] 四层建议，每句挂 passage_id（无依据留空）
                              │
                              ▼
             [Validator] A1–A3 + G1–G3 ──► 通过 / 降级为药类 / 拒答
                              │
                              ▼
             建议（农艺 / 物理 / 生物 / 化学，逐句带引用）
```

两条硬规则贯穿全系统：

- **能算的不交给模型**：阈值比较、单位检查、计数、合规判断都在代码里做；模型只负责「把片段组织成话」。
- **阈值/药剂名不写死在 prompt 里**：阈值每次由查表返回；药剂名只从农药登记目录取，不从手册取。

### 六个步骤（与口述稿一致）

| 步 | 名称 | 归属 | 输入 → 输出 |
|---|---|---|---|
| 1 | detect | Task 3 | 图像 → 框 + 类别 + 置信度（低于置信闸门的框不计、不出虫名）|
| 2 | count | 接缝 | 框 ÷ 布灯夜数 → 每陷阱每夜头数（监测信号）|
| 3 | context | Task 4 | 表单：作物、生长期、地区、布灯夜数、田间计数（每百丛/每百穴）、计划施药日期、采收日期 |
| 4 | retrieve | Task 4 | 四字段键（虫、作物、生长期、地区）→ 阈值表项 + 措施片段 |
| 5 | compose | Task 4 | Editor 写四层，每句挂 `passage_id`；挂不上的句子留空 |
| 6 | verify | Task 4 | Validator 断言 + 闸门；通过 / 降级 / 拒答 |

---

## 2. 交互与数据契约

### 2.1 两次交互

- **第一次（监测）**：上传图像 + 作物/生长期/地区/布灯夜数 → 返回每陷阱每夜头数（按类）。若语料里有同单位的**监测触发条件**（`threshold_type=monitoring_trigger`，`survey_method=light_trap_per_night`）则提示是否达到调查触发线；没有就只报计数并提示做田间调查。**不用田间阈值判「超标」。**
- **第二次（判定）**：用户提交田间计数（`per_100_hills` 或 `per_100_holes`）→ 代码按相同单位、相同生长期查阈值 → 判定；达标则给带引用建议。
- 单位不匹配（如只给了每陷阱每夜、没给田间计数）：**不换算**，说明缺什么，请用户补田间计数。

### 2.2 输入（`request.json`）

```json
{
  "request_id": "case_001",
  "crop": "rice",
  "growth_stage": "seedling",
  "region": "Jiangsu",
  "trap_nights": 4,
  "field_count": {"unit": "per_100_hills", "value": 3},
  "planned_application_date": "2027-09-10",
  "harvest_date": "2027-09-25",
  "detections": [{"class_id": 0, "conf": 0.41, "bbox": [x1, y1, x2, y2]}],
  "corpus_version": "v1.0",
  "model_version": "phase2_p2_1280_b8",
  "llm_model": "Qwen2.5-7B-Instruct@<snapshot>"
}
```

### 2.3 输出（`advice.json`）

```json
{
  "request_id": "case_001",
  "monitoring": {"per_trap_per_night": 4.0, "trigger": null, "trigger_status": "no_same_unit_rule"},
  "decision": {
    "metric": "per_100_hills",
    "value": 3.0,
    "threshold": {"value": 5.0, "unit": "per_100_hills",
                  "applicable_crop": "rice", "applicable_region": "Jiangsu",
                  "year": 2024, "source_id": "NYT_4298_2023#B"},
    "status": "below_threshold"
  },
  "layers": {
    "cultural":  [{"text": "...", "passage_id": "P_00123"}],
    "physical":  [],
    "biological": [],
    "chemical":  []
  },
  "refusals": [],
  "verification": {
    "citation_resolution": {"checked": 1, "resolved": 1},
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
| 田间计数单位与阈值单位不一致 | 拒答（或不进入判定），请补正确单位数据；**不换算** |
| 阈值表无该 (虫, 作物, 生长期, 地区, survey_method) 组合 | 拒答，列出缺失字段；不估算、不借用外省值 |
| 未达阈值 | 不给化学层 |
| 达阈值但药剂不过闸门 | 只给到药剂类别，不点名具体产品 |
| 任一句挂不上片段 | 该句不出现，计入 `unsupported` |
| 检测置信度低于闸门 | 不命名物种，不进入建议 |
| 只有灯诱计数、没有田间计数 | 只给监测信号与调查建议，不判超标 |

---

## 3. 三智能体设计

### 3.1 Retriever

两种操作分开，不混在一个检索里：

| 类型 | 数据 | 方式 |
|---|---|---|
| 阈值 | `thresholds.csv`（结构化表）| 代码精确查表：`(pest, crop, region, growth_stage, survey_method)`，返回 value/unit/source_id/year；需完全同单位 |
| 措施 | 文本片段库 | 混合检索：BM25 + 中文向量，先按 crop/region/year 元数据过滤，再排序 |

- 查询构造：虫 + 作物 + 生长期 + 地区 + 措施类型（农艺/物理/生物/化学）；化学查询额外带「登记/安全间隔期」意图。
- 返回：`top_k` 片段，每条含 `passage_id / source_id / issuer / crop / region / year / page / text`。
- 拒答线：无命中或最高分低于阈值 → 返回空并标记 `no_evidence`。
- 索引与语料版本绑定：`index_v1.0` 由 `corpus_v1.0` 构建，manifest 记录两者哈希。

### 3.2 Editor 与 LLMClient

`LLMClient`（`src/rag/llm_client.py`）：

- OpenAI 兼容协议，配置 `base_url` / `model` / `api_key_env`；本地 vLLM/Ollama 与外部 API 只是 base_url 不同。
- 方法：`generate_json(messages, json_schema, model, temperature=0, prompt_version=...)`。
- 每次调用写一条 `llm_log.jsonl`：`request_id, model_snapshot, prompt_version, prompt_sha256, temperature, response_format, passage_ids, raw_response, latency_ms, timestamp, cache_hit`。
- 缓存：`cache/<sha256(request_key)>.json`；正式 50 案例首跑后冻结，消融复用。
- 明确记录：**temperature=0 不等于完全可复现**，所以模型具体快照、参数、提示词哈希都必须留档。

Editor 约束：

- 输入：检索片段（带 id）+ 代码给出的判定结果（只传「超标/未超标/无表项」与可引用表项 id，**不把阈值写死在系统提示**）。
- 只能使用所给片段的事实；每条陈述必须带 `passage_id`；四层结构；某层无依据就留空。
- 化学层只允许登记目录里的产品名；闸门不过时只写类别。
- 不写「通常」「一般」「建议咨询当地」这类无来源填充句。
- 严格 JSON（schema 校验，失败重试 ≤2 次，仍失败记 `compose_failed`）。
- 不做：阈值比较、单位换算、登记/抗性/安全间隔期判断。

### 3.3 Validator（代码断言，不是让模型自查）

| 编号 | 断言 | 实现 |
|---|---|---|
| A1 | 引用可解析 | `passage_id` 在冻结语料可查，且 `text` 与 `text_sha256` 一致 |
| A2 | 数值一致 | 建议中每个数字能在所引片段/表项找到同值同单位 |
| A3 | 陈述有依据 | 每句至少挂一个 `passage_id`；挂不上计 `unsupported` |
| G1 | 登记 | 登记证号有效且登记作物/地区覆盖本案例 |
| G2 | 抗性 | 三态：`resistant` / `not_reported` / `unknown`；只有 `not_reported`（本地区本年无记录）才可通过，`unknown` 标注需人工确认，`resistant` 不通过 |
| G3 | 安全间隔期 | `harvest_date - planned_application_date >= phi_days`；任一日期缺失则标需人工确认 |
| H1 | 人工项 | 措施是否适合这块地：留给农户/农技员，系统不假装能自动判 |

- 化学层 G1–G3 全过才保留具体产品，否则降级为药剂类别并写明未过哪条。
- Validator 独立于 Editor：只看 `advice.json` + 语料。
- 校验报告写入 `advice.json.verification`，评测直接汇总。

---

## 4. 语料设计（四类来源）

### 4.1 Pilot 来源

| 编号 | 来源 | 用途 | 备注 |
|---|---|---|---|
| S1 | NY/T 4298—2023《气候智慧型农业 小麦-水稻生产技术规范》附录 B | 水稻主要病虫害防治时期与指标（稻飞虱、稻纵卷叶螟、二化螟等）| 长江中下游适用；注意其指标是**田间调查单位**（每百丛等），不是灯诱单位 |
| S2 | 江苏省植保植检站《2024 年水稻中后期主要病虫发生趋势及防治意见》 | 地方发生动态、预警、抗性提示 | 现为公开转载；**冻结前补省站原始发布页/PDF**；江阴市 2024 年第 11 期病虫情报可作地方补充，`region=Jiangyin` |
| S3 | 中国农药信息网（ICAMA）农药登记数据 | 登记产品、有效成分、剂型、登记作物、防治对象、安全间隔期 | 保存查询结果/标签文件，记登记证号、查询日期、有效期；**产品名唯一来源** |
| S4 | 全国农技中心《2025 年水稻重大病虫害防控技术方案》 | 绿色防控、生态调控、理化诱控、生物防治；虫种档案 | 只取非化学措施与虫种档案；文中药剂名不进产品库 |

规则：`产品名 ∈ S3`；阈值只能来自 S1/S2 且同单位、同生长期；S4 不能作阈值或登记依据。

### 4.2 数据表（结构）

```sql
-- 阈值/触发线表（代码查表）
thresholds(threshold_id, threshold_type,   -- action_threshold | monitoring_trigger
           pest_id, pest_name, crop, region, growth_stage,
           survey_method,                  -- per_100_hills | per_100_holes | per_100_plants | per_trap_per_night
           metric, value, unit,
           year, source_id, quote, note)

products(reg_no, product_name, active_ingredient, formulation,
         crop, region, phi_days, registrant, valid_until,
         source_id, accessed_at)

resistance(resistance_id, pest, active_ingredient, region, year,
           status,                        -- resistant | not_reported | unknown
           source_id)

passages(passage_id, source_id, doc_title, issuer, doc_type,
         crop, region, year, page_or_section, text, text_sha256,
         topic)                            -- cultural|physical|biological|chemical|biology

sources(source_id, doc_title, issuer, doc_type, url_or_isbn,
        published_at, accessed_at, license_note, file_sha256)
```

- `survey_method` 与 `unit` 必须一致；`light_trap_per_night` 只用于 `monitoring_trigger`，不能与 `action_threshold` 混用。
- `passage_id` 稳定编号（如 `P_000123`）与 `text_sha256` 绑定；一条片段只放一个可独立核验的陈述。
- 四字段元数据必填：`issuer`、`crop`、`region`、`year`。

### 4.3 冻结与版本

- `build_corpus.py`：解析 → 结构化 → 必填校验 → 去重 → 生成 `passages.jsonl` + 四表 + `manifest.json`。
- `manifest.json`：`corpus_version`、构建日期、源文件 sha256、条目数、覆盖的虫/作物/地区清单、构建命令。
- 冻结后不改；要改升版本（v1.0 → v1.1），评测结果必须写 `corpus_version`。
- Pilot 规模：水稻 + 江苏；60–120 条片段、10–20 条阈值/触发项、30–60 条登记记录；四类来源各至少 1 份。

### 4.4 质量检查

- 每条 `source_id` 有 URL/文号 + 访问日期 + 许可说明；
- 抽取后 pilot 100% 人工复核，扩展阶段 ≥20%；
- 单位只允许枚举：`per_trap_per_night`、`per_100_hills`、`per_100_holes`、`per_100_plants`、`percent`；
- 阈值/登记记录必须带年份；过期登记不进化学层；
- 不收录无出处经验说法；手册与标准冲突时以标准/登记为准并在 `note` 记差异。

---

## 5. 评测设计（与规格书对齐）

### 5.1 50 条案例

- 阈值倍数 0.5× / 0.9× / 1.1× / 2.0× 各约 12–13 条；
- 每条固定：虫、作物、生长期、地区、布灯夜数、灯诱头数、田间计数（每百丛/每百穴）、计划施药日期、采收日期、是否有登记产品、抗性状态；
- 一半案例刻意触发拒答条件（无表项 / 单位不匹配 / 无登记产品 / 抗性 unknown）测弃答准确率；
- `cases_v1.json` 在正式跑之前冻结；**评测只用田间计数与阈值判定**，灯诱计数只在监测字段里报告。

### 5.2 五个指标

| 指标 | 定义 | 说明 |
|---|---|---|
| Citation resolution rate | `passage_id` 可解析且 sha256 一致的比例 | 独立于语料答案 |
| Numeric agreement | 建议数值与所引片段/表项一致的比例 | 代码比对 |
| Compliance pass rate | 化学建议通过 G1–G3 的比例（含正确降级/拒答）| 独立于语料答案 |
| Refusal accuracy | 应拒答正确拒答、不应拒答正确给出的比例 | 双向 |
| Judgement accuracy | 超标/未超标判定正确率 | 答案来自本语料，**只测检索+比较，不代表农艺正确性**，单独报告 |

另报 `unsupported` 句数 / 总句数（对应 H2）。

### 5.3 消融与基线

| 变体 | 改动 | 测什么 |
|---|---|---|
| Full | 完整三智能体 | 主结果 |
| w/o Validator | 去掉校验 | H3 |
| w/o Retriever | 不给片段，只凭模型知识 | H2 |
| Threshold in prompt | 阈值直接写进系统提示，不经查表 | 「必须检索」设计 |
| Forced conversion | 单位不匹配强行换算 | H4 |
| Single-agent | 一个模型一次调用 | 基线 |

### 5.4 主张与证伪（沿用 outline）

- **H2**：强制每条陈述解析到片段能减少无依据说法。证伪：同批案例加约束前后 `unsupported` 率几乎不动。
- **H3**：独立 Validator 重算净收益为正。证伪：改错条数 ≥ 改对条数。
- **H4**：单位不匹配拒答比强行换算可靠。证伪：强行换算错得更少。
- 不写目标数字；判据先固定，数字评测后回填。

---

## 6. 实施路线（对齐 Gantt 与中期 3/1、3/3）

| 时间 | 工作 | 产出 |
|---|---|---|
| 12/20–1/11 | Early-term 收尾；`LLMClient` + 缓存/日志壳；`cases_v1.json` 模板；四份来源下载归档 | `src/rag/llm_client.py`、`cases/`、`corpus/sources/` |
| 1/11–1/31 | Pilot 语料 v0.1（水稻 + 江苏，四类来源各 ≥1 份）；`build_corpus.py`；阈值表 + 片段表；BM25 原型；10 条试跑 + LLM 选型 | `corpus_v0.1`、`retriever` 原型、10 条试跑记录 |
| 2/1–2/15 | Editor 接入（严格 JSON + 引用约束）；Validator A1–A3、G1–G3（登记表 + 抗性表）| 端到端可跑（小样本）|
| 2/16–2/28 | 扩语料至 v1.0；100% 复核 pilot；冻结 `corpus_v1.0` + `index_v1.0` | `manifest.json`、冻结声明 |
| 3/1–3/3 | 中期报告与 slides：链路、语料、10–20 条演示 | 中期交付 |
| 3/4–3/31 | 50 案例 + 消融 + 单智能体基线；指标表；错误分析 | `results/task4_metrics.csv`、消融表 |
| 4 月 | 写进论文；演示视频；复现检查 | 论文 Task 4 章 + 仓库脚本 |

**中期 viva 前最小闭环**：案例输入 → 阶段二查表判定 → 检索 → Editor 成稿 → Validator 校验 → 带引用建议；至少各 1 个「低于阈值只给农艺」「未过闸门降级」「单位不匹配拒答」。

---

## 7. 风险与退路

| 风险 | 应对 |
|---|---|
| 本地模型 JSON/中文质量不达标 | 10 条试跑先验；不达标则与导师确认用外部 API 并缓存；接口不改 |
| 农药登记目录反爬/改版 | 退到公开 PDF/页面人工录入；化学层宁可少给，不编 |
| S2 原始发布件找不到 | 先用公开转载版并标 `doc_type=reprint`，冻结前补原件；补不到就只作发生动态不作阈值来源 |
| 标准阈值单位不匹配灯诱计数 | 两阶段交互已隔离；灯诱只作监测信号，判定只用同单位田间计数；无同单位触发条件时不判超标 |
| 单位不匹配案例多导致拒答率高 | 设计结果不是 bug；如实报拒答准确率与拒答率 |
| 评测答案与语料同源 | Judgement accuracy 单独说明局限；citation/numeric/compliance 用独立检查 |

---

## 8. 本周就能落地的事

1. **LLM 路线确认**：默认路线 A（本地 OpenAI 兼容服务）；若要用外部 API 需和导师确认规格书「离线推理」口径。无论哪条，`LLMClient` 接口先写。
2. **四份来源归档**：下载 NY/T 4298—2023、江苏植保站 2024 趋势（找原件）、ICAMA 登记导出、全国农技中心 2025 方案，存入 `corpus/sources/` 并记 `sources` 表。
3. **仓库骨架**：`src/rag/`（llm_client / retriever / editor / validator / pipeline）、`corpus/`（sources / tables / passages / manifest.json）、`cases/cases_v1.json`、`results/task4_metrics.csv`。

---

## 9. 与检测侧的接口约定

- 默认检测模型：**P2-1280-b8**（test mAP50 0.7294）；小目标召回敏感场景可切 **P2-960-b16**，`model_version` 写入请求。
- 计数口径：只统计 `conf ≥ τ` 的框（τ 待定，建议在验证集按 Precision 选，如 0.25）；低于 τ 不出虫名。
- 类别映射：`configs/data.yaml` 24 类 id → 语料 `pest_name`；语料无对应阈值的类直接进入「无表项」拒答。
- 图像不存不留：上传即处理，输出只保留结构化记录（与伦理声明一致）。
