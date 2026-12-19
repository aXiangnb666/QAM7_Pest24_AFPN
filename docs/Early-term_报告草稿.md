# Early-term Progress Report — 草稿（v6，按 12-09 Webinar 要求：Vancouver 引用 + 9 refs + 模板结构）

> 提交前核对：页数 ≤5（估算 ~4.3 页，以 Word 实际为准）、模板方括号指导语已删除、空白填全、Vancouver 数字引用 [1]-[9] 按出现顺序编号。
> 对应 docx：`Early-term Progress Report Template-20261016/Early_Term_Progress_Report_Wang_Wenjie_v6.docx`

---

**北京邮电大学 本科毕业设计（论文）初期进度报告 / Project Early-term Progress Report**

| 栏目 | 内容 |
|---|---|
| School 学院 | Queen Mary School Hainan |
| Programme 专业 | Digital Media Technology |
| Family name 姓 | Wang |
| First Name 名 | Wenjie |
| BUPT number BUPT 学号 | 2023213829 |
| QM number QM 学号 | 231237055 |
| Class 班级 | 2023217705 |
| Project Title 论文题目 | Designing a Vision-Language Multi-Agent AI System for Reliable Agricultural Pest Management |

---

## Literature review

This project combines two lines of work that do not often meet. One is object detection for very small pests. The other is generating grounded, checkable advice in text. Detection can say what is present, but it cannot say what to do about it, and the text side usually does not reach the local facts that the advice depends on. In pest management a missed detection or an unverifiable recommendation leads to a mistimed treatment, so both halves of the problem matter.

### 1. Pest detection for very small objects

Pest24 [1] is the usual benchmark here: 25,378 field-trap images in 24 classes, with a long-tailed distribution from 53,347 instances for *Anomala corpulenta* down to 108 for *Holotrichia oblita*. The paper breaks the difficulty into three factors, relative scale, instance count and object adhesion, and notes that several detectors only reached their best results after the anchor sizes were reduced below the defaults. The very small object scale is therefore the core problem, and any method that keeps fine, high-resolution detail is worth testing.

YOLO is a strong and reproducible baseline for this task [2]. The specialised Pest24 detectors go further but change the whole model at once. Pest-YOLO [3] reports 69.59% mAP using an improved confidence loss and a box confluence step, and LCFANet [4] reports around 70% mAP with a lightweight cross-level feature-aggregation network. Because both change several parts together, it is hard to say which change caused the gain. This is something the experimental design of this project controls for directly.

The feature pyramid is the clearest place to improve small-object accuracy. FPN passes high-level semantics down to the low levels, and PAFPN adds a bottom-up path on top, but both only fuse neighbouring levels. Detail from the high-resolution low levels and semantics from the high levels both get worn down on the long path between them. AFPN [5] fuses non-neighbouring levels instead, and does it step by step: it fuses the two lowest levels first, then brings in the higher levels one at a time, and finishes with adaptive spatial fusion, where each spatial location learns its own weights over the levels before they are summed. Each fusion step is followed by a small residual unit. On MS COCO the authors report the largest gain on small objects (AP_s) among the pyramids they compare, at the lowest FLOPs. Since AFPN changes only the neck and keeps the backbone and head fixed, it is the smallest change worth testing against a YOLOv8 baseline.

### 2. Retrieval-augmented generation

A detector gives a label and a box, not a recommendation. Large language models can write the recommendation, but their built-in knowledge is general and dated. They cannot know a local and recent fact such as the pesticide-resistance status of one farm, and they tend to invent facts when pushed [6]. Retrieval-augmented generation grounds the model in a corpus and is now the common fix, but the basic version retrieves unconditionally and trusts whatever comes back.

Several later variants are more careful. Self-RAG [7] lets the model decide when to retrieve and then critiques its own output with reflection tokens, so retrieval is only used where it helps. Corrective RAG [8] adds a small evaluator that scores the retrieved passages and falls back to web search when they are not usable. On the evaluation side, SelfCheckGPT [9] detects hallucinations by sampling several responses and checking how much they agree, without needing any external resource. The point these works make for this project is simple. In a domain where a wrong number means a mistimed treatment, generation alone is not enough: each claim has to be checkable against a source, and a claim with no source should be flagged rather than shown as advice.

### 3. LLM multi-agent systems for pest advice

The closest existing system is PestMA [6], a multi-agent pipeline for pest management built around an editorial workflow. An Editor writes the advice, a Retriever gathers external knowledge to fill the Editor's gaps, and a Validator checks the result, which lifts accuracy to 92.6% after validation. PestMA shows that splitting the work across roles helps, but the authors also list two limitations. The first is that it relies only on live web search and would benefit from retrieval-augmented generation over a domain-specific, versioned knowledge base. That is exactly the direction this project takes: the same three roles, but running over a frozen, versioned local corpus where every claim can be resolved back to a passage.

### The gap

Detection reports what is present and where, not what should be done. Large language models can supply the second half, but they do not reach local or recent facts, and an answer without a source cannot be trusted where a mistake means a mistimed treatment. This project therefore targets a traceable line from image to action: a detector that keeps small-object detail, and a three-agent workflow over a frozen corpus where every recommendation resolves to a passage. A claim without a source is treated as unsupported.

## Summary of progress

Progress follows the Gantt chart in the Specification Report. Task 1, the literature search across detection, retrieval-augmented generation and multi-agent methods, is complete and consolidated in the review above.

**Task 2, dataset, is complete.** Pest24 was obtained and checked against the per-class instance counts in the paper: 25,378 images and 192,424 boxes across 24 classes match the published Table 2 exactly, except one class which differs by two instances, where the released annotation file is treated as ground truth. Three findings differ from the specification and are marked in bold for clarity.

1. **Resolution — the official public release is 800 × 600, not the 2095 × 1944 stated in the specification.** The full-resolution images were never made public, and every published baseline uses the 800 × 600 version. *The 2095 × 1944 figure in the specification was copied from the Pest24 paper's abstract, whereas the actual download is the reduced 800 × 600 release.*
2. **Split — the official release does provide a test set (7,600 images), contrary to the specification's statement that only training and validation were released.** The official ratio is 5:2:3, not the 6:2:2 stated in the specification. *That statement was also taken from the Pest24 paper; the downloaded archive in fact contains a test.txt inside its ImageSets folder.*
3. **Duplicates — the duplicates found are byte-identical scattered files (2,280 images, 9%), not the near-identical consecutive frames assumed in the specification.** One image per group was kept. *The specification inferred near-identical duplicates from the trap-camera setup; MD5 hashing showed they are byte-identical scattered files instead.*

The final split therefore uses the official ImageSets with global MD5 de-duplication, giving **train 12,038 / validation 4,697 / test 7,503 images (24,238 after de-duplication)**, with all 24 classes present in every part. The split is frozen as version 2 and released with the code, and the annotations were converted from VOC to YOLO format for training.

**Task 3, the baseline and the detection-head comparison, is complete.** A YOLOv8s baseline was trained by transfer learning at 800 × 800 (the native long edge, chosen after a resolution sweep from 640) for 300 epochs on the full de-duplicated version-2 split, reaching mAP50 = 0.7043 and mAP50-95 = 0.4469 on the frozen test set. This sits at the published YOLOv8s result on Pest24. The smallest classes remain the hard part: Rice planthopper reaches 0.092 and Plutella xylostella 0.096.

Five single-point changes were then tested against this baseline, each keeping everything else fixed: the AFPN neck, the BiFPN neck, the NWD loss, SimAM attention and the Inner-CIoU loss. None of them beat the baseline. With the neck initialised from scratch, PAFPN (mAP50 = 0.626) still beats AFPN (0.606) and BiFPN (0.601), and the pre-trained neck accounts for the rest of the gap to the baseline (about 6 points). This closes the neck and loss questions cleanly.

A sixth change, an extra P2 detection head at stride 4, was the one that helped, but only after a subtle fix. The first P2 runs were inconclusive because the extra branch shifted the later layer indices, and Ultralytics' name-based weight loading silently skipped most of the COCO pre-trained weights, so the P2 model was effectively trained from scratch. Once the transfer was repaired with an explicit per-layer mapping (319 of 437 tensors, 90.8% of trainable parameters), the fair comparison became clear. P2 keeps the overall mAP50 essentially unchanged (0.7051 against 0.7043) while lifting the three hardest classes substantially: Rice planthopper from 0.092 to 0.135 (+46%), Plutella xylostella from 0.096 to 0.143 (+49%), and Eight-character tiger from 0.143 to 0.214 (+50%). A size-based breakdown confirms the gain lands where it should: AP on small objects (area < 32²) rises by 4.1% while medium objects are essentially unchanged (−1.3%). The precision–recall trade-off is real — Recall rises from 0.660 to 0.716 while Precision falls from 0.793 to 0.659 — so the head detects more of the small pests but also adds false positives. This is the key positive result of the detection side: keeping high-resolution shallow detail recovers the very small pests that the standard head misses.

Two further runs with the same P2 head and the input upscaled to 960 and 1280 raise the test mAP50 to 0.7207 and 0.7294, and the 1280 run recovers precision (0.712); it used a smaller physical batch (8 against 16), so a matched control is planned.

The project is under version control in a public repository holding the split files, the data pipeline, the training script and the recorded results, so every figure in this report can be reproduced.

## On schedule as per GANTT chart?

Yes. Task 1 and Task 2 are complete within their windows, and Task 3 is ahead of schedule: the baseline and the detection-head comparison, which the chart places in January, are already finished. Task 4, the recommendation workflow, is not yet due.

## Next steps

The Mid-Term Targets in the Specification Report (March 2027) set three deliverables: a documented Pest24 partition released with the split files; a trained YOLOv8 baseline reported per class; and a trained small-object variant with an accuracy-and-cost comparison on the same partition. The next steps, in the order of the Gantt chart, are:

1. Task 1 (Gantt: review finalised, December). Finalise the background chapter from the literature review above.
2. Task 3 (Gantt: baseline and detection-head comparison, January–February). Close the detection side. The stride-4 P2 head, which lifts the three hardest classes without lowering overall mAP, replaces AFPN as the small-object variant and carries the accuracy-and-cost comparison. One control run (P2 at 960 with batch 8) is completed first to separate the effect of input size from that of batch size. A super-resolution-assisted variant is attempted only if time allows.
3. Task 4 (Gantt: trusted corpus, February; three-agent pipeline, March). Build the frozen, versioned corpus for the Retriever–Editor–Validator workflow and wire the three agents end to end so that every recommendation resolves to a passage. This is the main line of work up to the mid-term viva.
4. Mid-term report and slides (Gantt: 1 and 3 March), with the supervision log updated after each weekly meeting.

---

## References (Vancouver, numbered in order of appearance)

[1] Wang QJ, Zhang SY, Dong SF, Zhang GC, Yang J, Li R, et al. Pest24: a large-scale very small object data set of agricultural pests for multi-target detection. Computers and Electronics in Agriculture. 2020;175:105585. doi:10.1016/j.compag.2020.105585.

[2] Li Y, Jiang X, Jin G, Gong G. YOLO-based agricultural pest detection: a systematic performance analysis. In: ICIC 2025: International Conference on Intelligent Computing. Lecture Notes in Computer Science, vol 15855. Singapore: Springer; 2025. p. 205–216. doi:10.1007/978-981-96-9908-7_17.

[3] Wen C, Chen H, Ma Z, Zhang T, Yang C, Su H, et al. Pest-YOLO: a model for large-scale multi-class dense and tiny pest detection and counting. Frontiers in Plant Science. 2022;13:973985. doi:10.3389/fpls.2022.973985.

[4] Huang S, Tian Y, Tan Y, Liang Z. LCFANet: a novel lightweight cross-level feature aggregation network for small agricultural pest detection. Agronomy. 2025;15(5):1168. doi:10.3390/agronomy15051168.

[5] Yang G, Lei J, Zhu Z, Cheng S, Feng Z, Liang R. AFPN: asymptotic feature pyramid network for object detection. arXiv:2306.15988 [Preprint]. 2023. Available from: https://arxiv.org/abs/2306.15988

[6] Shi H, Li S, Yuan Z, Yang P. PestMA: LLM-based multi-agent system for informed pest management. arXiv:2504.09855 [Preprint]. 2025. Available from: https://arxiv.org/abs/2504.09855

[7] Asai A, Wu Z, Wang Y, Sil A, Hajishirzi H. Self-RAG: learning to retrieve, generate, and critique through self-reflection. arXiv:2310.11511 [Preprint]. 2023. Available from: https://arxiv.org/abs/2310.11511

[8] Yan SQ, Gu JC, Zhu Y, Ling ZH. Corrective retrieval augmented generation. arXiv:2401.15884 [Preprint]. 2024. Available from: https://arxiv.org/abs/2401.15884

[9] Manakul P, Liusie A, Gales MJF. SelfCheckGPT: zero-resource black-box hallucination detection for generative large language models. arXiv:2303.08896 [Preprint]. 2023. Available from: https://arxiv.org/abs/2303.08896
