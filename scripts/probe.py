import json, os, subprocess, sys, time, urllib.request, urllib.error
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
out = []
def save(): open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out))
# 1) Stooq coverage
for s in ("aapl.us", "bp.uk", "7203.jp", "0700.hk", "sap.de", "nesn.ch", "asml.nl", "bhp.au", "shop.ca", "1155.my", "2330.tw"):
    try:
        r = urllib.request.urlopen(urllib.request.Request("https://stooq.com/q/d/l/?s=%s&i=d" % s, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
        b = r.read().decode("utf-8", "replace")
        out.append("stooq %-8s %s %d bytes | %s" % (s, r.status, len(b), " / ".join(b.splitlines()[:2] + b.splitlines()[-1:])[:150]))
    except Exception as e:
        out.append("stooq %-8s ERR %s" % (s, str(e)[:80]))
save()
# 2) real pipeline with a limited resolver
env = dict(os.environ, RESOLVE_LIMIT="60")
for step in ("fetch_holdings.py", "build_universe.py", "fetch_returns.py"):
    t0 = time.time(); r = subprocess.run([sys.executable, os.path.join(here, step)], capture_output=True, text=True, timeout=1500, cwd=root, env=env)
    out.append("=== %s exit=%s %.0fs" % (step, r.returncode, time.time() - t0))
    out += ["  | " + l[:180] for l in (r.stdout.strip().splitlines()[-4:] + r.stderr.strip().splitlines()[-3:]) if "Deprecat" not in l]
    save()
t0 = time.time(); r = subprocess.run([sys.executable, os.path.join(here, "resolve_symbols.py")], capture_output=True, text=True, timeout=1500, cwd=root, env=env)
out.append("=== resolve_symbols.py exit=%s %.0fs" % (r.returncode, time.time() - t0))
out += ["  | " + l[:200] for l in (r.stdout.strip().splitlines()[-8:] + r.stderr.strip().splitlines()[-6:])]
try:
    sm = json.load(open(os.path.join(root, "data", "symbols.json")))
    out.append("mapped %d, failed %d" % (len(sm["map"]), len(sm["fail"])))
    out += ["  map %s -> %s (%s)" % (k, v["sym"], v["src"]) for k, v in list(sm["map"].items())[:25]]
except Exception as e:
    out.append("symbols.json read failed: %s" % e)
save(); print("\n".join(out)[:3000])
