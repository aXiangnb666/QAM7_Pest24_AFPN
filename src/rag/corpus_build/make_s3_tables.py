# -*- coding: utf-8 -*-
"""Rebuild the pilot S3 tables from the archived ICAMA records.

Input : ../corpus/sources/raw/S3_ICAMA/records_final.jsonl.gz
Output: ../corpus/sources/raw/S3_ICAMA/products_pilot.csv
        ../corpus/sources/raw/S3_ICAMA/product_uses_pilot.csv

Checks: reg_no unique; label extraction re-run from tag_sections equals stored label.
"""
import csv
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract13 import extract_rice_label  # noqa: E402

_cands = [
    os.environ.get("S3_DIR", ""),
    os.path.join(HERE, "..", "..", "corpus", "sources", "raw", "S3_ICAMA"),
    os.path.join(HERE, "..", "..", "..", "corpus", "s3_icama"),
]
S3 = next((os.path.normpath(c) for c in _cands if c and os.path.exists(os.path.join(c, "records_final.jsonl.gz"))), None)
if S3 is None:
    raise SystemExit("records_final.jsonl.gz not found; set S3_DIR")
SRC = os.path.join(S3, "records_final.jsonl.gz")


def clean(x):
    return (x or "").replace("\n", " ").strip()


def main():
    recs = []
    with gzip.open(SRC, "rt", encoding="utf-8") as fh:
        for ln in fh:
            recs.append(json.loads(ln))
    assert len({r["reg_no"] for r in recs}) == len(recs), "duplicate reg_no"
    mism = 0
    for r in recs:
        lab = extract_rice_label(r.get("tag_sections", {}), r["detail"]["uses"])
        if lab != r["label"]:
            mism += 1
    print("records", len(recs), "label_mismatch", mism)
    recs.sort(key=lambda x: x["reg_no"])

    with open(os.path.join(S3, "products_pilot.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reg_no", "product_name", "active_ingredient", "active_content", "formulation",
                    "category", "toxicity", "registrant", "first_approved", "valid_until",
                    "rice_targets", "rice_doses", "rice_methods",
                    "phi_days", "phi_status", "phi_values", "phi_evidence",
                    "max_uses", "max_uses_status", "max_uses_values", "max_uses_evidence",
                    "label_resistance_note", "query_terms", "source_id", "accessed_at"])
        for r in recs:
            d, l = r["detail"], r["label"]
            rice = [u for u in d["uses"] if "水稻" in u["crop"]]
            a = d["actives"][0] if d["actives"] else {"cn": "", "content": ""}
            w.writerow([r["reg_no"], d["农药名称"], a["cn"], a["content"], d["剂型"], d["农药类别"],
                        d["毒性"], d["登记证持有人"], d["首次批准日期"], d["有效期至"],
                        ";".join(sorted({u["target"] for u in rice})),
                        ";".join(sorted({u["dose"] for u in rice})),
                        ";".join(sorted({u["method"] for u in rice})),
                        l["phi_days"] if l["phi_days"] is not None else "", l["phi_flag"],
                        ";".join(map(str, l["phi_vals"])), clean(" | ".join(l["phi_sentences"])[:400]),
                        l["max_uses"] if l["max_uses"] is not None else "", l["max_uses_flag"],
                        ";".join(map(str, l["max_uses_vals"])), clean(" | ".join(l["max_uses_sentences"])[:300]),
                        clean(" | ".join(l["resistance_sentences"])[:240]),
                        ";".join(r["query_terms"]), "S3_ICAMA_registry", r["fetched_at"]])

    with open(os.path.join(S3, "product_uses_pilot.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reg_no", "crop", "target", "dose", "method"])
        for r in recs:
            for u in r["detail"]["uses"]:
                if "水稻" in u["crop"]:
                    w.writerow([r["reg_no"], u["crop"], u["target"], u["dose"], u["method"]])
    print("written to", S3)


if __name__ == "__main__":
    main()
