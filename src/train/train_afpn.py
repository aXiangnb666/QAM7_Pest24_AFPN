#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""训练 YOLOv8s+AFPN（neck 替换版），直接注入自定义模型到 trainer。

训练完在 test 划分上验证并追加一行到 results/metrics.csv。
"""
import argparse
import csv
import datetime
import os

from ultralytics.models.yolo.detect import DetectionTrainer

from model_afpn import build_afpn_model, load_pretrained

DATA = r"D:\QAM7_data\yolo_v2\data.yaml"
WEIGHTS = r"C:\Users\30251\Desktop\新建文件夹\毕设\QAM7\yolov8s.pt"
ROOT = r"C:\Users\30251\Desktop\新建文件夹\毕设\QAM7"
METRICS = os.path.join(ROOT, "results", "metrics.csv")


def main(epochs=100, imgsz=640, batch=8, name=None, channel_div=4):
    model = build_afpn_model(nc=24, channel_div=channel_div)
    load_pretrained(model, WEIGHTS)

    name = name or f"exp_{epochs}e_afpn"
    args = dict(
        model="yolov8s.yaml", data=DATA, epochs=epochs, imgsz=imgsz, batch=batch,
        seed=0, device="0", project="runs", name=name,
        exist_ok=True, pretrained=False, plots=False,
    )
    trainer = DetectionTrainer(overrides=args)
    trainer.model = model  # 注入自定义 AFPN 模型（nn.Module -> 跳过重建）
    trainer.train()

    # 训练后模型
    trained = trainer.model

    # 用 YOLO 包装器在 test 上验证（val 不重建模型，直接用 trained）
    from ultralytics import YOLO
    yolo = YOLO("yolov8s.yaml")
    yolo.model = trained
    m = yolo.val(data=DATA, split="test", imgsz=imgsz, batch=batch, device="0",
                 project="runs", name=name + "_test", exist_ok=True, plots=False)

    map50 = round(float(m.box.map50), 4)
    map = round(float(m.box.map), 4)
    row = {
        "date": datetime.date.today().isoformat(), "exp": name,
        "model": "yolov8s_afpn", "imgsz": imgsz, "batch": batch, "epochs": epochs,
        "seed": 0, "data_version": "v2", "device": "0",
        "map50": map50, "map50_95": map,
    }
    os.makedirs(os.path.dirname(METRICS), exist_ok=True)
    existed = os.path.exists(METRICS)
    with open(METRICS, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if not existed:
            w.writeheader()
        w.writerow(row)
    print(f"[result] test mAP50={map50}  mAP50-95={map}")
    print(f"[csv] {METRICS}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--name", default=None)
    ap.add_argument("--div", type=int, default=4, help="AFPN 通道压缩比（4=官方÷4，2=更宽通道改良）")
    args = ap.parse_args()
    main(args.epochs, args.imgsz, args.batch, args.name, args.div)
