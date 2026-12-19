# Detection side — experiment log (v2 split, YOLOv8s)

Last updated: 2026-12-19. All numbers are on the frozen v2 test split
(train 12,038 / val 4,697 / test 7,503), seed 0, 300-epoch budget with early
stopping (patience 100), Ultralytics `model.val` as the evaluator unless stated.

## 1. Resolution sweep (baseline)

| exp | imgsz | batch | test mAP50 | test mAP50-95 |
|---|---:|---:|---:|---:|
| baseline v2 | 640 | 8 (nbs 32) | 0.6849 | 0.4323 |
| **R800 baseline** | 800 (native long edge) | 16 (nbs 32) | **0.7043** | **0.4469** |

800 is the native long edge of the official 800 × 600 release; 960 and 1280 later are
upscaling (interpolated), not native resolution.

## 2. Single-point ablations against the 640/800 baseline

| change (one at a time) | test mAP50 | beat baseline? |
|---|---:|---|
| AFPN neck | 0.6055 | no |
| BiFPN neck | 0.6007 | no |
| random-init neck (control) | 0.6261 | no — isolates pre-training value (≈6 pts) |
| NWD loss | ≤ baseline | no |
| SimAM attention | ≤ baseline | no |
| Inner-CIoU loss | ≤ baseline | no |
| **P2 detection head (stride 4)** | see below | **yes, after transfer fix** |

With the neck trained from scratch, PAFPN (0.6261) still beats AFPN (0.6055) and BiFPN
(0.6007), so the COCO pre-trained neck explains the remaining gap to 0.6849/0.7043.

## 3. P2 detection head — four attempts, three invalid

The extra stride-4 branch shifts every later layer index in the P2 YAML
(P3/P4/P5 bottom-up neck 16/18/19/21 → 22/24/25/27, Detect 22 → 28). Ultralytics loads
pre-trained weights **by key name**, so `model.load()` silently skipped the neck and the
whole head. The first three P2 runs were therefore not what they claimed to be:

| attempt | failure | status |
|---|---|---|
| 1 | name-based load only transferred 219/437 tensors (no neck bottom-up, no Detect) | invalid |
| 2 | `model.train(..., pretrained=False)` → `weights=None` → random re-init | invalid |
| 3 | `pretrained=True` but `YOLO(yaml)` has `self.ckpt is None`, so the weight-passing block in `Model.train` is skipped entirely | invalid |
| **4** | save the remapped model to a `.pt` checkpoint, reload with `YOLO(.pt)` so `self.ckpt` is set | **valid** |

The valid fix (`src/train/res_p2.py`):

1. build the P2 model from YAML;
2. copy COCO weights with an **explicit semantic map** (`remap_key`):
   backbone/top-down by identical key; bottom-up 22/24/25/27 ← standard 16/18/19/21;
   Detect `cv2` groups 1/2/3 ← standard groups 0/1/2 (P2 group 0 is new); `dfl`;
   shape check on every tensor; new P2 layers 18/19/21 and the P2 head stay random;
3. `torch.save` the remapped model and load it back with `YOLO(.pt)`;
4. train with `pretrained=True`, `imgsz`, `batch`, `nbs=32`, `seed=0`, `--name`.

Audit (`src/train/audit_initialization.py`, nc=24 model, verified on the trainer-constructed
model, stride asserted equal to `[4, 8, 16, 32]`):

- 319 / 437 tensors semantically migrated (backbone 162, top-down 48, bottom-up 60,
  Detect cv2 42, DFL 1, matching BN counters 6);
- 30 tensors shape-mismatched (cv3 mid-layers: source channels 128 vs 80 in the saved
  P2 model), 6 final classification layers (nc 80 → 24), 82 new P2 tensors (random by
  design);
- **88.9 % of trainable parameters in the saved checkpoint** (9,659,504 / 10,866,192).
  Corrected 2026-12-20: the earlier 90.76 % (9,659,504 / 10,643,216) was computed on a
  freshly constructed `DetectionModel(cfg, nc=24)`, whose cv3 mid-channels are 64; the
  checkpoint that training actually saved has cv3 mid-channels 80 and 10,866,192
  parameters (confirmed by the fused summary in the log: 10,855,536). The tensor counts
  (319 OK / 30 shape / 88 none) are unchanged. The 88.74 % printed in the training log
  uses the nc=80 pre-migration model (10,905,718 state_dict elements) as denominator
  and should not be mixed with either figure.
- `Transferred 429/437 items` in the log is a key+shape count including BN buffers, not
  429 semantically correct tensors.
- The optimizer actually used is MuSGD (lr 0.01, momentum 0.9); `args.yaml` records the
  requested `momentum=0.937`, which the `auto` optimizer ignores.

Evidence that transfer reached training: log shows `Transferred 429/437` and initial box
loss drops from ~4.3 (random) to 1.7–2.5.

## 4. P2 and input upscaling — final matrix (test)

| exp | imgsz | batch | epochs run (best) | mAP50 | mAP50-95 | P | R |
|---|---:|---:|---|---:|---:|---:|---:|
| R800 baseline | 800 | 16 | early-stop | 0.7043 | 0.4469 | 0.7933 | 0.6601 |
| P2-800 | 800 | 16 | 178 (71) | 0.7051 | 0.4489 | 0.6588 | 0.7158 |
| P2-960-b16 | 960 | 16 | 183 (83) | 0.7207 | 0.4603 | 0.6679 | 0.7267 |
| P2-960-b8 (control) | 960 | 8 | 203 (103) | 0.7124 | 0.4575 | 0.7207 | 0.6896 |
| P2-1280-b8 | 1280 | 8 | 180 (80) | **0.7294** | **0.4708** | 0.7118 | 0.7227 |

Val best (Ultralytics): P2-800 0.6704/0.4324; 960-b16 0.6815/0.4463; 960-b8 0.6750/0.4376;
1280-b8 0.6816/0.4494. Val mAP50 is flat between 960 and 1280; val mAP50-95 keeps rising.

### Batch control (the 960-b8 run)

1280 could only run at physical batch 8 on 24 GB, while 960 ran at 16. The control run
holds imgsz at 960 and drops batch to 8:

| contrast | variable | ΔmAP50 | ΔmAP50-95 |
|---|---|---:|---:|
| 960-b8 vs 960-b16 | batch 16 → 8 | −0.0083 | −0.0028 |
| 1280-b8 vs 960-b8 | imgsz 960 → 1280 (same batch 8) | **+0.0170** | +0.0133 |
| 1280-b8 vs 960-b16 | both change (naive contrast) | +0.0087 | +0.0105 |

So the smaller batch is a penalty, not a bonus: the true upscaling gain 960 → 1280 at
fixed batch 8 is +1.70 pt, larger than the naive +0.87 pt. Caveat: the batch effect is
assumed transferable across imgsz (1280 at batch 16 does not fit in 24 GB).

## 5. Hard classes (test AP50)

| class | R800 | P2-800 | 960-b16 | 960-b8 | 1280-b8 |
|---|---:|---:|---:|---:|---:|
| Rice planthopper (class 0) | 0.0922 | 0.1350 | 0.1654 | 0.1817 | 0.2131 |
| Plutella xylostella (class 11) | 0.0955 | 0.1427 | 0.1417 | 0.1562 | 0.1930 |
| Eight-character tiger (class 16) | 0.1432 | 0.2142 | 0.3202 | 0.1758 | 0.2091 |

Eight-character tiger (≈99 train instances) and Nematode trench (≈100) swing by 12–14 pt
between configurations; their per-config numbers are not a stable signal.

## 6. Size-bucketed AP (val, pycocotools COCOeval, IoU 0.5:0.95)

GT val boxes: small 17,906 (58 %) / medium 13,077 (42 %) / large 1 (not interpretable).

| exp | AP_small | AP_medium | AR_small |
|---|---:|---:|---:|
| R800 | 0.2956 | 0.4643 | — |
| P2-800 | 0.3077 | 0.4584 | — |
| P2-960-b16 | **0.3192** | 0.4705 | **0.5951** |
| P2-960-b8 | 0.3169 | 0.4696 | 0.5736 |
| P2-1280-b8 | **0.3192** | **0.4751** | 0.5542 |

COCOeval mAP50-95 differs from Ultralytics `model.val` by ≈0.002 (0.4444 vs 0.4463 for
960-b16; 0.4483 vs 0.4502 for 1280-b8) because the evaluators differ. Keep the two
reporting channels separate.

## 7. Reading

- P2 at 800: overall mAP flat (+0.09 pt), three hard classes +46 % to +50 %, small AP
  +4.1 %, medium −1.3 %. Gain is recall-driven (R +5.6 pt, P −13.4 pt).
- Upscaling 800 → 960 → 1280: test mAP50 rises 0.7051 → 0.7207 → 0.7294; after removing
  the batch confound the 960 → 1280 step is +1.70 pt on test, but only +0.64 pt on val
  (and val mAP50 is flat between 960-b16 and 1280-b8). The claim is therefore "under the
  batch-8 configuration, 960 → 1280 improves test detection performance, with the gain
  more pronounced on the test split", not "consistently across splits". Precision
  recovers at 1280 (0.7118) while recall stays ~0.72.
- The two effects are measured at one setting each (batch effect at 960, resolution
  effect at batch 8); they are not assumed constant across imgsz (an interaction is
  possible and 1280 at batch 16 does not fit in 24 GB).
- Small AP stops improving after 960 (0.3192 at both), and small AR drops at 1280
  (0.5951 → 0.5542). Small AR is an aggregate: it does not mean every class loses small
  objects; a per-class size breakdown would be needed to locate the cause.
- Overall candidate: 1280-b8. Small-object recall candidate: 960-b16.
- Single seed, no repeats; differences under ~1 pt are within noise and should not be
  read as stable effects. All four models were looked at on test during selection, so
  test is no longer a strictly untouched confirmation split; model choice should rest
  on val and test used only for reporting.

## 8. Files

- `src/train/res_p2.py` — final P2 training script (semantic remap + `.pt` checkpoint path)
- `src/train/audit_initialization.py` — nc=24 transfer audit + stride assertion
- `src/train/final_pipeline.py` — unattended 960 → 1280 launcher used on the server
- `src/eval/eval_perclass.py`, `src/eval/eval_size_ap.py` — evaluation and size buckets
- `results/metrics.csv` — recorded runs (adds R800, P2-800, 960-b16, 960-b8, 1280-b8)
- `results/perclass_5way_test.csv`, `results/perclass/*.csv` — per-class AP50
- `results/size_ap_result.json` — size buckets
- `results/audit/` — 437-tensor transfer report and nc=24 audit summary
