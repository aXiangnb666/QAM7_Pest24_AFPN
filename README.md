# QAM7 — Vision-Language Multi-Agent System for Reliable Agricultural Pest Management

Final-year project (QHM6706). The system has two halves: (1) **very-small-object pest
detection** on the public **Pest24** dataset, and (2) a **Retriever-Editor-Validator**
multi-agent workflow that turns detections into grounded, checkable recommendations.

This repository currently holds the detection half. It trains a **YOLOv8s baseline**
and then runs a controlled ablation over six single-point changes (neck, head and loss
variants) to find what actually helps very small targets.

## Problem

Pest24 field-trap images contain pests that occupy a tiny fraction of the frame. The
paper names *relative scale*, *instance count* and *object adhesion* as the three
factors that dominate difficulty. The smallest class, Rice planthopper, is often below
5 px at 800 × 600 and stays near zero recall across every variant tested here.

## Data

- **Pest24**: 25,378 annotated trap images, 24 classes. The official public release is
  **800 × 600** (the 2095 × 1944 raw images described in the paper were never released).
- The dataset is used with its **official ImageSets split (5:2:3) plus global MD5
  de-duplication** (byte-identical scattered duplicates, 2,280 images / 9%, removed),
  giving **train 12,038 / val 4,697 / test 7,503** (24,238 after de-duplication), with
  all 24 classes in every part. The split is frozen as version 2.
- Class names (numeric-id → English mapping from the paper's Table 1) are in
  `configs/data.yaml`.

## Results (YOLOv8s, imgsz 640, seed 0, 300 epochs)

| model | neck / change | test mAP50 | test mAP50-95 |
|-------|---------------|-----------|--------------|
| YOLOv8s baseline | PAFPN, COCO pre-trained | **0.6849** | 0.4323 |
| YOLOv8s | PAFPN, random init | 0.6261 | 0.3737 |
| YOLOv8s + AFPN | AFPN | 0.6055 | 0.3628 |
| YOLOv8s + BiFPN | BiFPN | 0.6007 | 0.3580 |

The 0.6849 baseline uses effective batch 32 via gradient accumulation (`nbs=32`); the
earlier 0.681 row in `results/metrics.csv` is the same setup at batch 8.

### Ablation conclusion

Six single-point changes were tested against the baseline — AFPN, BiFPN, an extra P2
head, NWD loss, SimAM attention and Inner-CIoU loss — and **none beat the baseline**.
The controlled comparison isolates the two effects:

- **Structure**: with the neck initialised from scratch, PAFPN (0.626) still beats
  AFPN (0.606) and BiFPN (0.601).
- **Pre-training**: the COCO pre-trained neck adds the rest of the gap (0.685 vs 0.626,
  ≈ 6 points).

The conclusion is that the original pre-trained YOLOv8s is already the best setting for
this data, and the very small targets are limited by data/label scale rather than by
the network. The negative result is kept because it closes the neck question cleanly.

## Repository layout

```
src/data/prepare.py            data pipeline: parse → dedup → subset → split → audit → YOLO export
src/data/make_official_split.py  official ImageSets + MD5 de-dup → frozen v2 split
src/data/export_v2.py            VOC → YOLO export for the v2 split
src/train/train_baseline_v2.py   YOLOv8s baseline (v2, 300 epochs, nbs gradient accumulation)
src/train/train_baseline_randneck.py  random-neck control (pre-training value)
src/train/train_baseline_p2.py   P2-head variant
src/train/afpn.py + model_afpn.py + train_afpn.py     AFPN neck (3-level port)
src/train/bifpn.py + model_bifpn.py + train_bifpn.py  BiFPN neck
src/train/nwd_loss.py + train_baseline_nwd.py          NWD loss
src/train/inner_loss.py                                Inner-CIoU loss
src/train/attention.py                                 SimAM attention
src/train/screen.py                                    quick-screening harness (--method)
configs/yolov8s-p2.yaml        P2-head model config
configs/yolov8s-simam.yaml     SimAM-attention model config
results/metrics.csv            recorded experiment results
docs/AFPN_移植方案.md           AFPN migration plan
```

## Reproducing

1. Obtain Pest24 (official release, 800 × 600) and place it under `raw/`.
2. Install: `pip install ultralytics` (plus a CUDA-enabled `torch` on Windows — see note).
3. Point the path constants at the top of the scripts at your `raw/` and output dirs.
4. Build the v2 split and train:

```bash
python src/data/make_official_split.py          # frozen v2 split (official + de-dup)
python src/data/export_v2.py                    # VOC → YOLO for v2
python src/train/train_baseline_v2.py --epochs 300 --imgsz 640 --batch 8 --nbs 32
```

All random steps use `seed = 0`.

## Notes

- The data pipeline is CPU-only; training needs a GPU (≥ 8 GB for YOLOv8s @ 640).
- On Windows, PyPI's `torch` wheel is CPU-only; install the CUDA build with
  `pip install torch --index-url https://download.pytorch.org/whl/cu128`.
- Pest24 is made public for non-commercial use by the Institute of Intelligent
  Machines, CAS; see the paper (Computers and Electronics in Agriculture, 2020).
