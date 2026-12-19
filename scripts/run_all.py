"""Full refresh: holdings -> style box -> returns -> resolve unpriced symbols -> (if new symbols were found) one more pass."""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)


def run(step):
    print("=== %s" % step, flush=True)
    subprocess.run([sys.executable, os.path.join(here, step)], check=False)


def main():
    for s in ("fetch_holdings.py", "build_universe.py", "fetch_returns.py"):
        run(s)
    import resolve_symbols
    try:
        n = resolve_symbols.main()
    except Exception as e:  # never fail the whole refresh because of the resolver
        print("resolver failed:", e, file=sys.stderr)
        n = 0
    if n:
        print("new symbols found (%d); running a second pass" % n, flush=True)
        for s in ("fetch_holdings.py", "build_universe.py", "fetch_returns.py"):
            run(s)


if __name__ == "__main__":
    main()
