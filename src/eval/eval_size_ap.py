# -*- coding: utf-8 -*-
"""Size-bucketed AP with the COCO area convention (small < 32^2, medium 32^2..96^2, large > 96^2).

Two steps:
  1. --build-gt   builds val_gt_coco.json from YOLO-format val labels (COCO category id = class id + 1)
  2. evaluate     reads a val predictions.json produced by
                  `eval_perclass.py --save-json` (Ultralytics) and runs pycocotools COCOeval

Usage:
    python src/eval/eval_size_ap.py --build-gt --images data/yolo_v2/images/val \
        --labels data/yolo_v2/labels/val --data data/yolo_v2/data.yaml --out results/
    python src/eval/eval_size_ap.py --pred runs/detect/final_p2_960_val/predictions.json \
        --gt results/val_gt_coco.json --tag p2_960 --out results/

Note: COCOeval numbers (IoU 0.5:0.95) differ by ~0.002 from Ultralytics model.val on the
same predictions because the evaluators differ (matching rules, interpolation, maxDets).
Report them separately and never mix the two.
"""
import argparse
import json
import os
from collections import Counter
from pathlib import Path

import yaml


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--build-gt", action="store_true")
    p.add_argument("--images")
    p.add_argument("--labels")
    p.add_argument("--data")
    p.add_argument("--pred")
    p.add_argument("--gt")
    p.add_argument("--tag")
    p.add_argument("--out", default="results")
    return p.parse_args()


def build_gt(images_dir, labels_dir, data_yaml, out_json):
    from PIL import Image

    names = yaml.safe_load(Path(data_yaml).read_text(encoding="utf-8"))["names"]
    images, annotations, ann_id = [], [], 0
    for img_file in sorted(Path(images_dir).glob("*.jpg")):
        w, h = Image.open(img_file).size
        img_id = int(img_file.stem)
        images.append({"id": img_id, "width": w, "height": h, "file_name": img_file.name})
        lbl = Path(labels_dir) / (img_file.stem + ".txt")
        if not lbl.exists():
            continue
        for line in lbl.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            p = line.split()
            c = int(float(p[0]))
            x, y, bw, bh = map(float, p[1:])
            bw_px, bh_px = bw * w, bh * h
            annotations.append({
                "id": ann_id, "image_id": img_id, "category_id": c + 1,
                "bbox": [round((x - bw / 2) * w, 2), round((y - bh / 2) * h, 2),
                         round(bw_px, 2), round(bh_px, 2)],
                "area": round(bw_px * bh_px, 2), "iscrowd": 0,
            })
            ann_id += 1
    cats = [{"id": i + 1, "name": names[i]} for i in range(len(names))]
    Path(out_json).write_text(json.dumps({"images": images, "annotations": annotations,
                                          "categories": cats}), encoding="utf-8")
    cnt = Counter(
        "small" if a["area"] < 32 * 32 else ("medium" if a["area"] < 96 * 96 else "large")
        for a in annotations
    )
    print(f"GT: {len(images)} images, {len(annotations)} boxes, {dict(cnt)} -> {out_json}")


def evaluate(pred, gt, tag, out_dir):
    from pycocotools.coco import COCO
    from pycocotools.cocoeval import COCOeval

    coco_gt = COCO(gt)
    coco_dt = coco_gt.loadRes(str(pred))
    ev = COCOeval(coco_gt, coco_dt, "bbox")
    ev.evaluate()
    ev.accumulate()
    ev.summarize()
    s = ev.stats
    res = {
        "map50_95": round(float(s[0]), 4), "ap50_all": round(float(s[1]), 4),
        "ap_small": round(float(s[3]), 4), "ap_medium": round(float(s[4]), 4),
        "ap_large": round(float(s[5]), 4),
        "ar_small": round(float(s[9]), 4), "ar_medium": round(float(s[10]), 4),
    }
    print(f"[{tag}]", json.dumps(res), flush=True)
    out_json = os.path.join(out_dir, "size_ap_result.json")
    if os.path.exists(out_json):
        data = json.loads(Path(out_json).read_text(encoding="utf-8"))
    else:
        data = {}
    data[tag] = res
    Path(out_json).write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("updated", out_json)


def main():
    a = parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.build_gt:
        build_gt(a.images, a.labels, a.data, a.gt or os.path.join(a.out, "val_gt_coco.json"))
        return
    if not (a.pred and a.gt and a.tag):
        raise SystemExit("evaluation mode needs --pred --gt --tag")
    evaluate(a.pred, a.gt, a.tag, a.out)


if __name__ == "__main__":
    main()
