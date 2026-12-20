import re, time, json, os, requests
from list_parse import parse_list, total_pages
S=requests.Session()
S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36",
 "Referer":"https://www.icama.cn/BasicdataSystem/pesticideRegistration/queryselect.do"})
S.get("https://www.icama.cn/BasicdataSystem/pesticideRegistration/queryselect.do", timeout=30)
FIELDS=["djzh","nymc","cjmc","sf","nylb","zhl","jx","zwmc","fzdx","syff","dx","yxcf","yxcf_en","yxcfhl","yxcf2","yxcf2_en","yxcf2hl","yxcf3","yxcf3_en","yxcf3hl","yxqs_start","yxqs_end","yxjz_start","yxjz_end"]
def q(fzdx, pageNo, pageSize=20):
    d={k:"" for k in FIELDS}
    d.update({"pageNo":pageNo,"pageSize":pageSize,"dj":"1","accOrfuzzy":"2","zwmc":"水稻","fzdx":fzdx})
    return S.post("https://www.icama.cn/BasicdataSystem/pesticideRegistration/queryselect.do", data=d, timeout=40)
def get(fzdx, pageNo):
    for a in range(4):
        try:
            r=q(fzdx,pageNo); r.encoding="utf-8"
            if "内部错误" not in r.text and "共" in r.text: return r.text
        except Exception as e: pass
        time.sleep(2+a*2)
    raise RuntimeError(f"fail {fzdx} p{pageNo}")
os.makedirs("lists", exist_ok=True)
allrows={}
for term in ["飞虱","卷叶螟","二化螟","三化螟","大螟"]:
    h=get(term,1); tot=total_pages(h); pages=(tot+19)//20
    rows=parse_list(h)
    for p in range(2,pages+1):
        time.sleep(0.35); hh=get(term,p); rows+=parse_list(hh)
    json.dump(rows, open(f"lists/{term}.json","w",encoding="utf-8"), ensure_ascii=False, indent=0)
    print(term, tot, pages, len(rows), flush=True)
    for r in rows: allrows.setdefault(r["id"], r)
print("unique", len(allrows))
json.dump(allrows, open("lists/unique.json","w",encoding="utf-8"), ensure_ascii=False)
