#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 v2 划分（官方 ImageSets + 去重）导出为可训练的 YOLO 目录。

读 index.jsonl（parse 阶段已解析的 w/h/boxes）+ splits/v2.json + meta.json，
复制图像 + 转换 VOC→YOLO 标注，生成 D:/QAM7_data/yolo_v2/。
"""
import json
import os
import shutil

RAW = r"D:\QAM7_data\raw\Pest24"
PROC = r"D:\QAM7_data\processed"
IMG = os.path.join(RAW, "JPEGImages")
OUT = r"D:\QAM7_data\yolo_v2"


def main():
    # 类别映射：数字编号 -> 0..23
    meta = json.load(open(os.path.join(PROC, "meta.json"), encoding="utf-8"))
    classes = meta["classes"]
    nums = sorted(classes.keys(), key=int)
    id2yolo = {n: i for i, n in enumerate(nums)}
    names = [classes[n] for n in nums]

    # 加载 index.jsonl 到内存（25,378 行，每行 {id,w,h,boxes}）
    print("加载 index.jsonl ...")
    index = {}
    with open(os.path.join(PROC, "index.jsonl"), encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            index[r["id"]] = r

    # v2 划分
    spl = json.load(open(os.path.join(PROC, "splits", "v2.json"), encoding="utf-8"))

    for split in ("train", "val", "test"):
        ids = spl[split]
        img_dir = os.path.join(OUT, "images", split)
        lbl_dir = os.path.join(OUT, "labels", split)
        os.makedirs(img_dir, exist_ok=True)
        os.makedirs(lbl_dir, exist_ok=True)
        n = 0
        for iid in ids:
            r = index[iid]
            w, h = r["w"], r["h"]
            # 复制图像
            src = os.path.join(IMG, iid + ".jpg")
            dst = os.path.join(img_dir, iid + ".jpg")
            if not os.path.exists(dst):
                shutil.copy2(src, dst)
            # 转换标注
            lines = []
            for b in r["boxes"]:
                cls, x1, y1, x2, y2 = b
                cx = (x1 + x2) / 2 / w
                cy = (y1 + y2) / 2 / h
                bw = (x2 - x1) / w
                bh = (y2 - y1) / h
                lines.append(f"{id2yolo[str(cls)]} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            with open(os.path.join(lbl_dir, iid + ".txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines))
            n += 1
        print(f"  {split}: {n} 张完成")

    # data.yaml
    yaml = f"path: {OUT}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"
    for i, nm in enumerate(names):
        yaml += f"  {i}: {nm}\n"
    with open(os.path.join(OUT, "data.yaml"), "w", encoding="utf-8") as fh:
        fh.write(yaml)
    print(f"\n导出完成：{OUT}")
    print(f"  data.yaml: 24 类，path={OUT}")


if __name__ == "__main__":
    main()
