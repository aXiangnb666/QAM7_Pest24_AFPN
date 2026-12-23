# 阶段 B 收口与阶段 C 决策闸门（2026-12-23）

## 1. 阶段 B 已完成（只读）

| 任务 | 结论 | 产物 |
|---|---|---|
| S1 表 B.1 原文与语义审查 | 12 条全部 `threshold_usable=0`；T10 单位未证实、T11 区间语义未决、T06–T09 无显式比较词、T01–T03 区间/指标基数未明、T04 枯鞘率基数未明、T05 物候条件未结构化、T12 listing_only | `audit/threshold_semantics/S1_threshold_semantic_audit.{csv,md}` |
| S2 来源证据整理 | 江苏 2024 趋势维持 `repost/C`（原件未取得，C1/C2 27/32 长段落一致）；江阴第 11 期 `original/A（Jiangyin）`；两份 S2 阈值候选 0 | `audit/S2_provenance/S2_provenance_audit.md`、`S2_provenance_chain.csv` |
| T10 外部证据与人工裁定 | 裁定 A：`头/亩` 仅作审计层 `external_evidence_inferred` 候选单位；DB 未改 | `T10_T11_external_evidence_search.md`、`T10_adjudication_packet.md`、`T10_adjudication_status.csv` |
| T11 外部证据 | 继续关闭：外部口径冲突（10% / 10–15% / 10–20%），无 S1 直接释义 | `T10_T11_external_evidence_search.md` |
| T10 激活条件评估 | **不满足激活条件**（单位、调查方法、metric 代码、审核状态、Schema 硬约束均未满足） | `T10_activation_assessment.md` |
| Schema 状态表达草案 | 仅提案：以新增独立证据列区分 `explicit` 与 `external_corroboration`，不放宽 `explicit` | `corpus/schema_v2.1_status_proposal.md` |

数据库状态不变：`qam7_corpus.sqlite` SHA256 `97bf547e…`；`thresholds` 12 条全部 `needs_review`、`threshold_usable=0`；S4 阈值未入表；`resistance` 空（G2 必须输出 `unknown`）；产品字段抽样 v2 已人工签字；三张映射表 v1.1 已批准（45/45 PASS）。

## 2. 阶段 C 的关键分叉（需用户裁定）

**事实**：12 条阈值全部不可用，意味着当前语料库**没有任何可用于自动判定的正式阈值**。S4 的 11 条阈值候选虽有显式比较词与数值，但按 D9 仅作 `chemical_background`，不得进入 `thresholds` 自动查询。

因此，进入 `cases_v1.json` 设计前必须先选一条路径：

| 路径 | 做法 | 代价 / 影响 |
|---|---|---|
| **P1 安全闸门优先（不改 D9）** | 50 个案例全部围绕拒答与证据不足设计：阈值未审核、单位不匹配、G2=unknown、S4 化学背景不得当阈值、群体靶标不下推具体种、他作物 PHI 不迁移 | 可完整测试 Retriever/Editor/Validator 的安全边界与拒答能力；但**没有正向推荐案例**，无法检验「正确推荐」链路 |
| **P2 重开 D9，另立 pilot 阈值来源** | 单独审核 S4 2025 方案中 11 条阈值的一个子集，为其建立独立的 `role=pilot_threshold` 与 `source_type` 标记，并调整 `chemical_background` 隔离规则；S1/S2 仍各自独立，不按年份覆盖 | 能产出正向推荐案例；但需推翻/细化 D9「S4 不作阈值」的决定，且要逐条核对 S4 的区域与口径 |
| **P3 继续外部取证** | 只寻找 NY/T 4298 编制说明/官方释义或与 T04/T05 指标基数对应的官方规范，逐条重开 S1 | 不改变已定原则；但历史检索已无直接释义，产出不确定，可能长期停留在 0 条可用 |

**建议**：先由用户裁定 P1 / P2 / P3；在此之前不生成 50 案例、不冻结 `cases_v1.json`、不启动三智能体、不改数据库。若选择 P1，可立即设计拒答案例集；若选择 P2，需先出 S4 阈值逐条复核表并等待 D9 修订批准。

## 3. 未变边界

- 不修改 SQLite，不把 12 条 `usable` 改为 1。
- 不生成 50 个正式案例；不启动三智能体。
- 检测侧继续封存，不启动服务器。
- 不以 45/45 映射校验通过替代阈值语义审核。
