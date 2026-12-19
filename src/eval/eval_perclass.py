# -*- coding: utf-8 -*-
"""Evaluate a trained checkpoint on val and test: overall box metrics + per-class AP50.

Usage:
    python src/eval/eval_perclass.py --weights runs/phase2_p2_960/weights/best.pt \
        --data data/yolo_v2/data.yaml --imgsz 960 --batch 16 --tag p2_960 --out results/

Notes:
- `batch` only affects speed: inference runs in eval mode, so normalisation statistics
  do not change with batch size. It is kept equal to the training batch for bookkeeping.
- With --save-json, Ultralytics writes predictions.json under runs/detect/<name>/,
  which is the input for eval_size_ap.py.
"""
import argparse
import csv
import os

from ultralytics import YOLO


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--weights", required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--imgsz", type=int, default=800)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--device", default="0")
    p.add_argument("--tag", required=True, help="prefix for the output CSV files")
    p.add_argument("--out", default="results")
    p.add_argument("--save-json", action="store_true", help="write val predictions.json")
    p.add_argument("--plots", action="store_true", help="write confusion matrix / PR curves")
    return p.parse_args()


def main():
    a = parse_args()
    os.makedirs(a.out, exist_ok=True)
    model = YOLO(a.weights)
    names = model.names
    for split in ("val", "test"):
        r = model.val(
            data=a.data, split=split, imgsz=a.imgsz, device=a.device,
            verbose=False, batch=a.batch, plots=a.plots,
            save_json=(a.save_json and split == "val"),
            name=f"final_{a.tag}_{split}", exist_ok=True,
        )
        box = r.box
        per_cls = {}
        if getattr(box, "ap50", None) is not None and hasattr(box, "ap_class_index"):
            for i, c in enumerate(box.ap_class_index):
                per_cls[int(c)] = float(box.ap50[i])
        fn = os.path.join(a.out, f"{a.tag}_{split}_perclass.csv")
        with open(fn, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["class_id", "name", "ap50"])
            for c in range(len(names)):
                w.writerow([c, names[c], per_cls.get(c, -1.0)])
        print(
            f"[{a.tag}/{split}] mAP50={float(box.map50):.4f} "
            f"mAP50-95={float(box.map):.4f} P={float(box.mp):.4f} "
            f"R={float(box.mr):.4f} -> {fn}",
            flush=True,
        )


if __name__ == "__main__":
    main()
