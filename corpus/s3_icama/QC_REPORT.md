# S3 归档与抽取质检报告（ICAMA 农药登记，pilot：水稻）

访问日期：2026-12-20；抓取时间 15:06–15:14（北京时间）；执行：WorkBuddy（脚本化抓取，非人工逐条核对）。

## 1. 入口与故障说明

- 旧记录：`www.chinapesticide.org.cn` 返回 502。本次定位：该域 443 直连超时，80 可通；登记查询实际在 `www.icama.cn`（主站数据中心页面的 iframe 指向它），`https://www.icama.cn` 直连正常。与是否开代理无关。
- 三个接口（均在 `https://www.icama.cn/BasicdataSystem/pesticideRegistration/`）：
  - `queryselect.do`（POST 表单，需带全部字段）：列表 7 列（登记证号、农药名称、类别、剂型、总含量、有效期至、持有人）；
  - `viewpd.do?id=<32位id>`：登记证详情 + 有效成分（中英文名、含量）+ 制剂用药量（作物/场所、防治对象、用药量、施用方法）；
  - `tagview.do?pdno=<登记证号>`：核准标签全文（使用范围、使用技术要求、产品性能、注意事项、中毒急救等）。

## 2. 抓取范围（写在前面，避免误解为全量）

| 过滤条件 | 值 |
|---|---|
| 作物/场所 | 水稻（模糊） |
| 防治对象 | 飞虱 / 卷叶螟 / 二化螟 / 三化螟 / 大螟（模糊） |
| 有效期 | 仅有效期内（未勾选“包括已过有效期产品”） |
| 剂型构成 | 仅单剂（勾选“单剂”，排除混剂） |

命中（去重前）：飞虱 1512、卷叶螟 831、二化螟 493、三化螟 116、大螟 3；**去重后 2794 个登记证**。混剂未抓。

## 3. 抓取结果

| 项 | 数量 |
|---|---|
| 登记产品（唯一 reg_no） | 2794 |
| 详情页成功 | 2794（0 失败） |
| 核准标签成功 | 2794（0 失败） |
| 水稻用途行（product_uses_pilot） | 3124（260 个产品列出的水稻靶标 >1 个） |
| 有效成分数 = 1 的产品 | 2794（全部单剂） |
| 标签含多个作物 | 950 |

原始 HTML 快照：`S3_ICAMA_raw_html.tar.gz`（detail/ 2794 + tag/ 2794）；解析后的全部字段：`records_final.jsonl.gz`。

## 4. 标签字段抽取（安全间隔期 PHI / 每季最多使用次数）

规则抽取，无 LLM；按标签编号条目分块，句级归属到水稻（识别 `在X上`、`X安全间隔期`、`防治X` 等线索）；中文数字（“二十一天”）归一为阿拉伯数字。`phi_evidence` / `max_uses_evidence` 保留原句，便于逐条复核。

| 字段 | ok | ambiguous（多值，未定罪） | range（区间） | not_found |
|---|---:|---:|---:|---:|
| `phi_days` | 2465（88.2%） | 45 | 2 | 282 |
| `max_uses` | 2352（84.2%） | 53 | 9 | 380 |

口径：
- 只取“水稻”归属的值；多作物标签中其他作物的值不进 `phi_days`（原句保留在 evidence）。
- `ambiguous` 如速灭威“南方14天、北方25天”；`range` 如“7-10天”。两者 `phi_days` 置空，不得当作已知值使用。
- `not_found` 抽查显示两类：微生物农药/老标签确实未写安全间隔期；以及措辞变体尚未覆盖。按红线，**未抽取 ≠ 无要求**，下游只能标“未记载”，不得推断。
- `phi_days` 为“不少于X天”时取 X（保守方向）；`phi_evidence` 保留原文限定词。

## 5. 自检与已知局限

- 自检：重复 reg_no = 0；重建脚本重算 label 与存档 label 逐条相等（mismatch 0）。
- 抽查：随机 12 条 ok 样本 + 9 条典型变体（区域差异、多作物映射、中文数字、`安全采收间隔期`、`间隔X天收获`）由 WorkBuddy 目检，未见数值与句子矛盾；**这是 AI 抽查，不是人工 GT**。
- 局限：① 仅单剂、仅上述 5 个防治对象词；② `valid_until` 为抓取日快照；③ 混剂、其他水稻害虫（叶蝉、蓟马、稻水象甲、稻苞虫等只在个别标签的目标列里出现，未作为检索词）未纳入；④ 区域字段只能填 `全国`（登记数据不分省）。
- 靶标词需归一到 Pest24 类：`稻飞虱/飞虱/褐飞虱/灰飞虱`→0；`稻纵卷叶螟`→1；`三化螟`→2；`二化螟`→9（`螟虫` 19 条为泛称，待定）；`大螟`→5；其他词（叶蝉、蓟马、稻水象甲、稻苞虫、稻瘿蚊、潜叶蝇）不属 pilot 靶标，留在 uses 表但不映射。

## 6. 文件与校验

| 文件 | SHA256 |
|---|---|
| `records_final.jsonl.gz` | `e7cef7a88800b2473d205b5ea650bd11e0746c5988dff2c5dfe299a881f905f4` |
| `S3_ICAMA_raw_html.tar.gz` | `c39b1144319c83be20e55776af5511a1883714532b6269e992bf6af54a3beadb` |
| `products_pilot.csv` | `6da5c0e67b7ab430f2e0f05ce9e97c05c3ee64bdb2039304b5fc9f51233a14aa` |
| `product_uses_pilot.csv` | `7196a6e9f39fc4e8dd4e56d0bdaa72c68ef47f7fd16506938196b4411721e960` |
| `lists/unique.json` | `401709db6a2dec84dcc916014ad404fa87b940ac8f2589a478877df8e3d9e124` |

重跑：`python 02_recommender/code/corpus_build/make_s3_tables.py`（校验 label 一致性并重建两个 CSV）。抓取脚本：`code/corpus_build/{crawl_lists.py,crawl_details.py,s3_lib.py,list_parse.py}`，抽取脚本：`extract7.py`。

---

## 更新（2026-12-20 18:06，规则迭代 extract7 → extract12）

依据 60 条分层核验发现，抽取规则迭代到 `extract12.py` 后**全量重算 2794 条**（未手工改任何抽样行）：

| 字段 | ok | ambiguous | range | not_mentioned | parse_failed |
|---|---:|---:|---:|---:|---:|
| phi_status | 2542 | 64 | 2 | 185 | 1 |
| max_uses_status | 2404 | 41 | 9 | 287 | 53 |

- 旧统计（phi ok 2465/amb 45/range 2/not_found 282；max ok 2352/amb 53/range 9/not_found 380）作废；`not_found` 已按水稻语境拆为 `not_mentioned` / `parse_failed`（§4 旧表仅保留作历史）。
- 新 SHA256：`records_final.jsonl.gz` 见 `sources/README.md` 更新行；`products_pilot.csv` 同步更新；`product_uses_pilot.csv` 未变。
- 核验与错误类型见 `corpus/audit/products_sample60_audit_report.md`。


---

## 更新（2026-12-22，第二遍独立重读后规则迭代 extract12 → extract13）

本地 Qwen 第二遍重读 60 条样本触发规则复审，确认 3 类缺陷并全量重算 2794 条（未手工改行）：单字作物名（薤）跨作物串值；"安全期"同义词；"最后1次…收获前 X 天"表述。evidence 改为从原文回填（逐字）。共 14 个产品变化。

| 字段 | ok | ambiguous | range | not_mentioned | parse_failed |
|---|---:|---:|---:|---:|---:|
| phi_status | 2556 | 58 | 2 | 177 | 1 |
| max_uses_status | 2407 | 37 | 9 | 288 | 53 |

- 新哈希：`records_final.jsonl.gz` 9d029a21c3542b512de07f365f23766e8b4e34e2d28dff2986c229af648e9fb1；`products_pilot.csv` caa15b24260ec181de5bfd63d100b1b84bddda8602aff9ce314bd5b6d491aef5；`product_uses_pilot.csv` 未变。
- SQLite 重建后 `qam7_corpus.sqlite` 97bf547e609f512632ada195211a443e6298456984b6712d38a6446df256d1f6；`manifest.json` 1871db5afea6d8b691f4fe9b1b09be07399ad550b234f6f81df8d98a4f05a7fc。
- 详见 `corpus/audit/second_read_qwen_report.md`、`products_sample60_audit_report.md`（rev）。
