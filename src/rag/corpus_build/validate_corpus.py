# -*- coding: utf-8 -*-
"""Independent cross-check of qam7_corpus.sqlite against CSV/JSONL sources (Corpus v0.1)."""
import csv
import json
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CORPUS = os.path.join(ROOT, "corpus")
DB = os.path.join(CORPUS, "qam7_corpus.sqlite")
OUT = os.path.join(CORPUS, "crosscheck_v0.1.txt")

lines = []
def log(s):
    print(s); lines.append(s)

con = sqlite3.connect(DB)
log(f"integrity_check = {con.execute('PRAGMA integrity_check').fetchone()[0]}")
log(f"foreign_key_check rows = {len(con.execute('PRAGMA foreign_key_check').fetchall())}")
for t in ("sources", "products", "product_uses", "thresholds", "passages", "resistance"):
    log(f"count {t} = {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}")

# ---- products vs products_pilot.csv ----
cli = list(csv.DictReader(open(os.path.join(CORPUS, "sources/raw/S3_ICAMA/products_pilot.csv"), encoding="utf-8-sig")))
log(f"products_pilot.csv rows = {len(cli)}")
db = {r[0]: r for r in con.execute(
    "SELECT reg_no,product_name,active_ingredient,phi_days,max_uses,phi_status,max_uses_status FROM products")}
assert len(db) == len(cli) == 2794
mism = 0
for r in cli:
    d = db[r["reg_no"]]
    if d[1] != r["product_name"] or d[2] != r["active_ingredient"]:
        mism += 1; continue
    if (r["phi_days"] != "" and int(float(r["phi_days"])) != d[3]) or (r["phi_days"] == "" and d[3] is not None):
        mism += 1; continue
    if (r["max_uses"] != "" and int(float(r["max_uses"])) != d[4]) or (r["max_uses"] == "" and d[4] is not None):
        mism += 1
log(f"products key-field mismatches vs CSV = {mism}")
assert mism == 0

# ---- thresholds vs S1 jsonl ----
cands = [json.loads(l) for l in open(os.path.join(CORPUS, "extraction/S1_S4/S1_threshold_candidates.jsonl"), encoding="utf-8")]
dbth = con.execute("SELECT threshold_id,quote,value_low,comparator_raw,comparator_normalized,unit,unit_status,review_status,threshold_usable FROM thresholds ORDER BY threshold_id").fetchall()
assert len(dbth) == len(cands) == 12
bad = 0
for c, row in zip(cands, dbth):
    tid, quote, vlow, craw, cnorm, unit, ustatus, rstatus, usable = row
    if quote != c["quote"]: bad += 1; continue
    if (c["value_low"] != "" and float(c["value_low"]) != vlow): bad += 1; continue
    if (c["comparator_raw"] or None) != craw: bad += 1; continue
    if (c["comparator_normalized"] or None) != cnorm: bad += 1; continue
    if (c["unit"] or None) != unit: bad += 1; continue
    if ustatus != c["unit_status"] or rstatus != "needs_review" or usable != 0: bad += 1
log(f"thresholds mismatches vs S1 JSONL = {bad}")
assert bad == 0
log("thresholds usable rows = " + str(con.execute("SELECT COUNT(*) FROM thresholds WHERE threshold_usable=1").fetchone()[0]))
log("thresholds by source = " + str(con.execute("SELECT source_id,COUNT(*) FROM thresholds GROUP BY source_id").fetchall()))
log("thresholds comparator distribution = " + str(con.execute("SELECT IFNULL(comparator_normalized,'NULL'),COUNT(*) FROM thresholds GROUP BY comparator_normalized").fetchall()))
t10 = con.execute("SELECT threshold_id,pest_species,comparator_normalized,value_low,unit,unit_status,threshold_usable FROM thresholds WHERE note LIKE '%S1-T10%'").fetchone()
log(f"T10 row = {t10}")

# ---- passages vs S4 jsonl ----
p = [json.loads(l) for l in open(os.path.join(CORPUS, "extraction/S1_S4/S4_passage_candidates.jsonl"), encoding="utf-8")]
dbp = {r[0]: r for r in con.execute("SELECT passage_id,text_sha256,topic,role,page_start,page_end FROM passages")}
bad = 0
for c in p:
    d = dbp.get(c["candidate_id"])
    if not d or d[1] != c["text_sha256"] or d[2] != c["topic"] or d[3] != c["role"] or d[4] != c["pdf_page_start"] or d[5] != c["pdf_page_end"]:
        bad += 1
log(f"passages mismatches vs S4 JSONL = {bad}")
assert bad == 0

# ---- product_uses vs CSV preview (distinct rows) ----
rows = list(csv.DictReader(open(os.path.join(CORPUS, "extraction/S3_target_mapping/product_uses_v2_preview.csv"), encoding="utf-8-sig")))
uniq = set((r["reg_no"], r["crop_raw"], r["target_raw"], r["dose_raw"], r["method_raw"]) for r in rows)
log(f"product_uses preview rows={len(rows)} distinct={len(uniq)} db={con.execute('SELECT COUNT(*) FROM product_uses').fetchone()[0]}")
assert len(uniq) == con.execute("SELECT COUNT(*) FROM product_uses").fetchone()[0] == 3121
log("distinct products in product_uses = " + str(con.execute("SELECT COUNT(DISTINCT reg_no) FROM product_uses").fetchone()[0]))
log("target_status = " + str(con.execute("SELECT target_status,COUNT(*) FROM product_uses GROUP BY target_status").fetchall()))
log("螟虫 rows = " + str(con.execute("SELECT target_raw,detect_class,target_normalized,target_status,COUNT(*) FROM product_uses WHERE target_raw='螟虫' GROUP BY 1,2,3,4").fetchall()))

# ---- S4 background candidates must NOT be in thresholds ----
s4c = [json.loads(l) for l in open(os.path.join(CORPUS, "extraction/S1_S4/S4_threshold_candidates.jsonl"), encoding="utf-8")]
found = con.execute("SELECT COUNT(*) FROM thresholds WHERE quote LIKE '%药剂防治指标%' OR quote LIKE '%每亩卵块数%' OR quote LIKE '%带毒虫量%'").fetchone()[0]
log(f"S4 threshold candidates={len(s4c)}; matched in thresholds table={found}")
assert found == 0

log("ALL CROSSCHECKS PASSED")
open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
con.close()
