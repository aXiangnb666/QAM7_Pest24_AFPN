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
