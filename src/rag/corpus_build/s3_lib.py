import re, html, json

def _clean(s):
    s = re.sub(r'<br\s*/?>', '\n', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s).replace('\xa0', ' ')
    return s

def _txt(s):
    return re.sub(r'\s+', ' ', _clean(s)).strip()

def parse_detail(h):
    out = {}
    for k in ["登记证号","首次批准日期","有效期至","农药名称","毒性","剂型","登记证持有人","农药类别","总有效成分含量"]:
        m = re.search(r'<td[^>]*class="tab_lef_bot_w"[^>]*>\s*'+re.escape(k)+r'[：:]\s*</td>\s*<td[^>]*>(.*?)</td>', h, re.S)
        out[k] = _txt(m.group(1)) if m else ""
    # active ingredients
    m = re.search(r'有效成分信息(.*?)</table>', h, re.S)
    acts = []
    if m:
        for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S):
            tds = [_txt(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
            if len(tds) == 3 and tds[0] and not tds[0].startswith('有效成分'):
                acts.append({"cn": tds[0], "en": tds[1], "content": tds[2]})
    out["actives"] = acts
    # usage table
    m = re.search(r'制剂用药量信息(.*?)</table>', h, re.S)
    uses = []
    if m:
        for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S):
            tds = [_txt(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
            if len(tds) == 4 and tds[0] and tds[0] != '作物/场所':
                uses.append({"crop": tds[0], "target": tds[1], "dose": tds[2], "method": tds[3]})
    out["uses"] = uses
    return out

TAG_LABELS = ["农药登记证号","登记证持有人","农药名称","剂型","毒性及其标识","总有效成分含量","有效成分及其含量",
              "使用范围和使用方法","使用技术要求","产品性能","注意事项","中毒急救措施","储存和运输方法","质量保证期","备注","核准日期","重新核准日期"]

def parse_tag(h):
    # usage table first (raw html)
    uses = []
    m = re.search(r'使用范围和使用方法[：:]\s*</div>(.*?)</table>', h, re.S)
    if m:
        for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', m.group(1), re.S):
            tds = [_txt(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
            if len(tds) == 4 and tds[0] and tds[0] != '作物/场所':
                uses.append({"crop": tds[0], "target": tds[1], "dose": tds[2], "method": tds[3]})
    # sections from plain text
    body = _clean(h)
    lines = [x.strip() for x in body.splitlines() if x.strip()]
    sec = {}
    cur = None
    for ln in lines:
        found = None
        for lab in TAG_LABELS:
            if ln == lab + "：" or ln == lab + ":":
                found = lab; break
        if found:
            cur = found; sec.setdefault(cur, []); continue
        if cur:
            # inline label like "注意事项：xxxx"
            sec[cur].append(ln)
    for lab in list(sec.keys()):
        sec[lab] = " ".join(sec[lab]).strip()
    # inline: some pages put label+content on one line; handle "农药登记证号：PD..." via regex on body
    for lab in TAG_LABELS:
        if lab not in sec or not sec[lab]:
            mm = re.search(re.escape(lab) + r'[：:]\s*([^\n]+)', body)
            if mm: sec[lab] = mm.group(1).strip()
    return {"sections": sec, "uses": uses}

SENT_SPLIT = re.compile(r'(?<=[。；;])')

def extract_label_fields(tag_sec, uses):
    notes = tag_sec.get("注意事项", "") or ""
    tech = tag_sec.get("使用技术要求", "") or ""
    blob = tech + " " + notes
    phi_sents = [s.strip() for s in SENT_SPLIT.split(blob) if "安全间隔期" in s]
    max_sents = [s.strip() for s in SENT_SPLIT.split(blob) if ("最多使用" in s or "使用次数" in s)]
    res_sents = [s.strip() for s in SENT_SPLIT.split(blob) if ("抗性" in s or "轮换" in s or "作用机制" in s)]
    phi_vals = []
    for s in phi_sents:
        for mm in re.finditer(r'安全间隔期(?:为|是)?\s*(\d+(?:\s*[-~至]\s*\d+)?)\s*天', s):
            phi_vals.append(mm.group(1))
    phi_days = None
    if phi_vals and len(set(phi_vals)) == 1 and re.fullmatch(r'\d+', phi_vals[0]):
        phi_days = int(phi_vals[0])
    # only trust phi when rice is mentioned in same sentence or label is rice-only
    crops = sorted({u["crop"] for u in uses if u.get("crop")})
    rice_only = crops == ["水稻"]
    phi_rice = None
    if phi_days is not None:
        if rice_only or any("水稻" in s for s in phi_sents):
            phi_rice = phi_days
    max_uses = None
    for s in max_sents:
        mm = re.search(r'(?:每季|每个作物周期)[^。]{0,20}?(?:最多使用(?:次数)?(?:最多)?为?|使用次数最多为)\s*(\d+)\s*次', s)
        if not mm:
            mm = re.search(r'最多使用\s*(\d+)\s*次', s)
        if mm:
            max_uses = int(mm.group(1)); break
    return {"phi_days_all": phi_days, "phi_days": phi_rice,
            "phi_sentences": phi_sents[:3], "max_uses": max_uses, "max_uses_sentences": max_sents[:2],
            "resistance_sentences": res_sents[:2]}

if __name__ == "__main__":
    d = parse_detail(open("d_sample.html", encoding="utf-8").read())
    t = parse_tag(open("t_sample.html", encoding="utf-8").read())
    print(json.dumps(d, ensure_ascii=False, indent=1))
    print(json.dumps({k: (v[:60] if isinstance(v, str) else v) for k, v in t["sections"].items()}, ensure_ascii=False, indent=1))
    print(json.dumps(t["uses"], ensure_ascii=False))
    print(json.dumps(extract_label_fields(t["sections"], t["uses"]), ensure_ascii=False, indent=1))
