# -*- coding: utf-8 -*-
"""Validation for the three v1 mapping tables (v1.1 revision; no DB changes).

Tests (original 29 checks retained + v1.1 additions):
  T1 completeness: mapping raw values == DB distinct raw values; counts match
  T2 reversible traceability: every code has >=1 raw; codes never lose raw values
  T3 ambiguity preserved: ambiguous/unmapped have NULL code; status/code consistency
  T4 query isolation: group target never matches species-specific uses; detect_class not a target join
  T5 anchor rules: method codes anchored by an exact row; stage composite rules
  T6 target naming: 大螟 -> sesamia_inferens; scientific/english/Pest24 label separated
  T7 method separation & parent codes: ambiguous rows NULL; parent codes valid; water-diluted/ULV/foliar distinct
  T8 stage split & T12 isolation: two composite stages have distinct codes; T12 is non_threshold_context,
     excluded from effective threshold-stage lookup; effective join covers 11 numeric thresholds only
Run: python validate_mappings.py
"""
import csv, os, sqlite3
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.normpath(os.path.join(HERE, "..", ".."))
MAP = os.path.join(REC, "corpus", "mappings")
DB = os.path.join(REC, "corpus", "qam7_corpus.sqlite")
REPORT = os.path.join(MAP, "mapping_validation_report.md")


def load(name):
    with open(os.path.join(MAP, name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    t_rows = load("target_mapping_v1.csv")
    m_rows = load("method_mapping_v1.csv")
    g_rows = load("growth_stage_mapping_v1.csv")
    checks = []

    def chk(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    # ---- shared structural checks (original 6) ----
    for label, rows, raw_key in (("target", t_rows, "raw_value"), ("method", m_rows, "method_raw"), ("stage", g_rows, "stage_raw")):
        raws = [r[raw_key] for r in rows]
        chk(f"{label}: raw values unique", len(raws) == len(set(raws)), f"rows={len(rows)}")
        chk(f"{label}: mapping_version/review_status/evidence_source non-empty",
            all(r["mapping_version"].strip() and r["review_status"].strip() and r["evidence_source"].strip() for r in rows),
            f"versions={sorted({r['mapping_version'] for r in rows})}, review={sorted({r['review_status'] for r in rows})}")

    # ---- T1 completeness (6) ----
    db_targets = {r[0]: r[1] for r in con.execute("SELECT target_raw, COUNT(*) FROM product_uses GROUP BY target_raw")}
    db_methods = {r[0]: r[1] for r in con.execute("SELECT method_raw, COUNT(*) FROM product_uses GROUP BY method_raw")}
    db_stages = {r[0]: r[1] for r in con.execute("SELECT growth_stage, COUNT(*) FROM thresholds GROUP BY growth_stage")}
    t_raw = {r["raw_value"] for r in t_rows}; m_raw = {r["method_raw"] for r in m_rows}; g_raw = {r["stage_raw"] for r in g_rows}
    chk("T1 target completeness", t_raw == set(db_targets), f"mapping={len(t_raw)} db={len(db_targets)} missing={sorted(set(db_targets)-t_raw)} extra={sorted(t_raw-set(db_targets))}")
    chk("T1 method completeness", m_raw == set(db_methods), f"mapping={len(m_raw)} db={len(db_methods)} missing={sorted(set(db_methods)-m_raw)} extra={sorted(m_raw-set(db_methods))}")
    chk("T1 stage completeness", g_raw == set(db_stages), f"mapping={len(g_raw)} db={len(db_stages)} missing={sorted(set(db_stages)-g_raw)} extra={sorted(g_raw-set(db_stages))}")
    chk("T1 target counts sum", sum(db_targets.values()) == con.execute("SELECT COUNT(*) FROM product_uses").fetchone()[0], f"rows={sum(db_targets.values())}")
    chk("T1 method counts sum", sum(db_methods.values()) == con.execute("SELECT COUNT(*) FROM product_uses").fetchone()[0], f"rows={sum(db_methods.values())}")
    chk("T1 stage counts sum", sum(db_stages.values()) == con.execute("SELECT COUNT(*) FROM thresholds").fetchone()[0], f"rows={sum(db_stages.values())}")

    # ---- T2 reversible traceability (4) ----
    def rev_map(rows, raw_key, code_key):
        d = defaultdict(list)
        for r in rows:
            if r[code_key].strip():
                d[r[code_key]].append(r[raw_key])
        return d
    trev = rev_map(t_rows, "raw_value", "target_code")
    mrev = rev_map(m_rows, "method_raw", "method_code")
    grev = rev_map(g_rows, "stage_raw", "growth_stage_code")
    chk("T2 target every code has raw", all(len(v) >= 1 for v in trev.values()), f"codes={len(trev)}")
    chk("T2 method every code has raw", all(len(v) >= 1 for v in mrev.values()), f"codes={len(mrev)}")
    chk("T2 stage every code has raw", all(len(v) >= 1 for v in grev.values()), f"codes={len(grev)}")
    chk("T2 target code not shared across statuses",
        len({(r["target_code"], r["mapping_status"]) for r in t_rows if r["target_code"].strip()}) ==
        len({r["target_code"] for r in t_rows if r["target_code"].strip()}), "each target_code has one status")

    # ---- T3 ambiguity preserved (5) ----
    t_ok = all((bool(r["target_code"].strip()) == (r["mapping_status"] in ("exact", "group"))) for r in t_rows)
    m_ok = all((bool(r["method_code"].strip()) == (r["mapping_status"] in ("exact", "synonym"))) for r in m_rows)
    g_ok = all((bool(r["growth_stage_code"].strip()) == (r["mapping_status"] in ("exact", "composite"))) for r in g_rows)
    chk("T3 target code/status consistency", t_ok and all(r["mapping_status"] in ("exact", "group", "ambiguous", "unmapped") for r in t_rows), "")
    chk("T3 method code/status consistency", m_ok and all(r["mapping_status"] in ("exact", "synonym", "ambiguous", "unmapped") for r in m_rows), "")
    chk("T3 stage code/status consistency", g_ok and all(r["mapping_status"] in ("exact", "composite", "ambiguous", "unmapped") for r in g_rows), "")
    chk("T3 ambiguous/unmapped targets have NULL code",
        all(not r["target_code"].strip() for r in t_rows if r["mapping_status"] in ("ambiguous", "unmapped")),
        f"ambiguous={sum(r['mapping_status']=='ambiguous' for r in t_rows)} unmapped={sum(r['mapping_status']=='unmapped' for r in t_rows)}")
    chk("T3 ambiguous methods have NULL code", all(not r["method_code"].strip() for r in m_rows if r["mapping_status"] == "ambiguous"),
        f"ambiguous={sum(r['mapping_status']=='ambiguous' for r in m_rows)}")
    chk("T3 unmapped rows have no detect_class", all(not r["detect_class"].strip() for r in t_rows if r["mapping_status"] == "unmapped"), "")

    # ---- T4 query isolation (4) ----
    tmap = {r["raw_value"]: r for r in t_rows}
    uses = list(con.execute("SELECT use_id, reg_no, target_raw, detect_class FROM product_uses"))
    by_code = defaultdict(set); by_code_reg = defaultdict(set)
    for u in uses:
        code = tmap[u["target_raw"]]["target_code"].strip()
        if code:
            by_code[code].add(u["use_id"]); by_code_reg[code].add(u["reg_no"])
    spec_codes = [r["target_code"] for r in t_rows if r["mapping_status"] == "exact"]
    group_codes = [r["target_code"] for r in t_rows if r["mapping_status"] == "group"]
    chk("T4 group code only on group rows",
        group_codes == ["rice_planthopper_group"] and "rice_planthopper_group" not in spec_codes, f"group_codes={group_codes}")
    overlap = by_code.get("rice_planthopper_group", set()) & set().union(*[by_code[c] for c in spec_codes]) if spec_codes else set()
    chk("T4 group use rows never match species-specific codes", not overlap,
        f"group_uses={len(by_code.get('rice_planthopper_group', set()))} species_uses={sum(len(by_code[c]) for c in spec_codes)} overlap={len(overlap)}")
    chk("T4 raw↔code isolation for planthoppers",
        tmap["稻飞虱"]["target_code"] == "rice_planthopper_group" and tmap["褐飞虱"]["target_code"] == "brown_planthopper"
        and tmap["灰飞虱"]["target_code"] == "small_brown_planthopper" and not tmap["飞虱"]["target_code"].strip(), "")
    class0 = {r["target_code"].strip() for r in t_rows if r["detect_class"].strip() == "0"}
    has_amb0 = any(r["detect_class"].strip() == "0" and not r["target_code"].strip() for r in t_rows)
    chk("T4 detect_class 0 maps to multiple target codes (+ambiguous NULL)", len({c for c in class0 if c}) > 1 and has_amb0,
        f"class0 target_codes={sorted(class0)}")

    # ---- T5 anchors (3) ----
    mstat = defaultdict(set)
    for r in m_rows:
        if r["method_code"].strip(): mstat[r["method_code"]].add(r["mapping_status"])
    chk("T5 every method code has an exact anchor", all("exact" in v for v in mstat.values()),
        f"codes={ {k: sorted(v) for k, v in mstat.items()} }")
    gstat = defaultdict(set)
    for r in g_rows:
        gstat[r["growth_stage_code"]].add(r["mapping_status"])
    chk("T5 stage codes anchored by exact or composite", all(v & {"exact", "composite"} for v in gstat.values()),
        f"codes={ {k: sorted(v) for k, v in gstat.items()} }")
    chk("T5 stage composite explained in notes", all(len(r["notes"].strip()) > 0 for r in g_rows if r["mapping_status"] == "composite"), "")

    # ---- T6 target naming (v1.1 addition) ----
    big = tmap["大螟"]
    chk("T6 大螟 uses stable species code sesamia_inferens",
        big["target_code"] == "sesamia_inferens" and big["mapping_status"] == "exact", f"code={big['target_code']} status={big['mapping_status']}")
    chk("T6 大螟 scientific and English names separated",
        big["scientific_name"] == "Sesamia inferens" and big["english_name"] == "Pink stem borer", f"{big['scientific_name']} / {big['english_name']}")
    chk("T6 Pest24 detect label kept separately (Meadow borer)",
        big["pest24_detect_label"] == "Meadow borer" and big["detect_class"] == "5", f"detect_class={big['detect_class']} label={big['pest24_detect_label']}")
    chk("T6 non-null target codes are snake_case; exact rows have scientific_name",
        all(r["target_code"].strip().replace("_", "").islower() for r in t_rows if r["target_code"].strip())
        and all(r["scientific_name"].strip() for r in t_rows if r["mapping_status"] == "exact"),
        "format+scientific name")
    chk("T6 rows with detect_class carry a Pest24 label; unmapped/ambiguous generic have none",
        all(r["pest24_detect_label"].strip() for r in t_rows if r["detect_class"].strip())
        and all(not r["pest24_detect_label"].strip() for r in t_rows if r["mapping_status"] == "unmapped"),
        "label completeness")

    # ---- T7 method separation & parent codes (v1.1 addition) ----
    mmap = {r["method_raw"]: r for r in m_rows}
    chk("T7 composite methods remain ambiguous with NULL code",
        all(not mmap[k]["method_code"].strip() and mmap[k]["mapping_status"] == "ambiguous"
            for k in ("喷雾、泼浇", "喷雾,泼浇", "撒滴", "洒滴")),
        "ambiguous preserved")
    chk("T7 ambiguous methods have no parent_method_code",
        all(not r["parent_method_code"].strip() for r in m_rows if r["mapping_status"] == "ambiguous"), "")
    codes = {r["method_code"].strip() for r in m_rows if r["method_code"].strip()}
    chk("T7 parent_method_code values are existing codes and not self",
        all((not r["parent_method_code"].strip()) or (r["parent_method_code"].strip() in codes and r["parent_method_code"].strip() != r["method_code"].strip())
            for r in m_rows if r["method_code"].strip()),
        f"codes={sorted(codes)}")
    chk("T7 ULV / water-diluted / foliar spray are distinct codes (not merged into spray)",
        len({"spray", mmap["超低容量喷雾"]["method_code"], mmap["兑水喷雾"]["method_code"], mmap["茎叶喷雾"]["method_code"]}) == 4
        and mmap["超低容量喷雾"]["method_code"] == "ultra_low_volume_spray"
        and mmap["兑水喷雾"]["method_code"] == "water_diluted_spray",
        f"ULV={mmap['超低容量喷雾']['method_code']} diluted={mmap['兑水喷雾']['method_code']} foliar={mmap['茎叶喷雾']['method_code']}")

    # ---- T8 stage split & T12 isolation (v1.1 addition) ----
    gmap = {r["stage_raw"]: r for r in g_rows}
    chk("T8 two composite stages have distinct codes (not merged)",
        gmap["分蘖及圆秆拔节期"]["growth_stage_code"] == "tillering_to_round_stem_jointing_stage"
        and gmap["分蘖-拔节期"]["growth_stage_code"] == "tillering_to_jointing_stage"
        and gmap["分蘖及圆秆拔节期"]["growth_stage_code"] != gmap["分蘖-拔节期"]["growth_stage_code"],
        f"{gmap['分蘖及圆秆拔节期']['growth_stage_code']} vs {gmap['分蘖-拔节期']['growth_stage_code']}")
    chk("T8 T12 stage row is non_threshold_context",
        gmap["分蘖-拔节期"]["usage_scope"] == "non_threshold_context" and gmap["分蘖及圆秆拔节期"]["usage_scope"] == "threshold_context",
        f"T12 scope={gmap['分蘖-拔节期']['usage_scope']}")
    # linked threshold ids vs DB
    db_t = {r["threshold_id"]: (r["growth_stage"], r["value_low"], r["value_high"]) for r in con.execute("SELECT threshold_id, growth_stage, value_low, value_high FROM thresholds")}
    db_by_stage = defaultdict(set)
    for tid, (st, lo, hi) in db_t.items(): db_by_stage[st].add(tid)
    link_ok = True
    for r in g_rows:
        want = {int(x) for x in r["linked_threshold_ids"].split(";") if x.strip()}
        if want != db_by_stage[r["stage_raw"]]: link_ok = False
    chk("T8 linked_threshold_ids match thresholds table", link_ok, "per stage_raw")
    eff_rows = [r for r in g_rows if r["usage_scope"] == "threshold_context"]
    noneff_rows = [r for r in g_rows if r["usage_scope"] == "non_threshold_context"]
    chk("T8 usage_scope values valid", all(r["usage_scope"] in ("threshold_context", "non_threshold_context") for r in g_rows) and len(noneff_rows) == 1, f"threshold={len(eff_rows)} non_threshold={len(noneff_rows)}")
    chk("T8 effective threshold-stage join covers exactly the 11 numeric thresholds",
        sum(len(db_by_stage[r["stage_raw"]]) for r in eff_rows) == 11 and all(db_t[t][1] is not None for r in eff_rows for t in db_by_stage[r["stage_raw"]]),
        f"rows={sum(len(db_by_stage[r['stage_raw']]) for r in eff_rows)}")
    chk("T8 T12 excluded: its threshold has no value and its stage code is not in effective set",
        all(db_t[t][1] is None for r in noneff_rows for t in db_by_stage[r["stage_raw"]])
        and not ({r["growth_stage_code"] for r in eff_rows} & {r["growth_stage_code"] for r in noneff_rows}),
        f"excluded_threshold_ids={sorted(t for r in noneff_rows for t in db_by_stage[r['stage_raw']])}")
    chk("T8 exact-match isolation: query tillering_to_jointing_stage returns 0 threshold_context rows",
        sum(len(db_by_stage[r["stage_raw"]]) for r in eff_rows if r["growth_stage_code"] == "tillering_to_jointing_stage") == 0
        and sum(len(db_by_stage[r["stage_raw"]]) for r in eff_rows if r["growth_stage_code"] == "tillering_to_round_stem_jointing_stage") == 1,
        "T09 code returns 1 numeric threshold; T12 code returns 0 effective rows")

    # ---- report ----
    lines = ["# 三张映射表校验报告（v1.1 修订，2026-12-22）", "",
             f"- 数据源：`corpus/qam7_corpus.sqlite`（corpus v0.1 rev extract13）",
             "- 校验脚本：`code/corpus_build/validate_mappings.py`；本阶段**不修改数据库**，仅在 CSV 层验证。",
             "- 映射版本：`v1.1`（v1.0 的小修订：大螟物种代码、方法父子码与兑水喷雾独立代码、复合生育期拆分与 T12 隔离）；所有行 `review_status=approved`（人工签字：王文杰 2026-12-22，见 `corpus/audit/SIGNOFF_RECORD.md`）。", "",
             "## 测试结果", "", "| 检查 | 结果 | 说明 |", "|---|---|---|"]
    for name, ok, detail in checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines += ["", f"**总判定：{'PASS' if all(x[1] for x in checks) else 'FAIL'}**（{sum(x[1] for x in checks)}/{len(checks)}）", ""]

    lines += ["## 可逆追溯：代码 → 原始值", "", "### target_mapping_v1", "", "| target_code | raw_value | status | detect_class | Pest24 label | rows |", "|---|---|---|---|---|---:|"]
    for r in t_rows:
        if r["target_code"].strip():
            lines.append(f"| {r['target_code']} | {r['raw_value']} | {r['mapping_status']} | {r['detect_class']} | {r['pest24_detect_label']} | {db_targets.get(r['raw_value'], 0)} |")
    lines += ["", "未映射（NULL）：" + "、".join(f"{r['raw_value']}（{r['mapping_status']}，{db_targets.get(r['raw_value'], 0)}）" for r in t_rows if not r["target_code"].strip()), ""]
    lines += ["### method_mapping_v1", "", "| method_code | parent | raw_values | rows |", "|---|---|---|---:|"]
    m_groups = defaultdict(list)
    for r in m_rows:
        if r["method_code"].strip(): m_groups[r["method_code"]].append(r)
    for code, rs in m_groups.items():
        lines.append(f"| {code} | {rs[0]['parent_method_code']} | " + "、".join(f"{r['method_raw']}({r['mapping_status']})" for r in rs) + f" | {sum(db_methods.get(r['method_raw'],0) for r in rs)} |")
    lines += ["", "未映射（NULL）：" + "、".join(f"{r['method_raw']}（{r['mapping_status']}，{db_methods.get(r['method_raw'], 0)}）" for r in m_rows if not r["method_code"].strip()), ""]
    lines += ["### growth_stage_mapping_v1", "", "| growth_stage_code | raw_value | usage_scope | linked_threshold_ids | thresholds |", "|---|---|---|---|---:|"]
    for r in g_rows:
        lines.append(f"| {r['growth_stage_code']} | {r['stage_raw']} | {r['usage_scope']} | {r['linked_threshold_ids']} | {db_stages.get(r['stage_raw'],0)} |")
    lines += ["", "### 查询隔离验证（SQL 层计数）", "",
              f"- `target_code='rice_planthopper_group'` → {len(by_code.get('rice_planthopper_group', set()))} 条用途行 / {len(by_code_reg.get('rice_planthopper_group', set()))} 个产品；仅来自 raw `稻飞虱`。",
              f"- `target_code='brown_planthopper'` → {len(by_code.get('brown_planthopper', set()))} 条用途行；仅来自 raw `褐飞虱`；与 group 用途行交集 {len(by_code.get('brown_planthopper', set()) & by_code.get('rice_planthopper_group', set()))}。",
              f"- `detect_class=0` 覆盖的 target_code：{sorted(class0)}；其中包含 NULL（`飞虱` ambiguous）→ detect_class 不能作为农业靶标 JOIN 键。",
              "- 生育期：`usage_scope='threshold_context'` 覆盖 11 条有数值阈值（threshold_id 1–11）；`non_threshold_context` 仅 T12（无 value_low），其代码 `tillering_to_jointing_stage` 不在有效阈值检索集合中；`tillering_to_round_stem_jointing_stage` 仅对应 T09。",
              "", "## 说明", "",
              "- 本阶段不新增数据库列、不改 Schema v2.1；映射表在 CSV 层使用，已审核通过但尚未迁移数据库代码列。",
              "- 所有行 `review_status=approved`（2026-12-22）；`ambiguous` / `unmapped` 的 raw 不参与具体虫种查询和推荐。",
              "- `mapping_status` 词表：target=`exact|group|ambiguous|unmapped`；method=`exact|synonym|ambiguous|unmapped`；stage=`exact|composite|ambiguous|unmapped`。"]
    open(REPORT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("checks", len(checks), "passed", sum(x[1] for x in checks))
    for name, ok, detail in checks:
        if not ok: print("FAIL", name, detail)
    print("report", REPORT)
    return 0 if all(x[1] for x in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
