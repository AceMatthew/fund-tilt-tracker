"""Deeper discovery of where fund pages keep holdings data (read-only GETs)."""
import re, urllib.request, urllib.error, os
UA = "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)"
PAGES = [
 "https://www.avantisinvestors.com/avantis-investments/en-us/avantis-us-equity-etf/",
 "https://www.avantisinvestors.com/avantis-investments/en-us/avantis-international-equity-etf/",
 "https://www.dimensional.com/us-en/funds/dfai/international-core-equity-market-etf",
 "https://www.dimensional.com/us-en/funds/dfus/us-core-equity-market-etf",
]
out = []
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as x:
            return x.status, x.headers.get("Content-Type"), x.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), ""
    except Exception as e:
        return 0, str(e)[:100], ""
for u in PAGES:
    st, ct, t = get(u)
    out.append("=== %s -> %s %s %d chars" % (u, st, ct, len(t)))
    if st != 200: continue
    out.append("  <tr> rows: %d | <table: %d" % (len(re.findall(r"<tr", t)), len(re.findall(r"<table", t))))
    out.append("  total-holdings links: %s" % sorted(set(re.findall(r"[^\"'\s]*total-holdings[^\"'\s]*", t)))[:10])
    out.append("  script srcs: %s" % sorted(set(re.findall(r"<script[^>]+src=[\"']([^\"']+)", t)))[:15])
    out.append("  hrefs w/ holding|pdf|xls|csv: %s" % sorted(set(re.findall(r"href=[\"']([^\"']*(?:holding|\.pdf|\.xls|\.csv)[^\"']*)", t, re.I)))[:25])
    out.append("  data urls (api|graphql|json|csv|xls|holdings) in text: %s" % sorted(set(re.findall(r"[\"'](/?[A-Za-z0-9_./-]*(?:api|graphql|\.json|\.csv|\.xlsx?|holdings)[A-Za-z0-9_./?=&%-]*)[\"']", t)))[:30])
    for m in list(re.finditer(r"holdings", t, re.I))[:6]:
        out.append("  ctx: ..." + re.sub(r"\s+", " ", t[max(0, m.start()-100):m.end()+140]) + "...")
    # sample ticker-looking weights to see if rows are embedded
    out.append("  looks like embedded rows (ticker+weight json): %d" % len(re.findall(r"\"(?:ticker|symbol)\"\s*:\s*\"[A-Z.]{1,6}\"", t)))
    # follow total-holdings link if any
    for l in sorted(set(re.findall(r"(?:https://www\.avantisinvestors\.com)?(/avantis-investments/en-us/total-holdings/\d+/[^\"'\s]*)", t)))[:1]:
        s2, c2, t2 = get("https://www.avantisinvestors.com" + l.replace("&amp;", "&"))
        out.append("  FOLLOW %s -> %s %s %d chars; <tr %d; hrefs: %s" % (l, s2, c2, len(t2), len(re.findall(r"<tr", t2)),
                   sorted(set(re.findall(r"href=[\"']([^\"']*(?:csv|xls|download|export)[^\"']*)", t2, re.I)))[:10]))
os.makedirs("data", exist_ok=True)
open("data/probe.txt", "w").write("\n".join(out))
print("\n".join(out)[:2500])
