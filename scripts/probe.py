import re, urllib.request, urllib.error, os
UA = "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)"
U = "https://www.avantisinvestors.com/avantis-investments/en-us/total-holdings/114/?type=etf"
out = []
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as x:
            return x.status, x.headers.get("Content-Type"), x.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), ""
    except Exception as e:
        return 0, str(e)[:100], ""
st, ct, t = get(U)
out.append("%s %s %d chars; <tr rows %d" % (st, ct, len(t), len(re.findall(r"<tr", t))))
for kw in ("csv", "download", "xls", "export"):
    ms = list(re.finditer(kw, t, re.I))
    out.append("-- '%s': %d hits" % (kw, len(ms)))
    for m in ms[:6]:
        out.append("   ..." + re.sub(r"\s+", " ", t[max(0, m.start()-150):m.end()+200]) + "...")
out.append("-- urls ending csv/xlsx or under /download|/export: %s" % sorted(set(re.findall(r"[\"'(]([^\"'()\s<>]+(?:\.csv|\.xlsx?|/download[^\"'()\s<>]*|/export[^\"'()\s<>]*))", t, re.I)))[:30])
out.append("-- first table row sample: " + re.sub(r"\s+", " ", " ".join(re.findall(r"<tr.*?</tr>", t, re.S)[1:2]))[:600])
os.makedirs("data", exist_ok=True)
open("data/probe.txt", "w").write("\n".join(out)); print("\n".join(out)[:2500])
