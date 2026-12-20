import csv, io, json, os, re, urllib.request, urllib.error
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
UA = {"User-Agent": "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)"}
out = []
def save(): open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out))
def get(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:
        return 0, str(e)[:60].encode()
# 1) Dimensional history + turnover
def dim(t, d):
    st, b = get("https://tools-blob.dimensional.com/etf/%s/%s.csv" % (d, t))
    if st != 200: return st, None
    w = {}
    for r in csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"))):
        try: w[r["ticker"]] = w.get(r["ticker"], 0) + float(r["weight"])
        except Exception: pass
    return st, w
for t in ("DFUS", "DFAI"):
    st0, cur = dim(t, "20261218")
    out.append("%s 20261218: %s, %d names" % (t, st0, len(cur or {})))
    for d in ("20261217", "20261211", "20261130", "20261118", "20260930", "20251231", "20251218"):
        st, w = dim(t, d)
        if w and cur:
            names = set(w) | set(cur)
            turn = sum(abs(w.get(k, 0) - cur.get(k, 0)) for k in names) / 2
            out.append("  %s %s: %d names, one-way difference vs 12/18 = %.1f%%, names only in old: %d" % (t, d, len(w), turn * 100, len(set(w) - set(cur))))
        else:
            out.append("  %s %s: HTTP %s" % (t, d, st))
    save()
# 2) Avantis: any date parameter?
base = "https://www.avantisinvestors.com/avantis-investments/en-us/total-holdings/114/?type=etf"
for q in ("", "&date=2026-12-11", "&asOfDate=2026-12-11", "&asof=12/11/2026"):
    st, b = get(base + q, 90)
    m = re.search(r"as of\s*(\d{1,2}/\d{1,2}/\d{4})", b.decode("utf-8", "replace"), re.I)
    out.append("avantis %-22s -> %s %d bytes asof=%s" % (q or "(none)", st, len(b), m.group(1) if m else None))
save()
# 3) unresolved holdings
sm = json.load(open(os.path.join(root, "data", "symbols.json")))
names = {}
for t in ("VTI", "AVUS", "DFUS", "VXUS", "AVDE", "DFAI"):
    try:
        for r in json.load(open(os.path.join(root, "data", "holdings", t + ".json")))["rows"]:
            if len(r) > 3: names[r[3]] = (r[0], r[1], r[2], t)
    except Exception: pass
out.append("unresolved (%d):" % len(sm["fail"]))
for isin in sm["fail"]:
    n = names.get(isin)
    out.append("  %s %s" % (isin, "%s | %s | wt %.4f%% | %s" % (n[0], n[1], n[2] * 100, n[3]) if n else "(no longer held)"))
save(); print("\n".join(out)[:3500])
