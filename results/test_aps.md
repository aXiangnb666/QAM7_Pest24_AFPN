# Test 集 APs（COCOeval，IoU 0.5:0.95）

日期：2026-12-20
原始数据：`test_aps.csv`、`test_aps.json`、`test_gt_coco.json`；脚本：`../code/misc/eval_test_aps.py`。
GT：固定 v2 test（7,503 图 / 57,995 框；COCO 面积分桶 small 30,822 / medium 27,167 / large 6）。预测：各模型 `val(split=test, save_json)` 生成的 `predictions.json`（存 `runs_local/test_aps/<model>/`）。

## 结果

| Model | Input | mAP50-95 | mAP50 | AP_small | AP_medium | AR_small | AR_medium |
|---|---:|---:|---:|---:|---:|---:|---:|
| R800 | 800 | 0.4456 | 0.7002 | 0.3375 | 0.4641 | 0.5668 | 0.6286 |
| P2-800 | 800 | 0.4479 | 0.7030 | 0.3387 | 0.4652 | 0.5921 | 0.6266 |
| P2-960 | 960 | 0.4593 | 0.7188 | 0.3442 | 0.4752 | 0.5836 | 0.6266 |
| P2-1280 | 1280 | 0.4697 | 0.7271 | 0.3431 | 0.4788 | 0.5839 | 0.6293 |

（AP_large 只有 6 个框，不作结论，未列。）

## 读法

- 同输入 800：P2-800 相对 R800，AP_small +0.12pt、AR_small +2.53pt，AP_medium 基本持平。
- 上采样：AP_small 在 960 到 1280 之间基本持平（0.3442 → 0.3431），与 val 侧 COCOeval 结论一致；总体提升主要来自 mAP50-95 与 AP_medium。
- 与 val 的 COCOeval 分尺寸结果（AP_small 0.2956→0.3192→0.3192 for R800/P2-960/P2-1280）方向一致，但绝对值因拆分不同不可混用。

## 口径说明（必须保留）

1. 本表 `mAP50-95 / mAP50 / AP*` 全部来自 **pycocotools COCOeval**；与 Ultralytics `model.val` 的总体值有约 0.002–0.004 的差异（上表同文件后两列记录了本次 Ultralytics 值）。
2. 本次评估在本地环境（Ultralytics 8.4.218，batch 8，FP32）运行；服务器归档的总体 test mAP50（如 P2-800 0.7051、P2-960 0.7207、P2-1280 0.7294）是在服务器 8.4.236 / batch 16 上得到。本地同模型 Ultralytics 值略高 0.2–0.3pt（如 P2-800 0.7070 vs 0.7051），属版本/评估设置差异。**论文总体 mAP 仍用服务器归档值；APs 用本表 COCOeval 列，并写明评估器与版本。不要把两套口径混在同一张表里。**
3. 未用 test 结果做任何模型选择；四模型 test 仅作最终报告。
