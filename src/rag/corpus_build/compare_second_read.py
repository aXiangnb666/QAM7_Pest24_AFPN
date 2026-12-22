"""Compare the independent Qwen second read with the database values and the rule extractor.

Outputs:
  corpus/audit/second_read_qwen_compare.csv
  corpus/audit/second_read_qwen_compare.md
"""
import csv, gzip, json, os, re, sqlite3
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.normpath(os.path.join(HERE, "..", ".."))
AUDIT = os.path.join(REC, "corpus", "audit")
DB = os.path.join(REC, "corpus", "qam7_corpus.sqlite")
RECORDS = os.path.join(REC, "corpus", "sources", "raw", "S3_ICAMA", "records_final.jsonl.gz")
SEC = ("使用技术要求", "注意事项", "产品性能", "储存和运输方法")


def label_text(rec):
    sec = rec.get("tag_sections", {})
    return "\n".join((sec.get(k) or "").strip() for k in SEC if (sec.get(k) or "").strip())


def norm(s):
    return re.sub(r"\s+", "", s or "")


def nums_from_raw(raw):
    if not raw:
        return []
    out = []
    for tok in re.split(r"[;,，、/|]", str(raw)):
        tok = tok.strip()
        if not tok:
            continue
        m = re.match(r"^(\d+)(?:\s*[-—~至]\s*(\d+))?$", tok)
        if m:
            out.append(int(m.group(1)))
            if m.group(2):
                out.append(int(m.group(2)))
        else:
            for x in re.findall(r"\d+", tok):
                out.append(int(x))
    return sorted(set(out))


def model_view(ans, kind):
    """kind = 'phi' | 'mu'. Return (status, vals, scope, quote, mentioned)."""
    if not ans:
        return "no_answer", [], "", "", False
    pre = "phi" if kind == "phi" else "max_uses"
    vkey = "phi_values_days" if kind == "phi" else "max_uses_values"
    rkey = "phi_is_range" if kind == "phi" else "max_uses_is_range"
    scope = ans.get(f"{pre}_scope", "")
    mentioned = bool(ans.get(f"{pre}_mentioned"))
    quote = ans.get(f"{pre}_quote", "") or ""
    vals = ans.get(vkey) or []
    clean = []
    for v in vals:
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            clean.append(int(v))
        elif isinstance(v, str) and v.strip().isdigit():
            clean.append(int(v.strip()))
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, (int, float)) and not isinstance(x, bool):
                    clean.append(int(x))
    clean = sorted(set(clean))
    if (not mentioned) or (not clean) or scope == "other_crop_only" or scope == "not_stated":
        status = "absent" if scope != "other_crop_only" else "other_crop_only"
        return status, [], scope, quote, mentioned
    if ans.get(rkey) and len(clean) >= 2:
        return "range", clean, scope, quote, mentioned
    if len(clean) == 1:
        return "ok", clean, scope, quote, mentioned
    return "ambiguous", clean, scope, quote, mentioned


def compare_field(db_row, ans, kind):
    """Return dict with db/model summary and category."""
    if kind == "phi":
        st = db_row["phi_status"]; val = db_row["phi_days"]; raw = db_row["phi_value_raw"]; ev = db_row["phi_evidence"] or ""
    else:
        st = db_row["max_uses_status"]; val = db_row["max_uses"]; raw = db_row["max_uses_value_raw"]; ev = db_row["max_uses_evidence"] or ""
    if st == "ok":
        db_vals = [int(val)] if val is not None else []
        db_status = "ok"
    elif st in ("ambiguous", "range"):
        db_vals = nums_from_raw(raw)
        db_status = st
    elif st == "not_mentioned":
        db_vals = []; db_status = "absent"
    else:
        db_vals = []; db_status = st  # parse_failed / missing_evidence

    m_status, m_vals, m_scope, m_quote, m_ment = model_view(ans, kind)

    if db_status == "parse_failed":
        cat = "db_parse_failed"
    elif db_status == "absent" and m_status in ("absent", "other_crop_only"):
        cat = "agree_absent"
    elif db_status == "absent" and m_vals:
        cat = "model_finds_value_db_not_mentioned"
    elif db_status != "absent" and m_status in ("absent", "other_crop_only"):
        cat = "db_value_model_absent"
    elif sorted(db_vals) == sorted(m_vals):
        if db_status == "ok" and m_status == "ok":
            cat = "agree_value"
        elif db_status == "range" and m_status == "range":
            cat = "agree_range"
        elif db_status == "ambiguous" and m_status == "ambiguous":
            cat = "agree_multi"
        else:
            cat = f"agree_valueset_status_diff({db_status}->{m_status})"
    else:
        cat = "disagree_value"
    return {
        "db_status": st, "db_values": ";".join(map(str, db_vals)) if db_vals else "",
        "db_raw": raw or "", "db_evidence": ev[:300],
        "model_status": m_status, "model_values": ";".join(map(str, m_vals)) if m_vals else "",
        "model_scope": m_scope, "model_quote": (m_quote or "")[:200], "model_ment": m_ment,
        "model_uncertainty": ((ans or {}).get("uncertainty") or "")[:200],
        "category": cat,
    }


def main():
    sheet = list(csv.DictReader(open(os.path.join(AUDIT, "products_sample60.csv"), encoding="utf-8-sig")))
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    prod = {r["reg_no"]: dict(r) for r in con.execute("select * from products")}
    recs = {json.loads(l)["reg_no"]: json.loads(l) for l in gzip.open(RECORDS, "rt", encoding="utf-8")}
    second = {}
    for l in open(os.path.join(AUDIT, "second_read_qwen.jsonl"), encoding="utf-8"):
        try:
            d = json.loads(l); second[d["reg_no"]] = d
        except Exception:
            pass

    rows = []
    for s in sheet:
        reg = s["reg_no"]
        p = prod[reg]; d = second.get(reg)
        ans = d.get("answer") if d else None
        f_phi = compare_field(p, ans, "phi")
        f_mu = compare_field(p, ans, "mu")
        txt = norm(label_text(recs[reg]))
        def quote_ok(q):
            qn = norm(q)
            return bool(qn) and qn in txt
        rows.append({
            "sample_id": s["sample_id"], "reg_no": reg, "product_name": p["product_name"],
            "phi_stratum": s["sample_phi_stratum"], "parse_ok": d.get("parse_ok") if d else "",
            "latency_s": d.get("latency_s") if d else "",
            **{f"phi_{k}": v for k, v in f_phi.items()},
            "phi_quote_in_label": quote_ok(f_phi["model_quote"]),
            **{f"mu_{k}": v for k, v in f_mu.items()},
            "mu_quote_in_label": quote_ok(f_mu["model_quote"]),
        })

    csv_path = os.path.join(AUDIT, "second_read_qwen_compare.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    # ---------------- report ----------------
    def block(field, title, db_label):
        cats = Counter(r[f"{field}_category"] for r in rows)
        lines = [f"### {title}", "", "| 分类 | 条数 |", "|---|---:|"]
        order = ["agree_value", "agree_multi", "agree_range", "agree_absent",
                 "disagree_value", "model_finds_value_db_not_mentioned", "db_value_model_absent",
                 "db_parse_failed"]
        for k in order:
            if cats.get(k):
                lines.append(f"| {k} | {cats[k]} |")
        for k, v in cats.items():
            if k not in order:
                lines.append(f"| {k} | {v} |")
        lines.append("")
        lines.append(f"| sample | reg_no | 产品 | DB {db_label} | 模型读数 | 分类 | 模型依据 |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in rows:
            c = r[f"{field}_category"]
            if c.startswith("agree"):
                continue
            dbv = (f"{r[f'{field}_db_status']} / {r[f'{field}_db_values']}" if r[f"{field}_db_values"]
                   else r[f"{field}_db_status"])
            mv = f"{r[f'{field}_model_status']} / {r[f'{field}_model_values']}" if r[f"{field}_model_values"] else r[f"{field}_model_status"]
            lines.append(f"| {r['sample_id']} | {r['reg_no']} | {r['product_name']} | {dbv} | {mv} | {c} | "
                         f"{(r[f'{field}_model_quote'] or '')[:110]} |")
        lines.append("")
        return lines

    md = ["# 60 条产品字段：本地 Qwen 第二遍独立重读 vs 规则抽取/数据库", "",
          "- 模型：`qwen2.5-7b-instruct-local:latest`（Ollama，temperature 0，离线）",
          "- 输入：只给原始核准标签的 `使用技术要求 / 注意事项 / 产品性能 / 储存和运输方法` 原文 + 产品名 + 水稻登记靶标；未提供数据库值、未提供规则抽取中间结果、未提供本审计表 AI 判定。",
          "- 输出：`second_read_qwen.jsonl`（原始回答）；对照表 `second_read_qwen_compare.csv`。",
          "- 性质：这是**第二个 AI 的独立复核**，用于发现转录偏差/规则盲点，仍然不是人工 GT，不能标为 human verified。", ""]
    md.append(f"样本数：{len(rows)}；模型成功解析 JSON：{sum(1 for r in rows if r['parse_ok'] is True)}/{len(rows)}")
    md.append("")
    md += block("phi", "安全间隔期 PHI", "phi")
    md += block("mu", "每季最多使用次数 max_uses", "max_uses")

    # quote containment
    qp = sum(1 for r in rows if r["phi_quote_in_label"]); qm = sum(1 for r in rows if r["mu_quote_in_label"])
    md += ["### 引文可回查性", "",
           f"- PHI 引文能在标签原文逐字找到：{qp}/{len(rows)}；max_uses 引文能在标签原文逐字找到：{qm}/{len(rows)}。",
           "- 找不到引文的行通常是模型改写了原句（引用规整化），需把它当作模型表述而非原文证据。", ""]

    # high-priority list: model finds value where DB says absent, or numeric disagreement
    hp = [r for r in rows if r["phi_category"] in ("model_finds_value_db_not_mentioned", "disagree_value")
          or r["mu_category"] in ("model_finds_value_db_not_mentioned", "disagree_value")]
    md += ["### 需要人工重点看的分歧（数值冲突或 DB 未提及而模型读出）", ""]
    if not hp:
        md.append("（无）")
    else:
        md.append("| sample | reg_no | 产品 | 字段 | DB | 模型 | 分类 |")
        md.append("|---|---|---|---|---|---|---|")
        for r in hp:
            for f, lab in (("phi", "PHI"), ("mu", "max_uses")):
                c = r[f"{f}_category"]
                if c in ("model_finds_value_db_not_mentioned", "disagree_value"):
                    md.append(f"| {r['sample_id']} | {r['reg_no']} | {r['product_name']} | {lab} | "
                              f"{r[f'{f}_db_status']}/{r[f'{f}_db_values']}（{r[f'{f}_db_raw']}） | "
                              f"{r[f'{f}_model_status']}/{r[f'{f}_model_values']} | {c} |")
    md.append("")
    with open(os.path.join(AUDIT, "second_read_qwen_compare.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("rows", len(rows))
    for f in ("phi", "mu"):
        print(f, dict(Counter(r[f"{f}_category"] for r in rows)))
    print("quote_in_label phi/mu", qp, qm)
    print("written", csv_path)


if __name__ == "__main__":
    main()
