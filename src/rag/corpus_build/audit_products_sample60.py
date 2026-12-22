# -*- coding: utf-8 -*-
"""60-product stratified audit for Corpus v0.1 (AI pre-check against archived raw pages).

Sampling: seed 20261220; strata by products.phi_status:
  ok 30, ambiguous 10, range 2 (all), parse_failed 8, not_mentioned 10.
Auditor = WorkBuddy (AI), NOT human GT. Findings flag extraction rules; no manual row edits.

Outputs (corpus/audit/): products_sample60.csv, products_sample60_uses.csv
"""
import csv
import html
import json
import os
import random
import re
import sqlite3
import tarfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CORPUS = os.path.join(ROOT, "corpus")
DB = os.path.join(CORPUS, "qam7_corpus.sqlite")
OUT = os.path.join(CORPUS, "audit")
os.makedirs(OUT, exist_ok=True)
SEED = 20261220
STRATA = {"ok": 30, "ambiguous": 10, "range": 2, "parse_failed": 1, "not_mentioned": 17}  # parse_failed only 1 row left
RICE_HINT = ("稻飞虱", "稻纵卷叶螟", "二化螟", "三化螟", "大螟", "稻蓟马", "稻苞虫", "稻瘿蚊", "早稻", "晚稻", "中稻", "单季稻", "双季稻")


def text_of(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<br\s*/?>", "\n", h, flags=re.I)
    h = re.sub(r"<[^>]+>", "\n", h)
    return html.unescape(h).replace("\xa0", " ")


def norm(s):
    return re.sub(r"\s+", "", s or "")


def load_raw(needed_ids, needed_regs):
    detail, tag = {}, {}
    with tarfile.open(os.path.join(CORPUS, "sources/raw/S3_ICAMA/S3_ICAMA_raw_html.tar.gz"), "r:gz") as tf:
        for m in tf:
            if not m.isfile():
                continue
            kind, name = m.name.split("/", 1)
            if name.endswith(".html"):
                name = name[:-5]
            if kind == "detail" and name in needed_ids:
                detail[name] = tf.extractfile(m).read().decode("utf-8", "ignore")
            elif kind == "tag" and name in needed_regs:
                tag[name] = tf.extractfile(m).read().decode("utf-8", "ignore")
    return detail, tag


def crop_set(tt):
    cr = set()
    for m in re.finditer(r"水稻|小麦|玉米|甘蔗|柑橘|柑桔|苹果|茶叶|茶树|蔬菜|棉花|花生|大豆|甘蓝|枸杞|石榴", tt):
        cr.add(m.group(0))
    return cr


OTHER_CROP_WORDS = ("甘蓝", "十字花科", "茶树", "茶叶", "蔬菜", "柑橘", "柑桔", "苹果", "棉花", "小麦", "玉米",
                    "大豆", "花生", "烟草", "姜", "大葱", "蒜", "黄瓜", "西瓜", "荔枝", "香蕉", "松树", "小白菜", "茭白")

def rice_scoped(seg, rice_only, other_crops):
    if "水稻" in seg or any(k in seg for k in RICE_HINT):
        return True
    if any(k in seg for k in OTHER_CROP_WORDS):
        return False
    if any(c in seg for c in other_crops):
        return False
    return rice_only


def audit_phi(p, tt, ttn, crops):
    other = [c for c in crops if "水稻" not in c and c not in ("稻", "柑桔", "柑橘")]
    rice_only = bool(crops) and all(("水稻" in c or c == "稻") for c in crops)
    sents = [s.strip() for s in re.split(r"[。；;\n]", ttn)
             if ("安全间隔" in s or "安全期" in s or ("间隔" in s and ("收获" in s or "采收" in s))
                 or re.search(r"最后.{0,12}(?:收获前|采收前)\s*\d+\s*天", s))]
    # numbers + days in rice-scoped sentences (or all if rice-only / mapping with 水稻)
    nums = []
    for s in sents:
        if rice_scoped(s, rice_only, other):
            for m in re.finditer(r"(\d+)(?:\s*[-—~至]\s*(\d+))?\s*天", s):
                nums.append(int(m.group(1)))
                if m.group(2):
                    nums.append(int(m.group(2)))
    st = p["phi_status"]
    if st == "ok":
        val = p["phi_days"]
        evs = [x.strip() for x in (p["phi_evidence"] or "").split(" | ") if x.strip()]
        ttn_n = ttn.replace("安全采收间隔", "安全间隔")
        ev_in_raw = bool(evs) and all(norm(e) in ttn_n for e in evs)
        num_ok = val is not None and (val in nums)
        ok = ev_in_raw and num_ok
        verdict = "pass" if ok else ("evidence_not_in_raw" if not ev_in_raw else "value_not_near_interval_in_raw")
    elif st in ("ambiguous", "range"):
        vals = [int(x) for x in re.findall(r"\d+", p["phi_value_raw"] or "")]
        ok = bool(vals) and all(v in nums for v in vals)
        verdict = "pass_noted_values_present" if ok else "noted_values_not_found_in_rice_context"
    elif st == "parse_failed":
        simple = []
        for s in sents:
            if rice_scoped(s, rice_only, other) and re.search(r"安全间隔(?:使用)?期[^0-9]{0,6}\d+\s*天", s):
                simple.append(s)
        ok = not simple
        verdict = "missed_parse_possible" if simple else "complex_parse_failed"
    else:
        all_phi = [s.strip() for s in re.split(r"[。；;\n]", ttn) if ("安全间隔" in s or ("间隔" in s and ("收获" in s or "采收" in s)))]
        ok = not any(rice_scoped(s, rice_only, other) for s in all_phi)
        verdict = "pass_absent" if ok else "rice_statement_present_but_marked_not_mentioned"
    return verdict, int(ok), " || ".join(sents[:2])[:220]


def audit_mu(p, tt, ttn, crops):
    other = [c for c in crops if "水稻" not in c and c not in ("稻", "柑桔", "柑橘")]
    rice_only = bool(crops) and all(("水稻" in c or c == "稻") for c in crops)
    sents = [s.strip() for s in re.split(r"[。；;\n]", ttn)
             if any(k in s for k in ("每季", "每季节", "每季作物", "作物周期", "每个周期", "一季")) and "次" in s]
    nums = []
    for s in sents:
        if not rice_scoped(s, rice_only, other):
            continue
        for m in re.finditer(r"(\d+)(?:\s*[-—~至]\s*(\d+))?\s*次", s):
            pre = s[max(0, m.start() - 6):m.start()]
            if re.search(r"(?:最后|第)$", pre):
                continue
            nums.append(int(m.group(1)))
            if m.group(2):
                nums.append(int(m.group(2)))
    st = p["max_uses_status"]
    if st == "ok":
        val = p["max_uses"]
        evs = [x.strip() for x in (p["max_uses_evidence"] or "").split(" | ") if x.strip()]
        ttn_n = ttn.replace("安全采收间隔", "安全间隔")
        ev_in_raw = bool(evs) and all(norm(e) in ttn_n for e in evs)
        num_ok = val is not None and (val in nums)
        ok = ev_in_raw and num_ok
        verdict = "pass" if ok else ("evidence_not_in_raw" if not ev_in_raw else "value_not_in_rice_max_use_statement")
    elif st in ("ambiguous", "range"):
        vals = [int(x) for x in re.findall(r"\d+", p["max_uses_value_raw"] or "")]
        ok = bool(vals) and all(v in nums for v in vals)
        verdict = "pass_noted_values_present" if ok else "noted_values_not_in_rice_context"
    elif st == "parse_failed":
        simple = [s for s in sents if rice_scoped(s, rice_only, other) and
                  re.search(r"(?:每季|一季|每季作物)[^。；]{0,14}最多(?:使用|施用|施药)[^。；]{0,5}?\d+次", s)]
        ok = not simple
        verdict = "missed_parse_possible" if simple else "complex_parse_failed"
    else:
        all_mu = [s.strip() for s in re.split(r"[。；;\n]", ttn)
                  if any(k in s for k in ("每季", "每季节", "每季作物", "作物周期", "每个周期", "一季")) and "次" in s]
        ok = not any(rice_scoped(s, rice_only, other) for s in all_mu)
        verdict = "pass_absent" if ok else "rice_statement_present_but_marked_not_mentioned"
    return verdict, int(ok), " || ".join(sents[:2])[:220]


def main():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    fixed = os.path.join(OUT, "sample60_fixed_regs.csv")
    if os.path.exists(fixed):
        # keep the original 60-product sample fixed so sign-off sheet and second read stay comparable
        fx = list(csv.DictReader(open(fixed, encoding="utf-8-sig")))
        sample = [(r["sample_phi_stratum"], r["reg_no"]) for r in sorted(fx, key=lambda x: int(x["sample_id"]))]
    else:
        rng = random.Random(SEED)
        strata = {}
        for st, n in STRATA.items():
            regs = [r["reg_no"] for r in con.execute("SELECT reg_no FROM products WHERE phi_status=? ORDER BY reg_no", (st,))]
            rng.shuffle(regs)
            strata[st] = regs[:n]
        sample = [(st, reg) for st, regs in strata.items() for reg in regs]
    assert len(sample) == 60, len(sample)
    uniq = json.load(open(os.path.join(CORPUS, "sources/raw/S3_ICAMA/lists/unique.json"), encoding="utf-8"))
    reg_to_id = {m["reg_no"]: gid for gid, m in uniq.items()}
    detail, tag = load_raw({reg_to_id[r] for _, r in sample}, {r for _, r in sample})

    rows, use_out = [], []
    for st, reg in sample:
        p = con.execute("SELECT * FROM products WHERE reg_no=?", (reg,)).fetchone()
        gid = reg_to_id[reg]
        dt, tt = text_of(detail[gid]), text_of(tag[reg])
        dtn = norm(dt)
        ttn = re.sub(r"(?<=[0-9])\s+(?=[0-9])", "", norm(tt))
        crops = [u["crop_raw"] for u in con.execute("SELECT DISTINCT crop_raw FROM product_uses WHERE reg_no=?", (reg,))]
        pv, pp, pev = audit_phi(p, tt, ttn, crops)
        mv, mp, mev = audit_mu(p, tt, ttn, crops)

        # active single ingredient (independent scan)
        msec = re.search(r"有效成分信息(.*?)</table>", detail[gid], re.S)
        n_active_raw = 0
        if msec:
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", msec.group(1), re.S):
                tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
                if len(tds) == 3 and "有效成分" not in re.sub(r"<[^>]+>", "", tds[0]):
                    n_active_raw += 1
        active_pass = n_active_raw == 1 and p["ingredient_scope"] == "single_ingredient_only" and \
            p["active_ingredient"] in dt and p["active_ingredient"] in tt
        active_verdict = "pass" if active_pass else f"active_count_raw={n_active_raw}"

        # registration status
        mv_raw = re.search(r"有效期至[：:\s]*</td>\s*<td[^>]*>\s*([0-9\-/]+)", detail[gid])
        raw_v = mv_raw.group(1) if mv_raw else ""
        rv_iso = re.sub(r"(\d{4})-(\d{1,2})-(\d{1,2})",
                        lambda m: f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", raw_v.strip())
        exp_status = "valid_at_access" if rv_iso >= "2026-12-20" else "expired_at_access"
        reg_pass = bool(raw_v) and rv_iso == (p["valid_until"] or "") and p["registration_status"] == exp_status
        reg_verdict = "pass" if reg_pass else f"mismatch raw={rv_iso} db={p['valid_until']} status={p['registration_status']}"

        uses = con.execute("SELECT * FROM product_uses WHERE reg_no=? ORDER BY use_id", (reg,)).fetchall()
        dose_all = tgt_all = 1
        for u in uses:
            if u["dose_raw"].strip() == "/":
                dose_verdict, dp = "registry_value_missing_slash", 0
            else:
                in_raw = norm(u["dose_raw"]) in dtn
                unit_ok = bool(re.search(r"(克|毫升|升|千克|kg|ml|g|粒|袋|包)", u["dose_raw"])) and bool(re.search(r"\d", u["dose_raw"]))
                dp = in_raw and unit_ok
                dose_verdict = "pass" if dp else ("not_in_raw" if not in_raw else "unit_or_number_missing")
            tgt_raw_ok = u["target_raw"] in dt
            consistent = ((u["target_status"] in ("exact", "group")) == (u["target_normalized"] is not None)
                          and (u["detect_class_status"] in ("exact", "broad")) == (u["detect_class"] is not None))
            tp = tgt_raw_ok and consistent
            tgt_verdict = "pass" if tp else ("target_not_in_raw" if not tgt_raw_ok else "mapping_inconsistent")
            dose_all &= int(dp); tgt_all &= int(tp)
            use_out.append({
                "reg_no": reg, "sample_phi_stratum": st, "crop_raw": u["crop_raw"], "target_raw": u["target_raw"],
                "detect_class": u["detect_class"], "detect_class_status": u["detect_class_status"],
                "target_normalized": u["target_normalized"], "target_status": u["target_status"],
                "dose_raw": u["dose_raw"], "method_raw": u["method_raw"],
                "dose_verdict": dose_verdict, "dose_pass": int(dp), "target_verdict": tgt_verdict, "target_pass": int(tp),
            })

        rows.append({
            "sample_id": len(rows) + 1, "reg_no": reg, "product_name": p["product_name"],
            "sample_phi_stratum": st, "phi_status": p["phi_status"], "phi_days": p["phi_days"] if p["phi_days"] is not None else "",
            "phi_value_raw": p["phi_value_raw"] or "", "phi_verdict": pv, "phi_audit_pass": pp,
            "phi_evidence_db": (p["phi_evidence"] or "")[:240], "phi_raw_sentences": pev,
            "max_uses_status": p["max_uses_status"], "max_uses": p["max_uses"] if p["max_uses"] is not None else "",
            "max_uses_value_raw": p["max_uses_value_raw"] or "", "max_uses_verdict": mv, "max_uses_audit_pass": mp,
            "max_uses_evidence_db": (p["max_uses_evidence"] or "")[:240], "max_uses_raw_sentences": mev,
            "active_ingredient": p["active_ingredient"], "active_content": p["active_content"],
            "active_verdict": active_verdict, "active_pass": int(active_pass),
            "n_uses": len(uses), "dose_all_pass": dose_all, "target_all_pass": tgt_all,
            "valid_until": p["valid_until"], "registration_status": p["registration_status"],
            "registration_verdict": reg_verdict, "registration_pass": int(reg_pass),
        })

    with open(os.path.join(OUT, "products_sample60.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open(os.path.join(OUT, "products_sample60_uses.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(use_out[0].keys())); w.writeheader(); w.writerows(use_out)
    con.close()

    def pct(a, b): return f"{a}/{b} ({100 * a / b:.1f}%)" if b else "n/a"
    print("sample", len(rows), "uses", len(use_out))
    print("phi pass", pct(sum(r["phi_audit_pass"] for r in rows), len(rows)))
    print("max_uses pass", pct(sum(r["max_uses_audit_pass"] for r in rows), len(rows)))
    print("active pass", pct(sum(r["active_pass"] for r in rows), len(rows)))
    print("registration pass", pct(sum(r["registration_pass"] for r in rows), len(rows)))
    print("dose uses pass", pct(sum(r["dose_pass"] for r in use_out), len(use_out)))
    print("target uses pass", pct(sum(r["target_pass"] for r in use_out), len(use_out)))
    for fld in ("phi_verdict", "max_uses_verdict", "active_verdict", "registration_verdict"):
        print(fld, Counter(r[fld] for r in rows))
    for fld in ("dose_verdict", "target_verdict"):
        print(fld, Counter(r[fld] for r in use_out))
    print("\n-- flagged rows --")
    for r in rows:
        if (not r["phi_audit_pass"] or not r["max_uses_audit_pass"] or not r["active_pass"] or not r["registration_pass"]
                or "complex" in r["phi_verdict"] or "complex" in r["max_uses_verdict"]):
            print(r["sample_id"], r["reg_no"], r["product_name"], "| phi:", r["phi_status"], r["phi_verdict"],
                  "| mu:", r["max_uses_status"], r["max_uses_verdict"], "| active:", r["active_verdict"],
                  "| reg:", r["registration_verdict"])
            print("   PHI:", r["phi_raw_sentences"][:150])
            print("   MU :", r["max_uses_raw_sentences"][:150])


if __name__ == "__main__":
    main()
