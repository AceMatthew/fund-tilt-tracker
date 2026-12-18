# Fund Tilt Tracker

Explains why VTI / AVUS / DFUS (and VXUS / AVDE / DFAI) performed differently over 1D, 1W, 1M, YTD and 1Y:
a size/style box showing which part of the market drove the gap, and the individual stocks with the largest impact.

The site (`docs/`) is static and only reads JSON files, so using it needs no server or AI.

## One-time setup
1. Repo **Settings > Pages**: Source = *Deploy from a branch*, Branch = `main`, folder = `/docs`.
2. Repo **Settings > Actions > General > Workflow permissions**: *Read and write*.
3. **Actions** tab: run **Update holdings** once, then **Update prices**. Your site is at `https://<user>.github.io/<repo>/`.

## What runs automatically
- **Update prices**: weekday evenings. Stores only the computed returns, not price history.
- **Update holdings**: monthly. Re-downloads holdings and rebuilds the style-box assignments.
- If a source breaks, the site keeps the last good data and shows a warning banner.

## Holdings sources (`config.json`)
Vanguard funds are fetched automatically. For Avantis/Dimensional funds, paste the fund page's
"download holdings" CSV link into `sources.<TICKER>.url`, **or** drop a CSV at `data/manual/<TICKER>.csv`
(it needs ticker and weight columns; a file there always wins).

## Adding funds or groups
Edit `config.json` (append a ticker to a group, add a group, or set `"enabled": false`). The page picks it up.

## Rollback
Every change to `main` is made by merging a branch, with a `rollback/<timestamp>` branch pointing at `main` just before the merge.
To undo recent pushes: **Actions > Rollback > Run workflow**, enter a rollback point (e.g. `rollback/20261218-2102`). It adds revert commits back to that point (history kept).
