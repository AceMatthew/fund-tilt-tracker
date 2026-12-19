import json, os, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
out = []
import urllib.request
try:
    u = "https://investor.vanguard.com/vmf/api/VXUS/portfolio-holding/stock.json?start=1&count=20000"
    raw = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)", "Referer": "https://investor.vanguard.com/investment-products/etfs/profile/vxus"}), timeout=60).read()
    j = json.loads(raw)
    ent = (j.get("fund") or j).get("entity") or []
    out.append("VXUS raw: %d bytes, top keys %s, size=%s, entities=%d" % (len(raw), list(j)[:5], j.get("size"), len(ent)))
    for e in ent[:3] + ent[2000:2002]:
        out.append("  VXUS entity: " + json.dumps(e)[:420])
    out.append("  entities with empty ticker: %d of %d; with isin: %d" % (sum(1 for e in ent if not e.get("ticker")), len(ent), sum(1 for e in ent if e.get("isin"))))
except Exception as e:
    out.append("VXUS raw failed: %s" % e)
open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out))
for step in ("fetch_holdings.py", "build_universe.py", "fetch_returns.py"):
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, os.path.join(here, step)], capture_output=True, text=True, timeout=2400, cwd=root)
        out.append("=== %s exit=%s %.0fs" % (step, r.returncode, time.time() - t0))
        out += ["  out| " + l[:200] for l in r.stdout.strip().splitlines()[-12:]]
        out += ["  err| " + l[:200] for l in r.stderr.strip().splitlines()[-12:]]
    except subprocess.TimeoutExpired:
        out.append("=== %s TIMED OUT" % step)
    open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out))
try:
    st = json.load(open(os.path.join(root, "docs/data/status.json")))
    out.append("STATUS: " + json.dumps(st)[:1800])
    rt = json.load(open(os.path.join(root, "docs/data/returns.json")))
    out.append("asof %s; funds %s" % (rt["asof"], json.dumps(rt["funds"])[:600]))
    priced = sum(1 for v in rt["stocks"].values() if v[0] is not None)
    out.append("stocks priced: %d of %d" % (priced, len(rt["stocks"])))
    for g in ("us", "intl"):
        d = json.load(open(os.path.join(root, "docs/data/%s.json" % g)))
        out.append("%s: updated %s, funds %s, classified %d/%d" % (g, d["updated"], {k: len(v) for k, v in d["funds"].items()},
                   sum(1 for m in d["meta"].values() if m[1] >= 0), len(d["meta"])))
except Exception as e:
    out.append("summary failed: %s" % e)
open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out)); print("\n".join(out)[:3000])
