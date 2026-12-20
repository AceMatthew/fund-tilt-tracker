"""Daily (after the US close): pull ~14 months of adjusted closes per symbol and store only computed USD returns
(1D/1W/1M/YTD/1Y) in docs/data/returns.json. Foreign stocks are converted to USD with FX so they match the dollar-priced ETFs.
Also stores, per holdings as-of date, each stock's return since that date so older holdings snapshots can be rolled forward."""
import bisect, calendar, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from common import *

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


def main():
    gs = groups()
    syms, funds, asofs = set(), [], set()
    for g in gs:
        funds += g["funds"]
        gd = read_json(os.path.join(DATA, g["id"] + ".json"))
        if gd:
            syms |= set(gd["meta"])
            asofs |= {d for d in (gd.get("asofs") or {}).values() if d}
    syms -= set(funds)
    bench = funds[0]
    errors = []

    with ThreadPoolExecutor(8) as ex:
        fs = dict(ex.map(fetch, funds))
        ss = dict(ex.map(fetch, sorted(syms)))
        curs = sorted({v[2] for v in ss.values() if v} - {"USD"})
        fx = {c: v for c, v in ex.map(lambda c: (c, fetch(c + "USD=X")[1]), curs)}
    if not fs.get(bench):
        errors.append("could not fetch %s prices; kept previous data" % bench)
        status_update(errors_key="returns", errors=errors)
        sys.exit(1)
    nofx = [c for c in curs if not fx.get(c)]
    if nofx:
        errors.append("no FX rate for %s; those stocks are left unpriced" % ", ".join(nofx))

    bd = fs[bench][0]
    asof = bd[-1]
    ad = dt.date.fromisoformat(asof)
    refs = [bd[-2], (ad - dt.timedelta(days=7)).isoformat(), back(ad, 1).isoformat(),
            dt.date(ad.year - 1, 12, 31).isoformat(), back(ad, 12).isoformat()]
    stale = (ad - dt.timedelta(days=4)).isoformat()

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

    def rets(ser):
        if not ser:
            return [None] * 5
        out = [usd(ser, ref, asof) for ref in refs]
        return [None if v is None else round(v * 100, 3) for v in out]

    fr = {t: rets(fs.get(t)) for t in funds}
    sr = {s: rets(v) for s, v in ss.items()}
    since = {}
    for d in sorted(asofs):
        if d < asof:
            since[d] = {s: round(v * 100, 3) for s, v in ((s, usd(ser, d, asof)) for s, ser in ss.items() if ser) if v is not None}
    bad = [s for s, v in sr.items() if v[0] is None]
    if syms and len(bad) > len(syms) * .5:
        errors.append("%d of %d stocks had no price data (check symbol mapping)" % (len(bad), len(syms)))
    write_json(os.path.join(DATA, "returns.json"),
               {"asof": asof, "generated": now_iso(), "periods": PERIODS, "refdates": refs, "funds": fr, "stocks": sr, "since": since})
    write_index()
    status_update(errors_key="returns", errors=errors, returns_updated=now_iso())
    print("asof", asof, "|", len(sr) - len(bad), "of", len(syms), "stocks priced | currencies", len(curs), "| since dates", list(since))


if __name__ == "__main__":
    main()
