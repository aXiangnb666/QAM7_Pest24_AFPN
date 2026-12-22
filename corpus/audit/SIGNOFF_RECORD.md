# 产品字段抽样与映射表人工签字记录（2026-12-22）

## 1. 产品字段 60 条抽样（v2）

- 签字人：王文杰；日期：2026-12-22；对象：`products_sample60_human_signoff_sheet_v2.csv`（60 行、73 条用途行，corpus v0.1 rev extract13）。
- 签字方式：审阅 v2 签字表及 AI 辅助核验说明（`products_sample60_audit_report.md`、`second_read_qwen_report.md`、`SIGNOFF_GUIDE.md`）；重点确认 sample 43/48/53 与 extract13 修订后的 39/47/55/59；其余行认可 AI 辅助核验结果。**不是逐行人工重算，不把 AI 结果声称为人工 GT 之外的独立标注。**
- 重点意见：
  - sample 43（PD85121-27）：标签原文空白（“安全间隔期 天/每季最多使用 次”），库中 PHI/max_uses 为空、`parse_failed` 正确；3 条用途行均无异常。
  - sample 48（PD20084969）：**维持 `not_mentioned`**（“视虫情可用药1-2次”不视为每季最多使用次数）。
  - sample 53（PD85157-2）：**维持 `not_mentioned`**（其他作物的安全间隔期不迁移至水稻）。
  - 修订后的 39（14/2）、47（PHI 30）、55（PHI 14）、59（PHI 30）数值认可。
  - sample 4 剂量原文 `/` 按原文保留认可。
- 结果：`products_sample60_human_signoff_sheet_v2.csv` 的 6 个人工字段全部 `Y`，`reviewer=王文杰`，`review_date=2026-12-22`；注释见各行 `human_comment`。
- 口径更正：`products_sample60_human_signoff_sheet.csv`（v1）作废（被 Excel 占用且 39/47/55/59 为旧值）。

## 2. 三张映射表（v1.1）

- 签字人：王文杰；日期：2026-12-22；“三张映射表审核通过”。
- `target_mapping_v1.csv`、`method_mapping_v1.csv`、`growth_stage_mapping_v1.csv` 共 42 行，`review_status` 由 `pending_review` 改为 `approved`；`mapping_version` 保持 `v1.1`。
- 已确认边界：大螟 `target_code=sesamia_inferens` 且 Pest24 `Meadow borer` 单独保留；`喷雾、泼浇`/`撒滴`/`洒滴` 维持 `ambiguous`；`兑水喷雾` 独立 `water_diluted_spray`、`超低容量喷雾` 独立 `ultra_low_volume_spray`；两个复合生育期拆分，T12 为 `non_threshold_context` 不进有效阈值检索。

## 3. 后续约束

- 仍不进入 Schema v2.1；不改数据库；corpus v1.0 未冻结。
- 阈值语义待办（阻塞案例冻结）：T10 单位未确认、T11 区间触发语义、T06–T09 无显式比较词；S1 阈值仍全部 `threshold_usable=0`。
