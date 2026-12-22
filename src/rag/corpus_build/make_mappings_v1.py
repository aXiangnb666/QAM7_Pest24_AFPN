# -*- coding: utf-8 -*-
"""Generate the three versioned controlled-vocabulary mapping tables (v1.1 revision of v1.0).

No database is modified.  Codes are controlled identifiers, not English translations.
Run: python make_mappings_v1.py
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "corpus", "mappings"))
os.makedirs(OUT, exist_ok=True)

VER = "v1.1"
REV = "approved"
EV_T = "S3_ICAMA_registry: product_uses.target_raw (snapshot 2026-12-20; corpus rev 2026-12-22)"
EV_M = "S3_ICAMA_registry: product_uses.method_raw (snapshot 2026-12-20; corpus rev 2026-12-22)"
EV_G = "S1_NYT4298_2023: thresholds.growth_stage (Table B.1, PDF p.8 / printed p.5); threshold_id links from corpus thresholds"

# raw_value, target_code, mapping_status, detect_class, detect_class_status, pest24_detect_label,
# english_name, scientific_name, notes
TARGETS = [
    ("稻飞虱", "rice_planthopper_group", "group", "0", "exact", "Rice planthopper", "Rice planthopper (group)", "",
     "Pest24 class 0 label 'Rice planthopper' is a broad group; group target only, never auto-expanded to brown/small brown/white-backed planthopper"),
    ("稻纵卷叶螟", "rice_leaf_roller", "exact", "1", "exact", "Rice Leaf Roller", "Rice leaf roller", "Cnaphalocrocis medinalis", ""),
    ("二化螟", "striped_stem_borer", "exact", "9", "exact", "Stem borer", "Striped stem borer", "Chilo suppressalis", "Pest24 class 9 official label is 'Stem borer'"),
    ("飞虱", None, "ambiguous", "0", "broad", "Rice planthopper", "", "", "generic word; survey hint only; no specific species target; NULL code"),
    ("三化螟", "yellow_stem_borer", "exact", "2", "exact", "Striped rice borer", "Yellow stem borer", "Scirpophaga incertulas", "Pest24 class 2 official label is 'Striped rice borer'"),
    ("叶蝉", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("螟虫", None, "ambiguous", "", "ambiguous", "", "", "", "generic word for stem borers; must not be merged into 二化螟/三化螟/大螟; NULL code"),
    ("蓟马", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("稻水象甲", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("稻苞虫", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("稻瘿蚊", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("褐飞虱", "brown_planthopper", "exact", "0", "broad", "Rice planthopper", "Brown planthopper", "Nilaparvata lugens", "detect class 0 is broad; agricultural target kept at species level"),
    ("大螟", "sesamia_inferens", "exact", "5", "exact", "Meadow borer", "Pink stem borer", "Sesamia inferens",
     "stable species code based on 大螟 = Sesamia inferens (EPPO code SESAIN; common names pink borer/pink rice stem borer; ICAR-NBAIR 'pink stem borer'). Pest24 class 5 official label 'Meadow borer' is kept separately and is NOT asserted to be a synonym; approved by human sign-off 2026-12-22"),
    ("潜叶蝇", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("灰飞虱", "small_brown_planthopper", "exact", "0", "broad", "Rice planthopper", "Small brown planthopper", "Laodelphax striatellus", "detect class 0 is broad; agricultural target kept at species level"),
    ("稻蓟马", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("稻黏虫", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
    ("象甲", None, "unmapped", "", "unmapped", "", "", "", "not a Pest24 class; no species-level target evidence; keep unmapped"),
]

# method_raw, method_code, mapping_status, parent_method_code, notes
METHODS = [
    ("喷雾", "spray", "exact", "", "ordinary spray"),
    ("喷粉", "dusting", "exact", "", ""),
    ("撒施", "broadcast", "exact", "", ""),
    ("拌种", "seed_dressing", "exact", "", ""),
    ("超低容量喷雾", "ultra_low_volume_spray", "exact", "spray", "ULV spray; distinct application conditions; parent only for classification statistics, exact matching uses this code"),
    ("种子包衣", "seed_coating", "exact", "", ""),
    ("喷雾、泼浇", None, "ambiguous", "", "composite of spray + pouring/splashing; split into components before coding; never map to spray"),
    ("茎叶喷雾", "foliar_spray", "exact", "spray", "foliar spray; parent only for classification statistics"),
    ("撒滴", None, "ambiguous", "", "rare wording; cannot be uniquely resolved to spray/broadcast/drench; keep ambiguous"),
    ("洒滴", None, "ambiguous", "", "rare wording; cannot be uniquely resolved to spray/broadcast/drench; keep ambiguous"),
    ("撒施（苗床）", "broadcast", "synonym", "", "nursery-bed broadcast; the nursery-bed restriction stays in raw only"),
    ("喷雾,泼浇", None, "ambiguous", "", "composite of spray + pouring/splashing (ASCII comma variant); split before coding; never map to spray"),
    ("兑水喷雾", "water_diluted_spray", "exact", "spray", "water-diluted spray; kept separate from plain spray and ULV spray; parent only for classification statistics"),
    ("浸种", "seed_soaking", "exact", "", ""),
    ("毒土法", "toxic_soil_method", "exact", "", ""),
    ("喷雾法", "spray", "synonym", "", "formal wording of 喷雾, same application method; not a ULV/foliar variant"),
    ("啧雾", "spray", "synonym", "", "typo of 喷雾 in source label"),
    ("/喷雾", "spray", "synonym", "", "leading slash artifact in source label"),
]

# stage_raw, growth_stage_code, mapping_status, usage_scope, linked_threshold_ids, notes
STAGES = [
    ("育秧期", "seedling_nursery_stage", "exact", "threshold_context", "1;2;3;11", ""),
    ("穗期", "panicle_stage", "exact", "threshold_context", "5;7;8;10", "heading/panicle stage"),
    ("分蘖盛期", "peak_tillering_stage", "exact", "threshold_context", "6", ""),
    ("分蘖期", "tillering_stage", "exact", "threshold_context", "4", ""),
    ("分蘖及圆秆拔节期", "tillering_to_round_stem_jointing_stage", "composite", "threshold_context", "9",
     "composite stage with explicit 圆秆 (round-stem) jointing qualifier (S1-T09); not merged with 分蘖-拔节期"),
    ("分蘖-拔节期", "tillering_to_jointing_stage", "composite", "non_threshold_context", "12",
     "S1-T12 (大螟, listing_only, no numeric value); excluded from effective threshold-stage mapping; not merged with 分蘖及圆秆拔节期"),
]


def write(name, header, rows):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    print(name, len(rows))


write("target_mapping_v1.csv",
      ["raw_value", "target_code", "mapping_status", "detect_class", "detect_class_status",
       "pest24_detect_label", "english_name", "scientific_name", "mapping_version", "review_status",
       "evidence_source", "notes"],
      [[r[0], r[1] or "", r[2], r[3], r[4], r[5], r[6], r[7], VER, REV, EV_T, r[8]] for r in TARGETS])

write("method_mapping_v1.csv",
      ["method_raw", "method_code", "mapping_status", "parent_method_code", "mapping_version",
       "review_status", "evidence_source", "notes"],
      [[r[0], r[1] or "", r[2], r[3], VER, REV, EV_M, r[4]] for r in METHODS])

write("growth_stage_mapping_v1.csv",
      ["stage_raw", "growth_stage_code", "mapping_status", "usage_scope", "linked_threshold_ids",
       "mapping_version", "review_status", "evidence_source", "notes"],
      [[r[0], r[1] or "", r[2], r[3], r[4], VER, REV, EV_G, r[5]] for r in STAGES])
