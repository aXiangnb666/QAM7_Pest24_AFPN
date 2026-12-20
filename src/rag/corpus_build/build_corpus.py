# -*- coding: utf-8 -*-
"""Build Corpus v0.1 SQLite + manifest (Task 4).

Inputs
  corpus/schema_v2.sql
  corpus/sources/raw/S3_ICAMA/{records_final.jsonl.gz, lists/unique.json, S3_ICAMA_raw_html.tar.gz}
  corpus/extraction/S3_target_mapping/product_uses_v2_preview.csv
  corpus/extraction/S1_S4/{S1_threshold_candidates.jsonl, S4_passage_candidates.jsonl}
  corpus/sources/raw/{S1_NYT4298-2023.pdf, S2_Jiangyin_2024_no11.html,
                      S2_Jiangsu_2024_trend_reprint.html, S4_NATESC_2025_rice_plan.pdf}

Outputs (corpus/)
  qam7_corpus.sqlite, manifest.json, build_log.txt, build_validation_report.md

Rules enforced here
  * S4 11 threshold candidates are NOT inserted into thresholds (background only).
  * S2 has 0 numeric thresholds (both documents contain no 防治指标 figure); not inserted.
  * All thresholds enter with review_status='needs_review', threshold_usable=0.
  * product_uses keeps raw label text and both mapping layers (target/detect class).
  * All empty values carry a status; nothing means "no requirement".
"""
import csv
import datetime as dt
import hashlib
import gzip
import json
import os
import re
import sqlite3
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))          # .../02_recommender
CORPUS = os.path.join(ROOT, "corpus")
BUILD_VERSION = "0.1.0"
ACCESS_DATE = "2026-12-20"
SCHEMA = os.path.join(CORPUS, "schema_v2.sql")
DB = os.path.join(CORPUS, "qam7_corpus.sqlite")
MANIFEST = os.path.join(CORPUS, "manifest.json")
LOG = os.path.join(CORPUS, "build_log.txt")
REPORT = os.path.join(CORPUS, "build_validation_report.md")

RAW = os.path.join(CORPUS, "sources", "raw")
S3 = os.path.join(RAW, "S3_ICAMA")
EXTR = os.path.join(CORPUS, "extraction")
S14 = os.path.join(EXTR, "S1_S4")
TMAP = os.path.join(EXTR, "S3_target_mapping")

LOG_LINES = []


def log(msg):
    line = f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line)
    LOG_LINES.append(line)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_str(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def iso_date(s):
    s = (s or "").strip()
    if not s:
        return None
    s = s.replace("/", "-")
    y, m, d = [int(x) for x in s.split("-")]
    return f"{y:04d}-{m:02d}-{d:02d}"


def norm(s):
    return re.sub(r"\s+", "", s or "")


def split_status(label_flag, tech, notes, kind, crops):
    """Split legacy 'not_found' into not_mentioned / parse_failed, scoped to the RICE statements.

    parse_failed = a rice-scoped (or generic, non-other-crop) statement mentioning the item exists;
    not_mentioned = no such rice statement exists (mentions of other crops do not count)."""
    if label_flag != "not_found":
        return label_flag
    blob = (tech or "") + "。|。" + (notes or "")
    segs = [x.strip() for x in re.split(r"[。；;\n]", blob) if x.strip()]
    other_crops = [c for c in crops if ("水稻" not in c and c != "稻")]
    rice_only = bool(crops) and all(("水稻" in c or c == "稻") for c in crops)
    rice_hint = ("稻飞虱", "稻纵卷叶螟", "二化螟", "三化螟", "大螟", "稻蓟马", "稻苞虫", "稻瘿蚊")

    def rice_scoped(seg):
        if ("水稻" in seg) or any(k in seg for k in rice_hint):
            return True
        if any(c in seg for c in other_crops if len(c) >= 2):
            return False
        return rice_only

    if kind == "phi":
        cands = [x for x in segs if ("安全间隔" in x or ("间隔" in x and ("收获" in x or "采收" in x)))]
    else:
        trig = ("每季", "每季节", "每季作物", "作物周期", "每个周期", "一季")
        cands = [x for x in segs if any(k in x for k in trig) and "次" in x]
    if not cands:
        return "not_mentioned"
    return "parse_failed" if any(rice_scoped(x) for x in cands) else "not_mentioned"


def load_hashes():
    # source documents
    src_hashes = {
        "S1_NYT4298_2023": sha256_file(os.path.join(RAW, "S1_NYT4298-2023.pdf")),
        "S2_JiangsuPP_2024_trend": sha256_file(os.path.join(RAW, "S2_Jiangsu_2024_trend_reprint.html")),
        "S2_Jiangyin_2024_11": sha256_file(os.path.join(RAW, "S2_Jiangyin_2024_no11.html")),
        "S4_NATESC_2025_rice": sha256_file(os.path.join(RAW, "S4_NATESC_2025_rice_plan.pdf")),
        "S3_ICAMA_registry": sha256_file(os.path.join(S3, "records_final.jsonl.gz")),
    }
    # per-product raw pages (sha256 of raw HTML as archived)
    detail_sha, tag_sha = {}, {}
    with tarfile.open(os.path.join(S3, "S3_ICAMA_raw_html.tar.gz"), "r:gz") as tf:
        for m in tf:
            if not m.isfile():
                continue
            data = tf.extractfile(m).read()
            h = hashlib.sha256(data).hexdigest()
            kind, name = m.name.split("/", 1)
            if name.endswith(".html"):
                name = name[:-5]
            if kind == "detail":
                detail_sha[name] = h
            elif kind == "tag":
                tag_sha[name] = h
    return src_hashes, detail_sha, tag_sha


def build():
    for p in (DB, MANIFEST, REPORT):
        if os.path.exists(p):
            os.remove(p)
    t0 = dt.datetime.now().astimezone()
    log(f"build start {t0.isoformat()} version={BUILD_VERSION}")

    # ---------- schema ----------
    schema_sql = open(SCHEMA, encoding="utf-8").read()
    con = sqlite3.connect(DB)
    con.executescript(schema_sql)
    con.execute("PRAGMA foreign_keys=ON")
    log(f"schema loaded: {SCHEMA} sha256={sha256_str(schema_sql)}")

    src_hashes, detail_sha, tag_sha = load_hashes()
    log(f"raw page hashes: detail={len(detail_sha)} tag={len(tag_sha)}")

    # ---------- sources ----------
    sources = [
        ("S1_NYT4298_2023", "NY/T 4298-2023 气候智慧型农业 小麦-水稻生产技术规范", "农业农村部（FAOLEX 存档）",
         "standard", "https://faolex.fao.org/docs/pdf/chn220281.pdf", "2023-02-17", ACCESS_DATE,
         "公开行业标准文本（FAOLEX 官方存档复制件）", "original", "B",
         "FAOLEX 官方存档复制件；文本层为 OCR 质量；表 B.1 数值已对照原页核对（2026-12-20），阈值仍 needs_review"),
        ("S2_JiangsuPP_2024_trend", "2024年水稻中后期主要病虫发生趋势及防治意见",
         "江苏省植物保护植物检疫站（农资与市场转载）", "bulletin_reprint",
         "https://www.enongzi.com/news/details?id=cd801b73-6284-4afc-9d89-e70b7b89e1fa", "2024-07-30", ACCESS_DATE,
         "第三方转载页", "repost", "C",
         "省站原件 2026-12-20 在 nynct.jiangsu.gov.cn 等官方域名未检索到；保留 repost/C，不升级；阈值候选 0 条；抗性表述仅候选"),
        ("S2_Jiangyin_2024_11", "2024年第11期病虫情报（水稻大田第二次病虫总体防治意见）",
         "江阴市农业农村局（江阴市人民政府门户网）", "bulletin_local",
         "https://www.jiangyin.gov.cn/doc/2024/08/09/1249041.shtml", "2024-08-09", ACCESS_DATE,
         "江阴市人民政府门户网站公开页面", "original", "A",
         "region 仅限 Jiangyin，不得外推江苏全省；无防治指标数值；阈值候选 0 条"),
        ("S3_ICAMA_registry", "中国农药信息网农药登记数据（水稻登记产品子集：单剂、有效期内）",
         "农业农村部农药检定所", "catalogue",
         "https://www.icama.cn/BasicdataSystem/pesticideRegistration/queryselect.do", None, ACCESS_DATE,
         "公开登记数据在线快照；原始详情/标签 HTML 已归档", "original", "A",
         "水稻×{飞虱,卷叶螟,二化螟,三化螟,大螟}、有效期内、单剂 2794 个登记证；file_sha256 为 records_final.jsonl.gz"),
        ("S4_NATESC_2025_rice", "2025年水稻重大病虫害防控技术方案", "全国农业技术推广服务中心",
         "manual_guidance",
         "https://natesc.agri.cn/admin/UeditorUploadFiles/file/20250228/6387632546779101562331262.pdf",
         "2025-02-28", ACCESS_DATE, "官方汇编 PDF（含 6 份方案）", "compilation", "A",
         "官方汇编 PDF；水稻方案位于 PDF p.7–14；11 条阈值候选仅背景、不入 thresholds"),
    ]
    for sid, title, issuer, dtype, url, pub, acc, lic, stype, lvl, note in sources:
        fsha = src_hashes[sid]
        con.execute(
            "INSERT INTO sources(source_id,doc_title,issuer,doc_type,url_or_isbn,published_at,accessed_at,"
            "license_note,file_sha256,source_type,evidence_level,evidence_note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, title, issuer, dtype, url, pub, acc, lic, fsha, stype, lvl, note))
    log(f"sources inserted: {len(sources)}")

    # ---------- products ----------
    id_to_row = {}
    with gzip.open(os.path.join(S3, "records_final.jsonl.gz"), "rt", encoding="utf-8") as fh:
        for ln in fh:
            r = json.loads(ln)
            id_to_row[r["id"]] = r
    unique = json.load(open(os.path.join(S3, "lists", "unique.json"), encoding="utf-8"))
    reg_to_id = {meta["reg_no"]: gid for gid, meta in unique.items()}
    log(f"records={len(id_to_row)} unique_list={len(unique)} reg_to_id={len(reg_to_id)}")

    status_counts = {"phi": {}, "max_uses": {}}
    prod_rows = []
    for gid, r in id_to_row.items():
        d, lab = r["detail"], r["label"]
        sec = r.get("tag_sections", {})
        crops = [u.get("crop", "") for u in d.get("uses", []) if u.get("crop")]
        phi_status = split_status(lab["phi_flag"], sec.get("使用技术要求", ""), sec.get("注意事项", ""), "phi", crops)
        mu_status = split_status(lab["max_uses_flag"], sec.get("使用技术要求", ""), sec.get("注意事项", ""), "max_uses", crops)
        phi_days = lab["phi_days"] if phi_status == "ok" else None
        max_uses = lab["max_uses"] if mu_status == "ok" else None
        phi_raw = ";".join(str(v) for v in lab.get("phi_vals") or []) if phi_status in ("ambiguous", "range") else None
        mu_raw = ";".join(str(v) for v in lab.get("max_uses_vals") or []) if mu_status in ("ambiguous", "range") else None
        if phi_status in ("ambiguous", "range") and not phi_raw:
            phi_raw = None
        if mu_status in ("ambiguous", "range") and not mu_raw:
            mu_raw = None
        acts = d.get("actives") or [{"cn": "", "content": ""}]
        a = acts[0]
        valid_iso = iso_date(d.get("有效期至"))
        reg_status = "valid_at_access" if valid_iso and valid_iso >= ACCESS_DATE else "expired_at_access"
        row = (
            r["reg_no"], d.get("农药名称"), a.get("cn"), d.get("剂型"), "rice", "全国",
            phi_days, d.get("登记证持有人"), valid_iso, "S3_ICAMA_registry", ACCESS_DATE,
            a.get("content"), d.get("农药类别"), d.get("毒性"), max_uses, mu_status, phi_status,
            phi_raw, mu_raw, " | ".join(lab.get("phi_sentences") or [])[:500] or None,
            " | ".join(lab.get("max_uses_sentences") or [])[:400] or None,
            "single_ingredient_only", reg_status,
            detail_sha.get(gid), tag_sha.get(r["reg_no"]),
            f"https://www.icama.cn/BasicdataSystem/pesticideRegistration/viewpd.do?id={gid}",
            "needs_review",
        )
        prod_rows.append(row)
        status_counts["phi"][phi_status] = status_counts["phi"].get(phi_status, 0) + 1
        status_counts["max_uses"][mu_status] = status_counts["max_uses"].get(mu_status, 0) + 1

    con.executemany(
        "INSERT INTO products(reg_no,product_name,active_ingredient,formulation,crop,region,phi_days,registrant,"
        "valid_until,source_id,accessed_at,active_content,category,toxicity,max_uses,max_uses_status,phi_status,"
        "phi_value_raw,max_uses_value_raw,phi_evidence,max_uses_evidence,ingredient_scope,registration_status,"
        "detail_sha256,tag_sha256,evidence_url,review_status) VALUES(" + ",".join(["?"] * 27) + ")",
        prod_rows)
    log(f"products inserted: {len(prod_rows)} phi_status={status_counts['phi']} max_uses_status={status_counts['max_uses']}")

    # ---------- product_uses ----------
    uses_csv = os.path.join(TMAP, "product_uses_v2_preview.csv")
    use_rows = list(csv.DictReader(open(uses_csv, encoding="utf-8-sig")))
    inserted_uses, skipped_uses = 0, 0
    dup_keys = []
    seen = {}
    dedup_retained, dedup_dropped = [], []
    uses_csv_sha = sha256_file(uses_csv)
    for line_no, u in enumerate(use_rows, start=2):  # CSV line number (header = line 1)
        gid = reg_to_id.get(u["reg_no"])
        dsha = detail_sha.get(gid) if gid else None
        if dsha is None:
            raise SystemExit(f"missing detail sha for {u['reg_no']}")
        key = (u["reg_no"], u["crop_raw"], u["target_raw"], u["dose_raw"], u["method_raw"])
        full_row = tuple(sorted(u.items()))
        if key in seen:
            kept = seen[key]
            if tuple(sorted(kept["row"].items())) != full_row:
                raise SystemExit(f"duplicate key with non-identical fields at line {line_no}: {key}")
            skipped_uses += 1
            dup_keys.append(f"{u['reg_no']}|{u['target_raw']}|{u['dose_raw']}|{u['method_raw']}")
            dedup_dropped.append({
                "csv_line": line_no, "row": u, "duplicate_of_csv_line": kept["csv_line"],
                "duplicate_of_use_id": kept["use_id"],
            })
            log(f"drop identical duplicate product_use line {line_no} (kept line {kept['csv_line']}, use_id {kept['use_id']})")
            continue
        vals = (
            u["reg_no"], u["crop_raw"], u["crop_normalized"], u["crop_status"],
            u["target_raw"], int(u["detect_class"]) if u["detect_class"] != "" else None,
            u["detect_class_status"], u["target_normalized"] or None, u["target_status"],
            u["dose_raw"], u["method_raw"], "S3_ICAMA_registry", dsha, ACCESS_DATE,
        )
        cur = con.execute(
            "INSERT INTO product_uses(reg_no,crop_raw,crop_normalized,crop_status,target_raw,detect_class,"
            "detect_class_status,target_normalized,target_status,dose_raw,method_raw,source_id,source_sha256,"
            "accessed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", vals)
        use_id = cur.lastrowid
        seen[key] = {"csv_line": line_no, "use_id": use_id, "row": u}
        inserted_uses += 1
    # record retained rows only for keys that had duplicates (traceability)
    for d in dedup_dropped:
        kept = seen[(d["row"]["reg_no"], d["row"]["crop_raw"], d["row"]["target_raw"],
                     d["row"]["dose_raw"], d["row"]["method_raw"])]
        if not any(r["use_id"] == kept["use_id"] for r in dedup_retained):
            dedup_retained.append({"csv_line": kept["csv_line"], "use_id": kept["use_id"], "row": kept["row"]})
    log(f"product_uses csv={len(use_rows)} inserted={inserted_uses} skipped_identical_duplicates={skipped_uses}")

    # ---------- thresholds (S1 only; S4 & S2 deliberately excluded) ----------
    s1_cands = [json.loads(l) for l in open(os.path.join(S14, "S1_threshold_candidates.jsonl"), encoding="utf-8")]
    conflict_group = {
        "稻飞虱": "CG_0_RicePlanthopper", "稻纵卷叶螟": "CG_1_RiceLeafRoller",
        "二化螟": "CG_9_StemBorer", "三化螟": "CG_2_StripedRiceBorer", "大螟": "CG_5_MeadowBorer",
    }
    cond = {
        "S1-T05": "当代卵孵化盛期与水稻破口期相吻合（须与阈值同时满足）",
        "S1-T11": "秧苗 4 叶～5 叶（附条件，非 Pest24 类）",
    }
    cand_map = {}
    for c in s1_cands:
        vals = (
            "action_threshold",
            int(c["pest_id"]) if str(c["pest_id"]) != "" else None,
            c["pest_name"] or c["pest_name_zh"],
            c["pest_species"] or None, c["pest_species_status"] or None,
            "rice", c["region"], c["growth_stage"], c["survey_method"], c["metric"],
            float(c["value_low"]) if str(c["value_low"]) != "" else None,
            c["unit"] if c["unit"] != "" else None,
            2023, "S1_NYT4298_2023", c["quote"],
            f"candidate_id={c['candidate_id']}; flags={c['review_flags']}",
            float(c["value_low"]) if str(c["value_low"]) != "" else None,
            float(c["value_high"]) if str(c["value_high"]) != "" else None,
            c["value_raw"] or None, c["unit_raw"] or None, c["unit_status"],
            c["comparator_raw"] if c["comparator_raw"] != "" else None,
            c["comparator_normalized"] if c["comparator_normalized"] != "" else None,
            c["variety_type"] or None, cond.get(c["candidate_id"]),
            c["survey_method_raw"] or None,
            "PDF p.8 / printed p.5, 附录B（资料性）表 B.1",
            sha256_str(c["quote"]),
            "listing_only" if c["candidate_id"] == "S1-T12" else c["pest_species_status"],
            c["boundary_note"], "B", conflict_group.get(c["pest_name_zh"]),
            "needs_review", 0,
        )
        cur = con.execute(
            "INSERT INTO thresholds(threshold_type,pest_id,pest_name,pest_species,pest_species_status,crop,region,"
            "growth_stage,survey_method,metric,value,unit,year,source_id,quote,note,value_low,value_high,value_raw,"
            "unit_raw,unit_status,comparator_raw,comparator_normalized,variety_type,condition_text,"
            "survey_method_raw,page_ref,quote_sha256,target_status,boundary_note,evidence_level,conflict_group,"
            "review_status,threshold_usable) VALUES(" + ",".join(["?"] * 34) + ")", vals)
        cand_map[c["candidate_id"]] = cur.lastrowid
    log(f"thresholds inserted: {len(s1_cands)} (S1); S2=0; S4=0 by policy")
    # POLICY GUARD: no S4/S2 threshold in thresholds table
    bad = con.execute("SELECT COUNT(*) FROM thresholds WHERE source_id NOT IN ('S1_NYT4298_2023')").fetchone()[0]
    if bad:
        raise SystemExit("policy violation: non-S1 threshold present")
    usable = con.execute("SELECT COUNT(*) FROM thresholds WHERE threshold_usable=1").fetchone()[0]
    if usable:
        raise SystemExit("policy violation: usable threshold present before review")

    # ---------- passages (S4 40) ----------
    s4_pass = [json.loads(l) for l in open(os.path.join(S14, "S4_passage_candidates.jsonl"), encoding="utf-8")]
    for p in s4_pass:
        page_ref = f"PDF p.{p['pdf_page_start']}" if p["pdf_page_start"] == p["pdf_page_end"] \
            else f"PDF p.{p['pdf_page_start']}-{p['pdf_page_end']}"
        con.execute(
            "INSERT INTO passages(passage_id,source_id,doc_title,issuer,doc_type,crop,region,year,page_or_section,"
            "text,text_sha256,topic,role,page_start,page_end,section,review_status) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (p["candidate_id"], p["source_id"], p["doc_title"], p["issuer"], p["doc_type"], p["crop"],
             p["region"], p["year"], page_ref, p["text"], p["text_sha256"], p["topic"], p["role"],
             p["pdf_page_start"], p["pdf_page_end"], p["section"], "needs_review"))
    log(f"passages inserted: {len(s4_pass)} (S4)")

    # resistance intentionally empty in v0.1
    res_n = con.execute("SELECT COUNT(*) FROM resistance").fetchone()[0]
    log(f"resistance rows: {res_n} (empty in v0.1; S4 C40 & S2 C-level statements not activated)")

    con.commit()
    # ---------- validation ----------
    valid = validate(con, prod_rows, use_rows, s1_cands, s4_pass, sources, src_hashes, skipped_uses)
    con.close()

    # ---------- manifest ----------
    manifest = {
        "corpus_version": "corpus_v0.1-build-acceptance",
        "status": "built; thresholds NOT activated; cases NOT frozen",
        "built_at": t0.isoformat(timespec="seconds"),
        "access_date": ACCESS_DATE,
        "schema": {"version": "v2", "file": "schema_v2.sql", "sha256": sha256_str(schema_sql)},
        "builder": {"script": "code/corpus_build/build_corpus.py", "version": BUILD_VERSION,
                    "sha256": sha256_file(os.path.abspath(__file__))},
        "sqlite": {"file": "qam7_corpus.sqlite", "sha256": sha256_file(DB), "size_bytes": os.path.getsize(DB)},
        "sources": [
            {"source_id": s[0], "doc_title": s[1], "source_type": s[8], "evidence_level": s[9],
             "file_sha256": src_hashes[s[0]], "url": s[4], "published_at": s[5], "accessed_at": s[6]}
            for s in sources
        ],
        "record_counts": valid["counts"],
        "product_uses": {
            "source_rows": len(use_rows), "inserted": inserted_uses,
            "identical_duplicates_dropped": skipped_uses, "dropped_keys": dup_keys,
            "dedup": {
                "rule": "drop a row only when every field is identical to an earlier row (same reg_no/crop_raw/target_raw/dose_raw/method_raw AND all other columns equal); first occurrence retained",
                "key_fields": ["reg_no", "crop_raw", "target_raw", "dose_raw", "method_raw"],
                "full_row_identity_checked": True,
                "source_file": "corpus/extraction/S3_target_mapping/product_uses_v2_preview.csv",
                "source_sha256": uses_csv_sha,
                "source_rows": len(use_rows), "retained_rows": inserted_uses, "dropped_rows": skipped_uses,
                "retained": dedup_retained, "dropped": dedup_dropped,
            },
        },
        "products": {"scope": "single_ingredient_only", "phi_status_counts": status_counts["phi"],
                     "max_uses_status_counts": status_counts["max_uses"],
                     "valid_until_iso": True, "review_status": "all needs_review (60-sample audit pending)"},
        "thresholds": {"rows": len(s1_cands), "usable": 0, "review_status": {"needs_review": len(s1_cands)},
                       "by_source": {"S1_NYT4298_2023": len(s1_cands)},
                       "s2_thresholds": 0, "s4_background_candidates_in_thresholds": 0,
                       "candidate_id_to_threshold_id": cand_map,
                       "pending": ["S1-T10 unit unconfirmed (comparator '>' accepted)",
                                   "S1-T11 range 10-15 semantics pending",
                                   "S1-T06..T09 comparator NULL awaiting evidence"]},
        "passages": {"rows": len(s4_pass), "by_role": valid["passage_roles"]},
        "target_mapping": {"version": "v2 (2026-12-20)", "file": "corpus/extraction/S3_target_mapping/target_mapping_v2.csv",
                           "sha256": sha256_file(os.path.join(TMAP, "target_mapping_v2.csv")),
                           "target_status_counts": valid["target_status"], "detect_class_status_counts": valid["detect_status"]},
        "validation": valid["summary"],
        "notes": ["S2 thresholds 0 (no numeric 防治指标 in either S2 document)",
                  "S4 11 threshold candidates remain in corpus/extraction only; never queried",
                  "resistance empty; S2 resistance statement is repost/C candidate, not activated",
                  "S2 Jiangsu trend remains repost/C; Jiangyin remains original/A, region Jiangyin only"],
    }
    json.dump(manifest, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    log(f"manifest written {MANIFEST}")
    write_report(valid, manifest, status_counts)
    open(LOG, "w", encoding="utf-8").write("\n".join(LOG_LINES) + "\n")
    log("BUILD DONE")


def validate(con, prod_rows, use_rows, s1_cands, s4_pass, sources, src_hashes, skipped_uses):
    checks = {}
    ic = con.execute("PRAGMA integrity_check").fetchone()[0]
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    checks["integrity_check"] = ic
    checks["foreign_key_check"] = "ok" if not fk else str(len(fk))
    if ic != "ok" or fk:
        raise SystemExit(f"integrity failure: {ic} {fk[:3]}")
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("sources", "products", "product_uses", "thresholds", "passages", "resistance")}
    assert counts["products"] == len(prod_rows) == 2794, counts
    assert counts["product_uses"] == len(use_rows) - skipped_uses, counts
    assert counts["thresholds"] == len(s1_cands) == 12, counts
    assert counts["passages"] == len(s4_pass) == 40, counts
    assert counts["resistance"] == 0
    # threshold gate
    assert con.execute("SELECT COUNT(*) FROM thresholds WHERE threshold_usable<>0").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM thresholds WHERE review_status<>'needs_review'").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM thresholds WHERE source_id<>'S1_NYT4298_2023'").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM thresholds WHERE comparator_normalized=''").fetchone()[0] == 0
    # mapping cross checks
    target_status = dict(con.execute("SELECT target_status, COUNT(*) FROM product_uses GROUP BY target_status").fetchall())
    detect_status = dict(con.execute("SELECT detect_class_status, COUNT(*) FROM product_uses GROUP BY detect_class_status").fetchall())
    # 3 identical duplicate usage rows (稻纵卷叶螟) were dropped: exact loses 3 rows
    assert target_status == {"exact": 1448, "group": 1166, "ambiguous": 361, "unmapped": 146}, target_status
    assert detect_status == {"exact": 2609, "broad": 347, "ambiguous": 19, "unmapped": 146}, detect_status
    amb = con.execute("SELECT COUNT(*) FROM product_uses WHERE target_raw='螟虫' AND (target_normalized IS NOT NULL OR target_status<>'ambiguous' OR detect_class IS NOT NULL)").fetchone()[0]
    assert amb == 0, "螟虫 mapping violation"
    # group must not be species-specific labels
    grp = con.execute("SELECT DISTINCT target_normalized FROM product_uses WHERE target_status='group'").fetchall()
    assert grp == [("稻飞虱",)], grp
    # product status counts vs earlier analysis
    phi_c = dict(con.execute("SELECT phi_status, COUNT(*) FROM products GROUP BY phi_status").fetchall())
    mu_c = dict(con.execute("SELECT max_uses_status, COUNT(*) FROM products GROUP BY max_uses_status").fetchall())
    assert sum(phi_c.values()) == 2794 and sum(mu_c.values()) == 2794
    assert set(phi_c) <= {"ok", "ambiguous", "range", "not_mentioned", "parse_failed"}
    assert set(mu_c) <= {"ok", "ambiguous", "range", "not_mentioned", "parse_failed"}
    # ok <-> value non-null handled by CHECK but re-verify
    assert con.execute("SELECT COUNT(*) FROM products WHERE (phi_status='ok') <> (phi_days IS NOT NULL)").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM products WHERE (max_uses_status='ok') <> (max_uses IS NOT NULL)").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM products WHERE ingredient_scope<>'single_ingredient_only'").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM products WHERE detail_sha256 IS NULL OR tag_sha256 IS NULL").fetchone()[0] == 0
    # passages
    passage_roles = dict(con.execute("SELECT role, COUNT(*) FROM passages GROUP BY role").fetchall())
    assert sum(passage_roles.values()) == 40
    # source hash consistency with sources.csv? compare raw recompute already used
    # migration test in temp
    tmp = os.path.join(tempfile.mkdtemp(), "mig.sqlite")
    c = sqlite3.connect(tmp)
    c.executescript(open(os.path.join(CORPUS, "schema.sql"), encoding="utf-8").read())
    c.executescript(open(os.path.join(CORPUS, "migrate_v1_to_v2.sql"), encoding="utf-8").read())
    mic = c.execute("PRAGMA integrity_check").fetchone()[0]
    mfk = c.execute("PRAGMA foreign_key_check").fetchall()
    mcols = len(c.execute("PRAGMA table_info(thresholds)").fetchall())
    c.close()
    assert mic == "ok" and not mfk
    checks["migration_integrity"] = mic
    checks["migration_threshold_columns"] = mcols
    summary = {
        "integrity_check": ic, "foreign_key_check": "ok", "migration_v1_to_v2": "ok",
        "counts_enforced": True, "threshold_usable_rows": 0,
        "thresholds_source": "S1 only", "s4_thresholds_in_db": 0,
        "ambiguity_mapping_checked": True, "all_checks_passed": True,
    }
    return {"counts": counts, "passage_roles": passage_roles, "target_status": target_status,
            "detect_status": detect_status, "summary": summary, "phi_status": phi_c,
            "max_uses_status": mu_c, "migration_cols": mcols}


def write_report(valid, manifest, status_counts):
    lines = [
        "# Corpus v0.1 建库校验报告", "",
        f"- 构建时间：{manifest['built_at']}",
        f"- Schema：v2（`schema_v2.sql`，sha256 `{manifest['schema']['sha256']}`）",
        f"- SQLite：`qam7_corpus.sqlite`（sha256 `{manifest['sqlite']['sha256']}`，{manifest['sqlite']['size_bytes']} B）",
        f"- 校验：`integrity_check={valid['summary']['integrity_check']}`，`foreign_key_check={valid['summary']['foreign_key_check']}`，v1→v2 迁移测试 `{valid['summary']['migration_v1_to_v2']}`",
        "",
        "## 记录数量", "",
        "| 表 | 行数 | 说明 |", "|---|---:|---|",
        f"| sources | {valid['counts']['sources']} | S1/S2(×2)/S3/S4 |",
        f"| products | {valid['counts']['products']} | 水稻、有效期内、单剂 2794；全部 `single_ingredient_only` |",
        f"| product_uses | {valid['counts']['product_uses']} | 水稻用途行（源 CSV {manifest['product_uses']['source_rows']} 行，去掉完全相同的重复 {manifest['product_uses']['identical_duplicates_dropped']} 行：{manifest['product_uses']['dropped_keys']}）；保留 raw + 两层映射 |",
        f"| thresholds | {valid['counts']['thresholds']} | 仅 S1 12 条；全部 `needs_review`、`usable=0`；S2=0、S4=0 |",
        f"| passages | {valid['counts']['passages']} | 仅 S4 p.7–14 的 40 条；role 分布 {valid['passage_roles']} |",
        f"| resistance | {valid['counts']['resistance']} | v0.1 为空（S4 C40 与 S2 抗性仅候选，不激活） |",
        "",
        "## Products 状态拆分（空值均带状态，不代表“无要求”）", "",
        "| phi_status | 行数 |", "|---|---:|",
    ]
    for k in ("ok", "ambiguous", "range", "not_mentioned", "parse_failed"):
        lines.append(f"| {k} | {status_counts['phi'].get(k, 0)} |")
    lines += ["", "| max_uses_status | 行数 |", "|---|---:|"]
    for k in ("ok", "ambiguous", "range", "not_mentioned", "parse_failed"):
        lines.append(f"| {k} | {status_counts['max_uses'].get(k, 0)} |")
    lines += [
        "", "## 两层靶标映射检查", "",
        f"- target_status：`{valid['target_status']}`",
        f"- detect_class_status：`{valid['detect_status']}`",
        "- `螟虫` 19 行：`detect_class=NULL, target_normalized=NULL, target_status=ambiguous`（CHECK 强制，已查询确认 0 违规）",
        "- `target_status=group` 仅 `稻飞虱` 一个取值（不向褐飞虱/灰飞虱/白背飞虱扩散）",
        "",
        "## 阈值审核闸门", "",
        "- `thresholds` 12 行全部 `review_status=needs_review`、`threshold_usable=0`；`threshold_usable=1` 行数 = 0。",
        "- `comparator_normalized` 不含空串：T01–T03/T06–T09 为 NULL；T04/T05/T11 为 `>=` 候选；T10 为 `>`。",
        "- S4 11 条阈值候选只存在于 `corpus/extraction/S1_S4/S4_threshold_candidates.jsonl`，**不在 thresholds 表**。",
        "- S2（江苏趋势、江阴第11期）均无数值防治指标 → thresholds 中 S2 行数 = 0。",
        "",
        "## 来源与证据等级", "",
        "| source_id | source_type | evidence_level | file_sha256 (前16位) |", "|---|---|---|---|",
    ]
    for s in manifest["sources"]:
        lines.append(f"| {s['source_id']} | {s['source_type']} | {s['evidence_level']} | `{s['file_sha256'][:16]}…` |")
    lines += [
        "",
        "## 待决与限制", "",
        "- T10：比较符 `>` 已确认；单位未确认（`unit=NULL, unit_status=unconfirmed`），不可用。",
        "- T11：区间 10%–15% 已确认；触发语义待裁定，不得按 value_low=10 单边界使用。",
        "- T06–T09：无显式比较词，`comparator NULL`，等待判定依据。",
        "- S2 江苏趋势仍为 `repost/C`（省站原件未取得）；江阴为 `original/A` 但 `region=Jiangyin`。",
        "- Products 60 条分层抽样核验见 `audit/` 报告（AI 对照原始页面，待人工签字）。",
        "- **未冻结 corpus_v1.0，未生成 cases_v1.json，未启动三智能体。**",
    ]
    open(REPORT, "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    build()
