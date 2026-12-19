import re, urllib.request, urllib.error, os
UA = "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)"
BASE = "https://www.avantisinvestors.com/avantis-investments/en-us/total-holdings/114/?type=etf"
out = []
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40) as x:
            return x.status, x.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return 0, str(e)[:100]
def rows(t):
    tr = re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)
    return [[re.sub(r"<[^>]+>|\s+", " ", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)] for r in tr]
st, t = get(BASE)
out.append("BASE %s %d chars" % (st, len(t)))
R = rows(t); out.append("rows %d; header %s; first %s; last %s" % (len(R), R[0] if R else None, R[1] if len(R) > 1 else None, R[-1] if R else None))
out.append("pagination-ish html: " + " | ".join(re.sub(r"\s+", " ", m)[:300] for m in re.findall(r"<[^>]*(?:pagination|pager|page-link|paginat)[^>]*>.{0,300}", t, re.I)[:4]))
out.append("hrefs with page: %s" % sorted(set(re.findall(r"href=[\"']([^\"']*(?:page|offset|start)[^\"']*)", t, re.I)))[:10])
out.append("count text: %s" % re.findall(r"[^<>]{0,40}\bholdings\b[^<>]{0,40}", t)[:6])
out.append("embedded json hints: %s" % re.findall(r"(?:totalPages|pageSize|totalCount|page_size|holdingsData|pagesize)[^,;]{0,60}", t)[:8])
for q in ("&page=2", "&p=2", "&pageNumber=2", "&pageIndex=2", "&pg=2", "&offset=50", "&page=3"):
    s2, t2 = get(BASE + q); R2 = rows(t2)
    out.append("%s -> %s rows=%d first=%s" % (q, s2, len(R2), R2[1][:3] if len(R2) > 1 else None))
os.makedirs("data", exist_ok=True)
open("data/probe.txt", "w").write("\n".join(out)); print("\n".join(out))
