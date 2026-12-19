"""Shared helpers (standard library only, so the GitHub Actions need no installs)."""
import json, os, re, time, datetime as dt, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "docs", "data")        # served by GitHub Pages
HOLD = os.path.join(ROOT, "data", "holdings")    # normalized holdings (not served)
MANUAL = os.path.join(ROOT, "data", "manual")    # optional hand-dropped holdings CSVs
UA = "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)"
PERIODS = ["1D", "1W", "1M", "YTD", "1Y"]


def cfg():
    with open(os.path.join(ROOT, "config.json")) as f:
        return json.load(f)


def groups():
    return [g for g in cfg()["groups"] if g.get("enabled", True)]


def get(url, headers=None, opener=None, tries=4, timeout=30):
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            op = opener or urllib.request.build_opener()
            with op.open(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404):
                break
            time.sleep(2 * (i + 1))
        except Exception as e:  # network hiccup
            last = e
            time.sleep(2 * (i + 1))
    raise last


def jget(url, **kw):
    return json.loads(get(url, **kw))


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)


def write_index():
    write_json(os.path.join(DATA, "index.json"),
               {"groups": [{"id": g["id"], "name": g["name"], "funds": g["funds"]} for g in groups()]})


def status_update(errors_key=None, errors=None, **kw):
    p = os.path.join(DATA, "status.json")
    s = read_json(p, {}) or {}
    s.update(kw)
    if errors_key:
        s.setdefault("errors", {})[errors_key] = errors or []
    write_json(p, s)


def now_iso():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


# ---- Yahoo symbol mapping -------------------------------------------------
SUFFIX = {
    "japan": ".T", "united kingdom": ".L", "canada": ".TO", "australia": ".AX", "germany": ".DE",
    "france": ".PA", "switzerland": ".SW", "netherlands": ".AS", "sweden": ".ST", "denmark": ".CO",
    "hong kong": ".HK", "south korea": ".KS", "korea": ".KS", "korea, republic of": ".KS", "united states": "", "taiwan": ".TW", "india": ".NS",
    "italy": ".MI", "spain": ".MC", "singapore": ".SI", "norway": ".OL", "finland": ".HE",
    "belgium": ".BR", "ireland": ".IR", "israel": ".TA", "brazil": ".SA", "south africa": ".JO",
    "mexico": ".MX", "new zealand": ".NZ", "austria": ".VI", "portugal": ".LS", "poland": ".WA",
    "thailand": ".BK", "malaysia": ".KL", "indonesia": ".JK", "saudi arabia": ".SR",
}


def ysym(ticker, country="", us=False):
    t = str(ticker).strip().upper().replace(" ", "-").rstrip(".")
    if us:
        return t.replace(".", "-")
    if re.search(r"\.[A-Z]{1,3}$", t):
        return t
    c = (country or "").strip().lower()
    if c in ("china", "china a"):
        d = re.sub(r"\D", "", t)
        if not d:
            return t
        if len(d) <= 5:  # Hong Kong-listed H-share / red chip
            return d.zfill(4) + ".HK"
        return d + (".SS" if d.startswith(("6", "9")) else ".SZ")
    suf = SUFFIX.get(c)
    if not suf:
        return t
    if suf == ".HK" and t.isdigit():
        t = t.zfill(4)
    return t + suf


# Bloomberg exchange code (last token of Dimensional tickers) -> Yahoo suffix
BBG = {"US": "", "UN": "", "UW": "", "UQ": "", "UA": "", "UP": "", "LN": ".L", "JP": ".T", "JT": ".T", "CT": ".TO", "CN": ".TO",
       "AU": ".AX", "GR": ".DE", "GY": ".DE", "FP": ".PA", "SW": ".SW", "NA": ".AS", "SS": ".ST", "DC": ".CO", "HK": ".HK",
       "KS": ".KS", "KP": ".KQ", "TT": ".TW", "TWO": ".TWO", "IM": ".MI", "SM": ".MC", "SP": ".SI", "NO": ".OL", "FH": ".HE",
       "BB": ".BR", "ID": ".IR", "IT": ".TA", "PL": ".LS", "AV": ".VI", "NZ": ".NZ", "BZ": ".SA", "SJ": ".JO", "MM": ".MX",
       "PW": ".WA", "TB": ".BK", "MK": ".KL", "IJ": ".JK", "IN": ".NS", "IB": ".NS", "CH": "", "SR": ".SR"}



SYMFILE = os.path.join(ROOT, "data", "symbols.json")


def load_symbols():
    return read_json(SYMFILE, {"map": {}, "fail": {}}) or {"map": {}, "fail": {}}


def yahoo_from_bbg(ticker, code):
    """Bloomberg/OpenFIGI ticker + exchange code -> Yahoo symbol (None if the exchange is unknown)."""
    if code not in BBG:
        return None
    sym = str(ticker).strip().rstrip("/").rstrip(".").replace("/", "-").replace(" ", "-")
    if not sym:
        return None
    if BBG[code] == ".HK" and sym.isdigit():
        sym = sym.zfill(4)
    return sym + BBG[code]
