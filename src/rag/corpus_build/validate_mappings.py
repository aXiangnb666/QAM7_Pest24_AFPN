# -*- coding: utf-8 -*-
"""Validation for the three v1 mapping tables (no DB changes).

Tests:
  T1 completeness: mapping raw values == DB distinct raw values; counts match
  T2 reversible traceability: every code has >=1 raw; codes never lose raw values
  T3 ambiguity preserved: ambiguous/unmapped have NULL code; status/code consistency
  T4 query isolation: group target never matches species-specific uses; detect_class not a target join
  T5 anchor rules: method codes anchored by an exact row; stage composite rules
Run: python validate_mappings.py
"""
import csv, os, sqlite3, json
from collections import defaultdict, Counter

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
    checks = []  # (name, passed, detail)

    def chk(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    # ---- shared structural checks ----
    for label, rows, raw_key in (("target", t_rows, "raw_value"), ("method", m_rows, "method_raw"), ("stage", g_rows, "stage_raw")):
        raws = [r[raw_key] for r in rows]
        chk(f"{label}: raw values unique", len(raws) == len(set(raws)), f"rows={len(rows)}")
        chk(f"{label}: mapping_version/review_status/evidence_source non-empty",
            all(r["mapping_version"].strip() and r["review_status"].strip() and r["evidence_source"].strip() for r in rows),
            f"versions={sorted({r['mapping_version'] for r in rows})}, review={sorted({r['review_status'] for r in rows})}")

    # ---- T1 completeness ----
    db_targets = {r[0]: r[1] for r in con.execute("SELECT target_raw, COUNT(*) FROM product_uses GROUP BY target_raw")}
    db_methods = {r[0]: r[1] for r in con.execute("SELECT method_raw, COUNT(*) FROM product_uses GROUP BY method_raw")}
    db_stages = {r[0]: r[1] for r in con.execute("SELECT growth_stage, COUNT(*) FROM thresholds GROUP BY growth_stage")}

    t_raw = {r["raw_value"] for r in t_rows}
    m_raw = {r["method_raw"] for r in m_rows}
    g_raw = {r["stage_raw"] for r in g_rows}
    chk("T1 target completeness", t_raw == set(db_targets), f"mapping={len(t_raw)} db={len(db_targets)} missing={sorted(set(db_targets)-t_raw)} extra={sorted(t_raw-set(db_targets))}")
    chk("T1 method completeness", m_raw == set(db_methods), f"mapping={len(m_raw)} db={len(db_methods)} missing={sorted(set(db_methods)-m_raw)} extra={sorted(m_raw-set(db_methods))}")
    chk("T1 stage completeness", g_raw == set(db_stages), f"mapping={len(g_raw)} db={len(db_stages)} missing={sorted(set(db_stages)-g_raw)} extra={sorted(g_raw-set(db_stages))}")
    chk("T1 target counts sum", sum(db_targets.values()) == con.execute("SELECT COUNT(*) FROM product_uses").fetchone()[0], f"rows={sum(db_targets.values())}")
    chk("T1 method counts sum", sum(db_methods.values()) == con.execute("SELECT COUNT(*) FROM product_uses").fetchone()[0], f"rows={sum(db_methods.values())}")
    chk("T1 stage counts sum", sum(db_stages.values()) == con.execute("SELECT COUNT(*) FROM thresholds").fetchone()[0], f"rows={sum(db_stages.values())}")

    # ---- T2 reversible traceability ----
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
        len({(r["target_code"], r["mapping_status"]) for r in t_rows if r["target_code"].strip()} ) ==
        len({r["target_code"] for r in t_rows if r["target_code"].strip()}),
        "each target_code has one status")

    # ---- T3 ambiguity preserved ----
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
    chk("T3 unmapped rows have no detect_class",
        all(not r["detect_class"].strip() for r in t_rows if r["mapping_status"] == "unmapped"), "")

    # ---- T4 query isolation ----
    tmap = {r["raw_value"]: r for r in t_rows}
    uses = list(con.execute("SELECT use_id, reg_no, target_raw, detect_class FROM product_uses"))
    by_code = defaultdict(set)
    by_code_reg = defaultdict(set)
    for u in uses:
        code = tmap[u["target_raw"]]["target_code"].strip()
        if code:
            by_code[code].add(u["use_id"]); by_code_reg[code].add(u["reg_no"])
    spec_codes = [r["target_code"] for r in t_rows if r["mapping_status"] == "exact"]
    group_codes = [r["target_code"] for r in t_rows if r["mapping_status"] == "group"]
    chk("T4 group code only on group rows",
        group_codes == ["rice_planthopper_group"] and "rice_planthopper_group" not in spec_codes, f"group_codes={group_codes}")
    overlap = by_code.get("rice_planthopper_group", set()) & set().union(*[by_code[c] for c in spec_codes]) if spec_codes else set()
    chk("T4 group use rows never match species-specific codes",
        not overlap, f"group_uses={len(by_code.get('rice_planthopper_group', set()))} species_uses={sum(len(by_code[c]) for c in spec_codes)} overlap={len(overlap)}")
    # more direct: group raw 稻飞虱 should not carry any species code; species raw should not be group code
    chk("T4 raw↔code isolation for planthoppers",
        tmap["稻飞虱"]["target_code"] == "rice_planthopper_group" and tmap["褐飞虱"]["target_code"] == "brown_planthopper"
        and tmap["灰飞虱"]["target_code"] == "small_brown_planthopper" and not tmap["飞虱"]["target_code"].strip(), "")
    # detect_class is not a usable target key: class 0 spans several target codes plus ambiguous NULL
    class0 = {r["target_code"].strip() for r in t_rows if r["detect_class"].strip() == "0"}
    has_amb0 = any(r["detect_class"].strip() == "0" and not r["target_code"].strip() for r in t_rows)
    chk("T4 detect_class 0 maps to multiple target codes (+ambiguous NULL)",
        len({c for c in class0 if c}) > 1 and has_amb0, f"class0 target_codes={sorted(class0)}")

    # ---- T5 anchors ----
    mstat = defaultdict(set)
    for r in m_rows:
        if r["method_code"].strip():
            mstat[r["method_code"]].add(r["mapping_status"])
    chk("T5 every method code has an exact anchor", all("exact" in v for v in mstat.values()),
        f"codes={ {k: sorted(v) for k, v in mstat.items()} }")
    gstat = defaultdict(set)
    for r in g_rows:
        gstat[r["growth_stage_code"]].add(r["mapping_status"])
    chk("T5 stage codes anchored by exact or composite", all(v & {"exact", "composite"} for v in gstat.values()),
        f"codes={ {k: sorted(v) for k, v in gstat.items()} }")
    chk("T5 stage composite explained in notes",
        all(len(r["notes"].strip()) > 0 for r in g_rows if r["mapping_status"] == "composite"), "")

    # ---- report ----
    lines = ["# 三张映射表校验报告（v1.0，2026-12-22）", "",
             f"- 数据源：`{os.path.relpath(DB, REC)}`（corpus v0.1 rev extract13）",
             "- 校验脚本：`code/corpus_build/validate_mappings.py`；本阶段**不修改数据库**，仅在 CSV 层验证。",
             "- 复核状态：所有映射行 `review_status=pending_review`（待人工审核）。", "",
             "## 测试结果", "", "| 检查 | 结果 | 说明 |", "|---|---|---|"]
    for name, ok, detail in checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines += ["", f"**总判定：{'PASS' if all(x[1] for x in checks) else 'FAIL'}**（{sum(x[1] for x in checks)}/{len(checks)}）", ""]

    lines += ["## 可逆追溯：代码 → 原始值", "", "### target_mapping_v1", "", "| target_code | raw_value | status | rows |", "|---|---|---|---:|"]
    for r in t_rows:
        if r["target_code"].strip():
            lines.append(f"| {r['target_code']} | {r['raw_value']} | {r['mapping_status']} | {db_targets.get(r['raw_value'], 0)} |")
    lines += ["", "未映射（NULL）：" + "、".join(f"{r['raw_value']}（{r['mapping_status']}，{db_targets.get(r['raw_value'], 0)}）" for r in t_rows if not r["target_code"].strip()), ""]
    lines += ["### method_mapping_v1", "", "| method_code | raw_values | rows |", "|---|---|---:|"]
    for r in m_rows:
        if r["method_code"].strip():
            pass
    m_groups = defaultdict(list)
    for r in m_rows:
        if r["method_code"].strip():
            m_groups[r["method_code"]].append(r)
    for code, rs in m_groups.items():
        lines.append(f"| {code} | " + "、".join(f"{r['method_raw']}({r['mapping_status']})" for r in rs) + f" | {sum(db_methods.get(r['method_raw'],0) for r in rs)} |")
    lines += ["", "未映射（NULL）：" + "、".join(f"{r['method_raw']}（{r['mapping_status']}，{db_methods.get(r['method_raw'], 0)}）" for r in m_rows if not r["method_code"].strip()), ""]
    lines += ["### growth_stage_mapping_v1", "", "| growth_stage_code | raw_values | rows |", "|---|---|---:|"]
    g_groups = defaultdict(list)
    for r in g_rows:
        if r["growth_stage_code"].strip():
            g_groups[r["growth_stage_code"]].append(r)
    for code, rs in g_groups.items():
        lines.append(f"| {code} | " + "、".join(f"{r['stage_raw']}({r['mapping_status']})" for r in rs) + f" | {sum(db_stages.get(r['stage_raw'],0) for r in rs)} |")
    lines += ["", "### 查询隔离验证（SQL 层计数）", "",
              f"- `target_code='rice_planthopper_group'` → {len(by_code.get('rice_planthopper_group', set()))} 条用途行 / {len(by_code_reg.get('rice_planthopper_group', set()))} 个产品；仅来自 raw `稻飞虱`。",
              f"- `target_code='brown_planthopper'` → {len(by_code.get('brown_planthopper', set()))} 条用途行；仅来自 raw `褐飞虱`；与 group 用途行交集 {len(by_code.get('brown_planthopper', set()) & by_code.get('rice_planthopper_group', set()))}。",
              f"- `detect_class=0` 覆盖的 target_code：{sorted(class0)}；其中包含 NULL（`飞虱` ambiguous）→ detect_class 不能作为农业靶标 JOIN 键。",
              "", "## 说明", "",
              "- 本阶段不新增数据库列、不改 Schema v2.1；映射表在 CSV 层使用，待人工审核通过后再决定是否迁移。",
              "- `pending_review` 全部保留；`ambiguous` / `unmapped` 的 raw 不参与具体虫种查询和推荐。",
              "- `mapping_status` 词表：target=`exact|group|ambiguous|unmapped`；method=`exact|synonym|ambiguous|unmapped`；stage=`exact|composite|ambiguous|unmapped`。"]
    open(REPORT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("checks", len(checks), "passed", sum(x[1] for x in checks))
    for name, ok, detail in checks:
        if not ok:
            print("FAIL", name, detail)
    print("report", REPORT)
    return 0 if all(x[1] for x in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
