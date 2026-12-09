# -*- coding: utf-8 -*-
"""小目标方法快速筛选：50 epoch 串行跑多个方法，比 val mAP50 相对排序。

方法池（batch32 梯度累积，v2 数据，backbone 预训练，seed 0）：
  baseline     标准 YOLOv8s（对照，已有数据，不必重跑）
  simam        在 P3/P4/P5 后加 SimAM 无参注意力
  inner-ciou   用 Inner-CIoU 替换 CIoU 损失（ratio 可调，默认 1.05）
  simam-inner  SimAM + Inner-CIoU 组合

用法：
  python screen.py --method simam --epochs 50
  python screen.py --method inner-ciou --ratio 1.05 --epochs 50
"""
import argparse
import os
import sys

import torch
import ultralytics.nn.tasks as tasks
import ultralytics.utils.loss as loss_mod
from ultralytics import YOLO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attention import SimAM
from inner_loss import InnerBboxLoss

DATA = r"D:\QAM7_data\yolo_v2\data.yaml"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEIGHTS = os.path.join(ROOT, "yolov8s.pt")
SIMAM_YAML = os.path.join(ROOT, "configs", "yolov8s-simam.yaml")


def build_model(method, ratio):
    """按方法构建模型 + 应用 monkey-patch。返回 (YOLO 实例, 是否已加载预训练)。"""
    tasks.SimAM = SimAM  # 注册到 parse_model 的 globals

    use_simam = "simam" in method
    use_inner = "inner" in method

    if use_inner:
        loss_mod.BboxLoss = lambda reg_max, ratio=ratio: InnerBboxLoss(reg_max, ratio=ratio)
        print(f"[inner] ratio={ratio}，BboxLoss 已替换为 InnerBboxLoss")

    if use_simam:
        model = YOLO(SIMAM_YAML).load(WEIGHTS)
        print("[simam] 用 yolov8s-simam.yaml 构建 + 加载预训练")
        pretrained = False  # 已手动加载
    else:
        model = YOLO(WEIGHTS)
        print("[base] 用标准 yolov8s.pt")
        pretrained = True

    return model, pretrained


def main(method, epochs, imgsz, batch, nbs, ratio):
    model, pretrained = build_model(method, ratio)
    name = f"screen_{method.replace('-', '_')}_r{ratio:.2f}".replace(".", "p")

    model.train(
        data=DATA, epochs=epochs, imgsz=imgsz, batch=batch, nbs=nbs,
        seed=0, device="0", project="runs", name=name,
        exist_ok=True, pretrained=pretrained, plots=False,
    )
    print(f"[done] {name} {epochs} epochs 完成")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="simam",
                    choices=["baseline", "simam", "inner-ciou", "simam-inner"])
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--nbs", type=int, default=32)
    ap.add_argument("--ratio", type=float, default=1.05)
    a = ap.parse_args()
    main(a.method, a.epochs, a.imgsz, a.batch, a.nbs, a.ratio)
