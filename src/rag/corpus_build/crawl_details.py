import os, re, json, gzip, time, random, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from s3_lib import parse_detail, parse_tag, extract_label_fields

BASE = "https://www.icama.cn/BasicdataSystem/pesticideRegistration"
OUT_DIR = "out"; RAW_D = "raw/detail"; RAW_T = "raw/tag"
for p in (OUT_DIR, RAW_D, RAW_T): os.makedirs(p, exist_ok=True)
OUT_JSONL = os.path.join(OUT_DIR, "records.jsonl")
FAIL_JSONL = os.path.join(OUT_DIR, "failed.jsonl")
LOCK = threading.Lock()

meta = json.load(open("lists/unique.json", encoding="utf-8"))
terms = {}
for t in ["飞虱","卷叶螟","二化螟","三化螟","大螟"]:
    fp = f"lists/{t}.json"
    if os.path.exists(fp):
        for r in json.load(open(fp, encoding="utf-8")):
            terms.setdefault(r["id"], []).append(t)

done = set()
if os.path.exists(OUT_JSONL):
    for ln in open(OUT_JSONL, encoding="utf-8"):
        try: done.add(json.loads(ln)["id"])
        except Exception: pass
todo = [i for i in meta if i not in done]
print(f"total {len(meta)} done {len(done)} todo {len(todo)}", flush=True)

TL = threading.local()
def sess():
    if not hasattr(TL, "s"):
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36"})
        TL.s = s
    return TL.s

def fetch(url):
    for a in range(4):
        try:
            r = sess().get(url, timeout=45); r.encoding = "utf-8"
            if r.status_code == 200 and "内部错误" not in r.text and "系统异常" not in r.text:
                return r.text
        except Exception as e:
            pass
        time.sleep(1.5 + a * 2.5 + random.random())
    return None

def work(gid):
    m = meta[gid]; regno = m["reg_no"]
    dhtml = fetch(f"{BASE}/viewpd.do?r={random.random()}&id={gid}")
    if dhtml is None:
        return {"id": gid, "error": "detail_failed"}
    thtml = fetch(f"{BASE}/tagview.do?pdno={regno}")
    rec = {"id": gid, "reg_no": regno, "fetched_at": "2026-12-20",
           "query_terms": terms.get(gid, []), "list_meta": m,
           "detail": parse_detail(dhtml), "detail_len": len(dhtml),
           "tag_ok": thtml is not None}
    if thtml is not None:
        t = parse_tag(thtml)
        rec["tag_sections"] = t["sections"]
        rec["tag_uses"] = t["uses"]
        rec["label"] = extract_label_fields(t["sections"], t["uses"])
        with gzip.open(os.path.join(RAW_T, f"{regno}.html.gz"), "wt", encoding="utf-8") as f: f.write(thtml)
    with gzip.open(os.path.join(RAW_D, f"{gid}.html.gz"), "wt", encoding="utf-8") as f: f.write(dhtml)
    time.sleep(0.12 + random.random() * 0.22)
    return rec

t0 = time.time(); n = 0; fails = 0
with ThreadPoolExecutor(max_workers=3) as ex:
    futs = [ex.submit(work, i) for i in todo]
    for f in as_completed(futs):
        try: rec = f.result()
        except Exception as e: rec = {"id": "?", "error": repr(e)}
        with LOCK:
            if "error" in rec:
                fails += 1
                with open(FAIL_JSONL, "a", encoding="utf-8") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            else:
                with open(OUT_JSONL, "a", encoding="utf-8") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            if n % 100 == 0:
                print(f"{n}/{len(todo)} fails={fails} {time.time()-t0:.0f}s", flush=True)
print("DONE", n, "fails", fails, f"{time.time()-t0:.0f}s", flush=True)
