#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""YOLOv8s 基线，但 neck(PAFPN) 随机初始化（只加载 backbone + detect 预训练）。

用于和 AFPN 公平对照：AFPN neck 随机 vs PAFPN neck 随机，其余完全一致。
对照逻辑：
  - AFPN 版（model_afpn.py）：backbone(0-9) + Detect(22->11) 预训练，AFPN neck 随机
  - 本脚本：backbone(0-9) + Detect(22) 预训练，PAFPN neck(10-21) 随机
  → 唯一变量是 neck 结构（AFPN vs PAFPN），起点公平。
"""
import argparse
import csv
import datetime
import os

import torch

from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer
from ultralytics.nn.tasks import DetectionModel

DATA = r"D:\QAM7_data\yolo_v2\data.yaml"
WEIGHTS = r"C:\Users\30251\Desktop\新建文件夹\毕设\QAM7\yolov8s.pt"
ROOT = r"C:\Users\30251\Desktop\新建文件夹\毕设\QAM7"
METRICS = os.path.join(ROOT, "results", "metrics.csv")


def build_randneck_model(nc=24):
    """标准 YOLOv8s，neck(10-21) 随机初始化，backbone(0-9) + Detect(22) 载 COCO 预训练。"""
    m = DetectionModel(cfg="yolov8s.yaml", nc=nc, verbose=False)
    ckpt = torch.load(WEIGHTS, map_location="cpu", weights_only=False)
    sd = ckpt["model"].float().state_dict()
    new = {}
    for k, v in sd.items():
        if not k.startswith("model."):
            continue
        idx = int(k.split(".")[1])
        if idx <= 9 or idx == 22:  # backbone + detect，跳过 neck(10-21)
            new[k] = v
    missing, unexpected = m.model.load_state_dict(new, strict=False)
    n_backbone = sum(1 for k in new if int(k.split(".")[1]) <= 9)
    n_detect = sum(1 for k in new if k.startswith("model.22."))
    n_neck = sum(1 for k in sd if k.startswith("model.") and 10 <= int(k.split(".")[1]) <= 21)
    print(f"载入：backbone {n_backbone} 键, detect {n_detect} 键；neck(10-21) {n_neck} 键全部随机初始化")
    return m


def main(epochs=100, imgsz=640, batch=8, name=None):
    model = build_randneck_model(nc=24)
    name = name or f"exp_{epochs}e_randneck"
    args = dict(
        model="yolov8s.yaml", data=DATA, epochs=epochs, imgsz=imgsz, batch=batch,
        seed=0, device="0", project="runs", name=name,
        exist_ok=True, pretrained=False, plots=False,
    )
    trainer = DetectionTrainer(overrides=args)
    trainer.model = model  # 注入：backbone+detect 预训练、neck 随机的标准 YOLOv8s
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
        "model": "yolov8s_randneck", "imgsz": imgsz, "batch": batch, "epochs": epochs,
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
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    main(a.epochs, a.imgsz, a.batch, a.name)
