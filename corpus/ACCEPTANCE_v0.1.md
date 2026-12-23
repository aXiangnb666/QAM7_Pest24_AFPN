# Corpus v0.1 验收记录（2026-12-20；rev. 2026-12-22）

**结论（原文口径）**：`Corpus v0.1 technical build validation: PASS. Product-field sample audit: AI-assisted review completed and human sign-off recorded 2026-12-22 (sample 48/53 ruled not_mentioned). Not frozen as corpus_v1.0.`

| 验收项 | 结论 | 说明 |
|---|---|---|
| S2 来源等级 | 通过 | 江苏趋势转载页维持 C（原件未取得）；江阴官方原件 A，`region=Jiangyin` 限制正确 |
| Schema v2 | 通过 | `thresholds.unit` 可空 + CHECK（explicit ⇔ 非空）符合 T10 要求；v1→v2 迁移测试通过 |
| SQLite 完整性 | 通过 | `integrity_check=ok`、`foreign_key_check=0`、迁移测试通过 |
| 阈值安全闸门 | 通过 | 12 条 S1 候选全部 `review_status=needs_review`、`threshold_usable=0` |
| S4 阈值隔离 | 通过 | 11 条阈值候选只在提取文件；DB `thresholds` 无 S4 行，仅 40 条 passages |
| 两层靶标映射 | 通过 | `螟虫` 19 行 ambiguous；`group` 仅 `稻飞虱`，不扩张到具体种 |
| 产品去重 | 通过 | 3124→3121；manifest 记录规则、保留行/被删行、源文件 SHA256（见 `manifest.json` → `product_uses.dedup`） |
| 产品字段抽样 | **已人工签字（2026-12-22）** | AI 对照原始页核验 + 人工签字（`audit/SIGNOFF_RECORD.md`）；59/60 是 AI 自动核验通过数，不是最终字段准确率；sample 48/53 裁定维持 `not_mentioned` |
| 正式语料冻结 | 未冻结 | 不标记为 `corpus_v1.0`；不生成 50 案例；不启动三智能体 |

## 版本概念（三个独立版本）

| 版本 | 含义 | 当前状态 |
|---|---|---|
| `schema_v2` | 数据库结构版本 | 通过，已冻结用于 v0.1 构建 |
| `corpus_v0.1` | 已构建、通过技术校验的语料快照 | 已构建（sha256 见 manifest） |
| `corpus_v1.0` | 完成必要人工审核 + 阈值语义裁定后的正式实验语料 | 未冻结，前置条件未满足 |

## 保留的四个风险与落实位置

1. **抽样“0 个复核后错值”不等于准确率 100%**：区分三层证据：自动抽取结果 → AI 辅助页面核对（rev 后 59/60、59/60 为自动核验通过数；初版 57/60、53/60 作废）→ 人工最终签字（**已完成 2026-12-22**，见 `audit/SIGNOFF_RECORD.md` 与 `products_sample60_human_signoff_sheet_v2.csv`）。重点复核：不同作物/季节 PHI、储存期/收获期语境、最大使用次数周期（每季/每年/其他）、多适用条件是否被错误合并。
2. **`resistance` 为空 ⇒ G2 必须输出 `unknown`**：不得转成 `not_resistant` 或 `not_reported`；无记录不等于无抗性；在 Validator 中 G2=unknown 时不得以“无抗性”为由允许推荐具体农药产品。
3. **S4 化学背景段落必须与行动建议隔离**：`passages.role` 区分 `nonchemical / background / chemical_background / resistance_background`；`chemical_background`（20 条）只能解释政策/策略背景，不得充当正式阈值、产品登记依据或施药剂量依据；Retriever 查询须按 role 过滤。
4. **去重可追溯**：manifest `product_uses.dedup` 记录规则（完整字段全部相同才去重）、保留记录（csv_line/use_id/row）、被排除记录（含 duplicate_of）、源文件 `product_uses_v2_preview.csv` 及 SHA256 `fa6befdf…`。

## 未完成（阶段 B/C，暂不启动）

- 阶段 B：T10 单位证据；T11 区间触发语义；T06–T09 比较符依据；复核 T01–T05 生育期/品种/物候条件完整性。
- 阶段 C：50 案例设计（显式绑定 `threshold_id`、拒答案例覆盖单位不匹配/阈值未审核/证据不足）、冻结 `cases_v1.json`、再开发三智能体。


## 修订 rev. 2026-12-22（第二遍独立重读后）

- 本地 Qwen（离线）对固定 60 条样本做第二遍独立重读（只看原始标签原文）；触发并确认 3 类规则缺陷，`extract12 → extract13`，全量 2794 条重算：PHI `ok 2556 / ambiguous 58 / range 2 / not_mentioned 177 / parse_failed 1`；max_uses `ok 2407 / ambiguous 37 / range 9 / not_mentioned 288 / parse_failed 53`。15 个产品值/状态变化、19 个字段行（另 133 个产品仅 evidence 改为逐字句；明细见 `audit/extract12_vs_extract13_diff.csv` 与 `second_read_qwen_report.md` §3）。
- 重建 SQLite/manifest，`validate_corpus.py` 全部通过（integrity ok、外键 0、交叉校验通过）。
- 60 条 AI 审计重算：PHI 59/60、max_uses 59/60（唯一未过为 PD85121-27 原文空白，parse_failed 正确）；剂量 72/73、靶标 73/73、有效成分 60/60、登记状态 60/60。**仍为 AI 辅助，不是人工 GT；人工签字表更新为 `products_sample60_human_signoff_sheet_v2.csv`（v1 被 Excel 占用且 39/47/55/59 行值已变化，作废）。**
- 阈值闸门未变：`thresholds` 12 条全部 `usable=0`、S4 不进表、resistance 空、corpus_v1.0 未冻结、cases_v1 未生成、三智能体未启动。
- 版本说明：本次为 corpus_v0.1 的技术重建（rev），未升级为 v0.1.1 或 v1.0；SHA256 以 `manifest.json` 为准。


## 人工签字 rev. 2026-12-22（14:45）

- **产品字段抽样 v2**：王文杰 2026-12-22 签字；`products_sample60_human_signoff_sheet_v2.csv` 60 行六个人工字段均为 `Y`。重点意见：sample 43 标签原文空白、库值空且 `parse_failed` 正确；**sample 48 维持 `not_mentioned`**（“视虫情可用药 1-2 次”不视为每季最多使用次数）；**sample 53 维持 `not_mentioned`**（不将其他作物的安全间隔期迁移至水稻）；39/47/55/59 修订值认可。签字性质见 `SIGNOFF_RECORD.md`（认可 AI 辅助核验，非逐行人工重算）。
- **三张映射表 v1.1**：审核通过（王文杰 2026-12-22）；42 行 `review_status=approved`；校验 45/45 PASS（`mappings/mapping_validation_report.md`）；未改数据库/Schema v2.1。
- 未冻结 corpus_v1.0；T10/T11/T06–T09 阈值语义仍阻塞案例冻结；`thresholds` 仍全部 `usable=0`；未生成 cases_v1、未启动三智能体。

## 阶段 B 进度（2026-12-22）

- S1 阈值语义审查完成（只读）：`corpus/audit/threshold_semantics/S1_threshold_semantic_audit.{csv,md}`；12 条全部建议保持 `threshold_usable=0`（T10 单位未证实、T11 区间语义未决、T06–T09 无显式比较词、T01–T03 区间/指标基数未明、T04 枯鞘率基数未明、T05 物候条件未结构化、T12 listing_only）。
- 数据库未改（SQLite SHA256 `97bf547e…`）；未冻结 corpus_v1.0、未生成 cases_v1、未启动三智能体。S2 来源整理与阶段 C 仍待启动。

## 阶段 B 后续：S2 来源证据与 T10/T11 外部证据（2026-12-22，只读）

- S2：江苏趋势原件仍未取得，两处转载（enongzi、jsppa）正文高度一致但维持 repost/C；江阴维持 original/A（Jiangyin）。见 `audit/S2_provenance/S2_provenance_audit.md`。
- T10/T11：外部检索未找到对 NY/T 4298 的直接释义；T10 多篇官方/植保文件以「亩平/亩/每667m²」表述同一指标（强旁证，但非 S1 自身定义）；T11 外部口径不一致（10–15% 区间 vs 达10%触发 vs 10–20%）。见 `audit/threshold_semantics/T10_T11_external_evidence_search.md`。DB 未改，12 条阈值仍全部 `threshold_usable=0`；人工裁定前不激活。
- T10 状态更新（2026-12-22）：`external_evidence_found / pending_human_adjudication`（见 `audit/threshold_semantics/T10_adjudication_packet.md`）；S2 来源等级裁定通过并收口；T11 继续关闭。DB 未改。
- T10 人工裁定（2026-12-22）：**A**——接受外部旁证，将 `头/亩` 纳入候选标准化单位（仅审计记录，`external_evidence_inferred`）；DB `unit` 不写入、`unit_raw=头`、`unit_status=unconfirmed`、`comparator=>`、`review_status=needs_review`、`threshold_usable=0`。不据此激活阈值；未改 SQLite。
- 阶段 B 收口（2026-12-23）：T10 激活条件评估完成，结论为**不满足激活条件**（见 `audit/threshold_semantics/T10_activation_assessment.md`）；Schema v2.1 状态表达仅出草案（`schema_v2.1_status_proposal.md`，未实施）；阶段 C 决策闸门见 `STAGE_B_CLOSURE.md`（P1/P2/P3 待裁定）。DB 未改（sha `97bf547e…`），12 条阈值仍全部 `usable=0`。
