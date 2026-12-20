"""Daily (after the US close): pull ~14 months of adjusted closes per symbol and store only computed USD returns
(1D/1W/1M/YTD/1Y) in docs/data/returns.json. Foreign stocks are converted to USD with FX so they match the dollar-priced ETFs.
Also stores:
 - `since`: each stock's return from older holdings as-of dates to now (to roll old snapshots forward);
 - `starts`: each fund's holdings AT THE START of each period (exact historical file for Dimensional funds, nearest saved snapshot
   for the others), rolled to the exact start date, so the page can use real start-of-period weights."""
import bisect, calendar, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from common import *
import fetch_holdings as FH

SUBC = {"KWF": "KWD", "GBp": "GBP", "GBX": "GBP", "ILA": "ILS", "ZAc": "ZAR", "ZAC": "ZAR"}
ALT = {".TW": ".TWO", ".TWO": ".TW", ".SZ": ".SS", ".SS": ".SZ"}


def series(sym):
    now = int(time.time())
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d&includeAdjustedClose=true"
           % (urllib.parse.quote(sym), now - 400 * 86400, now + 86400))
    r = jget(url)["chart"]["result"][0]
    adj = ((r["indicators"].get("adjclose") or [{}])[0].get("adjclose")) or r["indicators"]["quote"][0]["close"]
    off = r["meta"].get("gmtoffset", 0)
    pts = [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat(), p) for t, p in zip(r["timestamp"], adj) if p]
    cur = r["meta"].get("currency") or "USD"
    names = ("%s %s" % (r["meta"].get("longName") or "", r["meta"].get("shortName") or "")).strip()
    return [d for d, _ in pts], [p for _, p in pts], SUBC.get(cur, cur), names


def sane(v):
    """Drop impossible/implausible returns (bad price data): at or below -97% or above +2500% in the period."""
    return v if v is not None and -0.97 < v < 25 else None


def back(d, months):
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12
        y -= 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def at(ser, target):
    ds, ps = ser[0], ser[1]
    i = bisect.bisect_right(ds, target) - 1
    return (ds[i], ps[i]) if i >= 0 else (None, None)


def fetch(s):
    for cand in [s] + [s[:-len(k)] + v for k, v in ALT.items() if s.endswith(k)][:1]:
        try:
            return s, series(cand)
        except Exception:
            pass
    return s, None


def archived_dates(t):
    d = os.path.join(ROOT, "data", "archive", t)
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []


def get_start(t, stype, ref, us, symmap, cap, cut):
    """Holdings of fund t at (or nearest to) date `ref` -> (snapshot_date, {symbol: weight}) or None."""
    if stype == "dimensional":
        try:
            items, used = FH.dimensional(t, on=ref)
            return used, {r[0]: r[2] for r in FH.normalize(items, us, symmap, cap, cut)}
        except Exception as e:
            print("history %s %s failed: %s" % (t, ref, e), file=sys.stderr)
    best = None
    for d in archived_dates(t):
        gap = abs((dt.date.fromisoformat(d) - dt.date.fromisoformat(ref)).days)
        if gap <= 10 and (best is None or gap < best[0]):
            best = (gap, d)
    if best:
        snap = read_json(os.path.join(ROOT, "data", "archive", t, best[1] + ".json"))
        return best[1], {s: w for s, w in snap["rows"]}
    return None


def main():
    gs = groups()
    c = cfg()
    cap, cut = c["holdings"]["max_per_fund"], c["holdings"]["cumulative_cutoff"]
    syms, funds, asofs, fus = set(), [], set(), {}
    for g in gs:
        funds += g["funds"]
        for t in g["funds"]:
            fus[t] = g.get("us", False)
        gd = read_json(os.path.join(DATA, g["id"] + ".json"))
        if gd:
            syms |= set(gd["meta"])
            asofs |= {d for d in (gd.get("asofs") or {}).values() if d}
    syms -= set(funds)
    bench = funds[0]
    errors = []

    with ThreadPoolExecutor(8) as ex:
        fs = dict(ex.map(fetch, funds))
    if not fs.get(bench):
        errors.append("could not fetch %s prices; kept previous data" % bench)
        status_update(errors_key="returns", errors=errors)
        sys.exit(1)

    bd = fs[bench][0]
    asof = bd[-1]
    ad = dt.date.fromisoformat(asof)
    refs = [bd[-2], (ad - dt.timedelta(days=7)).isoformat(), back(ad, 1).isoformat(),
            dt.date(ad.year - 1, 12, 31).isoformat(), back(ad, 12).isoformat()]
    stale = (ad - dt.timedelta(days=4)).isoformat()

    # holdings at the start of each period
    symmap = load_symbols()["map"]
    jobs = [(t, p) for t in funds for p in range(5)]
    with ThreadPoolExecutor(4) as ex:
        snaps = dict(zip(jobs, ex.map(lambda tp: get_start(tp[0], c["sources"].get(tp[0], {}).get("type"), refs[tp[1]], fus[tp[0]], symmap, cap, cut), jobs)))
    for sn in snaps.values():
        if sn:
            syms |= set(sn[1])
    syms -= set(funds)
    miss = sorted({t for (t, p), sn in snaps.items() if not sn and c["sources"].get(t, {}).get("type") == "dimensional"})
    if miss:
        errors.append("could not load historical holdings for %s; using current holdings" % ", ".join(miss))

    with ThreadPoolExecutor(8) as ex:
        ss = dict(ex.map(fetch, sorted(syms)))
        curs = sorted({v[2] for v in ss.values() if v} - {"USD"})
        fx = {cur: v for cur, v in ex.map(lambda cur: (cur, fetch(cur + "USD=X")[1]), curs)}
    nofx = [cur for cur in curs if not fx.get(cur)]
    if nofx:
        errors.append("no FX rate for %s; those stocks are left unpriced" % ", ".join(nofx))

    def between(ser, d0, d1):
        a, p0 = at(ser, d0)
        b, p1 = at(ser, d1)
        if not p0 or not p1 or b < stale:
            return None
        return p1 / p0 - 1

    def usd(ser, d0, d1):
        r = between(ser, d0, d1)
        if r is None:
            return None
        if ser[2] == "USD":
            return r
        f = fx.get(ser[2])
        f = between(f, d0, d1) if f else None
        return None if f is None else (1 + r) * (1 + f) - 1

    def ratio(ser, d0, d1):
        """USD return between any two dates (no staleness rule; used for old snapshots)."""
        a, p0 = at(ser, d0)
        b, p1 = at(ser, d1)
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1
        if ser[2] != "USD":
            f = fx.get(ser[2])
            if not f:
                return None
            _, q0 = at(f, d0)
            _, q1 = at(f, d1)
            if not q0 or not q1:
                return None
            r = (1 + r) * (q1 / q0) - 1
        return r

    def rets(ser):
        if not ser:
            return [None] * 5
        out = [sane(usd(ser, ref, asof)) for ref in refs]
        return [None if v is None else round(v * 100, 3) for v in out]

    fr = {t: rets(fs.get(t)) for t in funds}
    sr = {s: rets(v) for s, v in ss.items()}
    since = {}
    for d in sorted(asofs):
        if d < asof:
            since[d] = {s: round(v * 100, 3) for s, v in ((s, sane(usd(ser, d, asof))) for s, ser in ss.items() if ser) if v is not None}

    starts = {}
    for t in funds:
        per = []
        for p in range(5):
            sn = snaps.get((t, p))
            if not sn:
                per.append(None)
                continue
            sd, w = sn
            o, tot = {}, 0.0
            for s, x in w.items():
                r = ratio(ss[s], sd, refs[p]) if ss.get(s) and sd != refs[p] else None
                v = x * min(max(1 + (r or 0.0), 0.2), 5.0)  # limit how far one stock's weight can move (guards against bad data)
                o[s] = v
                tot += v
            per.append([[s, round(v / tot, 6)] for s, v in o.items()] if tot else None)
        if any(per):
            starts[t] = per

    bad = [s for s, v in sr.items() if v[0] is None]
    if syms and len(bad) > len(syms) * .5:
        errors.append("%d of %d stocks had no price data (check symbol mapping)" % (len(bad), len(syms)))
    write_json(os.path.join(DATA, "returns.json"),
               {"asof": asof, "generated": now_iso(), "periods": PERIODS, "refdates": refs, "funds": fr, "stocks": sr,
                "since": since, "starts": starts})
    write_index()
    status_update(errors_key="returns", errors=errors, returns_updated=now_iso())
    print("asof", asof, "|", len(sr) - len(bad), "of", len(syms), "stocks priced | currencies", len(curs),
          "| starts for", {t: sum(1 for x in v if x) for t, v in starts.items()})


if __name__ == "__main__":
    main()
