# Early-term Progress Report — 草稿（v4，标记 spec 出入 + 官方划分 v2 + 全量重训口径）

> 提交前核对：页数 ≤5、删除模板英文指导语、空白填全。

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

This project combines two lines of work that do not often meet. One is object detection for very small pests. The other is generating grounded, checkable advice in text. Detection can say what is present, but it cannot say what to do about it, and the text side usually does not reach the local facts that the advice depends on.

### 1. Pest detection for very small objects

Pest24 (Wang et al., 2020) is the usual benchmark here: 25,378 field-trap images in 24 classes, with a long-tailed distribution from 53,347 instances for *Anomala corpulenta* down to 108 for *Holotrichia oblita*. The paper breaks the difficulty into three factors, relative scale, instance count and object adhesion, and notes that several detectors only reached their best results after the anchor sizes were reduced below the defaults. The very small object scale is therefore the core problem, and any method that keeps fine, high-resolution detail is worth testing.

YOLO is a strong and reproducible baseline for this task (Li et al., 2025). The specialised Pest24 detectors go further but change the whole model at once. Pest-YOLO (Wen et al., 2022) reports 69.59% mAP using an improved confidence loss and a box confluence step, and LCFANet (Huang et al., 2025) reports around 70% mAP with a lightweight cross-level feature-aggregation network. Because both change several parts together, it is hard to say which change caused the gain. This is something the experimental design of this project controls for directly.

The feature pyramid is the clearest place to improve small-object accuracy. FPN passes high-level semantics down to the low levels, and PAFPN adds a bottom-up path on top, but both only fuse neighbouring levels. Detail from the high-resolution low levels and semantics from the high levels both get worn down on the long path between them. AFPN (Yang et al., 2023) fuses non-neighbouring levels instead, and does it step by step: it fuses the two lowest levels first, then brings in the higher levels one at a time, and finishes with adaptive spatial fusion, where each spatial location learns its own weights over the levels before they are summed. Each fusion step is followed by a small residual unit. On MS COCO the authors report the largest gain on small objects (AP_s) among the pyramids they compare, at the lowest FLOPs. Since AFPN changes only the neck and keeps the backbone and head fixed, it is the smallest change worth testing against a YOLOv8 baseline.

### 2. Retrieval-augmented generation

A detector gives a label and a box, not a recommendation. Large language models can write the recommendation, but their built-in knowledge is general and dated. They cannot know a local and recent fact such as the pesticide-resistance status of one farm, and they tend to invent facts when pushed (Shi et al., 2025). Retrieval-augmented generation grounds the model in a corpus and is now the common fix, but the basic version retrieves unconditionally and trusts whatever comes back.

Several later variants are more careful. Self-RAG (Asai et al., 2023) lets the model decide when to retrieve and then critiques its own output with reflection tokens, so retrieval is only used where it helps. Corrective RAG (Yan et al., 2024) adds a small evaluator that scores the retrieved passages and falls back to web search when they are not usable. On the evaluation side, SelfCheckGPT (Manakul et al., 2023) detects hallucinations by sampling several responses and checking how much they agree, without needing any external resource. The point these works make for this project is simple. In a domain where a wrong number means a mistimed treatment, generation alone is not enough: each claim has to be checkable against a source, and a claim with no source should be flagged rather than shown as advice.

### 3. LLM multi-agent systems for pest advice

The closest existing system is PestMA (Shi et al., 2025), a multi-agent pipeline for pest management built around an editorial workflow. An Editor writes the advice, a Retriever gathers external knowledge to fill the Editor's gaps, and a Validator checks the result, which lifts accuracy to 92.6% after validation. PestMA shows that splitting the work across roles helps, but the authors also list two limitations. The first is that it relies only on live web search and would benefit from retrieval-augmented generation over a domain-specific, versioned knowledge base. That is exactly the direction this project takes: the same three roles, but running over a frozen, versioned local corpus where every claim can be resolved back to a passage.

### The gap

Detection reports what is present and where, not what should be done. Large language models can supply the second half, but they do not reach local or recent facts, and an answer without a source cannot be trusted where a mistake means a mistimed treatment. This project therefore targets a traceable line from image to action: a detector that keeps small-object detail, and a three-agent workflow over a frozen corpus where every recommendation resolves to a passage. A claim without a source is treated as unsupported.

## Summary of progress

Progress follows the Gantt chart in the specification. Task 1, the literature search across detection, retrieval-augmented generation and multi-agent methods, is complete and consolidated in the review above.

**Task 2, dataset, is complete.** Pest24 was obtained and checked against the per-class instance counts in the paper: 25,378 images and 192,424 boxes across 24 classes match the published Table 2 exactly, except one class which differs by two instances, where the released annotation file is treated as ground truth. Three findings differ from the specification and are marked in bold for clarity.

1. **Resolution — the official public release is 800 × 600, not the 2095 × 1944 stated in the specification.** The full-resolution images were never made public, and every published baseline uses the 800 × 600 version. *The 2095 × 1944 figure in the specification was copied from the Pest24 paper's abstract, whereas the actual download is the reduced 800 × 600 release.*
2. **Split — the official release does provide a test set (7,600 images), contrary to the specification's statement that only training and validation were released.** The official ratio is 5:2:3, not the 6:2:2 stated in the specification. *That statement was also taken from the Pest24 paper; the downloaded archive in fact contains a test.txt inside its ImageSets folder.*
3. **Duplicates — the duplicates found are byte-identical scattered files (2,280 images, 9%), not the near-identical consecutive frames assumed in the specification.** One image per group was kept. *The specification inferred near-identical duplicates from the trap-camera setup; MD5 hashing showed they are byte-identical scattered files instead.*

The final split therefore uses the official ImageSets with global MD5 de-duplication, giving **train 12,038 / validation 4,697 / test 7,503 images (24,238 after de-duplication)**, with all 24 classes present in every part. The split is frozen as version 2 and released with the code, and the annotations were converted from VOC to YOLO format for training.

**Task 3, the baseline and neck comparison, is complete.** A YOLOv8s baseline was trained by transfer learning at 640 × 640 for 300 epochs on the full de-duplicated version-2 split (train 12,038 images), reaching mAP50 = 0.685 and mAP50-95 = 0.425 on the frozen test set. This sits close to the published YOLOv8s result on Pest24 (about 70% mAP@0.5), with the remaining gap explained by a smaller effective batch (8, gradient-accumulated to 32, against the literature's 32) and the 5:2:3 split against their 6:2:2. The smallest classes stay the hard part: Rice planthopper remains near zero (mAP50 = 0.058) and Plutella xylostella reaches 0.083.

Six single-point changes were then tested against this baseline, each keeping everything else fixed: the AFPN neck, the BiFPN neck, an extra P2 detection head, the NWD loss, SimAM attention and the Inner-CIoU loss. None of them beat the baseline. The fair comparison is the clearest part. With the neck initialised from scratch, PAFPN (mAP50 = 0.626) still beats AFPN (0.606) and BiFPN (0.601), and the pre-trained neck accounts for the rest of the gap to the baseline (0.685 against 0.626, about 6 points). The conclusion is that the original pre-trained YOLOv8s is already the best setting for this data, and the very small targets are limited by the data and labels rather than by the network. This negative result is reported as-is because it closes the neck question cleanly. Published figures such as Pest-YOLO's 69.59 and LCFANet's 70 are not directly comparable to these numbers, since they use their own training and metric settings.

The project is under version control in a public repository holding the split files, the data pipeline, the training script and the recorded results, so every figure in this report can be reproduced.

## On schedule as per GANTT chart?

Yes. Task 2 is complete within its window, and Task 3 is ahead of schedule: the baseline and the neck comparison, which the chart places in January, are already finished. Task 4, the recommendation workflow, is not yet due.

## Next steps

Until the mid-term report in March, in order:

1. Finalise the background chapter from the review above (Task 1).
2. Close the detection side (Task 3): the pre-trained YOLOv8s baseline is kept as the final detector. A super-resolution-assisted variant is the only remaining option if the very small targets are to be pushed further, and it is only attempted if time allows.
3. Start the trusted, frozen corpus for the Retriever-Editor-Validator workflow, and build the three-agent recommendation pipeline over it (Task 4). This is now the main line of work, since the detection side is settled.

---

## References

- Asai, A., Wu, Z., Wang, Y., Sil, A. and Hajishirzi, H. (2023) 'Self-RAG: learning to retrieve, generate, and critique through self-reflection', arXiv preprint arXiv:2310.11511.
- Huang, S., Tian, Y., Tan, Y. and Liang, Z. (2025) 'LCFANet: a novel lightweight cross-level feature aggregation network for small agricultural pest detection', Agronomy, 15(5).
- Li, Y., Jiang, X., Jin, G. and Gong, G. (2025) 'YOLO-based agricultural pest detection: a systematic performance analysis', in ICIC 2025: International Conference on Intelligent Computing. Lecture Notes in Computer Science, 15855. Singapore: Springer, pp. 205–216. doi: 10.1007/978-981-96-9908-7_17.
- Manakul, P., Liusie, A. and Gales, M. J. F. (2023) 'SelfCheckGPT: zero-resource black-box hallucination detection for generative large language models', arXiv preprint arXiv:2303.08896.
- Shi, H., Li, S., Yuan, Z. and Yang, P. (2025) 'PestMA: LLM-based multi-agent system for informed pest management', arXiv preprint arXiv:2504.09855.
- Wang, Q.-J., Zhang, S.-Y., Dong, S.-F., Zhang, G.-C., Yang, J., Li, R. and Wang, H.-Q. (2020) 'Pest24: a large-scale very small object data set of agricultural pests for multi-target detection', Computers and Electronics in Agriculture, 175, 105585. doi: 10.1016/j.compag.2020.105585.
- Wen, C., Chen, H., Ma, Z., Zhang, T., Yang, C., Su, H. and Chen, H. (2022) 'Pest-YOLO: a model for large-scale multi-class dense and tiny pest detection and counting', Frontiers in Plant Science, 13.
- Yan, S.-Q., Gu, J.-C., Zhu, Y. and Ling, Z.-H. (2024) 'Corrective retrieval augmented generation', arXiv preprint arXiv:2401.15884.
- Yang, G., Lei, J., Zhu, Z., Cheng, S., Feng, Z. and Liang, R. (2023) 'AFPN: asymptotic feature pyramid network for object detection', arXiv preprint arXiv:2306.15988.
- Yue, X., Li, X., Wang, F., Chen, Z., Hua, H., Yang, F. and Liu, C. (2026) 'IoT-machine vision integrated lightweight deep learning for pest recognition and density estimation in paddy fields', Signal, Image and Video Processing, 20, 569. doi: 10.1007/s11760-026-05556-3.
