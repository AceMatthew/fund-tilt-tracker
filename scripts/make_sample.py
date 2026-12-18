"""Writes clearly-labelled SAMPLE data so the site can be developed/tested without live data.
Real data from the scheduled jobs overwrites these files."""
import math, random
from common import *

random.seed(7)
SIG = [1.0, 2.2, 4.5, 10, 14]
DRIFT = [0, 0.3, 0.8, 9, 12]


def main():
    ret_f, ret_s = {}, {}
    asof = "2026-12-17"
    for g in groups():
        n = 450
        stocks = []
        for i in range(n):
            mc = math.exp(random.gauss(0, 1.6))
            stocks.append({"s": "%s%03d" % (g["id"][0].upper(), i), "mc": mc})
        stocks.sort(key=lambda x: -x["mc"])
        tot, cum = sum(x["mc"] for x in stocks), 0
        for x in stocks:
            x["size"] = 0 if cum / tot < .7 else 1 if cum / tot < .9 else 2
            x["style"] = random.choice([0, 1, 2])
            x["cell"] = x["size"] * 3 + x["style"]
            cum += x["mc"]
        tilts = [(0, 0), (0.9, 0.6), (0.4, 0.3)]  # (size tilt, value tilt) per fund
        funds, rets = {}, {}
        facs = [[random.gauss(0, 1) for _ in range(5)] for _ in range(3)]  # size / value / noise-free market
        for x in stocks:
            r = []
            for p in range(5):
                v = DRIFT[p] + SIG[p] * (0.5 * random.gauss(0, 1) + 0.25 * facs[0][p] * (x["size"] - 1)
                                         + 0.25 * facs[1][p] * (1 - x["style"]))
                r.append(round(v, 3))
            rets[x["s"]] = r
        for fi, t in enumerate(g["funds"]):
            ts, tv = tilts[min(fi, 2)]
            w = {x["s"]: x["mc"] * math.exp(ts * x["size"] * .8 + tv * (1 - x["style"]) * .8) for x in stocks}
            k = sum(w.values())
            funds[t] = [[s, round(v / k, 6)] for s, v in w.items()]
            ret_f[t] = [round(sum((v / k) * rets[s][p] for s, v in w.items()) + random.gauss(0, .03) * SIG[p], 3)
                        for p in range(5)]
        ret_s.update(rets)
        meta = {x["s"]: ["Sample Co %s" % x["s"], x["cell"]] for x in stocks}
        write_json(os.path.join(DATA, g["id"] + ".json"), {"updated": "2026-12-01", "funds": funds, "meta": meta})
    write_json(os.path.join(DATA, "returns.json"),
               {"asof": asof, "generated": now_iso(), "periods": PERIODS, "funds": ret_f, "stocks": ret_s})
    write_index()
    status_update(sample=True, returns_updated=now_iso())


if __name__ == "__main__":
    main()
