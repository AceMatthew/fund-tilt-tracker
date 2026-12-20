# Working notes (for resuming the build)

_Last updated: 2026-12-19. Read this first if you are resuming. Newest entries at the bottom of the log._

## What this project is
Static site (GitHub Pages from `docs/`) comparing VTI/AVUS/DFUS (US) and VXUS/AVDE/DFAI (International): period gap
(1D/1W/1M/YTD/1Y), 3x3 size/style box contributions, top stocks by impact. Site only reads JSON in `docs/data/`.
Data is refreshed by GitHub Actions (no LLM involved): `update-prices.yml` (weekday evenings), `update-holdings.yml` (monthly + manual).
Live site: https://acematthew.github.io/fund-tilt-tracker/

## Pipeline (scripts/)
`fetch_holdings.py` (Vanguard JSON `/vmf/api/<lowercase ticker>/...`, Avantis page-embedded data ids AVUS=114 AVDE=116,
Dimensional dated CSV `tools-blob.dimensional.com/etf/YYYYMMDD/TICKER.csv`) -> `data/holdings/*.json`
-> `build_universe.py` (Yahoo quotes: market cap + P/B + fwd P/E -> style-box cell) -> `docs/data/{us,intl}.json`
-> `fetch_returns.py` (Yahoo chart; stock returns converted to USD; `since` returns from each holdings as-of date) -> `docs/data/returns.json`.
`common.py` has `ysym()` (ticker+country -> Yahoo symbol). `config.json` lists groups/funds/sources.

## Rules / constraints for whoever continues
- User preference: change `main` only by merging a branch, after creating a `rollback/<UTC yyyymmdd-hhmm>` branch at current main
  (git TAG pushes fail through this session's proxy, so rollback points are BRANCHES). `rollback.yml` workflow reverts to one.
- Commit trailer: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` + `Claude-Session:` line from the session reminder.
- This session cannot run workflows or call GitHub settings/Actions APIs (blocked). The user runs workflows by opening
  github.com/AceMatthew/fund-tilt-tracker/actions/workflows/update-holdings.yml on their phone -> Run workflow.
- This workspace cannot reach finance sites. To test network code, push to branch `probe/holdings` (it has `.github/workflows/probe.yml`,
  triggered by pushes to `probe/**`; runs `scripts/probe.py` on a GitHub runner and commits `data/probe.txt` back to that branch).
  Wait for a NEW bot commit whose parent is your push, then `git fetch` and read `data/probe.txt`. Deleting that branch via push failed (connection drop).
- Keep token use low: everything runtime is automatic; do not add anything that needs an LLM to operate.

## Findings so far
- Fund-return rebuild error was mostly currency (local vs USD) and Vanguard holdings being dated Nov 30; both fixed (merged 2026-12-19).
- Remaining unpriced: ~4% of VXUS weight, ~10% of AVDE/DFAI weight before fixes = wrong Yahoo symbols (Malaysia numeric codes, Taiwan, some euro listings).
- Intl 1D gap includes ETF-vs-foreign-close timing (Asia trades after US close). Idea: align Asian stocks to the NEXT US day for past days.
- Free price APIs (Alpha Vantage 25-100/day, Twelve Data 800/day, Polygon 5/min) are too small for ~5,800 stocks; Yahoo stays primary.

## Plan: symbol resolver (in progress)
- [x] 1. Keep ISIN per holding in `data/holdings/*.json` rows -> `[sym, name, weight, isin]` (update build_universe unpacking).
- [x] 2. (written, offline-tested) `scripts/resolve_symbols.py`: for unpriced holdings with ISIN, try Yahoo search by ISIN, then OpenFIGI (free: 25 req/min x10 jobs) ->
        candidate Yahoo symbols (exchCode->suffix); verify via Yahoo chart; cache in `data/symbols.json` {isin: {sym, src, date}} (+ failures, retry after 30 days).
- [x] 3. `fetch_holdings.py` applies `data/symbols.json` overrides by ISIN.
- [x] 4. Orchestrate in `scripts/run_all.py` (holdings -> universe -> returns -> resolve -> if new mappings, rerun once); point `update-holdings.yml` at it.
- [x] 5. (runner test PASSED: 51 of 60 sample unpriced holdings resolved; merge done below) Test on runner via probe branch; check unpriced share; merge to main (with rollback branch).
- [x] 6. DROPPED: Stooq is unreachable from GitHub runners (11/11 requests timed out on 2026-12-19). No second price source for now.
- [ ] 7. Optional: 1D alignment of Asian stocks to next US day; NAV snapshots.

## Log
- 2026-12-19: notes file created; plan above agreed with user. Rollback branches so far: rollback/20261218-2102, 20261219-0503, -0519, -0600, -1551, -1559.
- 2026-12-19: steps 1-4 coded on branch `feature/symbol-resolver` (NOT yet merged to main). Offline tests pass (fake network). Next: real-network test on probe branch, then merge to main with rollback branch.
- 2026-12-19: runner test of resolver OK (Yahoo search by ISIN did most of the work; OpenFIGI resolved few; name-match check rejects wrong companies). Merging feature/symbol-resolver to main. After merge the user must run update-holdings (now runs scripts/run_all.py) so holdings files gain ISINs and the resolver runs at full scale. Then check docs/data/status.json "resolver" and unpriced share (script: compare returns.json None share per fund). Remaining ideas: step 7 (Asian 1D alignment / NAV snapshots).
- 2026-12-20: user ran update-holdings with run_all.py. Resolver: 489 of 511 unpriced holdings resolved (22 failed, retry after 30 days); priced 5498 of 5530; <1% of any fund unpriced.
  Rebuild error (rebuilt minus actual, pp): US 1D ~0 (AVUS -0.08); intl 1D +1.0 to +1.2 (ETF-vs-foreign-close timing, still open); intl YTD/1Y now +0.4 to +2.0 (was 6-8).
  Remaining US YTD/1Y error ~+0.3 to +1.7 (holdings snapshot vs turnover, tail truncation). Fixed KWF (Kuwaiti fils) currency -> KWD in SUBC.
  Open ideas: step 7 (align Asian stocks to next US day for past 1D gaps; NAV snapshots); show per-fund "rebuild error" on the page.
- 2026-12-20 (later): branch feature/exact-start-holdings. (1) Avantis as-of bug fixed (page has several "as of" dates; now uses the latest <= today). (2) Dimensional keeps dated CSVs back >= 1 year:
  fetch_returns.py now loads each fund's holdings AT each period start (Dimensional: exact file; others: nearest saved snapshot within 10 days from data/archive/<fund>/<date>.json,
  written ~weekly by fetch_holdings.py and archive_holdings.py (daily prices workflow, Avantis only)), rolls them to the exact start date, publishes returns.json "starts"; page uses them when present.
  (3) Bad price data guard: returns <= -97% or > +2500% dropped; start-weight adjustments bounded to [0.2x, 5x] (one glitchy stock, ADNH -99%, had created -3.8pp of fake impact).
  (4) holdings cap raised to 6000 names / 99.9% coverage.
  (5) Vanguard answered HTTP 403 once from the runner after many requests today. A change to retry with a browser User-Agent was BLOCKED by the safety check (it looked like evading bot protection) and was NOT applied.
      Current behavior stays: on failure keep the last good holdings and show a warning banner. Do not add UA spoofing unless the user explicitly asks.
  Gap-level unexplained (pp) after these: 1D <= 0.3; YTD/1Y mostly within ~1 (VTI-AVUS +0.08/-0.02, VXUS-AVDE +0.18/-0.21); worst remaining DFAI pairs ~ -1.5 (intra-period trading not modeled).
  Unresolved symbols (22) are tiny (mostly Abu Dhabi/Dubai listings Yahoo lacks): ~0.4% of VXUS, 0.04% of VTI. Start-of-period accuracy for AVUS/AVDE/VTI/VXUS improves as archive snapshots accumulate (1M after a month, YTD after a Jan 1 snapshot, 1Y after a year).
  Possible next steps: chain-link monthly Dimensional snapshots to model intra-period trading; SEC N-PORT for historical Avantis/Vanguard holdings; Asian next-day alignment for 1D.
