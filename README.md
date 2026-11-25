# QAM7 — Pest24 Small-Object Detection with YOLOv8 + AFPN

Final-year project (QHM6706) on very-small-object detection of agricultural pests.
The work trains a **YOLOv8 baseline** on the public **Pest24** dataset and then
replaces the neck (PAFPN) with an **Asymptotic Feature Pyramid Network (AFPN)** to
improve small-object detection.

## Problem

Pest24 consists of field trap images in which pests occupy a tiny fraction of the
frame. The paper identifies *relative scale*, *instance count*, and *object adhesion*
as the three factors that dominate detection difficulty. Our YOLOv8s baseline confirms
this: after only ~30 epochs it converges, and the smallest classes stay near zero mAP
(Rice planthopper ~0.07, Plutella xylostella ~0.04). The bottleneck is architectural
(multi-scale representation for tiny objects), not training time — which motivates
swapping the neck for AFPN, whose non-adjacent feature fusion targets exactly this gap.

## Data

- **Pest24**: 25,378 annotated trap images, 24 pest classes. The official public
  release is **800 × 600** (the 2095 × 1944 raw images described in the paper were
  never made public).
- This repository works on a **5,999-image subset** with a **frozen 6:2:2 split**
  (train 3,612 / val 1,203 / test 1,184), where every class appears in all three parts.
- The numeric-id → English-name mapping (from the paper's Table 1) and the 24 class
  names are listed in `configs/data.yaml`.

## Baseline results (YOLOv8s, imgsz 640, batch 8, seed 0)

| model | epochs | test mAP50 | test mAP50-95 |
|-------|--------|-----------|--------------|
| YOLOv8s | 30  | 0.5749 | 0.3383 |
| YOLOv8s | 100 | 0.5798 | 0.3451 |

Per-class metrics are in `results/metrics.csv`. Reference points from the literature
(trained on the same 800 × 600 release): YOLOv8-L 66.70, Pest-YOLO 69.59, LCFANet 70.4.

## Repository layout

```
src/data/prepare.py        data pipeline: parse → dedup → subset → split → audit → YOLO export
src/train/train_baseline.py  YOLOv8 training script (logs one row per run to results/metrics.csv)
configs/data.yaml          dataset config (class names + mapping)
results/metrics.csv        recorded experiment results
docs/AFPN_迁移方案.md       AFPN neck-swap migration plan (next step)
```

## Reproducing

1. Obtain Pest24 (official release, 800 × 600) and place it under `raw/`.
2. Install: `pip install ultralytics` (plus a CUDA-enabled `torch` on Windows — see note).
3. Edit the `ROOT` / `OUT` constants at the top of `src/data/prepare.py` to point at
   your `raw/` and output directories, and `DATA_YAML` in `src/train/train_baseline.py`.
4. Run the pipeline, then train:

```bash
python src/data/prepare.py parse && python src/data/prepare.py dedup
python src/data/prepare.py subset --target 6000
python src/data/prepare.py split && python src/data/prepare.py audit
python src/data/prepare.py export
python src/train/train_baseline.py --epochs 100 --imgsz 640 --batch 8
```

All random steps use `seed = 0`, so the split and subset are reproducible.

## Notes

- The data pipeline is CPU-only; training needs a GPU (≥ 8 GB for YOLOv8s @ 640).
- On Windows, PyPI's `torch` wheel is CPU-only; install the CUDA build with
  `pip install torch --index-url https://download.pytorch.org/whl/cu128`.
- Pest24 is made public for non-commercial use by the Institute of Intelligent
  Machines, CAS; see the paper (Computers and Electronics in Agriculture, 2020).
