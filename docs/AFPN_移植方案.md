# AFPN 移植方案（YOLOv8 neck 替换）

> 目标：把 YOLOv8 的 neck（PAFPN）换成 AFPN，其余全部不动，做一次干净的消融对照。
> 用途：1 月回 4090 正式施工时的照单清单。当前阶段只做方案，不改代码、不训练。

## 1. 背景与动机（和选题的对应）

基线结论（本机已测）：YOLOv8s 在 Pest24 上 30→100 epoch 只涨 0.5 点（mAP50 0.575→0.580），难类（Rice planthopper、Plutella xylostella）mAP 接近 0。说明瓶颈在**架构对小目标的表征能力**，不在训练时长。

AFPN 的卖点正好对应这个缺口：

1. **非相邻层直接融合**——传统 PAFPN 只融相邻层，语义/细节在逐层传递中丢失；AFPN 让 C3 与 C5 直接交互，小目标（高分辨率低层）的细节不再被中间层稀释。
2. **自适应空间融合（ASF）**——每个空间位置学一个权重，按需融合不同层，抑制多层信息冲突。

论文在 COCO 上对比 FPN/PAFPN，AFPN 在 AP_small 上增益最明显——这直接对口 Pest24 的超小目标。

## 2. AFPN 结构要点（来自论文 §III）

- **输入/输出**：YOLO 只喂 {C3, C4, C5}（stride 8/16/32），输出 {P3, P4, P5}，与原 neck 接口一致。
- **渐进融合**：
  1. 先融 C3 + C4（两个相邻低层）→ 中间特征；
  2. 再纳入 C5（高层）→ 中间特征；
  3. 最后 ASF 自适应融合得到 {P3, P4, P5}。
- **对齐**：上采样用 1×1 卷积 + 双线性插值；下采样用「核=步长=下采样倍率」的卷积（2×、4× 分别用 2×2/s2、4×4/s4）。
- **每轮融合后**：接 4 个残差单元（每个 = 2 个 3×3 卷积，类似 ResNet）。
- **ASF 模块**：对每个层级用 1×1 卷积生成权重图，跨层 softmax 归一化，再做逐位置加权求和。
- **规模**：AFPN-s / m / l 三档，按通道数缩放。

## 3. 参考实现（三个，按权威度排）

| 来源 | 说明 |
|---|---|
| `github.com/gyyang23/AFPN` | **论文官方**，MMDetection + YOLOv5 版，最权威，读结构以它为准 |
| Ultralytics PR **#3612**（`afpn` 分支，glenn-jocher 2023-07） | 官方在 ultralytics 上的 AFPN 实验，加了 `ASFF2`/`ASFF3` 到 `block.py` + `parse_model` 改动 + `yolov8-afpn.yaml`。**最贴近本项目版本，是主要搬运蓝本** |
| `github.com/zhang-dut/yolov8-pytorch` | 社区集成，含 `yolov8-AFPN-P345.yaml` 等现成 yaml |

注意：PR #3612 未合入主线，停留在实验分支，需要自己搬运并适配 ultralytics 8.4.218（我们当前版本）。

## 4. 具体改动清单（ultralytics 8.4.218，本机已确认路径）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `nn/modules/block.py` | 新增 `ASFF2`（两级）、`ASFF3`（三级）自适应融合模块，以及一个 `AFPN_Neck`（把上面 §2 的渐进融合 + 4 残差单元 + ASF 包成一个可解析模块） |
| 2 | `nn/modules/__init__.py` | 导出 `ASFF2` / `ASFF3` / `AFPN_Neck` |
| 3 | `nn/tasks.py` | 在 `parse_model` 里注册这些模块，按 yaml 的 `from / ch / f / args` 正确接线（ch 由上一节点推断） |
| 4 | `cfg/models/v8/yolov8-AFPN.yaml` | 新建：backbone 段与 `yolov8.yaml` 完全一致；`head` 段整体换成 AFPN（接口仍产出 P3/P4/P5 → Detect） |
| 5 | — | 通道对齐 YOLOv8s：backbone 输出 128/256/512，AFPN neck 内通道按 AFPN-s（或 m）配置，确保**参数量与 YOLOv8s neck 同量级**，才叫「只换 neck」 |

### 4.1 关键设计约束（决定「消融是否干净」）

- **只换 neck**：backbone、Detect 头、数据划分、超参（640 / batch / 100ep / seed）全部与基线一致。不加别的注意力/结构。
- **预训练初始化**：yolov8s.pt 里有 PAFPN neck 的权重，但 AFPN neck 是新的 → 用 `load` 时只加载 backbone 部分（filter 掉 neck 层），AFPN neck 随机初始化。这是标准「换 neck 微调」做法，报告里要写明。
- **同量级参数量**：若 AFPN-s 的 neck 参数量远大于原 PAFPN，结论就不能归因于「结构」而是「容量」，需换更小档或说明。

## 5. 验证与对照协议

1. **结构校验**：`yolo info model=yolov8-AFPN.yaml` 看层数/参数量/GFLOPs，与原 yolov8.yaml 对比，确认接口（P3/P4/P5）对得上、无断链。
2. **冒烟**：1 epoch / 200 张跑通，loss 下降、mAP 非 0。
3. **过拟合测试**：20 张图训到 mAP≈1（验证接线对、标签对）。
4. **正式对照**：同 v1 冻结划分（`D:\QAM7_data\yolo`）、同 640 / batch 8 / 100 ep / seed 0，只换 neck。
5. **记录**：结果追加 `results/metrics.csv`，新增 `model=yolov8s_afpn` 一行，字段同基线。

## 6. 风险与决策点

| 风险 | 处置 |
|---|---|
| PR #3612 未合主线，需手工搬运适配 8.4.218 | 施工时先在新 yaml 上把模块跑通（冒烟 + 过拟合），再谈正式训练 |
| 残差单元 ×4 可能显著增参 | 施工时打印参数量，若超原 neck 过多，砍残差单元数或换 AFPN 更小档 |
| 预训练权重不覆盖新 neck | 写明「backbone 预训练 + neck 随机初始化」，与文献惯例一致 |
| 结论归因 | 报告里强调「同数据、同超参、只换 neck」，避免被问「是不是别的也改了」 |

## 7. 时间线

- 现在（11 月）：本方案定稿，作为 1 月施工清单。
- 1 月：4090 上按 §5 顺序施工（结构校验→冒烟→过拟合→正式对照），与最终基线同批跑。
