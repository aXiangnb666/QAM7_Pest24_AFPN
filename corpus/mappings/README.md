# 映射表 v1.0（受控词表，CSV 层；不改数据库）

日期：2026-12-22；版本 `mapping_version=v1.0`；所有行 `review_status=pending_review`（待人工审核）。

| 文件 | 行数 | 内容 |
|---|---:|---|
| `target_mapping_v1.csv` | 18 | 农业靶标 raw（S3 `product_uses.target_raw`）→ `target_code`；同时保留检测类别 `detect_class` 及 `detect_class_status` |
| `method_mapping_v1.csv` | 18 | 施用方法 raw（S3 `product_uses.method_raw`）→ `method_code` |
| `growth_stage_mapping_v1.csv` | 6 | S1 阈值表生育期 raw（`thresholds.growth_stage`）→ `growth_stage_code` |
| `mapping_validation_report.md` | — | 校验结果（29/29 PASS）与代码→原文对照表 |

## 词表规则

- **代码是受控标识符，不是英文翻译**；同一个 raw 永远只有一个代码，原始中文值永远保留在 `raw_value / method_raw / stage_raw`。
- `mapping_status`：
  - target：`exact | group | ambiguous | unmapped`
  - method：`exact | synonym | ambiguous | unmapped`
  - stage：`exact | composite | ambiguous | unmapped`
- 只有 `exact / synonym / group / composite` 有非空代码；`ambiguous` 与 `unmapped` 的代码必须为空（不强行映射）。
- **group 不展开**：`稻飞虱 → rice_planthopper_group` 只表示群体靶标，不自动匹配 `brown_planthopper`（褐飞虱）、`small_brown_planthopper`（灰飞虱）等具体种；后两者按具体种登记用途严格匹配。
- **检测类别与农业靶标分离**：`detect_class=0` 同时覆盖 `rice_planthopper_group`、`brown_planthopper`、`small_brown_planthopper` 和 `飞虱`（ambiguous，无代码）→ 检测类别不能作为农业登记靶标的 JOIN 键。
- **方法同义词**：`喷雾法 / 啧雾（原文错字） / /喷雾（前缀残留） / 兑水喷雾` 归 `spray`；`撒施（苗床）` 归 `broadcast`（苗床限定仍在 raw）。复合方法（`喷雾、泼浇`、`喷雾,泼浇`）与无法唯一判定的 `撒滴/洒滴` 保持 `ambiguous`、代码为空。
- **复合生育期**：`分蘖及圆秆拔节期` 与 `分蘖-拔节期` 暂共用 `tillering_to_jointing_stage`（`composite`），后者为 S1-T12 大螟 listing_only 行（无数值）；两者是否等价需人工审核确认，不自动与单阶段合并。

## 已通过的三类测试（`validate_mappings.py`）

1. **可逆追溯**：18/18/6 条 raw 全覆盖；每个非空代码至少对应一个 raw；代码不跨状态混用；逐代码→raw→行数见校验报告。
2. **歧义不强行消除**：target `ambiguous=2`（飞虱 342 行、螟虫 19 行）与 `unmapped=9`（146 行）、method `ambiguous=4`（11 行）全部代码为空；`unmapped` 目标不带 `detect_class`。
3. **查询隔离**：`rice_planthopper_group` 仅 1166 条（仅 raw 稻飞虱），与 7 个具体种用途行（1448 条）交集 0；`detect_class=0` 跨多个 target_code 且含 NULL。

## 待人工审核（不阻塞映射表草案使用）

- `target_mapping` 具体种学名/英文名（尤其 `pink_stem_borer` 对应 Pest24 类 5 官方标签 "Meadow borer"）、未映射 9 类是否维持 unmapped；
- `method_mapping` 的 `撒滴/洒滴`、`喷雾、泼浇` 是否需要拆分或在原始数据侧清洗；
- `growth_stage_mapping` 两个复合期共码是否合理；
- 审核通过后再把 `review_status` 改为 `approved`，并决定是否进入 Schema v2.1（新增代码列）。**当前未改任何数据库结构或数据。**
