# -*- coding: utf-8 -*-
"""Two-layer target mapping for S3 product_uses (review artefact; no DB write).

Layer 1 (detection class): Pest24 class id used ONLY for detection-class linkage.
Layer 2 (agricultural target): species/group actually registered on the label;
species-level labels stay separate; broad words stay ambiguous.

Output: ../../corpus/extraction/S3_target_mapping/target_mapping_v2.csv
        ../../corpus/extraction/S3_target_mapping/target_mapping_counts.csv
        ../../corpus/extraction/S3_target_mapping/product_uses_v2_preview.csv
"""
import csv
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(ROOT, "corpus", "sources", "raw", "S3_ICAMA", "product_uses_pilot.csv")
OUT = os.path.join(ROOT, "corpus", "extraction", "S3_target_mapping")
os.makedirs(OUT, exist_ok=True)

# target_raw: (detect_class, detect_class_status, target_normalized, target_status, note)
MAP = {
    "稻飞虱": (0, "exact", "稻飞虱", "group", "Pest24 类 0 为广义 Rice planthopper；农业靶标保留群体名，不当作某一具体种"),
    "褐飞虱": (0, "broad", "褐飞虱", "exact", "检测类 0 为粗类；农业靶标按具体种保留"),
    "灰飞虱": (0, "broad", "灰飞虱", "exact", "检测类 0 为粗类；农业靶标按具体种保留"),
    "白背飞虱": (0, "broad", "白背飞虱", "exact", "检测类 0 为粗类；农业靶标按具体种保留"),
    "飞虱": (0, "broad", "", "ambiguous", "泛称：可触发稻飞虱类调查，但不得据此选具体种阈值/产品"),
    "稻纵卷叶螟": (1, "exact", "稻纵卷叶螟", "exact", ""),
    "三化螟": (2, "exact", "三化螟", "exact", ""),
    "二化螟": (9, "exact", "二化螟", "exact", ""),
    "大螟": (5, "exact", "大螟", "exact", ""),
    "螟虫": ("", "ambiguous", "", "ambiguous", "泛称：不得自动归入二化螟/三化螟/大螟"),
}
UNMAPPED_NOTE = "不在 Pest24 24 类检测类别中；无具体农业靶标证据前保持 unmapped"


def main():
    rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    counter = Counter(r["target"] for r in rows)
    mapping_rows = []
    for target, n in sorted(counter.items(), key=lambda x: (-x[1], x[0])):
        if target in MAP:
            dc, dcs, tn, ts, note = MAP[target]
        else:
            dc, dcs, tn, ts, note = "", "unmapped", "", "unmapped", UNMAPPED_NOTE
        mapping_rows.append({
            "target_raw": target, "uses_rows": n,
            "detect_class": dc, "detect_class_id_label": {"0": "Rice planthopper", "1": "Rice Leaf Roller",
                                                         "2": "Striped rice borer", "5": "Meadow borer",
                                                         "9": "Stem borer"}.get(str(dc), ""),
            "detect_class_status": dcs, "target_normalized": tn, "target_status": ts, "note": note,
        })
    with open(os.path.join(OUT, "target_mapping_v2.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["target_raw", "uses_rows", "detect_class", "detect_class_id_label",
                                          "detect_class_status", "target_normalized", "target_status", "note"])
        w.writeheader(); w.writerows(mapping_rows)

    # preview of product_uses with both layers
    lookup = {m["target_raw"]: m for m in mapping_rows}
    prev = []
    for r in rows:
        m = lookup[r["target"]]
        prev.append({"reg_no": r["reg_no"], "crop_raw": r["crop"], "crop_normalized": "rice",
                     "crop_status": "exact", "target_raw": r["target"], "detect_class": m["detect_class"],
                     "detect_class_status": m["detect_class_status"], "target_normalized": m["target_normalized"],
                     "target_status": m["target_status"], "dose_raw": r["dose"], "method_raw": r["method"]})
    with open(os.path.join(OUT, "product_uses_v2_preview.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(prev[0].keys()))
        w.writeheader(); w.writerows(prev)

    st = Counter(p["target_status"] for p in prev)
    dst = Counter(p["detect_class_status"] for p in prev)
    with open(os.path.join(OUT, "target_mapping_counts.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["layer", "status", "uses_rows"])
        for k, v in st.items():
            w.writerow(["agricultural_target", k, v])
        for k, v in dst.items():
            w.writerow(["detection_class", k, v])
    print("uses rows", len(rows), "distinct targets", len(counter))
    print("target_status", dict(st))
    print("detect_class_status", dict(dst))
    for m in mapping_rows:
        print(f"  {m['target_raw']}\t{m['uses_rows']}\tdet={m['detect_class']}/{m['detect_class_status']}\t"
              f"tgt={m['target_normalized'] or '-'}/{m['target_status']}")


if __name__ == "__main__":
    main()
