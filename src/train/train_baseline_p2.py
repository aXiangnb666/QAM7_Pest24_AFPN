#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""YOLOv8s + P2 检测头训练（针对 Pest24 小目标）。

P2(stride 4) 让 <10px 的目标有更高的特征分辨率。预训练只加载 backbone + P3/P4/P5 已有层，
P2 新增的 neck 路径和检测层随机初始化。
"""
import argparse
import csv
import datetime
import os

from ultralytics import YOLO

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = r"D:\QAM7_data\yolo\data.yaml"
CFG = os.path.join(ROOT, "configs", "yolov8s-p2.yaml")
WEIGHTS = os.path.join(ROOT, "yolov8s.pt")
METRICS = os.path.join(ROOT, "results", "metrics.csv")


def main(epochs=100, imgsz=640, batch=8, name=None):
    name = name or f"exp_{epochs}e_p2"
    model = YOLO(CFG).load(WEIGHTS)  # 构建 P2 结构 + 加载 yolov8s 预训练（新层随机）
    print(f"[data] {DATA}")
    print(f"[train] yolov8s-p2 epochs={epochs} imgsz={imgsz} batch={batch}")

    model.train(
        data=DATA, epochs=epochs, imgsz=imgsz, batch=batch,
        seed=0, device="0", project="runs", name=name,
        exist_ok=True, pretrained=False, plots=False,
    )

    m = model.val(data=DATA, split="test", imgsz=imgsz,
                  device="0", project="runs", name=name + "_test")

    row = {
        "date": datetime.date.today().isoformat(), "exp": name,
        "model": "yolov8s_p2", "imgsz": imgsz, "batch": batch, "epochs": epochs,
        "seed": 0, "data_version": "v1", "device": "0",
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
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    main(a.epochs, a.imgsz, a.batch, a.name)
