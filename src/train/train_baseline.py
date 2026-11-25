#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""YOLOv8 基线训练脚本（本机 4060 / 服务器 4090 通用）。

用法:
    python train_baseline.py --model yolov8s.pt --epochs 30 --imgsz 640 --batch 8
训练完在 test 划分上验证，并把一行指标追加到 results/metrics.csv。
"""
import argparse
import csv
import datetime
import os
from ultralytics import YOLO

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_YAML = r"D:\QAM7_data\yolo\data.yaml"
RUNS = os.path.join(ROOT, "runs")
RESULTS_DIR = os.path.join(ROOT, "results")
METRICS = os.path.join(RESULTS_DIR, "metrics.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="yolov8s.pt")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--name", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="0")
    ap.add_argument("--patience", type=int, default=0)
    args = ap.parse_args()

    short = args.model.replace(".pt", "")
    name = args.name or f"exp_{datetime.date.today():%Y%m%d}_{short}_{args.imgsz}_e{args.epochs}_s{args.seed}"
    print(f"[data] {DATA_YAML}")
    print(f"[train] {short} epochs={args.epochs} imgsz={args.imgsz} batch={args.batch} seed={args.seed} patience={args.patience}")

    model = YOLO(args.model)
    model.train(
        data=DATA_YAML, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
        seed=args.seed, device=args.device, project=RUNS, name=name,
        exist_ok=True, pretrained=True, patience=args.patience,
    )

    # 在 test 划分上验证
    m = model.val(data=DATA_YAML, split="test", imgsz=args.imgsz,
                  device=args.device, project=RUNS, name=name + "_test")

    row = {
        "date": datetime.date.today().isoformat(),
        "exp": name,
        "model": short,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "epochs": args.epochs,
        "seed": args.seed,
        "data_version": "v1",
        "device": args.device,
        "map50": round(float(m.box.map50), 4),
        "map50_95": round(float(m.box.map), 4),
    }
    os.makedirs(RESULTS_DIR, exist_ok=True)
    existed = os.path.exists(METRICS)
    with open(METRICS, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if not existed:
            w.writeheader()
        w.writerow(row)
    print(f"[result] test mAP50={row['map50']}  mAP50-95={row['map50_95']}")
    print(f"[csv] {METRICS}")


if __name__ == "__main__":
    main()
