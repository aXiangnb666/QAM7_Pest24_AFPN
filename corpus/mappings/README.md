# 映射表 v1.1（受控词表，CSV 层；不改数据库）

日期：2026-12-22；版本 `mapping_version=v1.1`（v1.0 的语义边界修订）；所有行 `review_status=approved`（人工签字：王文杰 2026-12-22，见 `corpus/audit/SIGNOFF_RECORD.md`）。

| 文件 | 行数 | 内容 |
|---|---:|---|
| `target_mapping_v1.csv` | 18 | 农业靶标 raw → `target_code`；保留 `detect_class / detect_class_status / pest24_detect_label`（Pest24 原始英文类名）及 `english_name / scientific_name` |
| `method_mapping_v1.csv` | 18 | 施用方法 raw → `method_code`，含 `parent_method_code`（仅分类统计用） |
| `growth_stage_mapping_v1.csv` | 6 | S1 生育期 raw → `growth_stage_code`，含 `usage_scope`（`threshold_context` / `non_threshold_context`）与 `linked_threshold_ids` |
| `mapping_validation_report.md` | — | 校验结果（45/45 PASS：原有 29 项 + v1.1 新增 16 项）与代码→原文对照 |

## v1.1 修订点（对应审核意见）

1. **大螟命名拆开**：`target_code=sesamia_inferens`（稳定物种代码）、`scientific_name=Sesamia inferens`、`english_name=Pink stem borer`；新增 `pest24_detect_label=Meadow borer` 单独保留 Pest24 class 5 原始英文标签；notes 写明依据 EPPO SESAIN / ICAR-NBAIR 等只支持物种名称，**不主张 Meadow borer 是 Pink stem borer 的标准同义词**；该行已随全表于 2026-12-22 人工签字通过。其他有检测类别的行同样补 `pest24_detect_label`。
2. **方法不无条件合并**：`喷雾、泼浇` / `喷雾,泼浇` / `撒滴` / `洒滴` 维持 `ambiguous`、代码与 parent 均为空，不进入精确匹配；`超低容量喷雾` 独立 `ultra_low_volume_spray`；`兑水喷雾` 从 spray 同义改为独立 `water_diluted_spray`（exact）；`茎叶喷雾` 为 `foliar_spray`。三者 `parent_method_code=spray` 仅用于分类统计，正式登记用途精确匹配仍用各自代码。`喷雾法` / `啧雾` / `/喷雾` 仅作 `spray` 的书写变体同义（notes 已说明）。
3. **复合生育期拆分**：`分蘖及圆秆拔节期 → tillering_to_round_stem_jointing_stage`（composite，T09）；`分蘖-拔节期 → tillering_to_jointing_stage`（composite，S1-T12 大螟 listing_only，无数值）。**T12 行 `usage_scope=non_threshold_context`**，从有效阈值生育期映射集合排除；`linked_threshold_ids` 与 thresholds 表逐行核对（有效 11 条数值阈值 vs T12 1 条）。

## 词表规则（不变）

- 代码是稳定的**受控标识符**，不是英文翻译；中文 raw 始终保留。
- `mapping_status`：target=`exact|group|ambiguous|unmapped`；method=`exact|synonym|ambiguous|unmapped`；stage=`exact|composite|ambiguous|unmapped`。`ambiguous/unmapped` 代码必须为空。
- **group 不展开**：`稻飞虱 → rice_planthopper_group` 不匹配 `brown_planthopper`（褐飞虱）/`small_brown_planthopper`（灰飞虱）等具体种。
- **检测类别与农业靶标分离**：`detect_class=0` 覆盖多个 target_code 且含 NULL（`飞虱` ambiguous），不能作农业靶标 JOIN 键。
- 复合及歧义方法不得拆成确定单一方法（如 `喷雾、泼浇` 不得映射为 `spray`）。

## 校验（`validate_mappings.py`）

原有 29 项全部保留（完整性 / 可逆追溯 / 歧义不消除 / 查询隔离 / 锚点），新增：
- T6 大螟物种代码、学名/英文名/Pest24 标签分离与格式；
- T7 复合方法保持 ambiguous、parent 码合法、ULV/兑水/茎叶与普通喷雾不合并；
- T8 两个复合生育期代码拆分、T12 `non_threshold_context`、`linked_threshold_ids` 对齐、有效阈值检索恰好 11 条且 `tillering_to_jointing_stage` 在有效集合中返回 0 条、`tillering_to_round_stem_jointing_stage` 仅返回 T09。

**总判定：PASS（45/45）**，详 `mapping_validation_report.md`。

## 审核状态

- 42 行已全部 `review_status=approved`（王文杰，2026-12-22）。
- 仍未进入 Schema v2.1（不加数据库代码列），数据库保持 corpus v0.1 rev extract13 不变；是否迁移代码列待后续决定。
