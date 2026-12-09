#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""YOLOv8s + NWD 损失（替换 CIoU），针对 Pest24 极小目标。

在 v2 官方划分 + 去重 + batch32（梯度累积）基线上，把 BboxLoss 的 CIoU 换成 NWD。
NWD 对小目标更宽容（IoU 对小框偏移极敏感），针对 recall≈0 的极小目标。
"""
import argparse
import csv
import datetime
import os

import ultralytics.utils.loss as loss_mod
from ultralytics import YOLO

from nwd_loss import NWDBboxLoss

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = r"D:\QAM7_data\yolo_v2\data.yaml"
WEIGHTS = os.path.join(ROOT, "yolov8s.pt")
METRICS = os.path.join(ROOT, "results", "metrics.csv")
NAME = "exp_300e_v2_baseline_nwd"


def main(epochs=300, imgsz=640, batch=8, nbs=32, nwd_c=1.0, name=NAME, resume=False):
    # monkey-patch：让 v8DetectionLoss 用 NWDBboxLoss（C 可调）
    loss_mod.BboxLoss = lambda reg_max, C=nwd_c: NWDBboxLoss(reg_max, C=C)
    print(f"[nwd] C={nwd_c}，BboxLoss 已替换为 NWDBboxLoss")

    if resume:
        last = os.path.join(ROOT, "runs", "detect", "runs", name, "weights", "last.pt")
        if not os.path.exists(last):
            print(f"[error] 未找到 last.pt：{last}")
            return
        model = YOLO(last)
        model.train(data=DATA, epochs=epochs, imgsz=imgsz, batch=batch,
                    seed=0, device="0", project="runs", name=name,
                    exist_ok=True, resume=True, plots=False)
    else:
        model = YOLO(WEIGHTS)
        model.train(data=DATA, epochs=epochs, imgsz=imgsz, batch=batch, nbs=nbs,
                    seed=0, device="0", project="runs", name=name,
                    exist_ok=True, pretrained=True, plots=False)

    m = model.val(data=DATA, split="test", imgsz=imgsz, device="0",
                  project="runs", name=name + "_test")

    row = {
        "date": datetime.date.today().isoformat(), "exp": name,
        "model": "yolov8s_nwd", "imgsz": imgsz, "batch": batch, "epochs": epochs,
        "seed": 0, "data_version": "v2", "device": "0",
        "map50": round(float(m.box.map50), 4),
        "map50_95": round(float(m.box.map), 4),
    }
    os.makedirs(os.path.dirname(METRICS), exist_ok=True)
    existed = os.path.exists(METRICS)
    with open(METRICS, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if not existed:
            w.writeheader()
        w.writerow(row)
    print(f"[result] test mAP50={row['map50']}  mAP50-95={row['map50_95']}")
    print(f"[csv] {METRICS}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=300)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--nbs", type=int, default=32)
    ap.add_argument("--nwd-c", type=float, default=12.8)
    ap.add_argument("--name", default=NAME)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    main(a.epochs, a.imgsz, a.batch, a.nbs, a.nwd_c, a.name, a.resume)
