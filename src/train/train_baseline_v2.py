#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""YOLOv8s 全量基线训练（v2 官方划分 + 去重，300 epoch）。

与 v1 的关键区别：全量 train 12,038（非 6,000 子集）+ 300 epoch（对齐文献）。
断点续传：--resume 从 last.pt 继续（ultralytics 原生恢复 optimizer/epoch）。
"""
import argparse
import csv
import datetime
import os

from ultralytics import YOLO

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = r"D:\QAM7_data\yolo_v2\data.yaml"
WEIGHTS = os.path.join(ROOT, "yolov8s.pt")
METRICS = os.path.join(ROOT, "results", "metrics.csv")
NAME = "exp_300e_v2_baseline"


def main(epochs=300, imgsz=640, batch=8, nbs=64, name=NAME, resume=False):
    if resume:
        last = os.path.join(ROOT, "runs", "detect", "runs", NAME, "weights", "last.pt")
        if not os.path.exists(last):
            print(f"[error] 未找到 last.pt：{last}")
            return
        model = YOLO(last)
        print(f"[resume] 从 {last} 续跑至 {epochs} epoch")
        model.train(data=DATA, epochs=epochs, imgsz=imgsz, batch=batch,
                    seed=0, device="0", project="runs", name=NAME,
                    exist_ok=True, resume=True, plots=False)
    else:
        model = YOLO(WEIGHTS)
        print(f"[train] yolov8s v2 全量 epochs={epochs} imgsz={imgsz} batch={batch}")
        model.train(data=DATA, epochs=epochs, imgsz=imgsz, batch=batch, nbs=nbs,
                    seed=0, device="0", project="runs", name=name,
                    exist_ok=True, pretrained=True, plots=False)

    # 训练完成后在 test 上验证
    m = model.val(data=DATA, split="test", imgsz=imgsz, device="0",
                  project="runs", name=NAME + "_test")

    row = {
        "date": datetime.date.today().isoformat(), "exp": name,
        "model": "yolov8s_v2", "imgsz": imgsz, "batch": batch, "epochs": epochs,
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
    ap.add_argument("--nbs", type=int, default=64)
    ap.add_argument("--name", default=NAME)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    main(a.epochs, a.imgsz, a.batch, a.nbs, a.name, a.resume)
