# 计算开销对比（Params / GFLOPs / 延迟 / 显存）

日期：2026-12-20
原始数据：`cost_benchmark.csv`、`cost_benchmark_meta.json`；脚本：`../code/misc/measure_cost.py`。

## 测量条件

| 项 | 值 |
|---|---|
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU（8.59 GB）— **开发机，不是 4090 训练服务器** |
| 环境 | PyTorch 2.11.0+cu128，CUDA 12.8，Ultralytics 8.4.218 |
| 精度 / batch | FP16，batch=1，无 TTA（四模型一致）|
| Inference latency | 预热 50 次，测 200 次；纯前向（preallocated CUDA tensor，无预处理/NMS）；每次迭代前后 `torch.cuda.synchronize()` |
| End-to-end latency | 预热 20 次，测 200 次；`YOLO.predict(conf=0.25)` 单张固定图像：letterbox 预处理 + 前向 + NMS；每次同步 |
| 显存峰值 | 前向 200 次循环后的 `torch.cuda.max_memory_allocated()`（只含 PyTorch 分配，不含 CUDA context）|
| GFLOPs | `ultralytics.utils.torch_utils.get_flops(model, imgsz)`（ultralytics-thop，stride-aware 估算）|

## 结果（FP16，batch 1）

| Model | Input | Params (M) | GFLOPs | Inference mean / median / p95 (ms) | End-to-end mean / median / p95 (ms) | Peak VRAM (GB) |
|---|---:|---:|---:|---|---|---:|
| R800 | 800 | 11.145 | 44.83 | 9.96 / 9.59 / 13.06 | 11.06 / 10.61 / 13.73 | 0.06 |
| P2-800 | 800 | 10.866 | 61.51 | 12.52 / 12.35 / 13.86 | 13.64 / 13.28 / 16.14 | 0.11 |
| P2-960 | 960 | 10.866 | 88.57 | 16.51 / 16.33 / 18.12 | 17.51 / 17.36 / 19.30 | 0.16 |
| P2-1280 | 1280 | 10.866 | 157.46 | 29.78 / 29.71 / 31.86 | 29.04 / 28.82 / 32.06 | 0.18 |

## 解读与注意

- **口径区分**：主指标建议用 **Model inference latency（纯前向）** 做架构对比；end-to-end 作为部署参考，包含预处理与 NMS，随 `conf` 阈值与后处理变化。两者都在表里，论文中要写明口径。
- **同输入尺寸比较才有意义**：R800（44.83）vs P2-800（61.51）同是 800，P2 多出 P2 分支，GFLOPs +37%，延迟 +2.6 ms（+26%）；P2-960/1280 的 GFLOPs 增长主要来自输入面积（960²/800²=1.44×，1280²/800²=2.56×），不能当作架构开销。
- **P2 参数量（10.866 M）少于 R800（11.145 M）**：分类分支中间通道为 80（R800 为 128）且最终输出 24 类，原因见 `../experiments/02_P2_init_audit/ERRATUM_actual_checkpoint.md`。
- **P2-1280 的 end-to-end 均值略低于纯前向**：`YOLO.predict` 内部使用融合后的模型与优化路径，而纯前向测的是未融合 FP16 模型；两者相差约 0.7 ms，属于实现差异，不是测量错误。同表内请以各口径的 median/p95 为准，不要把两个口径互相比较。
- **硬件限制**：以上绝对延迟只对这台 RTX 4060 Laptop 成立；4090 上数值会明显更低。相对关系（P2-800 > R800；960/1280 随面积增长）与硬件无关。若论文需要 4090 上的数字，可在服务器开机后用同一脚本复测并替换本表。
- 显存峰值为 batch=1 的推理分配峰值（1280 为 0.18 GB），远低于 4090 训练峰值；不能与训练显存（8–13 GB）混写。
