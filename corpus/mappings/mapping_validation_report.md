# 三张映射表校验报告（v1.0，2026-12-22）

- 数据源：`corpus\qam7_corpus.sqlite`（corpus v0.1 rev extract13）
- 校验脚本：`code/corpus_build/validate_mappings.py`；本阶段**不修改数据库**，仅在 CSV 层验证。
- 复核状态：所有映射行 `review_status=pending_review`（待人工审核）。

## 测试结果

| 检查 | 结果 | 说明 |
|---|---|---|
| target: raw values unique | PASS | rows=18 |
| target: mapping_version/review_status/evidence_source non-empty | PASS | versions=['v1.0'], review=['pending_review'] |
| method: raw values unique | PASS | rows=18 |
| method: mapping_version/review_status/evidence_source non-empty | PASS | versions=['v1.0'], review=['pending_review'] |
| stage: raw values unique | PASS | rows=6 |
| stage: mapping_version/review_status/evidence_source non-empty | PASS | versions=['v1.0'], review=['pending_review'] |
| T1 target completeness | PASS | mapping=18 db=18 missing=[] extra=[] |
| T1 method completeness | PASS | mapping=18 db=18 missing=[] extra=[] |
| T1 stage completeness | PASS | mapping=6 db=6 missing=[] extra=[] |
| T1 target counts sum | PASS | rows=3121 |
| T1 method counts sum | PASS | rows=3121 |
| T1 stage counts sum | PASS | rows=12 |
| T2 target every code has raw | PASS | codes=7 |
| T2 method every code has raw | PASS | codes=9 |
| T2 stage every code has raw | PASS | codes=5 |
| T2 target code not shared across statuses | PASS | each target_code has one status |
| T3 target code/status consistency | PASS |  |
| T3 method code/status consistency | PASS |  |
| T3 stage code/status consistency | PASS |  |
| T3 ambiguous/unmapped targets have NULL code | PASS | ambiguous=2 unmapped=9 |
| T3 ambiguous methods have NULL code | PASS | ambiguous=4 |
| T3 unmapped rows have no detect_class | PASS |  |
| T4 group code only on group rows | PASS | group_codes=['rice_planthopper_group'] |
| T4 group use rows never match species-specific codes | PASS | group_uses=1166 species_uses=1448 overlap=0 |
| T4 raw↔code isolation for planthoppers | PASS |  |
| T4 detect_class 0 maps to multiple target codes (+ambiguous NULL) | PASS | class0 target_codes=['', 'brown_planthopper', 'rice_planthopper_group', 'small_brown_planthopper'] |
| T5 every method code has an exact anchor | PASS | codes={'spray': ['exact', 'synonym'], 'dusting': ['exact'], 'broadcast': ['exact', 'synonym'], 'seed_dressing': ['exact'], 'ultra_low_volume_spray': ['exact'], 'seed_coating': ['exact'], 'foliar_spray': ['exact'], 'seed_soaking': ['exact'], 'toxic_soil_method': ['exact']} |
| T5 stage codes anchored by exact or composite | PASS | codes={'seedling_nursery_stage': ['exact'], 'panicle_stage': ['exact'], 'peak_tillering_stage': ['exact'], 'tillering_stage': ['exact'], 'tillering_to_jointing_stage': ['composite']} |
| T5 stage composite explained in notes | PASS |  |

**总判定：PASS**（29/29）

## 可逆追溯：代码 → 原始值

### target_mapping_v1

| target_code | raw_value | status | rows |
|---|---|---|---:|
| rice_planthopper_group | 稻飞虱 | group | 1166 |
| rice_leaf_roller | 稻纵卷叶螟 | exact | 831 |
| striped_stem_borer | 二化螟 | exact | 493 |
| yellow_stem_borer | 三化螟 | exact | 116 |
| brown_planthopper | 褐飞虱 | exact | 4 |
| pink_stem_borer | 大螟 | exact | 3 |
| small_brown_planthopper | 灰飞虱 | exact | 1 |

未映射（NULL）：飞虱（ambiguous，342）、叶蝉（unmapped，102）、螟虫（ambiguous，19）、蓟马（unmapped，14）、稻水象甲（unmapped，11）、稻苞虫（unmapped，8）、稻瘿蚊（unmapped，6）、潜叶蝇（unmapped，2）、稻蓟马（unmapped，1）、稻黏虫（unmapped，1）、象甲（unmapped，1）

### method_mapping_v1

| method_code | raw_values | rows |
|---|---|---:|
| spray | 喷雾(exact)、兑水喷雾(synonym)、喷雾法(synonym)、啧雾(synonym)、/喷雾(synonym) | 3033 |
| dusting | 喷粉(exact) | 30 |
| broadcast | 撒施(exact)、撒施（苗床）(synonym) | 17 |
| seed_dressing | 拌种(exact) | 11 |
| ultra_low_volume_spray | 超低容量喷雾(exact) | 7 |
| seed_coating | 种子包衣(exact) | 7 |
| foliar_spray | 茎叶喷雾(exact) | 3 |
| seed_soaking | 浸种(exact) | 1 |
| toxic_soil_method | 毒土法(exact) | 1 |

未映射（NULL）：喷雾、泼浇（ambiguous，4）、撒滴（ambiguous，3）、洒滴（ambiguous，2）、喷雾,泼浇（ambiguous，2）

### growth_stage_mapping_v1

| growth_stage_code | raw_values | rows |
|---|---|---:|
| seedling_nursery_stage | 育秧期(exact) | 4 |
| panicle_stage | 穗期(exact) | 4 |
| peak_tillering_stage | 分蘖盛期(exact) | 1 |
| tillering_stage | 分蘖期(exact) | 1 |
| tillering_to_jointing_stage | 分蘖及圆秆拔节期(composite)、分蘖-拔节期(composite) | 2 |

### 查询隔离验证（SQL 层计数）

- `target_code='rice_planthopper_group'` → 1166 条用途行 / 1165 个产品；仅来自 raw `稻飞虱`。
- `target_code='brown_planthopper'` → 4 条用途行；仅来自 raw `褐飞虱`；与 group 用途行交集 0。
- `detect_class=0` 覆盖的 target_code：['', 'brown_planthopper', 'rice_planthopper_group', 'small_brown_planthopper']；其中包含 NULL（`飞虱` ambiguous）→ detect_class 不能作为农业靶标 JOIN 键。

## 说明

- 本阶段不新增数据库列、不改 Schema v2.1；映射表在 CSV 层使用，待人工审核通过后再决定是否迁移。
- `pending_review` 全部保留；`ambiguous` / `unmapped` 的 raw 不参与具体虫种查询和推荐。
- `mapping_status` 词表：target=`exact|group|ambiguous|unmapped`；method=`exact|synonym|ambiguous|unmapped`；stage=`exact|composite|ambiguous|unmapped`。
