# 60 条产品字段：本地 Qwen 第二遍独立重读 vs 规则抽取/数据库

- 模型：`qwen2.5-7b-instruct-local:latest`（Ollama，temperature 0，离线）
- 输入：只给原始核准标签的 `使用技术要求 / 注意事项 / 产品性能 / 储存和运输方法` 原文 + 产品名 + 水稻登记靶标；未提供数据库值、未提供规则抽取中间结果、未提供本审计表 AI 判定。
- 输出：`second_read_qwen.jsonl`（原始回答）；对照表 `second_read_qwen_compare.csv`。
- 性质：这是**第二个 AI 的独立复核**，用于发现转录偏差/规则盲点，仍然不是人工 GT，不能标为 human verified。

样本数：60；模型成功解析 JSON：60/60

### 安全间隔期 PHI

| 分类 | 条数 |
|---|---:|
| agree_value | 32 |
| agree_multi | 7 |
| agree_range | 2 |
| agree_absent | 6 |
| disagree_value | 2 |
| model_finds_value_db_not_mentioned | 8 |
| db_parse_failed | 1 |
| agree_valueset_status_diff(ambiguous->range) | 2 |

| sample | reg_no | 产品 | DB phi | 模型读数 | 分类 | 模型依据 |
|---|---|---|---|---|---|---|
| 28 | PD20091704 | 毒死蜱 | ok / 7 | ok / 24 | disagree_value | 施药后应设立警示标志，人畜在施药24小时后方可进入施药地点。 |
| 43 | PD85121-27 | 乐果 | parse_failed | ok / 21 | db_parse_failed | 在水稻上的安全间隔期为   天，每季最多使用   次； |
| 44 | PD20091220 | 甲氨基阿维菌素苯甲酸盐 | not_mentioned | ok / 3 | model_finds_value_db_not_mentioned | 本品在十字花科甘蓝上使用的安全间隔期为3天，每季最多使用2次。 |
| 45 | PD20212851 | 球孢白僵菌 | not_mentioned | ok / 21 | model_finds_value_db_not_mentioned |  |
| 46 | PD20091232 | 苏云金杆菌 | not_mentioned | ok / 21 | model_finds_value_db_not_mentioned |  |
| 47 | PD20085578 | 毒死蜱 | ok / 30 | ok / 2 | disagree_value |  |
| 48 | PD20084969 | 苏云金杆菌 | not_mentioned | ok / 5 | model_finds_value_db_not_mentioned | 防治水稻二化螟：于卵孵化盛期至低龄幼虫高峰期施药，视虫情可用药1-2次，间隔期5-10天。 |
| 50 | PD20102021 | 苏云金杆菌 | not_mentioned | ok / 21 | model_finds_value_db_not_mentioned | 防治稻纵卷叶螟与烟青虫在卵孵化盛期 |
| 51 | PD20152342 | 苏云金杆菌 | not_mentioned | ok / 21 | model_finds_value_db_not_mentioned | 施药后的田水不得直接排入水体，作物花期、蚕室和桑园附近禁用。 |
| 53 | PD85157-2 | 辛硫磷 | not_mentioned | ok / 5 | model_finds_value_db_not_mentioned |  |
| 57 | PD20098009 | 异丙威 | not_mentioned | ok / 3 | model_finds_value_db_not_mentioned | 田间灌3-4厘米浅水层保持2-3天 |

### 每季最多使用次数 max_uses

| 分类 | 条数 |
|---|---:|
| agree_value | 45 |
| agree_range | 2 |
| model_finds_value_db_not_mentioned | 12 |
| db_parse_failed | 1 |

| sample | reg_no | 产品 | DB max_uses | 模型读数 | 分类 | 模型依据 |
|---|---|---|---|---|---|---|
| 43 | PD85121-27 | 乐果 | parse_failed | ok / 2 | db_parse_failed | 在水稻上的安全间隔期为   天，每季最多使用   次； |
| 44 | PD20091220 | 甲氨基阿维菌素苯甲酸盐 | not_mentioned | ok / 2 | model_finds_value_db_not_mentioned | 本品在十字花科甘蓝上使用的安全间隔期为3天，每季最多使用2次。 |
| 45 | PD20212851 | 球孢白僵菌 | not_mentioned | ok / 1 | model_finds_value_db_not_mentioned |  |
| 46 | PD20091232 | 苏云金杆菌 | not_mentioned | ok / 2 | model_finds_value_db_not_mentioned |  |
| 48 | PD20084969 | 苏云金杆菌 | not_mentioned | ok / 2 | model_finds_value_db_not_mentioned | 视虫情可用药1-2次 |
| 50 | PD20102021 | 苏云金杆菌 | not_mentioned | ok / 2 | model_finds_value_db_not_mentioned | 每季作物 |
| 51 | PD20152342 | 苏云金杆菌 | not_mentioned | ok / 2 | model_finds_value_db_not_mentioned | 建议与其他作用机制不同的杀虫剂轮换使用。 |
| 52 | PD20093338 | 苏云金杆菌 | not_mentioned | ok / 2 | model_finds_value_db_not_mentioned |  |
| 53 | PD85157-2 | 辛硫磷 | not_mentioned | ok / 1 | model_finds_value_db_not_mentioned |  |
| 54 | PD20230521 | 氯虫苯甲酰胺 | not_mentioned | ok / 1 | model_finds_value_db_not_mentioned |  |
| 56 | PD20085347 | 苏云金杆菌 | not_mentioned | ok / 1 | model_finds_value_db_not_mentioned |  |
| 58 | PD20081972 | 苏云金杆菌 | not_mentioned | ok / 1 | model_finds_value_db_not_mentioned |  |
| 60 | PD90106-20 | 苏云金杆菌 | not_mentioned | ok / 1 | model_finds_value_db_not_mentioned |  |

### 引文可回查性

- PHI 引文能在标签原文逐字找到：42/60；max_uses 引文能在标签原文逐字找到：40/60。
- 找不到引文的行通常是模型改写了原句（引用规整化），需把它当作模型表述而非原文证据。

### 需要人工重点看的分歧（数值冲突或 DB 未提及而模型读出）

| sample | reg_no | 产品 | 字段 | DB | 模型 | 分类 |
|---|---|---|---|---|---|---|
| 28 | PD20091704 | 毒死蜱 | PHI | ok/7（） | ok/24 | disagree_value |
| 44 | PD20091220 | 甲氨基阿维菌素苯甲酸盐 | PHI | not_mentioned/（） | ok/3 | model_finds_value_db_not_mentioned |
| 44 | PD20091220 | 甲氨基阿维菌素苯甲酸盐 | max_uses | not_mentioned/（） | ok/2 | model_finds_value_db_not_mentioned |
| 45 | PD20212851 | 球孢白僵菌 | PHI | not_mentioned/（） | ok/21 | model_finds_value_db_not_mentioned |
| 45 | PD20212851 | 球孢白僵菌 | max_uses | not_mentioned/（） | ok/1 | model_finds_value_db_not_mentioned |
| 46 | PD20091232 | 苏云金杆菌 | PHI | not_mentioned/（） | ok/21 | model_finds_value_db_not_mentioned |
| 46 | PD20091232 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/2 | model_finds_value_db_not_mentioned |
| 47 | PD20085578 | 毒死蜱 | PHI | ok/30（） | ok/2 | disagree_value |
| 48 | PD20084969 | 苏云金杆菌 | PHI | not_mentioned/（） | ok/5 | model_finds_value_db_not_mentioned |
| 48 | PD20084969 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/2 | model_finds_value_db_not_mentioned |
| 50 | PD20102021 | 苏云金杆菌 | PHI | not_mentioned/（） | ok/21 | model_finds_value_db_not_mentioned |
| 50 | PD20102021 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/2 | model_finds_value_db_not_mentioned |
| 51 | PD20152342 | 苏云金杆菌 | PHI | not_mentioned/（） | ok/21 | model_finds_value_db_not_mentioned |
| 51 | PD20152342 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/2 | model_finds_value_db_not_mentioned |
| 52 | PD20093338 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/2 | model_finds_value_db_not_mentioned |
| 53 | PD85157-2 | 辛硫磷 | PHI | not_mentioned/（） | ok/5 | model_finds_value_db_not_mentioned |
| 53 | PD85157-2 | 辛硫磷 | max_uses | not_mentioned/（） | ok/1 | model_finds_value_db_not_mentioned |
| 54 | PD20230521 | 氯虫苯甲酰胺 | max_uses | not_mentioned/（） | ok/1 | model_finds_value_db_not_mentioned |
| 56 | PD20085347 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/1 | model_finds_value_db_not_mentioned |
| 57 | PD20098009 | 异丙威 | PHI | not_mentioned/（） | ok/3 | model_finds_value_db_not_mentioned |
| 58 | PD20081972 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/1 | model_finds_value_db_not_mentioned |
| 60 | PD90106-20 | 苏云金杆菌 | max_uses | not_mentioned/（） | ok/1 | model_finds_value_db_not_mentioned |
