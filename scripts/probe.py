import re, sys, os, urllib.request, urllib.error, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_holdings as f
out = []
try:
    rows = f.avantis(114)
    tot = sum(r["weight"] for r in rows)
    out.append("AVUS via avantis(114): %d holdings, total MV %.0f" % (len(rows), tot))
    for r in sorted(rows, key=lambda r: -r["weight"])[:6]:
        out.append("   %-7s %-34s %.3f%% %s" % (r["ticker"], r["name"][:34], r["weight"] / tot * 100, r["country"]))
    out.append("   countries: %s" % sorted({r["country"] for r in rows}))
except Exception as e:
    out.append("AVUS parse FAILED: %s" % e)
out.append("--- page titles for ids 1..200 (head only)")
for i in range(1, 201):
    u = "https://www.avantisinvestors.com/avantis-investments/en-us/total-holdings/%d/?type=etf" % i
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": f.UA}), timeout=30) as x:
            head = x.read(40000).decode("utf-8", "replace")
        m = re.search(r"<title>(.*?)</title>", head, re.S)
        out.append("%d: %s" % (i, re.sub(r"\s+", " ", m.group(1))[:90] if m else "(no title)"))
    except urllib.error.HTTPError as e:
        out.append("%d: HTTP %d" % (i, e.code))
    except Exception as e:
        out.append("%d: err %s" % (i, str(e)[:50]))
    time.sleep(0.15)
os.makedirs("data", exist_ok=True)
open("data/probe.txt", "w").write("\n".join(out)); print("\n".join(out)[:1500])
