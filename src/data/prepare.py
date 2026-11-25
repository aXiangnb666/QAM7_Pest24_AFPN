#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Pest24 数据管线：parse → dedup → subset → split → audit

数据源：官方百度发布版（QAM7/Pest24/Pest24），800×600，25,378 图，24 类，
       XML 内 <name> 是数字编号，映射来自论文 Table 1。

用法：
    python prepare.py parse                 # 解析 XML → index.jsonl + meta.json
    python prepare.py dedup                 # dHash 去重 → dups.json
    python prepare.py subset --target 6000  # 保类抽样 → subset.json
    python prepare.py split --ratio 6:2:2   # 类内切分 → splits/v1.json
    python prepare.py audit                 # 审计 → reports/audit.md
"""
import argparse
import json
import os
import re
import sys

# 编号 → 英文名（论文 Table 1，唯一权威来源）
CLASSES = {
    1: "Rice planthopper", 2: "Rice Leaf Roller", 3: "Striped rice borer",
    5: "Armyworm", 6: "Bollworm", 7: "Meadow borer", 8: "Athetis lepigone",
    10: "Spodoptera litura", 11: "Spodoptera exigua", 12: "Stem borer",
    13: "Little Gecko", 14: "Plutella xylostella", 15: "Spodoptera cabbage",
    16: "Scotogramma trifolii Rottemberg", 24: "Yellow tiger", 25: "Land tiger",
    28: "Eight-character tiger", 29: "Holotrichia oblita", 31: "Holotrichia parallela",
    32: "Anomala corpulenta", 34: "Gryllotalpa orientalis", 35: "Nematode trench",
    36: "Agriotes fuscicollis Miwa", 37: "Melahotus",
}
ID_TO_NAME = {str(k): v for k, v in CLASSES.items()}

ROOT = r"D:\QAM7_data\raw\Pest24"
OUT = r"D:\QAM7_data\processed"
ANN = os.path.join(ROOT, "Annotations")
IMG = os.path.join(ROOT, "JPEGImages")


def parse(args):
    os.makedirs(OUT, exist_ok=True)
    xml_files = sorted(f for f in os.listdir(ANN) if f.endswith(".xml"))
    obj_re = re.compile(rb"<object>(.*?)</object>", re.S)
    name_re = re.compile(rb"<name>(.*?)</name>")
    box_re = re.compile(rb"<xmin>(\d+)</xmin>\s*<ymin>(\d+)</ymin>\s*<xmax>(\d+)</xmax>\s*<ymax>(\d+)</ymax>")
    size_re = re.compile(rb"<width>(\d+)</width>\s*<height>(\d+)</height>")

    n_boxes = 0
    per_class = {str(k): {"images": 0, "instances": 0} for k in CLASSES}
    seen_name = set()
    rows = []
    with open(os.path.join(OUT, "index.jsonl"), "w", encoding="utf-8") as out:
        for f in xml_files:
            image_id = f[:-4]
            with open(os.path.join(ANN, f), "rb") as fh:
                data = fh.read()
            m = size_re.search(data)
            w, h = (int(m.group(1)), int(m.group(2))) if m else (800, 600)
            boxes = []
            for om in obj_re.finditer(data):
                nm = name_re.search(om.group(1))
                bm = box_re.search(om.group(1))
                if not nm or not bm:
                    continue
                cls = nm.group(1).decode()
                seen_name.add(cls)
                box = [int(bm.group(i)) for i in range(1, 5)]
                boxes.append([int(cls), *box])
                if cls in per_class:
                    per_class[cls]["instances"] += 1
            # 每张图每类算 1 次（图像计数按"含该类"而非实例数）
            cls_in_img = {b[0] for b in boxes}
            for c in cls_in_img:
                c = str(c)
                if c in per_class:
                    per_class[c]["images"] += 1
            n_boxes += len(boxes)
            out.write(json.dumps({"id": image_id, "w": w, "h": h, "boxes": boxes}) + "\n")
            rows.append(image_id)

    meta = {
        "n_images": len(rows),
        "n_boxes": n_boxes,
        "classes": CLASSES,
        "per_class": per_class,
        "seen_name_ids": sorted(seen_name, key=int),
    }
    with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    print(f"parse 完成: {len(rows)} 图, {n_boxes} 框, 类别编号 {len(seen_name)} 个")
    print(f"索引: {os.path.join(OUT, 'index.jsonl')}")
    return meta


def _dhash(path):
    from PIL import Image
    im = Image.open(path).convert("L").resize((9, 8), Image.BILINEAR)
    px = list(im.getdata())
    bits = 0
    for r in range(8):
        row = px[r * 9:(r + 1) * 9]
        for c in range(8):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def dedup(args):
    """去重：只认字节级 MD5 完全相同。dHash@8x8 在此数据失效（背景近黑、70% 碰撞），弃用。"""
    import hashlib
    os.makedirs(OUT, exist_ok=True)
    ids = [f[:-4] for f in sorted(os.listdir(IMG)) if f.lower().endswith((".jpg", ".jpeg"))]
    print(f"计算 MD5: {len(ids)} 张...")
    md5s = {}
    for i, iid in enumerate(ids):
        with open(os.path.join(IMG, iid + ".jpg"), "rb") as fh:
            md5s[iid] = hashlib.md5(fh.read()).hexdigest()
        if (i + 1) % 5000 == 0:
            print(f"  {i + 1}/{len(ids)}")

    parent = {iid: iid for iid in ids}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    md5_groups = {}
    for iid, m in md5s.items():
        md5_groups.setdefault(m, []).append(iid)
    md5_dups = {m: g for m, g in md5_groups.items() if len(g) > 1}
    for g in md5_groups.values():
        for x in g[1:]:
            union(g[0], x)

    clusters = {}
    for iid in ids:
        clusters.setdefault(find(iid), []).append(iid)
    multi = {k: sorted(v) for k, v in clusters.items() if len(v) > 1}
    n_dup_imgs = sum(len(v) for v in multi.values())
    sizes = sorted((len(v) for v in multi.values()), reverse=True)
    result = {
        "n_images": len(ids),
        "n_md5_groups": len(md5_dups),
        "n_md5_dup_images": sum(len(v) for v in md5_dups.values()),
        "n_clusters": len(multi),
        "n_dup_images": n_dup_imgs,
        "largest_clusters": sizes[:20],
        "clusters": multi,
    }
    with open(os.path.join(OUT, "dups.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)
    print(f"字节级重复: {len(md5_dups)} 组 / {result['n_md5_dup_images']} 张 ({n_dup_imgs/len(ids)*100:.1f}%)")
    print(f"最大簇: {sizes[:8] if sizes else 0}")
    return result


def _load_index():
    img_classes, img_boxes = {}, {}
    with open(os.path.join(OUT, "index.jsonl"), encoding="utf-8") as fh:
        for line in fh:
            rec = json.loads(line)
            iid = rec["id"]
            boxes = rec["boxes"]
            img_boxes[iid] = boxes
            img_classes[iid] = {b[0] for b in boxes}
    return img_classes, img_boxes


def _dedup_pool():
    dups = json.load(open(os.path.join(OUT, "dups.json"), encoding="utf-8"))
    dropped = set()
    for cl in dups["clusters"].values():
        cl_sorted = sorted(cl)
        dropped.update(cl_sorted[1:])  # 每组保留最小 ID
    return dropped


def subset(args, floor=400):
    rng = __import__("random").Random(0)
    img_classes, _ = _load_index()
    dropped = _dedup_pool()
    pool = [iid for iid in img_classes if iid not in dropped]
    per_class = {c: [i for i in pool if c in img_classes[i]] for c in CLASSES}
    rare = {c: set(ids) for c, ids in per_class.items() if len(ids) <= floor}
    common = {c: ids for c, ids in per_class.items() if len(ids) > floor}
    shuffles = {c: rng.sample(ids, len(ids)) for c, ids in common.items()}

    def build(r):
        keep = {c: set(v) for c, v in rare.items()}
        for c, ids in common.items():
            q = max(1, int(round(len(ids) * r)))
            keep[c] = set(shuffles[c][:q])
        return sorted(set().union(*keep.values()))

    lo, hi, selected = 0.0, 1.0, build(0.5)
    for _ in range(40):
        mid = (lo + hi) / 2
        sel = build(mid)
        if len(sel) < args.target:
            lo = mid
        else:
            hi = mid
        selected = sel

    with open(os.path.join(OUT, "subset.json"), "w", encoding="utf-8") as fh:
        json.dump({"target": args.target, "n_selected": len(selected),
                   "ids": selected}, fh)
    print(f"subset: 选中 {len(selected)} 张（目标 {args.target}，floor={floor}）")
    sset = set(selected)
    for c in sorted(CLASSES):
        n = sum(1 for i in per_class[c] if i in sset)
        print(f"  {c:>2} {CLASSES[c]:32s} 子集 {n:>5}  / 全池 {len(per_class[c]):>5}")
    return selected


def split(args):
    rng = __import__("random").Random(0)
    img_classes, _ = _load_index()
    sub = json.load(open(os.path.join(OUT, "subset.json"), encoding="utf-8"))
    selected = sub["ids"]
    per_class = {c: [i for i in selected if c in img_classes[i]] for c in CLASSES}
    n_c = {c: len(ids) for c, ids in per_class.items()}

    assign = {}
    order = sorted(CLASSES, key=lambda c: n_c[c])  # 稀有类优先，保证其划分平衡
    for c in order:
        imgs = list(per_class[c]); rng.shuffle(imgs)
        tr = round(0.6 * n_c[c]); va = round(0.2 * n_c[c]); te = n_c[c] - tr - va
        pre = {"train": 0, "val": 0, "test": 0}
        for img in imgs:
            if img in assign:
                pre[assign[img]] += 1
        need_train = max(0, tr - pre["train"])
        need_val = max(0, va - pre["val"])
        for img in imgs:
            if img in assign:
                continue
            if need_train > 0:
                assign[img] = "train"; need_train -= 1
            elif need_val > 0:
                assign[img] = "val"; need_val -= 1
            else:
                assign[img] = "test"

    parts = {s: sorted(i for i, v in assign.items() if v == s) for s in ("train", "val", "test")}
    out = {"ratio": args.ratio, "n": {s: len(v) for s, v in parts.items()},
           "train": parts["train"], "val": parts["val"], "test": parts["test"]}
    os.makedirs(os.path.join(OUT, "splits"), exist_ok=True)
    with open(os.path.join(OUT, "splits", "v1.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print(f"split: train {len(parts['train'])} / val {len(parts['val'])} / test {len(parts['test'])}")
    return out, n_c


def audit(args):
    img_classes, img_boxes = _load_index()
    sub = json.load(open(os.path.join(OUT, "subset.json"), encoding="utf-8"))
    spl = json.load(open(os.path.join(OUT, "splits", "v1.json"), encoding="utf-8"))
    meta = json.load(open(os.path.join(OUT, "meta.json"), encoding="utf-8"))

    split_of = {}
    for s in ("train", "val", "test"):
        for i in spl[s]:
            split_of[i] = s
    sub_ids = set(sub["ids"])

    lines = ["# Pest24 子集与划分审计", ""]
    lines.append(f"- 子集 {sub['n_selected']} 张，划分 {spl['n']['train']}/{spl['n']['val']}/{spl['n']['test']} (train/val/test)")
    lines.append(f"- 全集 {meta['n_images']} 图 / {meta['n_boxes']} 框 / 24 类")
    lines.append("")
    lines.append("| idx | 类别 | 子集图 | train | val | test | test实例 |")
    lines.append("|---|---|---|---|---|---|---|")
    warn = []
    for c in sorted(CLASSES):
        imgs = [i for i in sub_ids if c in img_classes[i]]
        t = sum(1 for i in imgs if split_of.get(i) == "train")
        v = sum(1 for i in imgs if split_of.get(i) == "val")
        te = sum(1 for i in imgs if split_of.get(i) == "test")
        te_inst = sum(1 for i in imgs if split_of.get(i) == "test"
                      for b in img_boxes[i] if b[0] == c)
        if te == 0:
            warn.append(CLASSES[c])
        lines.append(f"| {c} | {CLASSES[c]} | {len(imgs)} | {t} | {v} | {te} | {te_inst} |")
    lines.append("")
    if warn:
        lines.append(f"⚠ 测试集缺失类别: {warn}")
    else:
        lines.append("所有类别在三个划分中均有样本。")
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    with open(os.path.join(OUT, "reports", "audit.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("audit 写入 reports/audit.md")
    print("\n".join(lines[:10]))


def export(args):
    """VOC → YOLO 转换 + 复制图像，产出可直接训练的 yolo/ 目录。"""
    import shutil
    _, img_boxes = _load_index()
    sub = json.load(open(os.path.join(OUT, "subset.json"), encoding="utf-8"))
    spl = json.load(open(os.path.join(OUT, "splits", "v1.json"), encoding="utf-8"))
    wh = {}
    with open(os.path.join(OUT, "index.jsonl"), encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            wh[r["id"]] = (r["w"], r["h"])

    ids_sorted = sorted(map(int, CLASSES.keys()))
    id2yolo = {str(k): i for i, k in enumerate(ids_sorted)}
    names = [CLASSES[k] for k in ids_sorted]

    base = os.path.join(OUT, "yolo")
    for split in ("train", "val", "test"):
        os.makedirs(os.path.join(base, "images", split), exist_ok=True)
        os.makedirs(os.path.join(base, "labels", split), exist_ok=True)
        for iid in spl[split]:
            shutil.copy2(os.path.join(IMG, iid + ".jpg"),
                         os.path.join(base, "images", split, iid + ".jpg"))
            w, h = wh[iid]
            lines = []
            for cls, x1, y1, x2, y2 in img_boxes[iid]:
                cx = (x1 + x2) / 2 / w
                cy = (y1 + y2) / 2 / h
                bw = (x2 - x1) / w
                bh = (y2 - y1) / h
                lines.append(f"{id2yolo[str(cls)]} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            with open(os.path.join(base, "labels", split, iid + ".txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines))

    data_yaml = f"path: {base}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"
    for i, n in enumerate(names):
        data_yaml += f"  {i}: {n}\n"
    with open(os.path.join(base, "data.yaml"), "w", encoding="utf-8") as fh:
        fh.write(data_yaml)
    n_img = sum(len(spl[s]) for s in ("train", "val", "test"))
    print(f"export: yolo/ 就绪，{n_img} 张图 + 标签，24 类")
    print(f"  {os.path.join(base, 'data.yaml')}")
    print(f"  images/train {len(spl['train'])} · val {len(spl['val'])} · test {len(spl['test'])}")
    return base


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["parse", "dedup", "subset", "split", "audit", "export"])
    ap.add_argument("--target", type=int, default=6000)
    ap.add_argument("--ratio", type=str, default="6:2:2")
    args = ap.parse_args()
    if args.cmd == "parse":
        parse(args)
    elif args.cmd == "dedup":
        dedup(args)
    elif args.cmd == "subset":
        subset(args)
    elif args.cmd == "split":
        split(args)
    elif args.cmd == "audit":
        audit(args)
    elif args.cmd == "export":
        export(args)
