# 语料来源归档（pilot：水稻 + 江苏）

日期：2026-12-20；访问日期统一 2026-12-20。清单：`sources.csv`。

| id | 文件 | 状态 |
|---|---|---|
| S1_NYT4298_2023 | `raw/S1_NYT4298-2023.pdf`（779,881 B）| 已归档。NY/T 4298—2023（FAOLEX 存档）；注意附录 B 指标为田间调查单位（每百丛等），不是灯诱单位 |
| S2_JiangsuPP_2024_trend | `raw/S2_Jiangsu_2024_trend_reprint.html`（58,168 B）| 已归档**转载页**；冻结前须补江苏省植保植检站原始发布件 |
| S2_Jiangyin_2024_11 | `raw/S2_Jiangyin_2024_no11.html`（11,130 B）| 已归档；`region=Jiangyin`，不能标为泛江苏 |
| S3_ICAMA_registry | `raw/S3_ICAMA/` | 已归档（2026-12-20）。范围：水稻 × {飞虱,卷叶螟,二化螟,三化螟,大螟}、有效期内、**单剂**，去重 2794 个登记证；详情+核准标签全抓（0 失败）；PHI ok 2556/2794、max_uses ok 2407/2794（规则迭代 v13, 2026-12-22；旧值 2542/2404 作废）；见 `raw/S3_ICAMA/QC_REPORT.md` |
| S4_NATESC_2025_rice | `raw/S4_NATESC_2025_rice_plan.pdf`（846,415 B）| 已归档；只取非化学措施与虫种档案，文中药剂名不进产品库 |

SHA256 见 `sources.csv` 同目录记录或下面的校验值：

```
64da040fe0a6df037cf4398d1235f7497c2ac6c9b4800e7bc867e42e3e7fba54  raw/S1_NYT4298-2023.pdf
210b50d012e66da24a2571ee22e8bf7a9b116188b4fd6e3a9d5f5ad0b4e0d42a  raw/S2_Jiangsu_2024_trend_reprint.html
c4961c879ee957c7447d96af9d16e1095f996c3c260767ede6e5a21050637140  raw/S2_Jiangyin_2024_no11.html
7ed61242c6da5b2fd35da14cc9c2087fc31e8ff4715f49192cba95b6e751ece6  raw/S4_NATESC_2025_rice_plan.pdf
9d029a21c3542b512de07f365f23766e8b4e34e2d28dff2986c229af648e9fb1  raw/S3_ICAMA/records_final.jsonl.gz
c39b1144319c83be20e55776af5511a1883714532b6269e992bf6af54a3beadb  raw/S3_ICAMA/S3_ICAMA_raw_html.tar.gz
caa15b24260ec181de5bfd63d100b1b84bddda8602aff9ce314bd5b6d491aef5  raw/S3_ICAMA/products_pilot.csv
7196a6e9f39fc4e8dd4e56d0bdaa72c68ef47f7fd16506938196b4411721e960  raw/S3_ICAMA/product_uses_pilot.csv
```

S3 抓取/解析脚本在 `code/corpus_build/`（`crawl_lists.py`、`crawl_details.py`、`s3_lib.py`、`extract13.py`（最终抽取规则）、`make_s3_tables.py`）。S3 仅覆盖单剂；混剂待定是否补抓。

下一步：S1/S4 抽文本与表格 → `thresholds` / `passages`；S2 补充原件；S3 表结构与 `schema.sql` 对齐（products 缺靶标/用药量/max_uses 等字段，待确认后改）。
