# T10 阈值激活条件评估（只读，2026-12-23）

依据 D21 人工裁定 A 与用户要求「T10 若最终接受 `头/亩`，仍应单独记录证据采纳依据，再评估它是否满足阈值激活的其他条件」。本评估**不修改数据库、不激活任何阈值**；SQLite SHA256 仍为 `97bf547e609f512632ada195211a443e6298456984b6712d38a6446df256d1f6`，`thresholds` 12 条全部 `needs_review / threshold_usable=0`。

## 1. T10 当前库内字段（`threshold_id=10`）

| 字段 | 当前值 |
|---|---|
| `pest_id / pest_name / pest_species / pest_species_status` | `1 / Rice Leaf Roller / 稻纵卷叶螟 / exact` |
| `crop / region / growth_stage` | `rice / 长江中下游（S1 适用范围，p.4 §1；含江苏） / 穗期` |
| `survey_method / survey_method_raw` | `unconfirmed / 未注明（同句前段为“每百丛”，不能自动继承为确定单位）` |
| `metric` | `larvae_count_unit_unconfirmed` |
| `value / value_low / value_high / value_raw` | `10000.0 / 10000.0 / NULL / 10000` |
| `unit_raw / unit / unit_status` | `头 / NULL / unconfirmed` |
| `comparator_raw / comparator_normalized` | `过 / >` |
| `source_id / evidence_level / page_ref` | `S1_NYT4298_2023 / B / PDF p.8 / printed p.5, 附录B（资料性）表 B.1` |
| `quote / quote_sha256` | `分蘖及圆秆拔节期每百丛有 50 个束尖，穗期平均幼虫过 10 000 头` / `c0b0a272…` |
| `conflict_group / review_status / threshold_usable` | `CG_1_RiceLeafRoller / needs_review / 0` |

## 2. 逐项条件核验

| 激活条件 | 状态 | 依据 / 阻塞 |
|---|---|---|
| 原文事实与比较符 | **满足** | 「过」是明确用字，`comparator_normalized='>'` 已确认；数值 10000 明确；`quote_sha256` 可回溯 |
| 虫种/作物/生育期语义 | **满足（A 层）** | 稻纵卷叶螟 `exact`、crop `rice`、穗期在映射表 v1.1 为 `panicle_stage`（exact） |
| 单位来源 | **未满足** | D21 裁定 A 只把 `头/亩` 作为审计层 `external_evidence_inferred` 候选；`unit_raw=头` 不变，DB `unit=NULL`、`unit_status=unconfirmed`，不认定为 S1 原文明确记载 |
| 调查方法 | **未满足** | `survey_method=unconfirmed`；外部旁证给出「亩平」这一计量口径，但 S1 未定义「每 667 m² 平均幼虫量」的取样/计数规程，无法作为已定义的 survey_method |
| 机器层 metric 代码 | **未满足** | 当前 `metric='larvae_count_unit_unconfirmed'` 是占位语义；若采纳候选单位，需先确定受控代码（如 `larvae_per_mu`）并验证与 B 层词表一致 |
| Schema CHECK 约束 | **未满足（硬阻塞）** | `schema_v2.sql` 的 `threshold_usable=1` 强制 `review_status='approved' AND comparator_normalized IS NOT NULL AND value_low IS NOT NULL AND unit_status='explicit' AND (unit_status='explicit')=(unit IS NOT NULL)`。按 D21 不得把 `external_evidence_inferred` 冒充 `explicit`，故**现行 schema 下不可能合法激活 T10** |
| 来源与审核状态 | **未满足** | `review_status='needs_review'`；S1 附录 B 为资料性附录，其作为自动判定阈值来源的适用性尚未单独审核批准 |
| 机器层代码迁移 | **未满足** | DB 中 `growth_stage='穗期'`、`region` 为中文长文本；映射表 v1.1 已批准但尚未迁移代码列（D15/D16/D17 明确暂缓 Schema v2.1） |
| 同组阈值隔离 | **需注意** | `conflict_group=CG_1_RiceLeafRoller` 同时含 T09（束尖/百丛）与 T10（幼虫/亩）；案例与检索必须显式绑定 `threshold_id`（D9），不得按 `pest_id=1` 混用 |

## 3. 结论

**T10 不满足激活条件。** 单位候选 `头/亩` 获得外部旁证支持，只解决了「单位方向」这一项；调查方法、机器层 metric 代码、审核状态、来源适用性以及 Schema 硬约束均未满足。按 D21 的三条限制：不修改 SQLite、不因单位候选得到支持就批准或激活 T10、将来入库前须先设计区分 `explicit` 与 `external_evidence_inferred` 的状态表达并单独审核来源适用性。

## 4. 若后续决定入库：状态表达设计草案（未实施）

见 `corpus/schema_v2.1_status_proposal.md`（仅草案，不改 schema_v2.sql、不改 DB）。核心建议是**不改写 `explicit` 的含义**，新增独立的证据类型列与审核列，使外部证据推定在 schema 层可被区分、可被单独审核，而不是放宽 `explicit` 约束。

## 5. 对案例冻结的影响

当前 12 条阈值中 `threshold_usable=1` 的行数为 **0**。在阈值语义未被逐条批准前，任何涉及「阈值判定」的正向推荐案例都缺少可引用的正式阈值；案例设计阶段必须先明确这一事实（见 stage-gate 记录 `corpus/STAGE_B_CLOSURE.md`）。
