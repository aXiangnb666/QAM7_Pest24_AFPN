#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用官方 ImageSets 划分 + 全局 MD5 去重，产出冻结的 splits/v2.json。

与 v1（自切 6000 子集）的区别：
- v2 用官方 train/val/test（5:2:3，原作者留），而非自切 6:2:2。
- 去重：每个 MD5 重复组只留 1 张，优先级 test > val > train，
  保证 test 里绝不出现与 train/val 字节级相同的图（修掉官方 448 张泄漏）。
"""
import json
import os
import re
from collections import Counter

RAW = r"D:\QAM7_data\raw\Pest24"
OUT = r"D:\QAM7_data\processed"
IMG = os.path.join(RAW, "JPEGImages")
ANN = os.path.join(RAW, "Annotations")
IMGSETS = os.path.join(RAW, "ImageSets")


def load_ids(name):
    with open(os.path.join(IMGSETS, name + ".txt")) as fh:
        return [ln.strip() for ln in fh if ln.strip()]


def main():
    tr = set(load_ids("train"))
    va = set(load_ids("val"))
    te = set(load_ids("test"))
    print(f"官方划分：train {len(tr)} / val {len(va)} / test {len(te)}")

    # 读 MD5 重复组（dups.json 的 clusters：{rep: [ids]}，组内字节级相同）
    dups = json.load(open(os.path.join(OUT, "dups.json"), encoding="utf-8"))
    clusters = dups["clusters"]

    # 去重：每个重复组留 1 张，优先级 test > val > train
    dropped = set()
    for rep, ids in clusters.items():
        group = set(ids)
        # 按优先级选保留者
        keep = None
        for pool, prio in ((te, "test"), (va, "val"), (tr, "train")):
            cands = group & pool
            if cands:
                keep = sorted(cands)[0]
                break
        if keep is None:
            keep = sorted(group)[0]
        dropped |= (group - {keep})

    final_tr = sorted(tr - dropped)
    final_va = sorted(va - dropped)
    final_te = sorted(te - dropped)
    print(f"去重：删 {len(dropped)} 张（含跨 split 泄漏），剩 {len(final_tr)+len(final_va)+len(final_te)} 张")
    print(f"  train {len(final_tr)} / val {len(final_va)} / test {len(final_te)}")

    # 验证无泄漏
    assert not (set(final_tr) & set(final_te)), "train/test 泄漏！"
    assert not (set(final_va) & set(final_te)), "val/test 泄漏！"
    assert not (set(final_tr) & set(final_va)), "train/val 泄漏！"

    # 类别覆盖审计（test 侧）
    meta = json.load(open(os.path.join(OUT, "meta.json"), encoding="utf-8"))
    classes = meta["classes"]
    te_cnt = Counter()
    for iid in final_te:
        xml = os.path.join(ANN, iid + ".xml")
        if os.path.exists(xml):
            for n in re.findall(rb"<name>(.*?)</name>", open(xml, "rb").read()):
                te_cnt[n.decode()] += 1
    missing = [k for k in classes if k not in te_cnt]
    print(f"test 类别覆盖：{len(te_cnt)}/24，缺失：{missing if missing else '无'}")

    out = {
        "version": "v2",
        "note": "official ImageSets (5:2:3) + global MD5 dedup, test-priority",
        "ratio": "official 5:2:3",
        "n_total": len(final_tr) + len(final_va) + len(final_te),
        "n": {"train": len(final_tr), "val": len(final_va), "test": len(final_te)},
        "train": final_tr,
        "val": final_va,
        "test": final_te,
        "test_class_instances": dict(sorted(te_cnt.items(), key=lambda x: int(x[0]))),
    }
    splits_dir = os.path.join(OUT, "splits")
    os.makedirs(splits_dir, exist_ok=True)
    with open(os.path.join(splits_dir, "v2.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(f"\n已冻结：{os.path.join(splits_dir, 'v2.json')}")
    print(f"总计 {out['n_total']} 张（train {out['n']['train']} / val {out['n']['val']} / test {out['n']['test']}）")


if __name__ == "__main__":
    main()
