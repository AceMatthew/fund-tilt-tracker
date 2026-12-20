"""Daily: save a (roughly weekly) snapshot of holdings for funds whose provider publishes no history (Avantis).
Snapshots are used by fetch_returns.py to get real start-of-period weights."""
import sys
from common import *
import fetch_holdings as FH


def main():
    c = cfg()
    cap, cut = c["holdings"]["max_per_fund"], c["holdings"]["cumulative_cutoff"]
    symmap = load_symbols()["map"]
    for g in groups():
        for t in g["funds"]:
            if c["sources"].get(t, {}).get("type") != "avantis":
                continue
            try:
                items, how = FH.load(t, c["sources"][t])
                rows = FH.normalize(items, g.get("us", False), symmap, cap, cut)
                new = FH.archive_snapshot(t, FH.LAST_ASOF or now_iso()[:10], rows)
                print(t, "snapshot", FH.LAST_ASOF, "saved" if new else "already have one this week")
            except Exception as e:
                print("archive failed for", t, e, file=sys.stderr)


if __name__ == "__main__":
    main()
