# -*- coding: utf-8 -*-
"""S4 (2025 年水稻重大病虫害防控技术方案, NATESC) passage + threshold candidates.

Input : ../../corpus/sources/raw/S4_NATESC_2025_rice_plan.pdf  (compilation PDF; rice plan = PDF pages 7-14)
Output: ../../corpus/extraction/S1_S4/S4_passage_candidates.jsonl
        ../../corpus/extraction/S1_S4/S4_rice_pages.json

Method: deterministic. Text layer read with PyMuPDF, page header "— n —" removed,
lines joined, split at an ordered list of section markers (asserted present once, in order).
No LLM. S4 chemical passages are background only and never feed `products`.
"""
import hashlib
import json
import os
import re
import sys

import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
PDF = os.path.join(ROOT, "corpus", "sources", "raw", "S4_NATESC_2025_rice_plan.pdf")
OUT = os.path.join(ROOT, "corpus", "extraction", "S1_S4")
os.makedirs(OUT, exist_ok=True)

PDF_PAGES = list(range(7, 15))  # 1-based PDF page numbers of the rice plan inside the compilation

SOURCE = {
    "source_id": "S4_NATESC_2025_rice",
    "doc_title": "2025年水稻重大病虫害防控技术方案",
    "issuer": "全国农业技术推广服务中心",
    "doc_type": "manual_guidance",
    "crop": "rice",
    "year": 2025,
}

# ordered markers: (substring, section, region, emit)
MARKERS = [
    ("2025 年水稻重大病虫害防控技术方案据全国农技中心预测", "方案引言", None, True),
    ("一、防控目标", "一、防控目标", None, True),
    ("二、防控策略", "二、防控策略", None, True),
    ("三、防控重点", "三、防控重点", None, True),
    ("（一）华南稻区", "三（一）华南稻区", "华南稻区", True),
    ("（二）长江中下游单双季混栽稻区", "三（二）长江中下游单双季混栽稻区", "长江中下游单双季混栽稻区", True),
    ("（三）长江中下游单季稻区", "三（三）长江中下游单季稻区", "长江中下游单季稻区", True),
    ("（四）西南稻区", "三（四）西南稻区", "西南稻区", True),
    ("（五）黄淮稻区", "三（五）黄淮稻区", "黄淮稻区", True),
    ("（六）北方稻区", "三（六）北方稻区", "北方稻区", True),
    ("四、防控措施", "四、防控措施", None, False),
    ("（一）非化学绿色防控技术", "四（一）非化学绿色防控技术", None, False),
    ("1. 选用抗（耐）性品种。", "四（一）1 选用抗（耐）性品种", None, True),
    ("2. 生态调控。", "四（一）2 生态调控", None, True),
    ("3. 农艺措施。", "四（一）3 农艺措施", None, False),
    ("（1）翻耕灌水灭蛹。", "四（一）3（1）翻耕灌水灭蛹", None, True),
    ("（2）健身栽培。", "四（一）3（2）健身栽培", None, True),
    ("（3）清洁田园。", "四（一）3（3）清洁田园", None, True),
    ("（4）稻鸭共育。", "四（一）3（4）稻鸭共育", None, True),
    ("4. 理化诱控。", "四（一）4 理化诱控", None, True),
    ("5. 生物农药控害。", "四（一）5 生物农药控害", None, True),
    ("6. 释放赤眼蜂。", "四（一）6 释放赤眼蜂", None, True),
    ("7. 物理阻隔。", "四（一）7 物理阻隔", None, True),
    ("（二）合理用药技术", "四（二）合理用药技术", None, False),
    ("1.种子处理。", "四（二）1 种子处理", None, True),
    ("2.带药移栽。", "四（二）2 带药移栽", None, True),
    ("3.免疫诱抗。", "四（二）3 免疫诱抗", None, True),
    ("4.综合施药。", "四（二）4 综合施药", None, True),
    ("（1）二化螟。", "四（二）4（1）二化螟", None, True),
    ("（2）稻飞虱。", "四（二）4（2）稻飞虱", None, True),
    ("（3）稻纵卷叶螟。", "四（二）4（3）稻纵卷叶螟", None, True),
    ("（4）稻瘟病。", "四（二）4（4）稻瘟病", None, True),
    ("（5）南方水稻黑条矮缩病。", "四（二）4（5）南方水稻黑条矮缩病", None, True),
    ("（6）纹枯病。", "四（二）4（6）纹枯病", None, True),
    ("（7）稻曲病、穗腐病和叶鞘腐败病。", "四（二）4（7）稻曲病、穗腐病和叶鞘腐败病", None, True),
    ("（8）细菌性病害。", "四（二）4（8）细菌性病害", None, True),
    ("（9）三化螟。", "四（二）4（9）三化螟", None, True),
    ("（10）条纹叶枯病和黑条矮缩病。", "四（二）4（10）条纹叶枯病和黑条矮缩病", None, True),
    ("（11）立枯病。", "四（二）4（11）立枯病", None, True),
    ("（12）福寿螺。", "四（二）4（12）福寿螺", None, True),
    ("五、注意事项", "五、注意事项", None, False),
    ("（一）优先使用生物农药，并适当提前施用。", "五（一）优先使用生物农药", None, True),
    ("（二）白叶枯病等细菌性病害流行期，", "五（二）细菌性病害流行期", None, True),
    ("（三）稻鸭、稻虾、稻鱼、稻蟹等种养区", "五（三）种养区及邻近区域", None, True),
    ("（四）稻田慎用有机磷类农药。", "五（四）稻田慎用有机磷类农药", None, True),
    ("（五）根据抗药性监测结果，", "五（五）抗药性监测与用药限制", None, True),
]


def norm_page(p):
    lines = []
    for ln in p.splitlines():
        ln = ln.strip()
        if not ln or re.fullmatch(r"—\s*\d+\s*—", ln):
            continue
        lines.append(ln)
    t = "".join(lines)
    t = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", t)
    t = re.sub(r"\s+", " ", t)
    return t


def classify_topic(section, text):
    if section.startswith("五") or section.startswith("四（二）"):
        return "chemical"
    if any(k in section for k in ("选用抗", "生态调控", "农艺措施", "翻耕灌水", "健身栽培", "清洁田园", "稻鸭共育")):
        return "cultural"
    if any(k in section for k in ("理化诱控", "物理阻隔")):
        return "physical"
    if any(k in section for k in ("生物农药", "释放赤眼蜂")):
        return "biological"
    if any(k in section for k in ("合理用药", "种子处理", "带药移栽", "免疫诱抗", "综合施药", "注意事项")) or \
       re.search(r"（\d+）", section):
        return "chemical"
    return "biology"


def role_of(section, text):
    if "抗药性" in section or "抗药性监测" in text[:30]:
        return "resistance_background"
    if section.startswith("四（二）") or section.startswith("五"):
        return "chemical_background"
    if section.startswith("四（一）"):
        return "nonchemical"
    return "background"


def main():
    doc = pymupdf.open(PDF)
    pages = []
    parts = []
    pmap = []  # page number per character
    for pno in PDF_PAGES:
        t = norm_page(doc[pno - 1].get_text())
        pages.append({"pdf_page": pno, "text": t, "chars": len(t)})
        parts.append(t)
        pmap.extend([pno] * len(t))
    full = "".join(parts)
    json.dump(pages, open(os.path.join(OUT, "S4_rice_pages.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # locate markers in order
    pos = 0
    locs = []
    for sub, section, region, emit in MARKERS:
        i = full.find(sub, pos)
        if i < 0:
            raise SystemExit(f"marker not found after {pos}: {sub}")
        locs.append(i)
        pos = i + len(sub)
    locs.append(len(full))

    out = []
    n = 0
    for k, (sub, section, region, emit) in enumerate(MARKERS):
        if not emit:
            continue
        a, b = locs[k], locs[k + 1]
        text = full[a:b].strip()
        if len(text) < 30:
            continue
        n += 1
        p_start = pmap[a]
        p_end = pmap[min(b - 1, len(pmap) - 1)]
        topic = classify_topic(section, text)
        role = role_of(section, text)
        flags = []
        if re.search(r"防治指标|枯鞘(丛|株)率|卵块数|带毒虫量", text):
            flags.append("contains_threshold_wording")
        if role == "chemical_background":
            flags.append("chemical_background_only")
        rec = {
            "candidate_id": f"S4-C{n:02d}",
            "source_id": SOURCE["source_id"],
            "doc_title": SOURCE["doc_title"],
            "issuer": SOURCE["issuer"],
            "doc_type": SOURCE["doc_type"],
            "crop": SOURCE["crop"],
            "region": region or "全国",
            "year": SOURCE["year"],
            "pdf_page_start": p_start,
            "pdf_page_end": p_end,
            "section": section,
            "topic": topic,
            "role": role,
            "flags": flags,
            "text": text,
            "text_chars": len(text),
            "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "notes": "",
        }
        if region == "长江中下游单季稻区":
            rec["notes"] = "江苏（除北部）属本稻区，可直接用于 pilot 江苏的区域背景"
        elif region == "黄淮稻区":
            rec["notes"] = "含安徽和江苏北部；江苏北部属本区"
        elif section.endswith("（2）稻飞虱"):
            rec["notes"] = "含区域细分：华南/西南/长江中下游重点褐飞虱、白背飞虱；黄淮重点白背飞虱、灰飞虱"
        elif section.endswith("（9）三化螟"):
            rec["notes"] = "仅 S4 给出三化螟数值指标；S1 表 B.1 无三化螟条目"
        elif section.endswith("（10）条纹叶枯病和黑条矮缩病"):
            rec["notes"] = "灰飞虱带毒虫量指标与病毒病挂钩，不自动归入 class 0 稻飞虱常规指标"
        out.append(rec)

    path = os.path.join(OUT, "S4_passage_candidates.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print("passages", len(out), "pages", len(pages), "chars", len(full))
    print("topics", Counter(r["topic"] for r in out))
    print("roles", Counter(r["role"] for r in out))
    for r in out:
        print(r["candidate_id"], r["pdf_page_start"], r["topic"], r["role"], "|", r["section"], "|", r["text"][:48])


if __name__ == "__main__":
    main()
