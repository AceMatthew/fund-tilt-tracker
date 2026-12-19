import datetime as dt, gzip, io, urllib.request, urllib.error, os, zipfile
UA = "Mozilla/5.0 (compatible; fund-tilt-tracker/1.0)"
out = []
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60) as x:
            return x.status, x.headers.get("Content-Type"), x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), b""
    except Exception as e:
        return 0, str(e)[:80], b""
today = dt.date.today()
for t in ("DFUS", "DFAI"):
    for k in range(0, 9):
        d = (today - dt.timedelta(days=k)).strftime("%Y%m%d")
        u = "https://tools-blob.dimensional.com/etf/%s/%s.csv" % (d, t)
        st, ct, b = get(u)
        out.append("%s %s -> %s %s %d bytes" % (t, d, st, ct, len(b)))
        if st == 200 and b:
            out.append("  first 40 bytes: %r" % b[:40])
            raw = b
            if b[:2] == b"\x1f\x8b": raw = gzip.decompress(b); out.append("  gzip -> %d bytes" % len(raw))
            elif b[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(b)); out.append("  zip/xlsx members: %s" % z.namelist()[:8]); raw = b""
            if raw:
                for enc in ("utf-8-sig", "utf-16", "cp1252"):
                    try:
                        txt = raw.decode(enc); lines = txt.splitlines()
                        if len(lines) > 3:
                            out.append("  decoded as %s: %d lines" % (enc, len(lines)))
                            out += ["  | " + l[:220] for l in lines[:8]]
                            out += ["  | ..." + l[:220] for l in lines[-3:]]
                            break
                    except Exception as e:
                        out.append("  %s failed: %s" % (enc, str(e)[:60]))
            break
os.makedirs("data", exist_ok=True)
open("data/probe.txt", "w").write("\n".join(out)); print("\n".join(out)[:2500])
