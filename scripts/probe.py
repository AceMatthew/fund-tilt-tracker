"""One-off discovery: fetch fund pages from a GitHub runner and list candidate holdings URLs."""
import json, re, urllib.request, urllib.error, os
UAS = {"bot": "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)",
       "browser": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
PAGES = [
 "https://www.avantisinvestors.com/avantis-investments/avantis-us-equity-etf/",
 "https://avantisinvestors.com/avantis-investments/avantis-us-equity-etf",
 "https://www.avantisinvestors.com/avantis-investments/avantis-international-equity-etf/",
 "https://www.avantisinvestors.com/avantis-investments/?t=documents&type=Mutual+Fund&type=ETF",
 "https://www.dimensional.com/us-en/funds/dfai/international-core-equity-market-etf",
 "https://www.dimensional.com/us-en/funds/dfus/us-core-equity-market-etf",
 "https://www.dimensional.com/us-en/funds/",
]
KEY = re.compile(r"holding|download|\.csv|\.xlsx|\.json|/api/|export|pricing-basket|portfolio|fund-data|dfa-|constituent", re.I)
out = []

def fetch(u, ua):
    r = urllib.request.Request(u, headers={"User-Agent": ua, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(r, timeout=30) as x:
            return x.status, x.headers.get("Content-Type"), x.geturl(), x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), u, (e.read() or b"")[:300]
    except Exception as e:
        return 0, str(e)[:120], u, b""

for u in PAGES:
    for name, ua in UAS.items():
        st, ct, final, body = fetch(u, ua)
        out.append("=== %s [%s] -> %s %s %d bytes final=%s" % (u, name, st, ct, len(body), final))
        if st == 200:
            t = body.decode("utf-8", "replace")
            links = sorted({m for m in re.findall(r"""["'(]((?:https?:)?//[^"'<>\s)]+|/[^"'<>\s)]{4,})["'(]""", t) if KEY.search(m)})
            out += ["   " + l for l in links[:80]]
            break
        else:
            out.append("   body: " + body[:200].decode("utf-8", "replace").replace("\n", " "))
os.makedirs("data", exist_ok=True)
open("data/probe.txt", "w").write("\n".join(out))
print("\n".join(out)[:3000])
