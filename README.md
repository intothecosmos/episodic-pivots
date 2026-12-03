# episodic-pivots

Rules-based Episodic Pivot workflow: scheduled scan → machine gates → catalyst evidence → brief →
nightly forward-return tracking → (weekly) evidence report. Brief: `CLAUDE.md`. Rulebook:
`rules/rubric-v2.md` (pending sign-off; v1.3 alongside). Note contract: `rules/log-template-v2.md`.

## Run by hand

```bash
pip install --break-system-packages yfinance requests pyyaml pandas   # tradingview-screener is optional since 2026-12-02 (withdrawn from PyPI; scan.py posts to the scanner directly without it)
cd scripts
python run_morning.py                    # premarket scan → Briefs/YYYY-MM-DD.md (label v1)
python run_morning.py --label v2         # 09:10 refresh
python run_morning.py --mode regular     # after the open, or an evening dry run
python outcomes.py                       # forward returns + simulated trades for every candidate/Log note
python outcomes.py AUTL                  # one ticker
python notes.py headers                  # refresh the auto header callouts in Log/
python notes.py set TICKER DATE key val  # set a frontmatter key (append-only contract)
python watchlist.py --current "SYM,SYM"  # desired ⚡EP Candidates composition + diff (sections: TODAY/OPEN/WATCH/AGING)
python historical.py --all               # Phase 2: universe → 2y bars → EP-days → SEC catalyst proxy (data/historical_eps.csv)
python stats.py                          # bucket/hypothesis report on the historical set (winsorized R, SE)
python stats.py --live --weeks 8         # same for the live pipeline
python intraday.py --update              # archive new/incomplete event bars (data/intraday/, coverage.csv)
python intraday.py --backfill --source hist --budget-min 9   # resumable backfill (1m ≤30d, 5m ≤60d, 1h older)
python intraday.py --verify CVNA 2026-10-29                   # archived bars vs the daily bar; --report for coverage
python market.py --today                 # append today's row to data/market.csv (index trend, VIX, Gate 0, EOD breadth)
python market.py --backfill              # rebuild market.csv 2025-04-01 → last session (breadth of live rows kept); --verify vs briefs
```

## What each script does

| Script | Reads | Writes |
| --- | --- | --- |
| `scan.py` | TradingView scanner (15-min delayed) | list of hits + Gate 0 regime (QQQ/SPY 10/20 SMA from daily bars) |
| `gates.py` | daily bars (stockanalysis → nasdaq → yfinance), earnings JSON | `data/candidates.csv` — frozen machine gates with basis per field |
| `catalyst.py` | SEC submissions, Nasdaq news, GlobeNewswire, finviz, Google News | evidence + heuristic pre-tier (A?/B?/C?/MA-target/unknown) |
| `brief.py` | the above | `Briefs/DATE.md`, `Briefs/watchlist-DATE.txt`, `Briefs/DATE.grades.json` |
| `outcomes.py` | daily + 5-min bars | `data/outcomes.csv`, Outcome block + `ret_5d/ret_20d/sim_r10/d1_low_held` keys in Log notes |
| `notes.py` | Log notes | header callouts, hindsight flags, key edits |
| `intraday.py` | yfinance 1m/5m/1h bars (pre/post) | `data/intraday/{TICKER}/{D0}.csv.gz` (D0..D5), `{D0}.pre14.csv.gz`, `coverage.csv` |
| `market.py` | daily bars QQQ/SPY/IWM/XBI, yfinance `^VIX` (CBOE fallback), one scanner breadth query, candidates/outcomes | `data/market.csv` — one row per session: trend fields, VIX, `gate0` (same rule as `scan.regime()`), breadth (live days), scan/EOD counts, `ep10_*` health |

## Scheduled runs (cloud, ET)

| Time | Task | Commit prefix |
| --- | --- | --- |
| 07:45 Mon–Fri | scan + brief v1 + analyst pass + watchlist + push/email | `auto: brief v1` |
| 09:10 Mon–Fri | brief v2 refresh | `auto: brief v2` |
| 16:35 Mon–Fri | outcomes + note updates + trail check + watchlist prune | `auto: outcomes` |
| 10:10 Sunday | weekly evidence review (Reviews/YYYY-Www.md): hypotheses vs historical + live, proposed changes | `auto: weekly review` |

Watchlist routine: the morning runs rebuild the TODAY section from the analyst pass; the evening run prunes
(drops names that broke the day-1 low, ages out after 5 sessions, removes stale watches); OPEN/WATCH follow
the Log note status. One Pine "EP Engine" alert on the watchlist is how it is watched in real time.

Matt's Obsidian vault is a clone of this repo (Obsidian Git auto-pull). Grades are frozen at
snapshot time; the analyst pass appends to the brief and never edits `candidates.csv`.

## Data notes

- All sources are keyless. `stockanalysis.com` needs a full Chrome User-Agent; SEC needs a named
  User-Agent; GlobeNewswire only answers curl's default UA. `.cache/` holds 6-hour history caches.
- The scanner's `gap` = open vs prior close; `premarket_change` = premarket last vs prior close and
  freezes at 09:30. `record_vol_ratio` compares volume-so-far to the largest day in the prior 252
  sessions — read it with its basis (`premarket` / `intraday HH:MM` / `fullday`).
- Simulated trades: entry = 5-min ORH (yfinance, ≤60 days old) else day-1 open; stop = ORL else day-1
  low; breakeven after a close ≥ entry + 1 ADR; exit on first close below the 10/20/50-day SMA.
  It compares rules against each other; it is not Matt's P&L.
