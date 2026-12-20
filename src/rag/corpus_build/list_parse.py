import re, html
def parse_list(h):
    rows=[]
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S):
        m=re.search(r"_viewpd\('([0-9a-f]{32})'\)", tr)
        if not m: continue
        cells=[html.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',c))).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
        if len(cells)<7: continue
        rows.append({"id":m.group(1),"reg_no":cells[0],"name":cells[1],"category":cells[2],"formulation":cells[3],"content":cells[4],"valid_until":cells[5],"registrant":cells[6]})
    return rows
def total_pages(h):
    m=re.search(r'共\s*([\d,]+)\s*条', h); n=int(m.group(1).replace(',','')) if m else 0
    pm=re.search(r"page\((\d+),20", h)
    return n
