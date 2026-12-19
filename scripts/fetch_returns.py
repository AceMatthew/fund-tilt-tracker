"""Daily (after the US close): pull ~14 months of adjusted closes per symbol, compute 1D/1W/1M/YTD/1Y returns
and store only those numbers in docs/data/returns.json. No price history is kept in the repo."""
import bisect, calendar, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from common import *


def series(sym):
    now = int(time.time())
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d&includeAdjustedClose=true"
           % (urllib.parse.quote(sym), now - 400 * 86400, now + 86400))
    r = jget(url)["chart"]["result"][0]
    adj = ((r["indicators"].get("adjclose") or [{}])[0].get("adjclose")) or r["indicators"]["quote"][0]["close"]
    off = r["meta"].get("gmtoffset", 0)
    pts = [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date().isoformat(), p) for t, p in zip(r["timestamp"], adj) if p]
    return [d for d, _ in pts], [p for _, p in pts]


def back(d, months):
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12
        y -= 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def at(ser, target):
    ds, ps = ser
    i = bisect.bisect_right(ds, target) - 1
    return (ds[i], ps[i]) if i >= 0 else (None, None)


def main():
    gs = groups()
    syms = set()
    funds = []
    for g in gs:
        funds += g["funds"]
        gd = read_json(os.path.join(DATA, g["id"] + ".json"))
        if gd:
            syms |= set(gd["meta"])
    syms -= set(funds)
    bench = funds[0]
    errors = []

    ALT = {".TW": ".TWO", ".TWO": ".TW", ".SZ": ".SS", ".SS": ".SZ"}

    def fetch(s):
        for cand in [s] + [s[:-len(k)] + v for k, v in ALT.items() if s.endswith(k)][:1]:
            try:
                return s, series(cand)
            except Exception:
                pass
        return s, None

    with ThreadPoolExecutor(8) as ex:
        fs = dict(ex.map(fetch, funds))
        ss = dict(ex.map(fetch, sorted(syms)))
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

    def rets(ser):
        if not ser:
            return [None] * 5
        d1, p1 = at(ser, asof)
        if not d1 or d1 < stale:
            return [None] * 5
        out = []
        for ref in refs:
            d0, p0 = at(ser, ref)
            out.append(round((p1 / p0 - 1) * 100, 3) if p0 else None)
        return out

    fr = {t: rets(fs.get(t)) for t in funds}
    sr = {s: rets(v) for s, v in ss.items()}
    bad = [s for s, v in sr.items() if v[0] is None]
    if syms and len(bad) > len(syms) * .5:
        errors.append("%d of %d stocks had no price data (check symbol mapping)" % (len(bad), len(syms)))
    write_json(os.path.join(DATA, "returns.json"),
               {"asof": asof, "generated": now_iso(), "periods": PERIODS, "refdates": refs, "funds": fr, "stocks": sr})
    write_index()
    status_update(errors_key="returns", errors=errors, returns_updated=now_iso())
    print("asof", asof, "|", len(sr) - len(bad), "of", len(syms), "stocks priced")


if __name__ == "__main__":
    main()
