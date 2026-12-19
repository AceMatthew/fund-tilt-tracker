"""Monthly: assign every holding to a 3x3 style-box cell (approximate, free data) and write docs/data/<group>.json.
Size: cumulative market-cap share of the group's universe (Large <70%, Mid <90%, Small rest).
Value/Growth: within each size, rank by average of book-to-market and forward earnings yield, then split
the reference fund's weight into thirds (Value / Blend / Growth)."""
import http.cookiejar, urllib.parse, urllib.request, sys
from common import *

SUB = {"GBp": ("GBP", .01), "GBX": ("GBP", .01), "ILA": ("ILS", .01), "ZAc": ("ZAR", .01)}


def session():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        get("https://fc.yahoo.com", opener=op, tries=1)
    except Exception:
        pass  # a 404 here still sets the cookie
    return op, get("https://query1.finance.yahoo.com/v1/test/getcrumb", opener=op).decode()


def quotes(op, crumb, syms):
    out = {}
    for i in range(0, len(syms), 40):
        batch = syms[i:i + 40]
        url = "https://query1.finance.yahoo.com/v7/finance/quote?symbols=%s&crumb=%s" % (
            urllib.parse.quote(",".join(batch)), urllib.parse.quote(crumb))
        try:
            for q in jget(url, opener=op)["quoteResponse"]["result"]:
                out[q["symbol"]] = q
        except Exception as e:
            print("quote batch failed:", e, file=sys.stderr)
    return out


def fx_rate(cur):
    if cur == "USD":
        return 1.0
    try:
        j = jget("https://query1.finance.yahoo.com/v8/finance/chart/%sUSD=X?range=5d&interval=1d" % cur)
        return float(j["chart"]["result"][0]["meta"]["regularMarketPrice"])
    except Exception:
        return None


def pct_rank(d):
    order = sorted(d, key=lambda s: d[s])
    n = max(len(order) - 1, 1)
    return {s: i / n for i, s in enumerate(order)}


def build(g):
    holds = {t: read_json(os.path.join(HOLD, t + ".json")) for t in g["funds"]}
    missing = [t for t, h in holds.items() if not h]
    if missing:
        raise ValueError("no holdings file for: " + ", ".join(missing))
    names, syms = {}, []
    for h in holds.values():
        for s, n, w, *_ in h["rows"]:
            if s not in names:
                names[s] = n
                syms.append(s)
    op, crumb = session()
    q = quotes(op, crumb, syms)
    fx = {}
    mcap, bm, ey = {}, {}, {}
    for s, x in q.items():
        cur, mult = x.get("currency") or "USD", 1.0
        if cur in SUB:
            cur, mult = SUB[cur]
        if cur not in fx:
            fx[cur] = fx_rate(cur)
        if x.get("marketCap") and fx[cur]:
            mcap[s] = x["marketCap"] * mult * fx[cur]
        if (x.get("priceToBook") or 0) > 0:
            bm[s] = 1 / x["priceToBook"]
        if (x.get("forwardPE") or 0) > 0:
            ey[s] = 1 / x["forwardPE"]
        if x.get("shortName") and names.get(s, s) == s:
            names[s] = x["shortName"][:28]
    # size buckets
    total, cum, size = sum(mcap.values()), 0.0, {}
    for s in sorted(mcap, key=lambda k: -mcap[k]):
        size[s] = 0 if cum / total < .70 else 1 if cum / total < .90 else 2
        cum += mcap[s]
    # value score
    rb, re_ = pct_rank(bm), pct_rank(ey)
    score = {}
    for s in size:
        parts = [r[s] for r in (rb, re_) if s in r]
        score[s] = sum(parts) / len(parts) if parts else 0.5
    ref = dict((s, w) for s, _n, w, *_ in holds[g["funds"][0]]["rows"])
    cell = {}
    for sz in range(3):
        members = sorted([s for s in size if size[s] == sz], key=lambda s: -score[s])
        wts = [max(ref.get(s, 0), 1e-7) for s in members]
        tot, c = sum(wts) or 1, 0.0
        for s, w in zip(members, wts):
            frac = c / tot
            cell[s] = sz * 3 + (0 if frac < 1 / 3 else 1 if frac < 2 / 3 else 2)
            c += w
    meta = {s: [names[s], cell.get(s, -1)] for s in syms}
    funds = {t: [[s, w] for s, _n, w, *_ in h["rows"]] for t, h in holds.items()}
    write_json(os.path.join(DATA, g["id"] + ".json"),
               {"updated": max(h["fetched"] for h in holds.values()), "asofs": {t: h.get("asof") or h["fetched"] for t, h in holds.items()}, "funds": funds, "meta": meta})
    unclassified = sum(1 for s in syms if s not in cell)
    print(g["id"], len(syms), "stocks;", unclassified, "unclassified")
    return ["%s: %d of %d stocks had no market data (shown as 'other')" % (g["id"], unclassified, len(syms))] if unclassified > len(syms) * .2 else []


def main():
    errors = []
    for g in groups():
        try:
            errors += build(g)
        except Exception as e:
            errors.append("%s universe: %s" % (g["id"], e))
            print("FAILED", g["id"], e, file=sys.stderr)
    write_index()
    status_update(errors_key="universe", errors=errors, universe_updated=now_iso(), sample=bool(errors))


if __name__ == "__main__":
    main()
