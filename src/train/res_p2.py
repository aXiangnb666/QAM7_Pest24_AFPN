# -*- coding: utf-8 -*-
"""R2: YOLOv8s + P2 检测头（stride 4），对齐 R800 正式基准，验证浅层特征能否挽救 Rice 极小目标漏检。

与 R800 基准唯一差异 = 检测头结构（P3/P4/P5 -> P2/P3/P4/P5），其余（v2 数据/800/nbs32/300ep/seed0/增强）完全一致。

权重迁移（修复版）：按模块语义显式映射，而非 ultralytics 默认的按 key 名精确匹配。
  - Backbone(0-9)：key 一致，完整迁移
  - Top-down Neck(12,15)：key 一致，完整迁移
  - Bottom-up Neck：标准 16/18/19/21 -> P2 22/24/25/27（Conv/C2f 语义对齐）
  - Detect 回归分支 cv2：标准组 0/1/2 -> P2 组 1/2/3（P3/P4/P5），完整迁移（与 nc 无关）
  - Detect dfl：迁移
  - Detect 分类分支 cv3 中间层：因 ch[0] 128->64 使 c3 128->64（nc=24 时），shape 不匹配，随机（P2 结构固有）
  - Detect 分类最终层 cv3.x.2：nc 80->24，随机
  - P2 新增（neck 层 16-21 中新增路径 + Detect 组 0）：随机初始化
"""
import argparse
import csv
import os
import time
from collections import defaultdict

import torch
from ultralytics import YOLO

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = "/root/autodl-tmp/qam7/data/yolo_v2/data.yaml"
CFG = os.path.join(ROOT, "configs", "yolov8s-p2.yaml")
WEIGHTS = os.path.join(ROOT, "yolov8s.pt")
PROJECT = os.path.join(ROOT, "runs")


def remap_key(k):
    """把 P2 模型的 key 映射到标准 yolov8s 的 key；返回 None 表示刻意随机初始化。"""
    # P2 新增路径（neck 16-21 中新增 + P3 PAN 融合层），语义与标准模型不同，显式排除
    if k.startswith(("model.18.", "model.19.", "model.21.")):
        return None
    bottom_up = {
        "model.22.": "model.16.",  # Conv P3 下采样
        "model.24.": "model.18.",  # C2f P4 特征
        "model.25.": "model.19.",  # Conv P4 下采样
        "model.27.": "model.21.",  # C2f P5 特征
    }
    for dst_p, src_p in bottom_up.items():
        if k.startswith(dst_p):
            return src_p + k[len(dst_p):]
    if k.startswith("model.28."):  # Detect
        rest = k[len("model.28."):]
        if rest.startswith("cv2."):
            parts = rest.split(".")
            g = int(parts[1])
            if g == 0:
                return None  # P2 回归头，随机
            return "model.22.cv2.%d.%s" % (g - 1, ".".join(parts[2:]))
        if rest.startswith("cv3."):
            parts = rest.split(".")
            g, sub = int(parts[1]), parts[2]
            if g == 0 or sub == "2":
                return None  # P2 分类头 / nc 相关最终层，随机
            return "model.22.cv3.%d.%s.%s" % (g - 1, sub, ".".join(parts[3:]))
        if rest.startswith("dfl."):
            return "model.22." + rest
        return None
    return k  # backbone + top-down：key 一致


def load_p2_weights(model, weights_path):
    """显式语义映射迁移 COCO 权重，并输出逐模块验收报告。返回迁移统计。"""
    ckpt = torch.load(weights_path, map_location="cpu", weights_only=False)
    src_sd = ckpt["model"].float().state_dict()
    dst_sd = model.model.state_dict()

    transfer = {}
    n_shape = 0
    n_none = 0
    for k, v in dst_sd.items():
        sk = remap_key(k)
        if sk is None:
            n_none += 1
            continue
        if sk in src_sd and src_sd[sk].shape == v.shape:
            transfer[k] = src_sd[sk]
        else:
            n_shape += 1

    dst_sd.update(transfer)
    model.model.load_state_dict(dst_sd, strict=False)

    n_total = len(dst_sd)
    n_trans = len(transfer)
    p_trans = sum(transfer[k].numel() for k in transfer)
    p_total = sum(v.numel() for v in dst_sd.values())

    # 逐模块（层）迁移统计
    layer_stat = defaultdict(lambda: [0, 0])
    for k in dst_sd:
        parts = k.split(".")
        lidx = int(parts[1]) if len(parts) > 1 and parts[0] == "model" and parts[1].isdigit() else -1
        layer_stat[lidx][1] += 1
        if k in transfer:
            layer_stat[lidx][0] += 1

    print("[迁移验收] tensor: %d/%d 迁移, %d 随机" % (n_trans, n_total, n_total - n_trans))
    print("[迁移验收] 参数: %d/%d = %.2f%%" % (p_trans, p_total, 100.0 * p_trans / p_total))
    print("[迁移验收] 刻意随机(映射None) %d, shape不符 %d" % (n_none, n_shape))
    print("[迁移验收] 逐模块:")
    for lidx in sorted(layer_stat):
        t, tot = layer_stat[lidx]
        mark = "" if t == tot else "   <== 部分/全部随机"
        print("    层%02d: %d/%d%s" % (lidx, t, tot, mark))
    return n_trans, n_total, p_trans, p_total


def main(imgsz=800, batch=16, nbs=32, epochs=300, verify=False, name="phase2_p2"):
    t0 = time.time()

    model = YOLO(CFG)  # 构建 P2 结构（随机初始化）
    n_trans, n_total, p_trans, p_total = load_p2_weights(model, WEIGHTS)

    if verify:
        # 仅验收：检查 Detect stride 配置（P2/P3/P4/P5 应为 4/8/16/32）
        detect = model.model.model[28]
        print("[迁移验收] Detect 输入层索引:", detect.ch if hasattr(detect, "ch") else "?")
        print("[迁移验收] 预期 stride: [4, 8, 16, 32]（P2/P3/P4/P5）")
        print("[迁移验收] 仅验证，不启动训练")
        return

    # 关键修复（2026-12-14）：YOLO(yaml) 的 self.ckpt=None，train 内部
    # `if not resume and self.ckpt:` 不成立，get_model 不会把迁移权重传给训练模型。
    # 必须保存迁移模型为 .pt 再加载，让 self.ckpt 非空，走预训练路径。
    tmp_pt = os.path.join(ROOT, "p2_transferred.pt")
    torch.save({
        "model": model.model, "epoch": -1, "best_fitness": None,
        "train_args": {"model": CFG, "data": DATA, "task": "detect"},
        "optimizer": None, "ema": None, "updates": None, "task": "detect", "resume": None,
    }, tmp_pt)
    model = YOLO(tmp_pt)  # 重新加载，self.ckpt 非空
    os.remove(tmp_pt)

    model.train(
        data=DATA, epochs=epochs, imgsz=imgsz, batch=batch, nbs=nbs,
        seed=0, device="0", project=PROJECT, name=name,
        exist_ok=True, pretrained=True, plots=False,
    )
    hours = (time.time() - t0) / 3600

    best = os.path.join(PROJECT, name, "weights", "best.pt")
    val_map50 = val_map5095 = test_map50 = test_map5095 = -1
    if os.path.exists(best):
        mv = YOLO(best)
        rv = mv.val(data=DATA, split="val", imgsz=imgsz, device="0", verbose=False, batch=8)
        val_map50, val_map5095 = round(float(rv.box.map50), 4), round(float(rv.box.map), 4)
        mt = YOLO(best)
        rt = mt.val(data=DATA, split="test", imgsz=imgsz, device="0", verbose=False, batch=8)
        test_map50, test_map5095 = round(float(rt.box.map50), 4), round(float(rt.box.map), 4)

    total_params = sum(p.numel() for p in model.model.parameters()) / 1e6
    print("[result] %s imgsz=%d batch=%d nbs=%d epochs=%d 用时 %.2fh" % (name, imgsz, batch, nbs, epochs, hours))
    print("[result] 参数量 %.2fM  迁移 %d/%d tensor (%.2f%% 参数)" % (total_params, n_trans, n_total, 100.0 * p_trans / p_total))
    print("[result] val mAP50=%s mAP50-95=%s" % (val_map50, val_map5095))
    print("[result] test mAP50=%s mAP50-95=%s" % (test_map50, test_map5095))

    summary = os.path.join(ROOT, "results", name + ".csv")
    with open(summary, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["name", "imgsz", "batch", "nbs", "epochs", "hours", "params_M",
                    "n_transferred", "n_total", "pct_params", "val_map50", "val_map50_95", "test_map50", "test_map50_95"])
        w.writerow([name, imgsz, batch, nbs, epochs, round(hours, 2), round(total_params, 2),
                    n_trans, n_total, round(100.0 * p_trans / p_total, 2), val_map50, val_map5095, test_map50, test_map5095])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--imgsz", type=int, default=800)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--nbs", type=int, default=32)
    ap.add_argument("--epochs", type=int, default=300)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--name", type=str, default="phase2_p2")
    a = ap.parse_args()
    main(a.imgsz, a.batch, a.nbs, a.epochs, a.verify, a.name)
