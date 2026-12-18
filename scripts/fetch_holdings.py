"""Monthly: download each fund's holdings and store a normalized copy in data/holdings/.
A fund that fails keeps its previous file; the error is shown on the site."""
import csv, io, os, re, sys
from common import *

PAT = {
    "ticker": r"^(ticker|symbol|identifier|trading symbol)",
    "name": r"(name|description|security)",
    "weight": r"(weight|% of (net|fund|total|assets)|percent|pct|% net)",
    "country": r"(country|domicile|location)",
}
SKIP = re.compile(r"\b(cash|futures?|currency|treasury|repo|swap|collateral)\b", re.I)


def num(x):
    try:
        return float(str(x).strip().replace("%", "").replace(",", "").replace("$", ""))
    except ValueError:
        return None


def parse_csv(text):
    rows = list(csv.reader(io.StringIO(text)))
    hdr = start = None
    for i, r in enumerate(rows):
        low = [c.strip().lower() for c in r]
        if any(re.search(PAT["ticker"], c) for c in low) and any(re.search(PAT["weight"], c) for c in low):
            hdr, start = low, i + 1
            break
    if hdr is None:
        raise ValueError("no header row containing ticker and weight columns")
    idx = {}
    for k, pat in PAT.items():
        for j, c in enumerate(hdr):
            if re.search(pat, c) and j not in idx.values():
                idx[k] = j
                break
    out = []
    for r in rows[start:]:
        if len(r) <= max(idx.values()):
            continue
        t = r[idx["ticker"]].strip()
        w = num(r[idx["weight"]])
        if not t or t in ("-", "--") or w is None or w <= 0:
            continue
        out.append({"ticker": t, "name": r[idx["name"]].strip() if "name" in idx else t,
                    "weight": w, "country": r[idx["country"]].strip() if "country" in idx else ""})
    return out


def pick(d, keys):
    low = {k.lower(): v for k, v in d.items()}
    for k in keys:
        if k.lower() in low and low[k.lower()] not in (None, ""):
            return low[k.lower()]
    return None


def find_list(o):
    best = []
    if isinstance(o, list):
        if o and all(isinstance(x, dict) for x in o) and pick(o[0], ["ticker", "symbol"]) is not None:
            best = o
        for x in o:
            c = find_list(x)
            if len(c) > len(best):
                best = c
    elif isinstance(o, dict):
        for v in o.values():
            c = find_list(v)
            if len(c) > len(best):
                best = c
    return best


def vanguard(t):
    base = "https://investor.vanguard.com/investment-products/etfs/profile/api/%s/portfolio-holding/stock" % t
    hd = {"Referer": "https://investor.vanguard.com/investment-products/etfs/profile/%s" % t.lower()}
    items, seen = [], set()
    for page in range(30):
        url = base if page == 0 else "%s?start=%d&count=500" % (base, len(items))
        new = [x for x in find_list(jget(url, headers=hd)) if str(pick(x, ["ticker", "symbol"])) not in seen]
        if not new:
            break
        for x in new:
            seen.add(str(pick(x, ["ticker", "symbol"])))
        items += new
    out = []
    for x in items:
        w = num(pick(x, ["percentWeight", "weight", "pctWeight", "percentOfFund"]) or "")
        if w and w > 0:
            out.append({"ticker": str(pick(x, ["ticker", "symbol"])),
                        "name": str(pick(x, ["longName", "name", "shortName"]) or ""),
                        "weight": w, "country": str(pick(x, ["country", "countryName"]) or "")})
    if not out:
        raise ValueError("Vanguard response had no usable holdings")
    return out


def load(t, src):
    mp = os.path.join(MANUAL, t + ".csv")
    if os.path.exists(mp):
        with open(mp, encoding="utf-8-sig", errors="replace") as f:
            return parse_csv(f.read()), "manual file"
    if src.get("type") == "vanguard":
        return vanguard(t), "vanguard"
    if src.get("type") == "csv" and src.get("url"):
        return parse_csv(get(src["url"]).decode("utf-8-sig", "replace")), src["url"]
    raise ValueError("no source: set a url in config.json or add data/manual/%s.csv" % t)


def main(only=None):
    c = cfg()
    cap, cut = c["holdings"]["max_per_fund"], c["holdings"]["cumulative_cutoff"]
    errors = []
    for g in groups():
        for t in g["funds"]:
            if only and t not in only:
                continue
            try:
                items, how = load(t, c["sources"].get(t, {}))
                items = [x for x in items if not SKIP.search(x["name"])]
                items.sort(key=lambda x: -x["weight"])
                tot = sum(x["weight"] for x in items)
                kept, cum = [], 0.0
                for x in items:
                    if len(kept) >= cap or cum / tot >= cut:
                        break
                    kept.append(x)
                    cum += x["weight"]
                agg = {}
                for x in kept:
                    s = ysym(x["ticker"], x["country"], g.get("us", False))
                    a = agg.setdefault(s, [s, x["name"][:28], 0.0])
                    a[2] += x["weight"]
                ks = sum(a[2] for a in agg.values())
                rows = [[a[0], a[1], round(a[2] / ks, 6)] for a in agg.values()]
                write_json(os.path.join(HOLD, t + ".json"),
                           {"fund": t, "fetched": now_iso()[:10], "source": how, "rows": rows})
                print("ok", t, len(rows), "holdings via", how)
            except Exception as e:
                errors.append("%s holdings: %s" % (t, e))
                print("FAILED", t, e, file=sys.stderr)
    status_update(errors_key="holdings", errors=errors, holdings_updated=now_iso())


if __name__ == "__main__":
    main(sys.argv[1:] or None)
