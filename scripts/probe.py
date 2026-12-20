import itertools, json, os, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
out = []
def save(): open(os.path.join(root, "data", "probe.txt"), "w").write("\n".join(out))
for step in ("fetch_holdings.py", "build_universe.py", "fetch_returns.py"):
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(here, step)], capture_output=True, text=True, timeout=2400, cwd=root)
    out.append("=== %s exit=%s %.0fs" % (step, r.returncode, time.time() - t0))
    out += ["  | " + l[:200] for l in (r.stdout.strip().splitlines()[-6:] + [x for x in r.stderr.strip().splitlines() if "Deprecat" not in x][-4:])]
    save()
D = lambda f: json.load(open(os.path.join(root, "docs/data", f)))
try:
    st = D("status.json"); out.append("errors: " + json.dumps(st.get("errors"))[:700])
    R = D("returns.json"); P = ["1D", "1W", "1M", "YTD", "1Y"]
    out.append("returns.json %.1f MB; stocks %d; priced %d" % (os.path.getsize(os.path.join(root, "docs/data/returns.json")) / 1e6, len(R["stocks"]), sum(1 for v in R["stocks"].values() if v[0] is not None)))
    out.append("starts: %s" % {t: [bool(x) for x in v] for t, v in R["starts"].items()})
    sd = R.get("since", {})
    def start(d, f, p):
        st_ = (R["starts"].get(f) or [None] * 5)[p]
        if st_: return {k: w for k, w in st_}
        w = dict(d["funds"][f]); s = sd.get(d.get("asofs", {}).get(f), {}); o = {}; t = 0
        for k, x in w.items():
            r = R["stocks"].get(k, [None] * 5)[p]; v = x if r is None else x * min(max(1 + s.get(k, 0) / 100, 0.2), 5) / max(1 + r / 100, 0.2); o[k] = v; t += v
        return {k: v / t for k, v in o.items()}
    out.append("pair | per period: actual gap / unexplained")
    for g in ("us", "intl"):
        d = D(g + ".json"); out.append("%s asofs %s" % (g, d.get("asofs")))
        for A, B in itertools.combinations(d["funds"], 2):
            row = []
            for p in range(5):
                wa, wb = start(d, A, p), start(d, B, p); ra, rb = R["funds"][A][p], R["funds"][B][p]; ex = 0
                for k in set(wa) | set(wb):
                    r = R["stocks"].get(k, [None] * 5)[p]
                    if r is not None: ex += (wa.get(k, 0) - wb.get(k, 0)) * (r - rb)
                row.append("%s %+.2f/%+.2f" % (P[p], ra - rb, (ra - rb) - ex))
            out.append("%-5s-%-5s | %s" % (A, B, " | ".join(row)))
except Exception as e:
    out.append("summary failed: %s" % e)

try:
    d = D("intl.json"); A, B, p = "VXUS", "AVDE", 3
    wa, wb = start(d, A, p), start(d, B, p); rb = R["funds"][B][p]; cur = dict(d["funds"][A])
    rows = []
    for k in set(wa) | set(wb):
        r = R["stocks"].get(k, [None] * 5)[p]
        if r is None: continue
        rows.append(((wa.get(k, 0) - wb.get(k, 0)) * (r - rb), k, d["meta"].get(k, [k])[0], wa.get(k, 0) * 100, wb.get(k, 0) * 100, cur.get(k, 0) * 100, r))
    rows.sort(key=lambda x: -abs(x[0]))
    out.append("VXUS vs AVDE YTD: biggest contributors (impact, sym, name, startwt VXUS%, startwt AVDE%, current VXUS wt%, YTD return%)")
    for x in rows[:18]: out.append("  %+7.3f %-12s %-26s %.3f %.3f cur %.3f ret %+.0f" % x)
    ext = [(r, k) for k, v in R["stocks"].items() for r in [v[p]] if r is not None and (r > 400 or r < -80)]
    out.append("extreme YTD returns (>+400%% or <-80%%): %d of %d priced" % (len(ext), sum(1 for v in R["stocks"].values() if v[p] is not None)))
    out.append("  e.g. " + ", ".join("%s %+.0f%%" % (k, r) for r, k in sorted(ext)[:10] + sorted(ext)[-8:]))
    tot_a = sum(w for k, w in cur.items() if R["stocks"].get(k, [None])[p] is None)
    out.append("VXUS current weight unpriced: %.2f%%; start weights sum of top 20 names: %.1f%%" % (tot_a * 100, sum(sorted(wa.values(), reverse=True)[:20]) * 100))
except Exception as e:
    out.append("diag failed: %s" % e)
save(); print("\n".join(out)[:3500])
