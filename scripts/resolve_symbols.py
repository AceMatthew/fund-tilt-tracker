"""Find the right Yahoo symbol for holdings that could not be priced, using their ISIN.
1) Yahoo search by ISIN  2) OpenFIGI (free, no key: 25 requests/min x 10 ISINs) -> ticker + exchange -> Yahoo symbol.
Every candidate must have recent prices AND a company name that overlaps the holding's name.
Results are cached in data/symbols.json and applied by fetch_holdings.py; failures are retried after 30 days."""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from common import *
from fetch_returns import series

FAIL_DAYS = 30
STOP = {"corp", "inc", "ltd", "limited", "holdings", "holding", "group", "company", "class", "common", "stock", "plc", "bhd", "berhad",
        "tbk", "the", "and", "shares", "ordinary", "adr", "reg", "registered", "international", "co"}


def toks(name):
    return {t for t in re.findall(r"[a-z0-9]{3,}", (name or "").lower())} - STOP


def usable(sym, holdname, cutoff, check_name=True):
    try:
        ds, ps, cur, names = series(sym)
    except Exception:
        return False
    if not ds or ds[-1] < cutoff:
        return False
    ht = toks(holdname)
    return (not check_name) or (not ht) or bool(ht & toks(names))


def yahoo_search(isin):
    url = "https://query1.finance.yahoo.com/v1/finance/search?q=%s&quotesCount=8&newsCount=0&listsCount=0" % urllib.parse.quote(isin)
    try:
        j = jget(url, tries=2)
    except Exception:
        return []
    return [q["symbol"] for q in j.get("quotes", []) if q.get("quoteType") == "EQUITY" and q.get("symbol")][:4]


def figi(isins):
    body = json.dumps([{"idType": "ID_ISIN", "idValue": i} for i in isins]).encode()
    hdr = {"Content-Type": "application/json", "User-Agent": UA}
    if os.environ.get("OPENFIGI_KEY"):
        hdr["X-OPENFIGI-APIKEY"] = os.environ["OPENFIGI_KEY"]
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.openfigi.com/v3/mapping", data=body, headers=hdr, method="POST"), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(30 * (attempt + 1))
                continue
            return [{}] * len(isins)
        except Exception:
            time.sleep(5)
    return [{}] * len(isins)


def figi_candidates(res):
    out = []
    for d in (res or {}).get("data", []) or []:
        if d.get("marketSector") != "Equity":
            continue
        s = yahoo_from_bbg(d.get("ticker"), d.get("exchCode"))
        if s and s not in out:
            out.append(s)
    return out[:6]


def main():
    started = time.time()
    rt = read_json(os.path.join(DATA, "returns.json"))
    if not rt:
        print("no returns.json yet; nothing to resolve")
        return 0
    cutoff = (dt.date.fromisoformat(rt["asof"]) - dt.timedelta(days=6)).isoformat()
    today = dt.date.today().isoformat()
    sm = load_symbols()
    funds = {t for g in groups() for t in g["funds"]}
    todo = {}
    for t in funds:
        h = read_json(os.path.join(HOLD, t + ".json"))
        for row in (h or {}).get("rows", []):
            sym, name, w, isin = (list(row) + [""])[:4]
            if not isin or rt["stocks"].get(sym, [0])[0] is not None or isin in sm["map"]:
                continue
            f = sm["fail"].get(isin)
            if f and (dt.date.today() - dt.date.fromisoformat(f)).days < FAIL_DAYS:
                continue
            todo[isin] = name
    lim = int(os.environ.get("RESOLVE_LIMIT", "0") or 0)
    if lim:
        todo = dict(list(todo.items())[:lim])
    print("unpriced holdings with ISIN to resolve:", len(todo))
    found = {}

    def via_yahoo(item):
        isin, name = item
        for s in yahoo_search(isin):
            if usable(s, name, cutoff, check_name=False):
                return isin, s
        return isin, None

    with ThreadPoolExecutor(6) as ex:
        for isin, s in ex.map(via_yahoo, list(todo.items())):
            if s:
                found[isin] = {"sym": s, "src": "yahoo-search", "date": today}
    print("resolved by Yahoo search:", len(found))

    left = [i for i in todo if i not in found]
    cands = {}
    for k in range(0, len(left), 10):
        if time.time() - started > 1500:
            break
        batch = left[k:k + 10]
        for isin, res in zip(batch, figi(batch)):
            cands[isin] = figi_candidates(res)
        time.sleep(2.6)

    def via_figi(isin):
        for s in cands.get(isin, []):
            if usable(s, todo[isin], cutoff, check_name=True):
                return isin, s
        return isin, None

    nf = 0
    with ThreadPoolExecutor(6) as ex:
        for isin, s in ex.map(via_figi, list(cands)):
            if s:
                found[isin] = {"sym": s, "src": "openfigi", "date": today}
                nf += 1
    print("resolved by OpenFIGI:", nf)
    for isin in todo:
        if isin in found:
            sm["map"][isin] = found[isin]
            sm["fail"].pop(isin, None)
        else:
            sm["fail"][isin] = today
    write_json(SYMFILE, sm)
    status_update(resolver={"date": today, "tried": len(todo), "resolved": len(found), "total_mapped": len(sm["map"])})
    return len(found)


if __name__ == "__main__":
    main()
