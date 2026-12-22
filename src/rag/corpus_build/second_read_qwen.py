"""Second, independent read of the 60-product audit sample with the local Qwen model.

INPUT  : raw approved-label text only (使用技术要求 / 注意事项 / 产品性能 / 储存和运输方法),
         product name and the registered rice targets.  NO database values and NO output
         of the rule extractor are shown to the model.
OUTPUT : corpus/audit/second_read_qwen.jsonl  (one JSON per product, resumable)
         corpus/audit/second_read_qwen_compare.csv / .md  (via compare_second_read.py)

Run:  python second_read_qwen.py [--limit N]
"""
import csv, gzip, json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.normpath(os.path.join(HERE, "..", ".."))
AUDIT = os.path.join(REC, "corpus", "audit")
SAMPLE = os.path.join(AUDIT, "products_sample60.csv")
RECORDS = os.path.join(REC, "corpus", "sources", "raw", "S3_ICAMA", "records_final.jsonl.gz")
OUT = os.path.join(AUDIT, "second_read_qwen.jsonl")
URL = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen2.5-7b-instruct-local:latest"

SECTIONS = ("使用技术要求", "注意事项", "产品性能", "储存和运输方法")

PROMPT = """你是农药标签信息核对员。下面是一份农药核准标签的原文节选（中文）。
请只根据原文回答两个问题，只针对「水稻」这一登记作物；不要使用外部知识，不要猜测、不要补全；原文没写就如实说没写。

产品名称：{name}
登记的水稻用途靶标：{targets}

标签原文：
{text}

判定规则（必须遵守）：
1. 安全间隔期：只认「安全间隔期 / 安全采收间隔期 / 收获前间隔」这类收获前间隔；不要把「施药间隔期 / 两次施药间隔几天」当成安全间隔期。
2. 最多使用次数：只认「每季 / 每季作物 / 每个作物周期 / 一季」的最多使用次数；不要把「每年」「每茬」「每次」「最后一次」「第X次」当成每季最多使用次数。
3. 只取明确针对水稻的表述；其它作物的表述不要混入。
4. 若原文对水稻给出多个值（如南方/北方、早稻/晚稻、不同靶标），把所有数字平铺列出，不要挑一个；只有原文明确写成区间（如 7—10 天、7～10 天、7至10天）时才把 is_range 置 true，此时列出下限和上限两个整数；只写一个数时数组只有一个元素且 is_range 为 false。
5. 数组里只能放普通整数，不要放嵌套数组或 true/false。
6. quote 必须逐字摘自原文，不要改写。

只输出一个 JSON 对象，不要任何解释或代码块标记。格式：
{{
 "phi_scope": "rice_only|other_crop_only|mixed|not_stated",
 "phi_mentioned": true,
 "phi_values_days": [21],
 "phi_is_range": false,
 "phi_quote": "",
 "max_uses_scope": "rice_only|other_crop_only|mixed|not_stated",
 "max_uses_mentioned": true,
 "max_uses_values": [2],
 "max_uses_is_range": false,
 "max_uses_quote": "",
 "uncertainty": ""
}}"""


def label_text(rec):
    sec = rec.get("tag_sections", {})
    parts = []
    for k in SECTIONS:
        v = (sec.get(k) or "").strip()
        if v:
            parts.append(f"【{k}】{v}")
    return "\n".join(parts)


def chat(prompt, retries=3):
    body = json.dumps({
        "model": MODEL, "messages": [{"role": "user", "content": prompt}],
        "stream": False, "format": "json",
        "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 500},
    }).encode("utf-8")
    last = None
    for a in range(retries):
        try:
            req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            return d["message"]["content"], d.get("total_duration", 0) / 1e9
        except Exception as e:  # noqa
            last = e
            time.sleep(3 + a * 3)
    raise RuntimeError(f"ollama failed: {last!r}")


def parse_json(txt):
    t = txt.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t)
    except Exception:
        m = re.search(r"\{.*\}", t, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
    return None


def main():
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    rows = list(csv.DictReader(open(SAMPLE, encoding="utf-8-sig")))
    recs = {json.loads(l)["reg_no"]: json.loads(l)
            for l in gzip.open(RECORDS, "rt", encoding="utf-8")}
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT, encoding="utf-8"):
            try:
                done.add(json.loads(l)["reg_no"])
            except Exception:
                pass
    todo = [r for r in rows if r["reg_no"] not in done]
    if limit:
        todo = todo[:limit]
    print(f"total={len(rows)} done={len(done)} todo={len(todo)}", flush=True)

    t0 = time.time()
    for i, r in enumerate(todo, 1):
        rec = recs[r["reg_no"]]
        uses = rec["detail"]["uses"]
        targets = sorted({u["target"] for u in uses if "水稻" in u["crop"]})
        text = label_text(rec)
        prompt = PROMPT.format(name=rec["detail"]["农药名称"] or r["product_name"],
                               targets="、".join(targets), text=text)
        try:
            content, secs = chat(prompt)
            ans = parse_json(content)
            rec_out = {
                "reg_no": r["reg_no"], "sample_id": r["sample_id"],
                "model": MODEL, "temperature": 0, "answer": ans,
                "parse_ok": ans is not None, "raw": content,
                "latency_s": round(secs, 2), "label_len": len(text),
                "prompt_version": "v1-2026-12-22",
                "label_sections": list(SECTIONS),
            }
        except Exception as e:
            rec_out = {"reg_no": r["reg_no"], "sample_id": r["sample_id"],
                       "model": MODEL, "parse_ok": False, "error": repr(e)}
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec_out, ensure_ascii=False) + "\n")
        print(f"{i}/{len(todo)} {r['reg_no']} parse_ok={rec_out.get('parse_ok')} "
              f"lat={rec_out.get('latency_s')} {time.time()-t0:.0f}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
