# QAM7 — Vision-Language Multi-Agent System for Reliable Agricultural Pest Management

Final-year project (QHM6706). The system has two halves: (1) **very-small-object pest
detection** on the public **Pest24** dataset, and (2) a **Retriever-Editor-Validator**
multi-agent workflow that turns detections into grounded, checkable recommendations.

**Current status (2026-12-23):** the detection half is complete and frozen — a YOLOv8s
baseline, a controlled ablation over single-point neck/head/loss changes, and the result
that survives them: an extra stride-4 **P2 detection head** combined with **input
upscaling**. The second half has completed **Stage A (offline local-LLM decision)** and
**Stage B (corpus + threshold semantic audit)**; Stage C (case set and multi-agent
evaluation) is paused pending the P1/P2/P3 decision recorded in
`corpus/STAGE_B_CLOSURE.md`.

## Problem

Pest24 field-trap images contain pests that occupy a tiny fraction of the frame. The
paper names *relative scale*, *instance count* and *object adhesion* as the three
factors that dominate difficulty. The smallest class, Rice planthopper, is often below
5 px at 800 × 600 and has very low recall across every variant tested here.

## Data

- **Pest24**: 25,378 annotated trap images, 24 classes. The official public release is
  **800 × 600** (the 2095 × 1944 raw images described in the paper were never released).
- **Official ImageSets split (5:2:3) plus global MD5 de-duplication** (byte-identical
  scattered duplicates, 2,280 images / 9 %, removed): **train 12,038 / val 4,697 /
  test 7,503** (24,238 after de-duplication), all 24 classes in every part. Frozen as
  version 2. Class names are in `configs/data.yaml`.
- The split IDs are published as `splits/v2.json` (image-ID lists only: no images, no
  file paths). The three lists are pairwise disjoint and cover the 24,238 images.

## Results (v2 test split, seed 0, 300-epoch budget, early stopping patience 100)

### Resolution and single-point ablations (640 baseline)

| model / change | imgsz | batch | test mAP50 | test mAP50-95 |
|---|---:|---:|---:|---:|
| YOLOv8s baseline | 640 | 8 (nbs 32) | 0.6849 | 0.4323 |
| YOLOv8s random-neck control | 640 | 8 | 0.6261 | 0.3737 |
| YOLOv8s + AFPN neck | 640 | 8 | 0.6055 | 0.3628 |
| YOLOv8s + BiFPN neck | 640 | 8 | 0.6007 | 0.3580 |
| NWD loss / SimAM / Inner-CIoU | 640 | 8 | ≤ baseline | ≤ baseline |
| **YOLOv8s baseline at native size** | **800** | **16** | **0.7043** | **0.4469** |

With the neck initialised from scratch, PAFPN still beats AFPN and BiFPN, and the
COCO pre-trained neck accounts for the remaining gap to the baseline (≈ 6 points). The
neck question is closed: none of AFPN, BiFPN, NWD, SimAM or Inner-CIoU beats the plain
pre-trained YOLOv8s.

### P2 detection head and input upscaling

| exp | imgsz | batch | epochs (best) | test mAP50 | mAP50-95 | P | R |
|---|---:|---:|---|---:|---:|---:|---:|
| R800 baseline | 800 | 16 | early stop | 0.7043 | 0.4469 | 0.7933 | 0.6601 |
| P2-800 | 800 | 16 | 178 (71) | 0.7051 | 0.4489 | 0.6588 | 0.7158 |
| P2-960-b16 | 960 | 16 | 183 (83) | 0.7207 | 0.4603 | 0.6679 | 0.7267 |
| P2-960-b8 (batch control) | 960 | 8 | 203 (103) | 0.7124 | 0.4575 | 0.7207 | 0.6896 |
| **P2-1280-b8** | 1280 | 8 | 180 (80) | **0.7294** | **0.4708** | 0.7118 | 0.7227 |

960 and 1280 are **upscaling** (interpolation) of the 800 × 600 release, not native
resolution: a 7 px target becomes ≈ 8.4 px at 960 and ≈ 11.2 px at 1280.

Hard classes, test AP50:

| class | R800 | P2-800 | 960-b16 | 960-b8 | 1280-b8 |
|---|---:|---:|---:|---:|---:|
| Rice planthopper | 0.0922 | 0.1350 | 0.1654 | 0.1817 | 0.2131 |
| Plutella xylostella | 0.0955 | 0.1427 | 0.1417 | 0.1562 | 0.1930 |
| Eight-character tiger | 0.1432 | 0.2142 | 0.3202 | 0.1758 | 0.2091 |

Size-bucketed AP on val (pycocotools COCOeval, IoU 0.5:0.95; small < 32²):

| exp | AP_small | AP_medium | AR_small |
|---|---:|---:|---:|
| R800 | 0.2956 | 0.4643 | — |
| P2-800 | 0.3077 | 0.4584 | — |
| P2-960-b16 | 0.3192 | 0.4705 | 0.5951 |
| P2-960-b8 | 0.3169 | 0.4696 | 0.5736 |
| P2-1280-b8 | 0.3192 | 0.4751 | 0.5542 |

### Reading the results

- **P2 at 800** keeps overall mAP flat (+0.09 pt) while lifting the three hardest classes
  by 46–50 % and small-object AP by 4.1 %, at the cost of precision (0.793 → 0.659) and
  a recall gain (0.660 → 0.716).
- **Upscaling** raises test mAP50 monotonically (0.7051 → 0.7207 → 0.7294), and the 1280
  run recovers precision (0.7118). The batch control shows that physical batch 16 → 8 at
  960 costs 0.83 pt, so the clean upscaling gain 960 → 1280 at batch 8 is **+1.70 pt**
  on test, not the naive +0.87 pt. On val the 960 → 1280 step at batch 8 is only
  +0.64 pt and val mAP50 is flat between 960-b16 and 1280-b8, so the gain is stated as
  "more pronounced on the test split", not "consistent across splits".
- The batch effect (measured at 960) and the resolution effect (measured at batch 8) are
  point estimates at one setting each; an interaction is possible and 1280 at batch 16
  does not fit in 24 GB.
- Small AP stops improving after 960 and small AR drops at 1280. Overall candidate:
  P2-1280-b8; small-object-recall candidate: P2-960-b16.
- Single seed; differences below ≈ 1 pt are not claimed as stable. Eight-character tiger
  (≈ 99 train instances) and Nematode trench (≈ 100) swing by 12–14 pt across configs.
  All four models were inspected on test during selection, so test is not a strictly
  untouched split; further selection should rely on val.

### Cost and test-split APs

Measured with `cost_benchmark.csv` / `test_aps.csv` (details in `results/cost_benchmark.md`
and `results/test_aps.md`). Latency was measured on the RTX 4060 Laptop development GPU
(FP16, batch 1, 200 iterations, CUDA-synced); absolute values are hardware-specific.

| Model | Input | Params (M) | GFLOPs | Inference median (ms) | End-to-end median (ms) | Peak VRAM (GB) | Test AP_small (COCOeval) |
|---|---:|---:|---:|---:|---:|---:|---:|
| R800 | 800 | 11.145 | 44.83 | 9.59 | 10.61 | 0.06 | 0.3375 |
| P2-800 | 800 | 10.866 | 61.51 | 12.35 | 13.28 | 0.11 | 0.3387 |
| P2-960 | 960 | 10.866 | 88.57 | 16.33 | 17.36 | 0.16 | 0.3442 |
| P2-1280 | 1280 | 10.866 | 157.46 | 29.71 | 28.82 | 0.18 | 0.3431 |

Test AP_small is flat between 960 and 1280 (0.3442 → 0.3431), consistent with the val
size-bucket result; COCOeval APs are reported separately from Ultralytics `model.val`.

## Weight-transfer pitfall (why three P2 runs were discarded)

Adding the P2 branch shifts the layer indices of the P3/P4/P5 neck and the Detect head
(16/18/19/21 → 22/24/25/27, Detect 22 → 28). Ultralytics loads checkpoints **by key
name**, so `model.load()` silently skipped the moved layers and the whole head; and
`YOLO(yaml)` has `self.ckpt = None`, so `Model.train` never passes manually loaded
weights to the trainer (the `weights = None if pretrained is False else self.model`
branch only runs when `self.ckpt` is set).

The valid path (`src/train/res_p2.py`): remap COCO weights with an explicit per-layer
semantic map and shape check, **save the remapped model to a `.pt`**, then reload it with
`YOLO(.pt)` and train with `pretrained=True`. Audit on the nc=24 trainer model:
319 / 437 tensors migrated; **88.9 % of trainable parameters** in the saved checkpoint
(10.866 M params; a freshly built nc=24 model would have 10.643 M / 90.76 %, but the
actual trained checkpoint keeps cv3 mid-channels at 80). Stride asserted
`[4, 8, 16, 32]`. Details in `docs/P2_experiment_log.md` and `results/audit/`.

## Repository layout

```
src/data/prepare.py              data pipeline: parse → dedup → subset → split → audit → YOLO export
src/data/make_official_split.py  official ImageSets + MD5 de-dup → frozen v2 split
src/data/export_v2.py            VOC → YOLO export for the v2 split
src/train/train_baseline_v2.py   YOLOv8s baseline (v2, 300 epochs, nbs gradient accumulation)
src/train/train_baseline_randneck.py  random-neck control (pre-training value)
src/train/train_baseline_p2.py   early P2 attempt (superseded — see pitfall above)
src/train/res_p2.py              final P2 training script (semantic re-map + .pt checkpoint)
src/train/audit_initialization.py  nc=24 transfer audit, stride assertion
src/train/final_pipeline.py      unattended 960 → 1280 launcher used on the server
src/train/afpn.py, bifpn.py, nwd_loss.py, inner_loss.py, attention.py, screen.py
src/eval/eval_perclass.py        val/test per-class AP50 (+ optional plots, predictions.json)
src/eval/eval_size_ap.py         COCO size-bucket AP from predictions.json
configs/yolov8s-p2.yaml          P2-head model config (Detect on layers 18, 21, 24, 27)
splits/v2.json                   frozen v2 split: train 12,038 / val 4,697 / test 7,503 image IDs
results/metrics.csv              recorded runs
results/perclass_5way_test.csv   24-class AP50: R800 / P2-800 / 960-b16 / 960-b8 / 1280-b8
results/perclass/                per-class val/test AP50 for each P2 run
results/size_ap_result.json      size-bucketed AP (COCOeval)
results/audit/                   437-tensor transfer report and nc=24 audit
results/cost_benchmark.*         Params / GFLOPs / latency / VRAM for the four models
results/test_aps.*               test-split COCOeval APs (small/medium) for the four models
results/annotation_overlay_check/ 28-image sampled overlay review (sheets + sample list)
docs/P2_experiment_log.md        full detection-side experiment log
docs/Early-term_报告草稿.md       early-term report draft (Chinese)
docs/Task4_plan.md               Task 4 (Retriever-Editor-Validator) architecture and corpus plan
docs/Task4_decisions.md          D1–D21 decisions: offline local LLM, threshold semantics, schema rules
docs/QHM6706-Supervision_log_Wang_Wenjie.docx  supervision log
corpus/schema.sql                initial corpus schema: thresholds, products, resistance, passages, sources
corpus/schema_v2.sql, schema_v2.patch, migrate_v1_to_v2.sql  schema v2 and migration
corpus/schema_v2.1_status_proposal.md  status-expression proposal (not implemented)
corpus/ACCEPTANCE_v0.1.md        corpus acceptance criteria
corpus/LANGUAGE_POLICY.md        evidence-language policy
corpus/STAGE_B_CLOSURE.md        Stage B closure + Stage C decision gate (P1/P2/P3)
corpus/audit/                    threshold semantic audit, S2 provenance, second-read adjudication, sign-off
corpus/build_history/, corpus/build_v0.1/  build manifests, logs, validation reports
corpus/s3_icama/                 pilot ICAMA registration tables (2,794 single-active rice products) + QC report
src/rag/llm_client.py            OpenAI-compatible LLM client (local server or API), logging + cache
src/rag/corpus_build/            ICAMA crawl, label PHI/max-use extraction, table rebuild scripts
```

## Reproducing

1. Obtain Pest24 (official release, 800 × 600) under `raw/`.
2. `pip install ultralytics pycocotools` (plus a CUDA build of `torch`).
3. Point the path constants at the top of the scripts at your data and output dirs.
4. Build the v2 split and train:

```bash
python src/data/make_official_split.py          # frozen v2 split (official + de-dup)
python src/data/export_v2.py                    # VOC → YOLO for v2
python src/train/train_baseline_v2.py --epochs 300 --imgsz 800 --batch 16 --nbs 32
python src/train/res_p2.py --imgsz 1280 --batch 8 --nbs 32 --epochs 300 --name phase2_p2_1280
```

5. Evaluate and bucket by size:

```bash
python src/eval/eval_perclass.py --weights runs/phase2_p2_1280/weights/best.pt \
    --data data/yolo_v2/data.yaml --imgsz 1280 --batch 8 --tag p2_1280 --save-json --plots
python src/eval/eval_size_ap.py --build-gt --images data/yolo_v2/images/val \
    --labels data/yolo_v2/labels/val --data data/yolo_v2/data.yaml
python src/eval/eval_size_ap.py --pred runs/detect/final_p2_1280_val/predictions.json \
    --gt results/val_gt_coco.json --tag p2_1280
```

All random steps use `seed = 0`. Training weights (`.pt`), logs and archives are kept
outside the repository due to size.

## Notes

- The data pipeline is CPU-only; training needs a GPU. P2 at 1280 with batch 8 fits in
  24 GB; batch 16 at 1280 does not.
- Ultralytics `model.val` and pycocotools `COCOeval` differ by ≈ 0.002 mAP50-95 on the
  same predictions; the two are reported separately.
- `configs/yolov8s-p2.yaml` declares `nc: 80` (COCO) so it can be built before the
  dataset yaml is known; the trainer rebuilds it with `nc = 24` from the data yaml.
- Pest24 is public for non-commercial use by the Institute of Intelligent Machines, CAS;
  see the paper (Computers and Electronics in Agriculture, 2020).
- **Licence note (Ultralytics / AGPL-3.0).** The detector code and the pre-trained
  checkpoints in this project build on the Ultralytics `ultralytics` package, which is
  released under the GNU Affero General Public License v3.0 (AGPL-3.0). Use of Ultralytics
  code and models carries the obligations of that licence. This note records the licence
  of the Ultralytics components; it does not by itself relicense every file in this
  repository under AGPL-3.0, and any redistribution of Ultralytics-derived code or
  weights must comply with AGPL-3.0.
