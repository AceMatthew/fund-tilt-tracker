import json, os, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
out = []
import urllib.request, urllib.error
V = "https://investor.vanguard.com"
for u in (V+"/vmf/api/VXUS/portfolio-holding/stock.json?start=1&count=20000", V+"/vmf/api/vxus/portfolio-holding/stock.json?start=1&count=20000",
          V+"/vmf/api/VXUS/portfolio-holding/stock.json", V+"/vmf/api/VXUS/portfolio-holding/stock.json?start=1&count=500",
          V+"/investment-products/etfs/profile/api/VXUS/portfolio-holding/stock", V+"/vmf/api/VTI/portfolio-holding/stock.json?start=1&count=5"):
    try:
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)", "Referer": V + "/investment-products/etfs/profile/vxus"}), timeout=60)
            st, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            st, raw = e.code, e.read()
        txt = raw.decode("utf-8", "replace")
        try:
            j = json.loads(txt); ent = (j.get("fund") or {}).get("entity") or j.get("entity") or []
            out.append("%s -> %s %d bytes keys=%s entities=%d" % (u.replace(V, ""), st, len(raw), list(j)[:6], len(ent)))
            out.append("   head: " + json.dumps(j)[:600])
        except Exception:
            out.append("%s -> %s %d bytes non-json: %s" % (u.replace(V, ""), st, len(raw), " ".join(txt.split())[:500]))
    except Exception as e:
        out.append("%s -> failed %s" % (u, str(e)[:100]))
open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out))
for step in ():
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
