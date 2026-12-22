# T10 人工裁定包（S1-T10，2026-12-22）

- 当前状态：**`human_adjudicated_A_candidate_unit_recorded_not_activated`**（2026-12-22 王文杰裁定 A）
- 对象：S1-T10 / thresholds.threshold_id=10（稻纵卷叶螟，穗期，数值 10000）
- 数据库：**未修改**（`qam7_corpus.sqlite` SHA256 `97bf547e…`；该行 `unit_raw=头`、`unit=NULL`、`unit_status=unconfirmed`、`comparator_normalized=>`、`review_status=needs_review`、`threshold_usable=0`）
- 依据文件：`S1_threshold_semantic_audit.{md,csv}`、`T10_T11_external_evidence_search.md`

## 1. 原文事实（S1 NY/T 4298—2023，附录 B 表 B.1，PDF p.8 / 印刷 p.5）

> 分蘖及圆秆拔节期每百丛有 50 个束尖，穗期平均幼虫过 10 000 头

| 字段 | 原文事实 |
|---|---|
| 害虫 | 稻纵卷叶螟（Pest24 类 1，target_code rice_leaf_roller） |
| 生育期 | 穗期 |
| 数值 | 10 000 |
| 比较词 | 「过」→ `>`（显式） |
| 原始单位 | 仅「头」 |
| 规范化单位 | NULL（`unit_status=unconfirmed`） |
| 上下文 | 前句「每百丛有 50 个束尖」属于另一指标（束尖数）；本句未重复「每百丛」 |
| 标准自身 | 附录 B 为**资料性**附录；全文 9 页无调查方法/单位定义/脚注 |

## 2. 外部旁证（检索 2026-12-22；详见 `T10_T11_external_evidence_search.md`）

| 来源（发布主体） | 平行表述 | 单位 |
|---|---|---|
| 遵义市农业农村局（2015） | 分蘖及圆杆拔节期每百丛有50个束尖，穗期**亩平均**有幼虫10000条以上 | 亩平均 |
| 湖南省植保植检站 2024 防控技术方案 | …或**穗期亩平**有幼虫10000头以上 | 亩平 |
| 湖南《水稻病虫害绿色防控技术规程》表1 | 分蘖及圆秆拔节期每百丛有50个束尖，**穗期亩平幼虫过10000条** | 亩平（句式最接近） |
| 娄底市 2022 重点任务及技术措施 | …**穗期亩平**有幼虫10000条以上 | 亩平 |
| 茂名市 2024 晚稻“两迁”害虫防治意见 | 稻纵卷叶螟**10000头/亩**以上 | 头/亩 |
| 农机新闻网转《中国农作物病虫害》（非官方，旁证） | 穗期**每667m²**平均有幼虫10000头以上 | 每667 m²（=1亩） |

**评估边界**：
- 外部证据强烈支持两点：(1) 10 000 头 **不是**「每百丛」；(2) 预期单位候选为 **头/亩**。
- 但这是其他年份/地区的植保技术文件或地方规程，不是对 NY/T 4298—2023 的直接释义/官方勘误；属于 **external corroboration**，不是 S1 原文事实。

## 3. 需要你裁定的事项（三选一）

- **A. 接受外部旁证作为 T10 单位解释**
  - 审计记录中新增候选标准化单位 `头/亩`，保留原始单位 `头` 与外部证据来源；
  - 不覆盖原文、不改写 S1 quote；
  - 若同时希望改数据库，需单独确认改法（`unit=头/亩`；`unit_status` 现仅 explicit/inferred/unconfirmed，可能需新增 `external_evidence` 状态或先只改审计记录并保留 DB 不变）；**单位解决不等于可用**，`review_status` 仍 needs_review、`threshold_usable` 仍 0，需另行走激活评估。
- **B. 不接受外部旁证（仅以 S1 原文为准）**
  - 维持 `unit=NULL`、`unit_status=unconfirmed`、`threshold_usable=0`；
  - 若无新的 S1 官方释义/编制说明，T10 永久不可用。
- **C. 暂缓**：保持 `external_evidence_found / pending_human_adjudication`，不改任何记录。

## 4. 即使接受单位，T10 激活仍需单独满足的条件（避免“合理解释=可用”）

| 激活条件 | 现状 |
|---|---|
| `review_status=approved` | 仍 `needs_review`（需人工批准） |
| `comparator_normalized` 显式且在词表 | `>` 已确认 |
| `value_low` 非空 | 10000，满足 |
| `unit_status=explicit` 且 `unit` 非空 | 若接受外部证据需记录证据采纳并确定状态映射，未满足 |
| 指标口径明确（幼虫量，非束尖）、适用条件 | 穗期/稻纵卷叶螟明确；S1 为资料性附录且目标“防治指标”未写“防治”动作词，仍需审核确认 |
| 不与 S4 背景阈值混用 | S4 阈值仍只作背景；不因 T10 修订而启用 S4 |

## 5. 人工裁定（已完成，2026-12-22）

- 裁定：**A——接受外部旁证，将 `头/亩` 纳入 T10 的候选标准化单位**。边界：这是有外部证据支持的**推定单位**，不认定为 S1 原文明确记载的单位。
- 记录：`unit_raw=头` 不变；`unit` 暂不写入数据库，审计记录候选值 `头/亩`（`candidate_unit_status=external_evidence_inferred`）；`unit_status` 审计层标外部证据推定、不冒充 `explicit`；`comparator=>` 维持；`review_status=needs_review`；`threshold_usable=0`。
- 采纳理由：① 湖南《水稻病虫害绿色防控技术规程》平行句式最接近且明确「穗期亩平」；② 其他官方/植保技术材料同向旁证；③ 无证据支持「每百丛」。
- 三个限制：不修改 SQLite / 不改现有字段；不因单位候选得到支持就批准 T10 或激活阈值；将来若入库，先设计能区分 `explicit` 与 `external_evidence_inferred` 的状态表达并单独审核来源适用性。
- 最终审计结论：**外部证据支持将「头/亩」作为候选标准化单位，但 S1 原文未明确记载该单位，故保留原始单位「头」，候选单位仅用于审计记录，不据此激活阈值。**
- 签字：王文杰　日期：2026-12-22
