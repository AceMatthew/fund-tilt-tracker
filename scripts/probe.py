import json, os, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
out = []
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
