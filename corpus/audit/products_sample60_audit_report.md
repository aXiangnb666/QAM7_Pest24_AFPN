# 产品字段 60 条分层抽样核验报告（Corpus v0.1，rev. 2026-12-22）

日期：2026-12-22（rev）；初版 2026-12-20；核验对象：`corpus/qam7_corpus.sqlite`（Corpus v0.1，经 extract13 重建）；核验人：**WorkBuddy（AI 对照归档原始页面）**，不是人工 GT；逐行证据见 `products_sample60.csv`、`products_sample60_uses.csv`；人工签字表 **`products_sample60_human_signoff_sheet_v2.csv`**（v1 在 Excel 中打开被占用；v2 已按重建后的库值刷新 39/47/55/59 四行，**已签字（王文杰 2026-12-22，见 `SIGNOFF_RECORD.md`）**）。

**结论口径（重要）**：`Corpus v0.1 technical build validation: PASS (revalidated after extract13). Product-field sample audit: AI-assisted review completed and human sign-off recorded 2026-12-22 (sample 48/53 ruled not_mentioned). Not frozen as corpus_v1.0.` 本报告的 59/60、59/60 是**自动核验通过数**（AI 对照原始页面 + 规则复核），**不是最终字段准确率**；三层证据（自动抽取 → AI 辅助页面核对 → 人工最终签字）均已完成（人工签字 2026-12-22，认可 AI 辅助核验并记录 sample 48/53 裁定）。**不得把"AI 复核后 0 个错值"表述为 100% 准确。**

## 1. 抽样

- 固定 60 个产品（`sample60_fixed_regs.csv`，保持 2026-12-20 初版样本不变，使签字表与第二读结果可比）：原按 `phi_status` 分层 ok 30、ambiguous 10、range 2、parse_failed 1、not_mentioned 17；共 73 条水稻用途行。
- 原始证据：从 `S3_ICAMA_raw_html.tar.gz` 独立提取 detail/tag 页面，用与抽取器不同的正则重扫，不引用抽取器中间值。

## 2. 字段级结果（extract13 重建后）

| 字段 | 核验单位 | 样本量 | 自动核验通过数（AI） | 复核后错值 | 数据缺口 | 说明（非最终准确率） |
|---|---|---:|---:|---:|---:|---|
| PHI（安全间隔期） | 产品 | 60 | 59/60 (98.3%) | **0** | — | 唯一 flagged 为 PD85121-27：标签原文空白"为 天"，DB `parse_failed` 正确 |
| 最大使用次数 | 产品 | 60 | 59/60 (98.3%) | **0** | — | 唯一 flagged 同上；另有 PD85157-2"其他作物…"歧义按保守 `not_mentioned`（见 `second_read_qwen_report.md` §4） |
| 剂量 | 水稻用途行 | 73 | 72/73 (98.6%) | **0** | 1（登记页原文 `/`） | 有数值的 72 行全部与原始详情页一致、数值+单位完整；全库 `dose_raw='/'` 41/3121 原样保留 |
| 靶标 | 水稻用途行 | 73 | 73/73 (100%) | 0 | — | `target_raw` 均逐字来自原始标签；两层映射状态一致 |
| 有效成分 | 产品 | 60 | 60/60 (100%) | 0 | — | 原始详情页有效成分行均为 1 行；`single_ingredient_only` 成立 |
| 登记状态 | 产品 | 60 | 60/60 (100%) | 0 | — | `valid_until` 与原始详情页一致，`valid_at_access/expired_at_access` 正确 |

**口径说明**：初版（extract12）的 57/60、53/60 作废。extract13 把"安全期、最后1次…收获前 X 天、单字作物名"等规则补齐并保留原文证据后，样本重算如下：PHI 与 max_uses 各 59/60 通过；未通过的 1 条是标签自身缺数字（parse_failed 正确）。人工签字（2026-12-22）确认上述结果。

人工重点复核清单（签字表逐行填写）：不同作物/季节是否有不同 PHI；储存期/收获期等语境是否混淆；最大使用次数对应每季/每年/其他周期；多个适用条件是否被错误合并。

## 3. 抽样发现驱动的规则迭代（不手工改行）

初版核验驱动 `extract7 → extract12`；2026-12-22 的第二遍独立重读（本地 Qwen，60 条）又驱动 `extract12 → extract13`，均**全量 2794 条重算**：

| 迭代 | 规则改动 | 全量覆盖变化 |
|---|---|---|
| v7 | 初版 | PHI ok 2465、amb 45、range 2、not_found 282；max ok 2352、amb 53、range 9、not_found 380 |
| v8–v12 | 映射句/区域双值/全标签段落/早稻晚稻/冒号作物/同句作物词等 | PHI ok 2542、amb 64、range 2、not_mentioned 185、parse_failed 1；max ok 2404、amb 41、range 9、not_mentioned 287、parse_failed 53 |
| **v13**（2026-12-22） | ① 单字作物名（薤等）纳入"其他作物"；② "安全期"作安全间隔期同义；③ "最后1次…/不少于…收获前 X 天" 作 PHI（排除"收获前X天禁止使用"的禁令句）；④ evidence 从原文回填逐字句 | **PHI ok 2556、amb 58、range 2、not_mentioned 177、parse_failed 1；max ok 2407、amb 37、range 9、not_mentioned 288、parse_failed 53** |

v13 值/状态变化的 15 个产品（另 133 个产品仅 evidence 改为原文逐字句）：
- 跨作物串值（7）：PD20151931、PD20142196、PD20101924、PD20140304、PD20132660、PD20093778、PD20142502
- "安全期/安全期间隔期"同义（4）：PD20095151（14 天）、PD20085578（30 天）、PD20110155（7 天）、PD20092293（30 天）
- "最后1次…收获前/采收前 X 天"（4）：PD20060113、PD20060112（30 天）、PD20091187（15 天）、PD20090277（30 天）

已修复的典型错误（初版，均非手工修）：
- **错归**：PD20070604 由 `14;15;35`→`14`；PD20220191 由 `7;28`→`28`；PD20082447 由 `3;5;7;21`→`21`；PD20097897 由 `14;28`→`14`；PD84105-7 黄瓜 3 天不再误归水稻。
- **漏抽**：PD20093265（PHI 写在储存和运输段）30 天；多作物映射句；"在水面上使用"；"安全 间隔期"空格等。
- **歧义化而非猜值**：早稻/晚稻、南方/北方、不同靶标全部保留双值、`phi_days=NULL`。

## 4. 残留错误类型与规则待办

| 错误类型 | 最终样本中数量 | 性质 | 处置 |
|---|---:|---|---|
| `dose_registry_missing_slash` | 1/73（全库 41/3121 条用途行） | 登记详情页剂量栏原文为 `/`（无剂量） | `dose_raw` 原样保留；不得解释为"无限量" |
| `complex_parse_failed` | 1（PD85121-27，标签自身缺数字） | 原文"安全间隔期为天，每季最多使用次" | 保持 `parse_failed`、不可用 |
| `other_crop_generic_statement` | 1（PD85157-2："其他作物安全间隔期为7天…"） | 人工已裁定 | **维持 `not_mentioned`**；不将其他作物的安全间隔期迁移至水稻 |
| `max_use_without_season_word` | 1（PD20084969："视虫情可用药1-2次"） | 有次数区间但未写"每季" | 人工已裁定：**维持 `not_mentioned`** |

`evidence_normalized_not_verbatim`：v13 改为从原文回填 evidence 后，60 条样本中不再出现（初版的 4 个字段实例已消除）。

## 5. 尚未解决的上游事项

- 阈值 T10（单位未确认）、T11（区间触发语义）、T06–T09（无比较符）仍未激活；`thresholds` 全部 `usable=0`。
- 本核验与第二遍 Qwen 重读均为 AI 辅助；人工签字已于 2026-12-22 完成（`SIGNOFF_RECORD.md`），签字意见：sample 48/53 维持 `not_mentioned`，sample 43 空白 parse_failed 正确，39/47/55/59 修订值认可。
- 第二遍重读方法、剩余 24 条分歧裁定见 `second_read_qwen_report.md`、`second_read_qwen_compare.csv`、`second_read_qwen_adjudication.csv`。

文件：`products_sample60.csv`（60 行，含库值、原始句子、判定）、`products_sample60_uses.csv`（73 行）、`products_sample60_human_signoff_sheet_v2.csv`、本报告、`second_read_qwen_*`。
