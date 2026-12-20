# Corpus v0.1 验收记录（2026-12-20）

**结论（原文口径）**：`Corpus v0.1 technical build validation: PASS. Product-field sample audit: AI-assisted review completed, pending human sign-off. Not frozen as corpus_v1.0.`

| 验收项 | 结论 | 说明 |
|---|---|---|
| S2 来源等级 | 通过 | 江苏趋势转载页维持 C（原件未取得）；江阴官方原件 A，`region=Jiangyin` 限制正确 |
| Schema v2 | 通过 | `thresholds.unit` 可空 + CHECK（explicit ⇔ 非空）符合 T10 要求；v1→v2 迁移测试通过 |
| SQLite 完整性 | 通过 | `integrity_check=ok`、`foreign_key_check=0`、迁移测试通过 |
| 阈值安全闸门 | 通过 | 12 条 S1 候选全部 `review_status=needs_review`、`threshold_usable=0` |
| S4 阈值隔离 | 通过 | 11 条阈值候选只在提取文件；DB `thresholds` 无 S4 行，仅 40 条 passages |
| 两层靶标映射 | 通过 | `螟虫` 19 行 ambiguous；`group` 仅 `稻飞虱`，不扩张到具体种 |
| 产品去重 | 通过 | 3124→3121；manifest 记录规则、保留行/被删行、源文件 SHA256（见 `manifest.json` → `product_uses.dedup`） |
| 产品字段抽样 | **待人工签字** | AI 对照原始页核验完成；**不是人工 GT，不是最终字段准确率** |
| 正式语料冻结 | 未冻结 | 不标记为 `corpus_v1.0`；不生成 50 案例；不启动三智能体 |

## 版本概念（三个独立版本）

| 版本 | 含义 | 当前状态 |
|---|---|---|
| `schema_v2` | 数据库结构版本 | 通过，已冻结用于 v0.1 构建 |
| `corpus_v0.1` | 已构建、通过技术校验的语料快照 | 已构建（sha256 见 manifest） |
| `corpus_v1.0` | 完成必要人工审核 + 阈值语义裁定后的正式实验语料 | 未冻结，前置条件未满足 |

## 保留的四个风险与落实位置

1. **抽样“0 个复核后错值”不等于准确率 100%**：区分三层证据：自动抽取结果 → AI 辅助页面核对（57/60、53/60 为自动核验通过数）→ 人工最终签字（未完成）。人工签字表：`corpus/audit/products_sample60_human_signoff_sheet.csv`。重点复核：不同作物/季节 PHI、储存期/收获期语境、最大使用次数周期（每季/每年/其他）、多适用条件是否被错误合并。
2. **`resistance` 为空 ⇒ G2 必须输出 `unknown`**：不得转成 `not_resistant` 或 `not_reported`；无记录不等于无抗性；在 Validator 中 G2=unknown 时不得以“无抗性”为由允许推荐具体农药产品。
3. **S4 化学背景段落必须与行动建议隔离**：`passages.role` 区分 `nonchemical / background / chemical_background / resistance_background`；`chemical_background`（20 条）只能解释政策/策略背景，不得充当正式阈值、产品登记依据或施药剂量依据；Retriever 查询须按 role 过滤。
4. **去重可追溯**：manifest `product_uses.dedup` 记录规则（完整字段全部相同才去重）、保留记录（csv_line/use_id/row）、被排除记录（含 duplicate_of）、源文件 `product_uses_v2_preview.csv` 及 SHA256 `fa6befdf…`。

## 未完成（阶段 B/C，暂不启动）

- 阶段 B：T10 单位证据；T11 区间触发语义；T06–T09 比较符依据；复核 T01–T05 生育期/品种/物候条件完整性。
- 阶段 C：50 案例设计（显式绑定 `threshold_id`、拒答案例覆盖单位不匹配/阈值未审核/证据不足）、冻结 `cases_v1.json`、再开发三智能体。
