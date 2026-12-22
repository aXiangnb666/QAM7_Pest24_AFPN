# extract12 → extract13 差异清单（2026-12-22）

- 值/状态发生变化：**15 个产品、19 个字段行**（PHI 14 行、max_uses 5 行），逐行见 `extract12_vs_extract13_diff.csv`。
- 仅 evidence 文本变化（值不变）：133 个产品（v13 改为从原文回填逐字句）。
- 旧库：`corpus/build_history/qam7_corpus_v0.1_rev1_extract12.sqlite`，SHA256 `4ae066284eea8c58636dcafd506b15e08cda409b0fef3e57f39dd9306197a151`（manifest `manifest_v0.1_rev1_extract12.json`）。
- 新库：`corpus/qam7_corpus.sqlite`，SHA256 `97bf547e609f512632ada195211a443e6298456984b6712d38a6446df256d1f6`。
- 规则脚本：`extract12.py`（旧）`f223c4ad…`；`extract13.py`（新）`ae2a74ac…`，均保留。

## 原因分组（15 个产品）

| 组 | 产品数 | reg_no |
|---|---:|---|
| 单字作物名跨作物串值 | 7 | PD20151931、PD20142196、PD20101924、PD20140304、PD20132660、PD20093778、PD20142502 |
| "安全期/安全期间隔期"同义 | 4 | PD20095151、PD20085578、PD20110155、PD20092293 |
| "最后一次…收获前 X 天" PHI | 4 | PD20060113、PD20060112、PD20091187、PD20090277 |
