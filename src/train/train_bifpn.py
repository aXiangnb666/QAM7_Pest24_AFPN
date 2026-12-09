#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""训练 YOLOv8s+BiFPN（neck 替换版），v2 全量数据 300 epoch。

同 AFPN 的注入式训练，只是 neck 换成 BiFPN。训练完 test 验证 + 追加 metrics.csv。
"""
import argparse
import csv
import datetime
import os

from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer

from model_bifpn import build_bifpn_model, load_pretrained

DATA = r"D:\QAM7_data\yolo_v2\data.yaml"
WEIGHTS = r"C:\Users\30251\Desktop\新建文件夹\毕设\QAM7\yolov8s.pt"
ROOT = r"C:\Users\30251\Desktop\新建文件夹\毕设\QAM7"
METRICS = os.path.join(ROOT, "results", "metrics.csv")


def main(epochs=300, imgsz=640, batch=8, name=None):
    model = build_bifpn_model(nc=24)
    load_pretrained(model, WEIGHTS)

    name = name or f"exp_{epochs}e_v2_bifpn"
    args = dict(
        model="yolov8s.yaml", data=DATA, epochs=epochs, imgsz=imgsz, batch=batch,
        seed=0, device="0", project="runs", name=name,
        exist_ok=True, pretrained=False, plots=False,
    )
    trainer = DetectionTrainer(overrides=args)
    trainer.model = model
    trainer.train()

    trained = trainer.model
    yolo = YOLO("yolov8s.yaml")
    yolo.model = trained
    m = yolo.val(data=DATA, split="test", imgsz=imgsz, batch=batch, device="0",
                 project="runs", name=name + "_test", exist_ok=True, plots=False)

    map50 = round(float(m.box.map50), 4)
    map5095 = round(float(m.box.map), 4)
    row = {
        "date": datetime.date.today().isoformat(), "exp": name,
        "model": "yolov8s_bifpn", "imgsz": imgsz, "batch": batch, "epochs": epochs,
        "seed": 0, "data_version": "v2", "device": "0",
        "map50": map50, "map50_95": map5095,
    }
    os.makedirs(os.path.dirname(METRICS), exist_ok=True)
    existed = os.path.exists(METRICS)
    with open(METRICS, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if not existed:
            w.writeheader()
        w.writerow(row)
    print(f"[result] test mAP50={map50}  mAP50-95={map5095}")
    print(f"[csv] {METRICS}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=300)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    main(a.epochs, a.imgsz, a.batch, a.name)
