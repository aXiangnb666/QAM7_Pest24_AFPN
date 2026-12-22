import re

CN_DIG = {"零":0,"一":1,"二":2,"两":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9}
def cn2int(s):
    if s.isdigit(): return int(s)
    if s == "十": return 10
    if "十" in s:
        a, b = s.split("十", 1)
        return (CN_DIG.get(a,1) if a else 1) * 10 + (CN_DIG.get(b,0) if b else 0)
    if len(s) == 1 and s in CN_DIG: return CN_DIG[s]
    return None
CN_RE = re.compile(r'([一二三四五六七八九十两]{1,4})(?=\s*(?:天|次))')
def norm_cn(text):
    t = re.sub(r"(?<=[0-9])\s+(?=[0-9])", "", text or "")
    t = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", t)
    return CN_RE.sub(lambda m: (str(cn2int(m.group(1))) if cn2int(m.group(1)) is not None else m.group(0)), t)

NUM_TIAN = re.compile(r'(\d+)(?:\s*[-—~至]\s*(\d+))?\s*天')
NUM_CI = re.compile(r'(\d+)(?:\s*[-—~至]\s*(\d+))?\s*次')
ITEM_RE = re.compile(r'(?:^|[\s。；;])(?:\[(\d{1,2})\]|(\d{1,2})[、．)）]|(\d{1,2})\.(?!\d))\s*')
RICE_PEST_HINT = ("稻飞虱", "稻纵卷叶螟", "二化螟", "三化螟", "稻蓟马", "稻苞虫", "稻瘿蚊", "稻叶蝉", "稻螟",
                  "早稻", "晚稻", "中稻", "单季稻", "双季稻", "再生稻")
APP_INT = re.compile(r'(?:每次|施药|重复施药|再次施药|用药|喷药|喷施|叶面喷施)\s*间隔(?:期)?(?:为|是)?\s*$')
MAXUSE_TRIG = ("每季", "每季节", "每季作物", "作物周期", "每个周期", "一季")
# PHI expressed as a minimum pre-harvest interval (must not be confused with "收获前X天禁止使用")
HARVEST_PHI = re.compile(
    r"(?:最后(?:1)?次(?:用药|施药|使用)?[^。；;]{0,14}(?:收获前|采收前)\s*\d+\s*天)"
    r"|(?:(?:不少于|至少)[^。；;]{0,14}(?:收获前|采收前)\s*\d+\s*天)")

def _has_rice(s):
    return ("水稻" in s) or ("稻飞虱" in s) or ("稻纵卷叶螟" in s) or ("二化螟" in s) or ("三化螟" in s) or \
           ("稻" in s and any(p in s for p in RICE_PEST_HINT))

def _other_crop_in(s, other_crops):
    # single-character crop names derived from the product's own registered uses (e.g. 薤) must count
    return any(c in s for c in other_crops)

CROP_BEFORE_PHI = re.compile(r'(?:在)?([\u4e00-\u9fa5A-Za-z（）()]{1,14}?)(?:作物)?(?:上)?(?:使用的)?(?:安全间隔(?:期)?|安全采收间隔期)')
ZAISHANG = re.compile(r'在([^，。；,;：:]{1,14}?)(?:作物上|上)')
COLON_CROP = re.compile(r'[：:]\s*([\u4e00-\u9fa5]{2,6})\s*[：:]')

GENERIC_TERMS = {"水面", "田面", "土壤", "作物", "植株", "叶面", "茎叶", "种子", "苗床", "本田",
                 "大田", "田间", "生长季", "生长期", "本品", "该产品", "产品", "该药", "药剂", "农药",
                 "使用", "安全", "的", "在", "施用", "作物上", "作物生长期"}
CROP_SUFFIX = ("树", "菜", "豆", "瓜", "果", "茶", "桑", "稻", "麦", "玉米", "棉", "薯", "烟", "麻",
               "蔗", "花", "苗", "蒜", "葱", "韭", "芹", "茄", "椒", "萝卜", "白菜", "甘蓝", "莲",
               "藕", "菇", "耳", "竹", "蕉", "荔", "枣", "梨", "桃", "葡萄", "柑", "橘", "橙", "柚",
               "梅", "柿", "杏", "樱桃", "猕猴桃", "草莓", "芒果", "西瓜", "甜瓜", "黄瓜", "丝瓜", "苦瓜")

def _crop_like(x, other_crops):
    if not x or x in GENERIC_TERMS:
        return False
    if ("水稻" in x) or _has_rice(x):
        return False
    if _other_crop_in(x, other_crops):
        return True
    if any(suf in x for suf in CROP_SUFFIX):
        return True
    return False

def _explicit_other_crop(s, other_crops):
    """True if s names a non-rice crop as owner of the statement."""
    # mapping style: "安全间隔期：甘蓝5天、萝卜7天..." -> crop token after the colon
    tail = re.split(r"[:：]", s)[-1]
    tok = re.match(r"\s*([\u4e00-\u9fa5A-Za-z（）()]{1,12}?)(?:\d|\s|$)", tail)
    if tok and _crop_like(tok.group(1), other_crops):
        return True
    for m in COLON_CROP.finditer(s):
        x = m.group(1)
        if _crop_like(x, other_crops):
            return True
    for m in ZAISHANG.finditer(s):
        x = m.group(1)
        if _crop_like(x, other_crops):
            return True
    for m in CROP_BEFORE_PHI.finditer(s):
        x = m.group(1)
        if x in GENERIC_TERMS:
            continue
        if ('水稻' in x) or _has_rice(x):
            continue
        if _crop_like(x, other_crops):
            return True
    return False

def split_items(text):
    text = text.strip()
    if not text: return []
    marks = [m for m in ITEM_RE.finditer(text)]
    if not marks: return [text]
    items = []
    if marks[0].start() > 0 and text[:marks[0].start()].strip(): items.append(text[:marks[0].start()].strip())
    for i, m in enumerate(marks):
        end = marks[i+1].start() if i+1 < len(marks) else len(text)
        body = text[m.end():end].strip()
        if body: items.append(body)
    return items

SENT_SPLIT = re.compile(r'(?<=[。；;])')
def _sents(block):
    return [s.strip() for s in SENT_SPLIT.split(block) if s.strip()]

def _classify(block, sentence, seg, other_crops, mapping):
    if _has_rice(seg) and not _explicit_other_crop(seg, other_crops) and not _other_crop_in(seg, other_crops): return "rice"
    if _other_crop_in(seg, other_crops) and not _has_rice(seg): return "other"
    if _explicit_other_crop(seg, other_crops) and not _has_rice(seg): return "other"
    if _has_rice(seg): return "rice"
    if _explicit_other_crop(seg, other_crops): return "other"
    b_r = _has_rice(block); b_o = _other_crop_in(block, other_crops) or _explicit_other_crop(block, other_crops)
    if b_r and not b_o: return "rice"
    if b_o and not b_r: return "other"
    s_r = _has_rice(sentence); s_o = _other_crop_in(sentence, other_crops) or _explicit_other_crop(sentence, other_crops)
    if s_r and not s_o: return "rice"
    if s_o and not s_r: return "other"
    if (not s_r) and (not _has_rice(sentence)):
        toks = re.findall(r"[\u4e00-\u9fa5]{1,6}?(?:树|菜|豆|瓜|果|茶|桑|稻|麦|玉米|棉|薯|烟|麻|蔗|柑|橘|橙|柚|梅|柿|茄|椒|萝卜|白菜|甘蓝)", sentence)
        if any(_crop_like(t, other_crops) for t in toks):
            return "other"
    if (("防治" in sentence) or ("用于" in sentence)) and not s_r: return "other"
    if mapping: return "unknown"
    return "rice"

def _positional_map(s, kind, other_crops):
    if ("分别" not in s) or ("在" not in s) or ("上" not in s): return None
    m = re.search(r'在([^。；]{2,60}?)上', s)
    if not m: return None
    crops = [c.strip() for c in re.split(r'[、和及]', m.group(1)) if c.strip()]
    if len(crops) < 2: return None
    for cl in re.split(r'[；;。]', s):
        if "分别为" not in cl: continue
        if kind == "phi" and "天" in cl:
            vals = [int(x[0]) for x in NUM_TIAN.findall(cl)]
            if len(vals) == len(crops):
                idx = next((i for i, c in enumerate(crops) if '水稻' in c or c == '稻'), None)
                return (vals[idx], None) if idx is not None else "other"
        if kind == "use" and "次" in cl:
            vals = [int(x[0]) for x in NUM_CI.findall(cl)]
            if len(vals) == len(crops):
                idx = next((i for i, c in enumerate(crops) if '水稻' in c or c == '稻'), None)
                return (vals[idx], None) if idx is not None else "other"
    return None

def extract_rice_label(sections, uses):
    def _norm(x):
        return norm_cn(x or "").replace("安全采收间隔", "安全间隔")
    tech = _norm(sections.get("使用技术要求", ""))
    notes = _norm(sections.get("注意事项", ""))
    extra = "。".join(_norm(sections.get(k, "")) for k in ("产品性能", "中毒急救措施", "储存和运输方法") if sections.get(k))
    blocks = split_items(tech) + split_items(notes) + split_items(extra)
    # verbatim evidence map: normalized sentence key -> raw sentence
    def _key(x):
        return re.sub(r"\s+", "", _norm(x))
    _raw_map = {}
    for _raw in (sections.get("使用技术要求", ""), sections.get("注意事项", ""),
                 "。".join(sections.get(k, "") or "" for k in ("产品性能", "中毒急救措施", "储存和运输方法"))):
        for _rb in split_items(_raw or ""):
            for _rs in _sents(_rb):
                _raw_map.setdefault(_key(_rs), _rs.strip())
    def _ev(sent):
        return _raw_map.get(_key(sent), sent)
    crops = sorted({u["crop"] for u in uses if u.get("crop")})
    other_crops = [c for c in crops if '水稻' not in c and c != '稻']

    phi_rice, phi_sents, phi_flags = [], [], []
    use_rice, use_sents = [], []
    for block in blocks:
        for s in _sents(block):
            n_tian = len(NUM_TIAN.findall(s)); n_ci = len(NUM_CI.findall(s))
            has_sec = ("安全间隔" in s) or ("安全期" in s)
            has_sec_blk = ("安全间隔" in block) or ("安全期" in block)
            has_harv = ("收获" in s) or ("采收" in s)
            region = ("南方" in s and "北方" in s)
            # ---- PHI ----
            harvest_phi = bool(HARVEST_PHI.search(s))
            if has_sec or has_sec_blk or (has_harv and "间隔" in s) or harvest_phi:
                pos = _positional_map(s, "phi", other_crops) if "分别" in s else None
                if isinstance(pos, tuple):
                    phi_rice.append(pos)
                    _e = _ev(s)
                    if _e not in phi_sents: phi_sents.append(_e)
                elif pos == "other":
                    pass
                else:
                    colon_map = has_sec and (n_tian >= 2) and any(k in s for k in ("安全间隔期：", "安全间隔期:", "安全间隔期为：", "安全间隔期为:", "安全间隔期分别为", "分别"))
                    mapping = (("分别" in s) or colon_map) and not region
                    prev_end = 0
                    for m in NUM_TIAN.finditer(s):
                        a, b = m.start(), m.end()
                        seg = s[prev_end:a] if prev_end else s[:a]; prev_end = b
                        win = s[max(0, a-20):a]
                        if APP_INT.search(win): continue
                        # qualification
                        ctx_before = s[max(0, a-20):a]
                        ctx_after = s[b:min(len(s), b+8)]
                        local_phi = ("安全间隔" in ctx_before) or ("安全期" in ctx_before) or ("收获" in ctx_before) or ("采收" in ctx_before) \
                                    or (harvest_phi and ("收获前" in ctx_before or "采收前" in ctx_before)) \
                                    or ("间隔" in ctx_before and ("收获" in ctx_after or "采收" in ctx_after or harvest_phi))
                        pre_rice = has_sec_blk and bool(re.search(
                            r"(?:水稻|稻飞虱|稻纵卷叶螟|二化螟|三化螟|大螟|早稻|晚稻|中稻)[^0-9，。；;]{0,5}$", ctx_before[-18:]))
                        if not (colon_map or region or local_phi or pre_rice): continue
                        pair = (int(m.group(1)), int(m.group(2)) if m.group(2) else None)
                        cls = _classify(block, s, seg, other_crops, mapping)
                        if cls == "rice":
                            phi_rice.append(pair)
                            _e = _ev(s)
                            if _e not in phi_sents: phi_sents.append(_e)
            # ---- max uses ----
            if any(k in s for k in MAXUSE_TRIG) and "次" in s:
                pos = _positional_map(s, "use", other_crops) if "分别" in s else None
                if isinstance(pos, tuple):
                    use_rice.append(pos)
                    _e = _ev(s)
                    if _e not in use_sents: use_sents.append(_e)
                elif pos == "other":
                    pass
                else:
                    colon_map = any(k in s for k in ("使用次数：", "使用次数:", "次数：", "次数:", "分别"))
                    mapping = colon_map
                    prev_end = 0
                    for m in NUM_CI.finditer(s):
                        a, b = m.start(), m.end()
                        seg = s[prev_end:a] if prev_end else s[:a]; prev_end = b
                        win = s[max(0, a-20):a]
                        if APP_INT.search(win): continue
                        if re.search(r"(?:最后|第)\s*$", win[-6:]): continue
                        if ("间隔" in win) and not ("最多" in win.split("间隔")[-1]): continue
                        pair = (int(m.group(1)), int(m.group(2)) if m.group(2) else None)
                        if _classify(block, s, seg, other_crops, mapping) == "rice":
                            use_rice.append(pair)
                            _e = _ev(s)
                            if _e not in use_sents: use_sents.append(_e)

    def _resolve(hits):
        if not hits: return None, "not_found", []
        if any(p[1] is not None for p in hits):
            return None, "range", sorted({p[0] for p in hits} | {p[1] for p in hits if p[1]})
        vals = sorted({p[0] for p in hits})
        if len(vals) == 1: return vals[0], "ok", vals
        return None, "ambiguous", vals

    phi, pflag, pvals = _resolve(phi_rice)
    mu, mflag, mvals = _resolve(use_rice)
    res_sents = [s for blk in blocks for s in _sents(blk) if ('抗性' in s or '轮换' in s or '作用机制' in s)]
    return {"phi_days": phi, "phi_flag": pflag, "phi_vals": pvals,
            "phi_sentences": phi_sents[:3], "max_uses": mu, "max_uses_flag": mflag,
            "max_uses_vals": mvals, "max_uses_sentences": use_sents[:2],
            "resistance_sentences": res_sents[:2], "crops": crops, "rice_only": (len(other_crops) == 0)}
