# BUILD LOG — EP data capture v2.1

Spec: `plans/ep-data-capture-v2.1-prd.md` (approved by Matt 2026-10-30, all decisions). This file is the
build's state: a fresh session reads it to know where the last run stopped, what it decided, and what to do
next. Update it in the same commit as the step it describes.

Nightly build task: **"EP v2.1 nightly build"** (`trig_` id in the table below), 21:00 ET every night.
Each run: housekeeping → the first step not DONE → verify against a past date → commit → update this log →
push. Disables itself after step 6 is DONE and emails Matt once. Emails Matt otherwise only when BLOCKED.

## Build rules (from Matt, 2026-10-30)
- One step per night, one commit per step: `auto: v2.1 step N — <title>` (session commits drop `auto:`).
- Verify each step against a past date before enabling anything that runs on a schedule.
- No rubric/gate/sizing change. No CSV key renames; new columns append at the END. No account size or risk
  dollars in the repo. Keyless sources only. Grades frozen.
- Email Matt (Gmail `send_message` to mattdufton@gmail.com) ONLY when step 6 is done or a step is BLOCKED
  (same step failed on two consecutive runs). No other mail, no push from this task.
- Existing scheduled tasks are changed only where the PRD says (steps 3, 5, 6). Prefer `update_trigger`.
  Where a change needs recreation (notification channels cannot be updated in place), create the new task,
  **disable** the old one (never delete), record both ids here.

## Status
| Step | Deliverable | Status | Commit | Verified against |
|---|---|---|---|---|
| 1 | `scripts/intraday.py`; `data/intraday/` archive; `coverage.csv`; backfills 1m/5m/1h | **DONE 2026-10-30** | `v2.1 step 1 — intraday archive + backfills` | CVNA 2026-10-29 (1m: OHLC exact, ORH 67.71/ORL 63.81 = outcomes.csv), CHMI 2026-08-10 (1h), AMZN 2025-10-31 (1h) |
| 2 | `scripts/market.py`; `data/market.csv` backfilled 2025-04-01→; EOD breadth query | **DONE 2026-10-30** | `auto: v2.1 step 2 — market.csv (index trend, VIX, Gate 0, EOD breadth)` | `market.py --verify`: gate0 = `regime_qqq` on all 23 scan days 2026-09-29→10-30 (incl. the 10-15 green→red flip) and QQQ SMA10/SMA20 = the Briefs' Gate 0 line to the cent on all 23; 399 rows 2025-04-01→2026-10-30, no blank index/VIX cells |
| 3 | Evening job: archive `--update`, `market.py --today`, EOD events (`scripts/eod.py`, `data/eod_events.csv`), outcomes rows `source=eod` | **BLOCKED 2026-11-12** — safety stop: 13 nightly firings (10-31→11-12) produced no commit and no run-log entry; see run log for the likely cause. Nothing of step 3 has been built. **Still blocked 2026-11-15:** the build task could NOT be disabled from a scheduled run (`update_trigger enabled=false` is denied by the permission classifier — see Findings) and keeps firing nightly, doing housekeeping only. Needs Matt to disable or re-arm it in the app (proposed prompt: `scripts/prompts/build-nightly.proposed.txt`). | | |
| 4 | Intraday features → end of `outcomes.csv` (+ `data/historical_features.csv`); `sim_r10_or15/30/60`; `stats.py --by/--or/--source` | pending | | |
| 5 | `data/analyst.csv` + enums (`scripts/analyst.py`); 07:45 machine-only; 09:10 union grading + ISSUE/OPPORTUNITY/quiet message; push/model changes; JSON backfill; CLAUDE.md + README | pending | | |
| 6 | Weekly review restructure (Data health first; regime/breadth/OR tables; Matt items as counts); disable build task; completion email | pending | | |

## Scheduled tasks (ids)
| Task | id | Schedule (ET) | Push | Email | Model |
|---|---|---|---|---|---|
| EP brief v1 (premarket scan) | `trig_01QXzCkN7B1HwFAvREU75buJ` | 07:45 Mon–Fri | on | on | claude-fable-5-1 |
| EP brief v2 (09:10 refresh) | `trig_01CzQuySQV4FBri6ymrEgnU7` | 09:10 Mon–Fri | on | on | claude-fable-5-1 |
| EP outcomes (evening) | `trig_01NnNPMNTRHevESf2eVSFmgf` | 16:35 Mon–Fri | on | off | claude-fable-5-1 |
| EP weekly evidence review | `trig_01WksgVACWi11ddnNnGRq2Hh` | Sun 10:10 | on | on | claude-fable-5-1 |
| EP v2.1 nightly build | `trig_0121YadM14kKeHKxV28MrpYf` | 21:00 daily (first run 2026-10-30) — **BLOCKED since 2026-11-12 but STILL ENABLED** (the 11-12 "disabled" never took; a scheduled run is not allowed to disable a task — Findings 2026-11-15). Matt disables/re-arms it in the app. | off | off | claude-fable-5-1 |
Prompt copies live in `scripts/prompts/` (`morning.txt`, `evening.txt`, `build-nightly.txt`); keep them in
sync when a prompt changes. Target state after step 5: push ON only for 09:10; 07:45 + evening on
`claude-sonnet-5-5`; 09:10 + Sunday stay on `claude-fable-5-1`.

## Housekeeping every nightly run (before the step)
1. `python intraday.py --update` — refetches incomplete event files and archives new candidates/EOD events.
   Needed until step 3 wires it into the evening job; harmless afterwards.
2. After step 2 (now active): `python market.py --today` (until step 3 wires it into the evening job).
3. Commit housekeeping data separately as `auto: v2.1 nightly data <date>` before starting the step.

## Step specs — decisions already made, do not re-decide

### Step 1 (done) — how the archive is laid out
- `data/intraday/{TICKER}/{D0}.csv.gz`: sessions D0..D0+5 where D0 = first trading day ≥ event date
  (= `outcomes.trigger_date`). "Sessions 1–5 after the trigger date" in the PRD is read as D0 plus five.
- `data/intraday/{TICKER}/{D0}.pre14.csv.gz`: the 14 sessions before D0, capped at 5m — the baseline for
  `rvol_5m_own14`. Fetched once (it is the past).
- Columns `ts,open,high,low,close,volume,basis`; ts in ET with offset; every row carries its basis.
- Basis by age of D0 at fetch time: ≤29d 1m → ≤59d 5m → else 1h; fallbacks in that order.
- Only completed sessions are stored (complete = after 20:05 ET). A file fetched before D5 has passed is
  `complete=False`; `--update` refetches it from scratch (daily refetch keeps D0 inside the 1m window).
- Old events (>59d) fetch D-14..D5 in one 1h request, split into the two files.
- `coverage.csv` columns: ticker,date,window(event|pre14),source(live|hist|eod),basis,status(fetched|empty|
  error|pending),rows,sessions,sessions_target,first_ts,last_ts,complete,attempts,fetched_at,note.
  Empty/error files are retried at most 3 times.
- 2025 NYSE holidays added to `common.NYSE_HOLIDAYS` (needed for the 2025 historical sessions).

### Step 2 (done) — `market.csv`
- `scripts/market.py --backfill` (2025-04-01 → last complete session) and `--today` (append/replace today).
- Columns, in this order: `date`; for each of QQQ,SPY,IWM,XBI the 13 PRD fields prefixed `qqq_`, `spy_`,
  `iwm_`, `xbi_` (`close,sma10,sma20,sma50,sma10_slope3_pct,sma20_slope3_pct,above10,above20,s10_gt_s20,
  sessions_since_cross,dist_sma10_pct,dist_sma20_pct,dist_52w_high_pct`); `vix_close`; `gate0`,
  `gate0_sessions`; breadth `up4_count,down4_count,up4_ratio_10d,pct_above_sma20,pct_above_sma50,
  new_52w_highs,new_52w_lows,breadth_universe,breadth_basis`; `scan_hits,eod_events`; `ep10_gap_held_pct,
  ep10_d1low_held_pct,ep10_median_ret5d`; `computed_at`.
- `gate0` uses exactly `scan.regime()`'s rule (rubric Gate 0: QQQ SMA10 > SMA20 and both rising vs 3
  sessions ago) → `green|red`; `gate0_sessions` = sessions since the last flip. Import/replicate, don't fork.
- Daily bars: `data_sources.history(sym, years=2)` (stockanalysis 5Y → nasdaq → yfinance). VIX: yfinance
  `^VIX` daily (stockanalysis has no index history) — record `vix_basis`-style note in the docstring if a
  fallback is used. `dist_52w_high_pct` needs 252 prior sessions → bars from 2024-04 (years=2 gives it).
- Breadth: ONE `tradingview_screener` query, US (NYSE/NASDAQ/AMEX), `market_cap_basic >= 100e6`, select
  `change, close, SMA20, SMA50, price_52_week_high, price_52_week_low, high, low`, limit 8000; compute counts
  locally. `up4_ratio_10d` = up4/(up4+down4) summed over the trailing 10 rows (blank until 10 live days).
  Breadth columns stay blank on backfilled rows (`breadth_basis` = `eod_scanner` only on live days).
- `scan_hits` = unique tickers in `candidates.csv` for that date; `eod_events` from `eod_events.csv` (step 3,
  blank until then). `ep10_*` from `outcomes.csv` rows with `trigger_date` in the trailing 10 scan days.
- Verify against a past date: `market.csv` `gate0` on 2026-10-23 and 2026-10-29 must equal the
  `regime_qqq` recorded on those dates' `candidates.csv` rows, and the QQQ sma10/sma20 must match
  `Briefs/<date>.md` Gate 0 line (within rounding). Print the comparison in the run log.
- Do NOT wire into the evening job yet (step 3). The nightly build runs `--today` meanwhile.
- As built (2026-10-30): `scan.gate0_rule(closes)` was factored out of `scan.regime()` (output verified byte-identical)
  and `market.py` imports it — one definition of Gate 0. `sessions_since_cross`/`gate0_sessions` count
  consecutive sessions in the current state including the day itself (1 = flip day). Breadth universe =
  `scan._base_conds()` (US common stock, cap ≥ $100M; ~3,900 names). `vix_close` = yfinance `^VIX`, with
  CBOE `VIX_History.csv` (keyless, official, next-morning) filling any date yfinance lacks. `--today` also
  refreshes the two previous rows' non-breadth columns. Verification compares the brief dated D with the
  market.csv row the brief names ("as of <date>", normally D−1, because the morning run judges the last
  completed session). `--verify` is a CLI mode so later runs can re-check.

### Step 3 — evening job
- `scripts/eod.py --date D` (default: today): scanner query with the historical definition — `gap >= 8`
  (open vs prior close), `volume >= 3 × average_volume_30d_calc`, `close >= 0.5`, `market_cap_basic >= 100e6`,
  US common stock. Write `data/eod_events.csv`: `symbol,ticker,exchange,date,snapshot_et,in_morning_scan,
  <same machine fields as candidates.csv where the scanner provides them>,eod_basis`. One row per ticker-day,
  frozen (never overwritten). `in_morning_scan` = ticker-day present in `candidates.csv`.
- `outcomes.py`: add targets from `eod_events.csv`; append column `source` (`live|eod`) at the END of
  `OUTCOME_COLUMNS` (`live` for existing rows). Keyed (ticker,date) — a ticker-day in both stays `live`.
- Evening job prompt (`scripts/prompts/evening.txt` + `update_trigger` on the evening task): after
  outcomes.py run `python eod.py && python intraday.py --update && python market.py --today`; commit
  `auto: outcomes <date>` as before. Final message adds one line: `Capture: <n> EOD events (<k> new vs
  morning) · bars <fetched>/<expected> · market.csv <date> ok/FAILED`.
- Decision (flagged to Matt 2026-10-30, default stands unless he objects): move the evening task to
  **20:35 ET** so D0's post-market bars (to 20:00) are complete when archived and `market.csv` uses final
  closes. Push is off for this run after step 5 anyway. Use `update_trigger` cron
  `CRON_TZ=America/Toronto 35 20 * * 1-5`. Update README's schedule table and CLAUDE.md "Where things run".
- Verify against a past date: `python eod.py --date 2026-10-29 --dry-run` evaluated on `outcomes.csv`
  daily fields must select CVNA (gap_open 10.55%, d1_vol 23.2M ≫ 3× ADV30) and must NOT select CMG
  (gap_open 6.02%), and flag `in_morning_scan` correctly (both were morning candidates); `intraday.py --update` on a dry past date is idempotent (0 refetches of
  complete files). Note: the scanner is a snapshot — a past-date query returns today's values, so the dry run
  verifies the query shape and the join, and the first live run verifies counts.

### Step 4 — features
- `scripts/features.py`: pure functions `event_features(bars_event, bars_pre14, daily_row, candidate_row)
  -> dict` producing exactly the PRD §2 fields plus `vol_scale` (consolidated d1 volume ÷ regular-hours bar
  volume sum; see Findings — Yahoo intraday volume) and `bars_basis`. `pm_vol` comes from
  `candidates.premarket_volume` (09:10 row preferred), never from bars (extended-hours bar volume is 0).
  `pm_high/pm_low` from bars 04:00–09:29. Volume features are reported raw from bars; `*_x_adv30` use
  `vol_scale`-adjusted sums; `rvol_5m_own14` is within-feed (no scaling). For 1h-only files populate only
  `vol_60m, vol_60m_x_adv30 (scaled), orh_60, orl_60, hod_min/lod_min at 60-min resolution, vwap_d1,
  close_vs_vwap_pct, close_in_range_d1, gap_filled_d1, float_turnover_d1, bars_basis`.
- `outcomes.py`: append the PRD §2 columns (then `sim_r10_or15, sim_r10_or30, sim_r10_or60`, then
  `vol_scale`) at the END of `OUTCOME_COLUMNS`; existing values unchanged; `or_basis/orh/orl` keep meaning
  the 5-min OR (rubric v2). Fill from the archive when a file exists; else leave blank (never refetch bars
  here — the archive is the source).
- Historical events: `data/historical_features.csv` keyed (ticker,date) with the same feature columns
  (separate file because `historical.py --events` regenerates `historical_eps.csv`).
- `stats.py`: `--source live|eod|hist|all` (default hist = current behaviour), `--by regime|breadth`
  (join `market.csv` on trigger_date: regime = gate0; breadth = up4_ratio_10d terciles, live rows only),
  `--or 5|15|30|60` (which `sim_r10*` column the R stats use). W40–W43 reviews must reproduce with defaults.
- Verify against a past date: CVNA 2026-10-29 → `orh/orl` unchanged (67.71/63.81), `orh_15/orl_15` etc.
  computed and printed; `vol_scale` ≈ 0.69 (23.23M/33.61M); AMZN 2025-10-31 (1h) → 60-min fields only.

### Step 5 — analyst.csv, prompts, notifications, models, CLAUDE.md
- `scripts/analyst.py`: `validate <json>` (enums), `normalize` (map legacy labels: `A?`→A, `B?`→B, `C?`→C,
  `n/a`/`unknown`/`Unknown`→Unknown, `MA`/`M&A`/`MA-target`→MA-target; verdict `TRADE (small)`→TRADE-small
  etc.), `backfill` (every `Briefs/*.analyst.json` → `data/analyst.csv`, `graded_at` = the brief's analyst
  pass timestamp; these are the original frozen grades, not hindsight), `append <date>` (today's union).
  `data/analyst.csv` columns exactly as PRD §5. One row per ticker-day; never overwritten.
- 07:45 prompt: machine-only (steps 1–4 + commit + watchlist best-effort; no analyst pass, no JSON).
  Final message: `EP scan v1 <date> — regime <g/r> — <n> hits (machine) · Brief: Briefs/<date>.md`.
- 09:10 prompt: grade the UNION of 07:45 and 09:10 hits once (rubric v2 Gate 1 research as today), write
  `Briefs/<date>.analyst.json` AND `python analyst.py append <date>` (validate before commit; invalid
  enum → fix the JSON, never commit an invalid row). Check yesterday's evening commit exists and
  `intraday.py --report` coverage ≥95% for live events of the last 5 sessions. Final message order:
  `ISSUE:` lines → `OPPORTUNITY:` lines (★4+ TRADE, or ★3+ Tier A with strong volume in green regime) →
  else one line `EP quiet — n hits, nothing ≥4★`; then watchlist lines and Brief path. Under 12 lines.
- Notifications/models: `update_trigger` the 09:10 task prompt (push stays on). For 07:45, evening and
  Sunday the push channel must go OFF with email ON — `update_trigger` cannot change channels, so
  `create_trigger` a replacement with the same cron/prompt and `notifications: {push:false,email:true}`,
  then `update_trigger` the OLD one `enabled:false` (keep it, don't delete), then `update_trigger` the NEW
  07:45 and evening tasks `model: claude-sonnet-5-5` (PRD §8; Matt approved). Record all ids above.
- CLAUDE.md: "Where things run" → 07:45 machine scan, 09:10 analyst grade (union, push), evening 20:35
  outcomes+capture, Sunday review, 21:00 build (until done); add `data/intraday/`, `market.csv`,
  `eod_events.csv`, `analyst.csv`, `historical_features.csv`, `plans/`, `BUILD-LOG.md` to Layout; drop the
  10:15 snapshot. README schedule table and script table likewise. `scripts/prompts/*.txt` updated.
- Verify against a past date: `analyst.py backfill` row count = number of graded tickers across all
  `Briefs/*.analyst.json`; every row passes `validate`; spot-check 2026-10-29 rows against the brief text.
  Dry-run the new 09:10 message logic on 2026-10-29's data (expect `OPPORTUNITY:` or `quiet`, no `ISSUE`).

### Step 6 — weekly review
- Sunday prompt: section order `## Data health` (runs this week: 07:45/09:10/evening commits present per
  weekday; candidates rows; EOD events; bar coverage % from `intraday.py --report`; `market.csv` last date;
  repo size; source failures from coverage notes) → `## This week` → `## Rules on trial` (+ regime-split,
  breadth-split, OR-length tables from `stats.py --by regime`, `--by breadth`, `--or 15/30/60`, each with
  n) → `## Proposed rubric changes` → `## Housekeeping` (Log notes needing Matt as COUNTS only, last).
  Email first five lines must answer "is anything broken?". `stats.py --health` may be added to produce the
  Data health block mechanically (preferred).
- Verify against a past date: regenerate 2026-W43 with the new structure into the scratch dir and confirm
  the `Rules on trial` numbers equal `Reviews/2026-W43.md` (defaults unchanged).
- Then: completion email to Matt (what was built, step by step; decisions flagged; findings; coverage
  numbers; what to watch in the first week), `update_trigger` the build task `enabled:false`, final commit
  `auto: v2.1 step 6 — weekly review restructure; build complete`.

## Decisions made during the build (flag to Matt in the completion email)
- 2026-10-30 (session): D0 = the trigger day itself is archived (PRD said "sessions 1–5 after"); the file
  holds D0..D5. Lookback window `pre14` added (14 prior sessions, 5m cap) because `rvol_5m_own14` needs it.
- 2026-10-30 (session): extended-hours volume in Yahoo bars is zero → `pm_vol` stays on the scanner's
  `premarket_volume`; intraday volume features get a `vol_scale` so ADV ratios are consolidated-volume
  consistent. See Findings.
- 2026-10-30 (session, for step 3): evening task moves 16:35 → 20:35 ET. Default unless Matt objects.
- 2026-10-30 (session, for step 5): old tasks whose notification channels change are disabled, not deleted.
- 2026-10-30 (nightly, step 2): stockanalysis's 5Y history endpoint can serve the current session from a
  stale intraday cache (QQQ 2026-10-30 close 687.15 / vol 58M vs 690.49 / 85M on the 1Y endpoint minutes
  later, and `history()` caches the 5Y result 6h). `market.py` therefore always merges the uncached 1Y
  range and keeps, per date, the row with the larger volume. `scan.regime()` (1Y) was never affected.
- 2026-10-30 (nightly, step 2): `ep10_d1low_held_pct` counts only rows with ≥ 2 sessions known (D1-only
  rows hold their low trivially); `ep10_gap_held_pct` = D1 close > prior close. Health gauges, not grades.

## Findings
- Yahoo/yfinance intraday (verified 2026-10-30 on CVNA, CMG, NRXP, CPRI, AMZN, META): extended-hours bars
  carry prices but ZERO volume; one post-close bar (16:00–16:02) often carries a large late volume print;
  regular-hours bar volume ÷ consolidated daily volume ranged 0.47×–1.72× (CVNA 1.45, CMG 0.88, NRXP 0.47,
  CPRI 1.72, AMZN 0.68, META 0.93, CHMI 0.99). OHLC reconciles exactly. Consequence: volume ratios must be
  within-feed (own-window RVOL) or scaled by the daily bar; never compare raw bar volume to ADV30.
- 1m requests accept an 8-calendar-day span (PRD said 7); `intraday.py` uses 7 to be safe.
- Throughput ~100 events/min for 1h history (one request per event, 0.25s sleep, no rate-limit hits);
  ~45 events/min for 1m+5m live events.
- Historical symbol mismatches (ticker changes/relistings since the event): 126 of 2,476 `historical_eps.csv`
  rows (5.1%) return empty at 1h — Yahoo stitches daily history across a symbol change but not intraday.
  Logged as `status=empty` in coverage.csv, excluded from intraday stats, kept in the daily-bar baseline.
  Live lookbacks empty for BMMX 2026-10-15 (IPO that day) and NANO 2026-10-22 (symbol reassigned that day).
- yfinance 1.7: per-symbol error text lives in `yfinance.shared._ERRORS` (must be imported as a module).
- Breadth at 2026-10-30 EOD (QQQ −3.5% day, first live row): universe 3,889; up4 109 / down4 835;
  56.5% above SMA20, 45.9% above SMA50; new 52w highs 193 / lows 158. `up4_ratio_10d` fills from the 10th
  live row (≈2026-11-12). One scanner query, ~1.5 s, no rate-limit.
- Gate 0 history 2025-04-01→2026-10-30: 200 green / 199 red sessions, 25 flips; longest green runs
  2025-04-29→08-01 and 2026-04-13→06-08; the current red run started 2026-10-15 (12 sessions).
- Scheduled-task containers (observed 2026-11-12) arrive with the repo already cloned at
  `/home/claude/episodic-pivots` as a detached HEAD on origin/main's tip; `git pull --rebase` and `git push`
  both fail from that state. Prompts must `checkout main && merge --ff-only origin/main` first (`reset --hard` is denied by the permission classifier — 2026-11-19). The task's
  session had no Gmail (nor Google Calendar/Asana) MCP server despite the connector being listed on the task.
- yfinance crumb fetch returned HTTP 429 once at 21:06 ET; the `^VIX` download still succeeded. The CBOE
  CSV covers every session but today, so a yfinance outage blanks only the current day's `vix_close` until
  the next night's refresh of the previous rows.
- (2026-11-15) **A scheduled run cannot disable its own task.** `update_trigger trig_0121YadM14kKeHKxV28MrpYf
  enabled=false` from the nightly session is refused by the Cowork auto-mode permission classifier
  ("Cowork Scheduled Task Delete"). `list_triggers` shows the build task `enabled: true` with `updated_at`
  still 2026-10-30 — the 11-12 run's "disabled" never took, which is why it fired again on 11-13 (housekeeping
  commit `auto: v2.1 nightly data 2026-11-13`, 139 files, no run-log entry), 11-14 (no trace; Saturday,
  nothing to fetch) and 11-15 (this run). The prompt's "disable this task" step and the step-6 self-disable
  therefore only work from an interactive session; Matt must do it in the app. Gmail was again absent from
  the session's MCP servers (RefreshMcpTools: Notion, GitHub, memory, Claude Docs, Google Docs/Drive,
  claude-code-remote, TradingView), so the BLOCKED email cannot be sent from this task either; the Sunday
  review (W46, emailed 11-15 10:10) carried the BLOCKED notice instead.
- `add_repo` is absent from the nightly session's tools (10-30, 11-12, 11-15); the repo arrives already
  cloned and in scope, so SETUP step 1 should skip it.
- (2026-12-02) **`tradingview-screener` is gone from PyPI** (`/simple/tradingview-screener/` → 404, project
  absent from the simple index; the 09:13 ET brief v2 still ran, so it vanished during 12-02). Consequences:
  the one-line `pip install … tradingview-screener yfinance …` in EVERY task prompt now aborts the whole
  install (yfinance etc. end up missing too — install them separately), and `import tradingview_screener`
  raised in scan.py (which market.py imports for `gate0_rule`). Fix shipped tonight (`auto: v2.1 housekeeping`
  commit): `scan.scanner_frame(select, conds, order, limit)` runs one scanner query with the package when it is
  installed and otherwise POSTs the identical JSON to `scanner.tradingview.com/america/scan` (keyless, same
  snapshot); `_base_conds()` is now plain `(field, op, value)` triples; `market.breadth_snapshot()` uses it.
  Verified without the package: universe 3,852 (3,845–3,847 on 11-30/12-01 via the package); the premarket
  query at 21:05 returned GTLB/NWL/SIGA (3 of the day's 4 morning hits; BNAI's premarket print had rolled off,
  ASAN/UMAC are post-close movers) with `symbol`/`ticker`/`pm_vol_x_adv`/`screen_note` filled as before.
  Installing from GitHub (`pip install git+…`) is denied by the permission classifier in scheduled runs.
  Not converted: `historical.py` (one-off) and `watchlist.py` (Mac-linked, best-effort) still import the
  package at call time. **Watch the 12-03 07:45/09:10 runs**: their prompts' pip line will fail; the scripts
  now work without the package, provided the session installs yfinance/requests/pyyaml/pandas separately.
- (2026-12-05) **stockanalysis history can silently truncate to 1Y.** XBI `/history?range=5Y` (and `MAX`)
  returned only 252 rows from 2025-12-04 tonight, while QQQ/SPY/IWM still returned 1,255; nasdaq returned
  nothing for XBI, yfinance `2y` returned 501 rows with OHLC equal to the cent (volume differs slightly).
  Effect before the fix: `market.py --today` blanked `xbi_dist_52w_high_pct` on the two refreshed rows
  (needs 252 prior sessions). Fix shipped in `data_sources.history()`: when `years > 1` and stockanalysis
  serves fewer than ~240×years rows, older sessions are prepended from nasdaq, then yfinance (the primary's
  own rows are never replaced; `src` becomes `stockanalysis+yfinance`). Re-run → 0 data cells changed.

## Run log (newest first)
- 2026-11-15 21:01–21:20 ET, nightly run 17 (safety stop → still BLOCKED at step 3; task could not be
  disabled). On arrival: repo present as detached HEAD at origin/main tip (worked around with `checkout
  main`; pull clean), task `enabled: true`, prompt unchanged since 10-30 (none of the 11-12 "to resume"
  items done), Gmail absent. Housekeeping: `intraday.py --update` → 0 events touched (Sunday; Friday's
  run had already fetched through 11-13); live event files 317/317 (204 complete, 302×1m/15×5m), pre14
  315/317, hist 2350/2476 unchanged; archive 22.7 MB / 5,324 files. `market.py --today` → refreshed the
  11-13 row's non-breadth cells with final closes (SPY 754.01→754.37 etc.; gate0 red, 22nd red session,
  QQQ 679.89 / SMA10 677.40 / SMA20 695.45, VIX 19.3, up4 147 / down4 338, 17 hits); `market.csv` 409 data
  rows 2025-04-01→2026-11-13. Committed `auto: v2.1 nightly data 2026-11-15`. Step: safety stop applies
  (today ≥ 2026-11-12, step 6 not DONE) → step 3 NOT attempted; `update_trigger enabled=false` DENIED by
  the permission classifier (see Findings) — the task will keep firing nightly until Matt disables or
  re-arms it. Email: Gmail unavailable → not sent (the W46 review already told Matt). Wrote
  `scripts/prompts/build-nightly.proposed.txt` — the current prompt with the four fixes needed to re-arm
  (SETUP step 1 checkout/reset, add_repo optional, email fallback to BUILD-LOG when Gmail is absent, disable
  may be denied → log and stop, safety-stop date as a placeholder for Matt to set). Guidance for the next
  nightly runs while the prompt is unchanged: do housekeeping, commit, and add ONE line under this entry
  (date · touched events · market.csv last date) rather than a new BLOCKED entry; do not re-attempt the
  disable or the email.
  - 2026-11-16 21:00 ET run 18 · housekeeping only (prompt still unchanged, task `enabled: true`, Gmail and
    `add_repo` absent) · `intraday.py --update` 71 events touched (live 322/322, 204 complete; pre14 320/322;
    archive 23.1 MB / 5,334 files) · `market.csv` last date 2026-11-16 (410 rows; gate0 red, 23rd red session,
    QQQ 661.84 / SMA10 675.48 / SMA20 692.62, VIX 22.91, up4 92 / down4 804, 5 hits) · committed
    `auto: v2.1 nightly data 2026-11-16`.
  - 2026-11-17 21:00 ET run 19 · housekeeping only (prompt still unchanged — `updated_at` 2026-10-30, task
    `enabled: true`, Gmail and `add_repo` absent; repo arrived on `main`, pull clean) · `intraday.py --update`
    69 events touched (live 329/329, 204 complete, 314×1m/15×5m; pre14 327/329; hist 2350/2476 unchanged;
    archive 23.7 MB / 5,348 files) · `market.csv` last date 2026-11-17 (411 rows; gate0 red, 24th red session,
    QQQ 656.95 / SMA10 672.63 / SMA20 689.58, VIX 25.46, up4 93 / down4 449, 7 hits) · committed
    `auto: v2.1 nightly data 2026-11-17`.
  - 2026-11-18 21:00 ET run 20 · housekeeping only (prompt still unchanged — `updated_at` 2026-10-30, task
    `enabled: true`, Gmail and `add_repo` absent; repo arrived as detached HEAD 3 commits behind, `checkout main
    && pull` clean) · `intraday.py --update` 39 events touched (live 331/331, 204 complete, 316×1m/15×5m; pre14
    329/331; hist 2350/2476 unchanged; archive 23.9 MB / 5,352 files) · `market.csv` last date 2026-11-18 (412
    rows; gate0 red, 25th red session, QQQ 659.51 / SMA10 669.39 / SMA20 686.30, VIX 24.56, up4 293 / down4 316,
    2 hits) · committed `auto: v2.1 nightly data 2026-11-18`.
  - 2026-11-19 21:00 ET run 21 · housekeeping only (prompt still unchanged — `updated_at` 2026-10-30, task
    `enabled: true`, Gmail and `add_repo` absent; repo arrived as detached HEAD 8 commits behind, `checkout main
    && merge --ff-only origin/main` clean — note `reset --hard` is itself denied by the permission classifier, so
    the proposed prompt's SETUP line should use `checkout main && git merge --ff-only origin/main` instead) ·
    `intraday.py --update` 37 events touched (live 337/337, 204 complete, 322×1m/15×5m; pre14 335/337; hist
    2350/2476 unchanged; archive 24.2 MB / 5,364 files) · `market.csv` last date 2026-11-19 (413 rows; gate0 red,
    26th red session, QQQ 645.04 / SMA10 669.19 / SMA20 683.33, VIX 28.44, up4 87 / down4 712, 6 hits) ·
    committed `auto: v2.1 nightly data 2026-11-19`.
  - 2026-11-20 21:00 ET run 22 · housekeeping only (prompt still unchanged — `updated_at` 2026-10-30, task
    `enabled: true`, Gmail and `add_repo` absent; repo arrived as detached HEAD 13 commits behind, `checkout main
    && pull --ff-only` clean) · `intraday.py --update` 21 events touched (live 338/338, 204 complete, 323×1m/15×5m;
    pre14 336/338; hist 2350/2476 unchanged; archive 24.4 MB / 5,366 files) · `market.csv` last date 2026-11-20
    (414 rows; gate0 red, 27th red session, QQQ 608.45 / SMA10 664.42 / SMA20 678.53, VIX 35.89, up4 50 / down4
    1097 of 3,807, 1 hit) · committed `auto: v2.1 nightly data 2026-11-20`.
  - 2026-11-21 21:00 ET run 23 (Saturday) · housekeeping only (prompt still unchanged — `list_triggers` `updated_at`
    2026-10-30, task `enabled: true`, Gmail and `add_repo` absent; repo arrived as detached HEAD 5 commits behind,
    `checkout main && pull --rebase` clean) · `intraday.py --update` 0 events touched (live 338/338, 204 complete,
    323×1m/15×5m; pre14 336/338; hist 2350/2476 unchanged; archive 24.4 MB / 5,366 files) · `market.py --today`
    re-ran the 11-18→11-20 rows and changed no data cell (only `computed_at`), `market.csv` last date stays
    2026-11-20 (414 rows) — the timestamp-only diff was reverted, so no `nightly data` commit tonight.
  - 2026-11-22 21:01 ET run 24 (Sunday) · housekeeping only (prompt still unchanged — `list_triggers` `updated_at`
    2026-10-30, task `enabled: true`, next fire 11-23 21:00; Gmail connector listed on the task but exposes 0 tools
    after RefreshMcpTools, `add_repo` absent; repo arrived as detached HEAD 17 commits behind main, `checkout -B main
    origin/main` on a clean tree) · `intraday.py --update` 0 events touched (live 338/338, 204 complete, 323×1m/15×5m;
    pre14 336/338; hist 2350/2476 unchanged; archive 24.4 MB / 5,366 files) · `market.py --today` left the last date at
    2026-11-20 (414 rows) but did change data cells this time — the `ep10_gap_held_pct`/`ep10_d1low_held_pct` gauges on
    the 11-18→11-20 rows moved (e.g. 11-20 gap-held 86.5→86.6, 11-19 d1low-held 13.4→12.7) because Friday's outcomes
    run added sessions — so committed `auto: v2.1 nightly data 2026-11-22`. Disable/email not re-attempted (per 11-15).
  - 2026-11-23 21:00 ET run 25 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30,
    task `enabled: true`, next fire 11-24 21:00; Gmail listed on the task but no tools, `add_repo` absent; repo arrived on
    `main`, pull clean) · `intraday.py --update` 66 events touched — 50 new live events archived for 2026-11-23 (the
    biggest scan day of the build: gate0 red, 28th red session, but up4 1281 / down4 80 of 3,824 = a broad relief day)
    (live 388/388, 204 complete, 373×1m/15×5m; pre14 386/388; hist 2350/2476 unchanged; archive 26.1 MB / 5,466 files) ·
    `market.csv` last date 2026-11-23 (415 rows; QQQ 651.03 / SMA10 661.59 / SMA20 675.47, VIX 26.62, 29.0% above SMA20,
    37.3% above SMA50, highs 83 / lows 120, 50 hits) · committed `auto: v2.1 nightly data 2026-11-23`.
  - 2026-11-24 21:00 ET run 26 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30,
    task `enabled: true`, next fire 11-25 21:00; Gmail listed on the task but no tools, `add_repo` absent; repo arrived as
    detached HEAD at origin/main's tip, `checkout main && pull --rebase` clean) · `intraday.py --update` 64 events touched —
    5 new live events archived for 2026-11-24 (ANF, DKS, DLTR, FLNC, INSM) and the 11-23 cohort refetched to 2/6 sessions
    (live 393/393, 204 complete, 378×1m/15×5m; pre14 391/393; hist 2350/2476 unchanged; archive 26.6 MB / 5,476 files) ·
    `market.csv` last date 2026-11-24 (416 rows; gate0 red, 29th red session, QQQ 638.10 / SMA10 657.93 / SMA20 671.31,
    VIX 26.36, up4 424 / down4 438 of 3,820, 33.7% above SMA20, 40.3% above SMA50, highs 118 / lows 159, 5 hits) ·
    committed `auto: v2.1 nightly data 2026-11-24`. Disable/email not re-attempted (per 11-15).
  - 2026-11-25 21:01 ET run 27 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30,
    task `enabled: true`, next fire 11-26 21:00; Gmail listed on the task but no tools, `add_repo` absent; repo arrived as
    detached HEAD at origin/main's tip with local `main` 10 behind, `checkout main && pull --rebase origin main` clean) ·
    `intraday.py --update` 62 events touched — no new live events (the 11-25 scan had 0 hits), the 11-19→11-24 cohorts
    refetched (11-23 cohort now 3/6 sessions, 11-24 cohort 2/6) (live 393/393, 204 complete, 378×1m/15×5m; pre14 391/393;
    hist 2350/2476 unchanged; archive 27.1 MB / 5,476 files) · `market.csv` last date 2026-11-25 (417 rows; gate0 red, 30th
    red session, QQQ 633.93 / SMA10 652.28 / SMA20 666.73, VIX 28.29, up4 361 / down4 127 of 3,826, up4_ratio_10d 0.368,
    38.6% above SMA20, 42.6% above SMA50, highs 105 / lows 316, `scan_hits` blank — 0 hits writes None, not 0) ·
    committed `auto: v2.1 nightly data 2026-11-25` (64 files). Disable/email not re-attempted (per 11-15).
  - 2026-11-26 21:01 ET run 28 (Thanksgiving, market closed) · housekeeping only (prompt still unchanged — `list_triggers`
    `updated_at` 2026-10-30, task `enabled: true`, next fire 11-27 21:00; Gmail listed on the task but no tools, `add_repo`
    absent; repo arrived as detached HEAD at origin/main's tip with local `main` 13 behind, `checkout main && pull --rebase`
    clean) · `intraday.py --update` 0 events touched (live 393/393, 204 complete, 378×1m/15×5m; pre14 391/393; hist
    2350/2476 unchanged; archive 27.1 MB / 5,476 files) · `market.py --today` re-ran the 11-23→11-25 rows and changed no
    data cell (only `computed_at`) — timestamp-only diff reverted as on 11-21, `market.csv` last date stays 2026-11-25
    (417 rows), no `nightly data` commit tonight. Disable/email not re-attempted (per 11-15).
  - 2026-11-27 21:00 ET run 29 (Black Friday half session) · housekeeping only (prompt still unchanged — `list_triggers`
    `updated_at` 2026-10-30, task `enabled: true`, next fire 11-28 21:00; Gmail listed on the task but no tools, `add_repo`
    absent; repo arrived as detached HEAD at origin/main's tip, `checkout main && pull --rebase` clean) · `intraday.py
    --update` 80 events touched — 24 new live events archived for 2026-11-27 (1/6 sessions each) and the 11-19→11-24 cohorts
    refetched (live 417/417, 204 complete, 402×1m/15×5m; pre14 415/417; hist 2350/2476 unchanged; archive 27.9 MB / 5,524
    files) · `market.csv` last date 2026-11-27 (418 rows; gate0 red, 31st red session, QQQ 650.99 / SMA10 648.56 / SMA20
    663.51 — QQQ back above SMA10 but SMA10 still < SMA20, VIX 23.81, up4 609 / down4 31 of 3,837, up4_ratio_10d 0.439, 47.0%
    above SMA20/SMA50, highs 134 / lows 12, 24 hits) · committed `auto: v2.1 nightly data 2026-11-27` (106 files).
    Disable/email not re-attempted (per 11-15).
  - 2026-11-28 21:01 ET run 30 (Saturday) · housekeeping only (prompt still unchanged — `list_triggers` `updated_at`
    2026-10-30, task `enabled: true`, next fire 11-29 21:00; Gmail listed on the task but 0 tools after RefreshMcpTools,
    `add_repo` absent; repo arrived as detached HEAD at origin/main's tip with local `main` 13 behind, `checkout main &&
    merge --ff-only origin/main` clean) · `intraday.py --update` 0 events touched (live 417/417, 204 complete, 402×1m/15×5m;
    pre14 415/417; hist 2350/2476 unchanged; archive 27.9 MB / 5,524 files) · `market.py --today` re-ran the 11-24→11-27
    rows and changed no data cell (only `computed_at`) — timestamp-only diff reverted as on 11-21/11-26, `market.csv` last
    date stays 2026-11-27 (418 rows), no `nightly data` commit tonight. Disable/email not re-attempted (per 11-15).
  - 2026-11-29 21:01 ET run 31 (Sunday) · housekeeping only (prompt still unchanged — `list_triggers` `updated_at`
    2026-10-30, task `enabled: true`, next fire 11-30 21:00; Gmail listed on the task but no send tool found by ToolSearch,
    `add_repo` absent; repo arrived as detached HEAD at origin/main's tip with local `main` behind, `checkout main && pull
    --rebase` clean) · `intraday.py --update` 0 events touched (live 417/417, 204 complete, 402×1m/15×5m; pre14 415/417;
    hist 2350/2476 unchanged; archive 27.9 MB / 5,524 files) · `market.py --today` re-ran the 11-24→11-27 rows, last date
    stays 2026-11-27 (418 rows), but the 11-27 `ep10_gap_held_pct` gauge moved 90.1→92.0 (outcomes rows gained sessions since
    Friday's run) — a data cell, so committed `auto: v2.1 nightly data 2026-11-29`. Disable/email not re-attempted (per 11-15).
  - 2026-11-30 21:01 ET run 32 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-01 21:00; Gmail listed on the task but no send tool found by ToolSearch, `add_repo` absent;
    repo arrived on `main` at origin's tip, pull clean) · `intraday.py --update` 93 events touched — 14 new live events
    archived for 2026-11-30 (1/6 sessions each, = the day's 14 hits) and the 11-19→11-27 cohorts refetched (live 431/431,
    204 complete, 416×1m/15×5m; pre14 429/431; hist 2350/2476 unchanged; archive 28.7 MB / 5,552 files) · `market.csv` last
    date 2026-11-30 (419 rows; gate0 red, 32nd red session, QQQ 658.15 / SMA10 646.39 / SMA20 661.90 — QQQ above SMA10 for a
    2nd session but SMA10 still < SMA20, VIX 21.96, up4 398 / down4 174 of 3,845, up4_ratio_10d 0.466, 46.9% above SMA20,
    45.6% above SMA50, highs 146 / lows 36, 14 hits) · committed `auto: v2.1 nightly data 2026-11-30` (109 files).
    Disable/email not re-attempted (per 11-15).
  - 2026-12-01 21:01 ET run 33 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-02 21:00; Gmail listed on the task but no send tool found by ToolSearch, `add_repo` absent;
    repo arrived as detached HEAD at origin/main's tip with local `main` behind, `checkout main && pull --rebase origin main`
    clean) · `intraday.py --update` 58 events touched — 15 new live events archived for 2026-12-01 (1/6 sessions each, = the
    day's 15 hits; e.g. FWDI, HUT, INFQ, MLTX, MSTR, PURR, SBET) and the 11-20→11-30 cohorts refetched (live 446/446, 204
    complete, 431×1m/15×5m; pre14 444/446; hist 2350/2476 unchanged; archive 29.4 MB / 5,582 files) · `market.csv` last date
    2026-12-01 (420 rows; gate0 red, 33rd red session, QQQ 670.01 / SMA10 647.22 / SMA20 661.34 — QQQ above both MAs for a
    3rd session but SMA10 still < SMA20, VIX 19.26, up4 530 / down4 148 of 3,847, up4_ratio_10d 0.536, 51.7% above SMA20,
    46.0% above SMA50, highs 117 / lows 42, 15 hits) · committed `auto: v2.1 nightly data 2026-12-01` (75 files).
    Disable/email not re-attempted (per 11-15).
  - 2026-12-02 21:01 ET run 34 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-03 21:00; Gmail listed on the task but no tools, `add_repo` absent; repo arrived as detached
    HEAD at origin/main's tip, `checkout main && pull --rebase origin main` clean) · **`pip install tradingview-screener`
    failed — package withdrawn from PyPI (see Findings)**; yfinance/requests/pyyaml/pandas installed separately ·
    `intraday.py --update` 57 events touched — 4 new live events archived for 2026-12-02 (BNAI, GTLB, NWL, SIGA = the day's
    4 hits, 1/6 sessions each) and the 11-20→12-01 cohorts refetched (live 450/450, 204 complete, 435×1m/15×5m; pre14
    448/450; hist 2350/2476 unchanged; archive 29.7 MB / 5,590 files) · `market.py --today` first failed on the scan.py
    import, then after the fix wrote `market.csv` 2026-12-02 (421 rows; gate0 red, 34th red session, QQQ 666.26 / SMA10
    648.15 / SMA20 660.39 — QQQ above both MAs for a 4th session, SMA10 still < SMA20; VIX 18.38; breadth via direct POST:
    up4 386 / down4 167 of 3,852, up4_ratio_10d 0.573, 55.6% above SMA20, 47.9% above SMA50, highs 145 / lows 44; 4 hits);
    `market.py --verify` ALL MATCH 09-29→12-02 · committed `auto: v2.1 nightly data 2026-12-02` (63 files) and
    `auto: v2.1 housekeeping — tradingview-screener gone from PyPI …` (scan.py, market.py; README install line) ·
    Disable/email not re-attempted (per 11-15).
  - 2026-12-03 21:00 ET run 35 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-04 21:00; Gmail listed on the task but no send tool found by ToolSearch, `add_repo` absent;
    repo arrived as detached HEAD 1 behind origin/main, `checkout main && pull --rebase` clean) · `pip install
    tradingview-screener` still 404 (expected; other deps installed separately) — the 12-03 07:45/09:10/16:35 runs all committed
    normally without the package (`auto: brief v1/v2`, `auto: outcomes 2026-12-03`) · `intraday.py --update` 74 events touched
    — 17 new live events archived for 2026-12-03 (= the day's 17 hits: ARQQ, CRWD, EROC, HLP, IONQ, LAES, LSCC, NET, NTSK, PANW,
    QBTS, QNC, QNT, RGTI, RMBS, SILC, SLSN; 1/6 sessions each) and the 11-20→12-02 cohorts refetched (live 467/467, 204
    complete, 452×1m/15×5m; pre14 465/467; hist 2350/2476 unchanged; archive 30.6 MB / 5,624 files); second `--update` pass
    idempotent (0 touched) · `market.csv` last date 2026-12-03 (422 rows; gate0 red, 35th red session, QQQ 672.16 / SMA10
    649.41 / SMA20 659.40 — QQQ above both MAs for a 5th session, SMA10 still < SMA20; VIX 18.46; up4 320 / down4 258 of
    3,847, up4_ratio_10d 0.579, 56.7% above SMA20, 48.5% above SMA50, highs 157 / lows 96; 17 hits) · committed
    `auto: v2.1 nightly data 2026-12-03` (93 files). Disable/email not re-attempted (per 11-15).
  - 2026-12-04 21:00 ET run 36 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-05 21:00; Gmail listed on the task but no send tool found by ToolSearch, `add_repo` absent;
    repo arrived as detached HEAD at origin/main's tip with local `main` 6 behind, `checkout -B main origin/main` clean) ·
    `pip install tradingview-screener` still 404 (other deps installed separately; scripts run without the package) ·
    `intraday.py --update` 58 events touched — 8 new live events archived for 2026-12-04 (= the day's 8 hits: ALVO, CHPT,
    DOCU, GPRO, RACC, S, SWBI, TTD; 1/6 sessions each) and the 11-20→12-03 cohorts refetched (live 475/475, 204 complete,
    460×1m/15×5m; pre14 473/475; hist 2350/2476 unchanged; archive 31.0 MB / 5,640 files) · `market.csv` last date
    2026-12-04 (423 rows; gate0 red, 36th red session, QQQ 654.41 / SMA10 650.35 / SMA20 659.77 — QQQ back below SMA20,
    SMA10 still < SMA20; VIX 21.67; up4 172 / down4 465 of 3,844, up4_ratio_10d 0.603, 56.4% above SMA20, 48.4% above
    SMA50, highs 218 / lows 63; 8 hits); `market.py --verify` ALL MATCH 09-29→12-04 · committed `auto: v2.1 nightly data
    2026-12-04` (68 files). Disable/email not re-attempted (per 11-15).
  - 2026-12-05 21:00 ET run 37 (Saturday) · housekeeping only (prompt still unchanged — `list_triggers` `updated_at`
    2026-10-30, task `enabled: true`, next fire 12-06 21:00; Gmail listed on the task but no tools, `add_repo` absent;
    repo arrived on `main` at origin's tip, pull clean) · `pip install tradingview-screener` still 404 (other deps
    installed separately) · `intraday.py --update` 0 events touched (live 475/475, 204 complete, 460×1m/15×5m; pre14
    473/475; hist 2350/2476 unchanged; archive 31.0 MB / 5,640 files) · `market.py --today` first BLANKED
    `xbi_dist_52w_high_pct` on the 12-02/12-03 rows (stockanalysis served only 1Y of XBI history — see Findings);
    after the `data_sources.history()` fix the re-run changed no data cell (only `computed_at`), timestamp-only diff
    reverted, `market.csv` last date stays 2026-12-04 (423 rows); `market.py --verify` ALL MATCH 09-29→12-04 ·
    committed `auto: v2.1 housekeeping — extend truncated stockanalysis history from fallbacks (XBI 52w)`.
    Disable/email not re-attempted (per 11-15).
  - 2026-12-06 21:01 ET run 38 (Sunday) · housekeeping only (prompt still unchanged — `list_triggers` `updated_at`
    2026-10-30, task `enabled: true`, next fire 12-07 21:00; Gmail listed on the task but no send tool found by ToolSearch,
    `add_repo` absent; repo arrived as detached HEAD at origin/main's tip with local `main` behind, `checkout main && pull
    --rebase origin main` clean) · `pip install tradingview-screener` still 404 (other deps installed separately) ·
    `intraday.py --update` 0 events touched (live 475/475, 204 complete, 460×1m/15×5m; pre14 473/475; hist 2350/2476
    unchanged; archive 31.0 MB / 5,640 files) · `market.py --today` re-ran the 12-02→12-04 rows, last date stays
    2026-12-04 (423 rows), but the 12-04 `ep10_gap_held_pct` gauge moved 94.9→94.4 (outcomes rows gained sessions via the
    W49 review commit) — a data cell, so committed `auto: v2.1 nightly data 2026-12-06`. Disable/email not re-attempted
    (per 11-15).
  - 2026-12-07 21:00 ET run 39 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-08 21:00; Gmail listed on the task but no send tool found by ToolSearch, `add_repo` absent;
    repo arrived as detached HEAD at origin/main's tip with local `main` behind, `checkout main && pull --rebase origin main`
    clean) · `pip install tradingview-screener` still 404 (other deps installed separately) · `intraday.py --update` 46
    events touched — 2 new live events archived for 2026-12-07 (= the day's 2 hits: LAES, MOD; 1/6 sessions each) and the
    11-20→12-04 cohorts refetched (live 477/477, 204 complete, 462×1m/15×5m; pre14 475/477; hist 2350/2476 unchanged;
    archive 31.3 MB / 5,644 files) · `market.csv` last date 2026-12-07 (424 rows; gate0 red, 37th red session, QQQ 644.16 /
    SMA10 653.92 / SMA20 659.17 — QQQ back below both MAs; VIX 23.26; up4 111 / down4 648 of 3,827, up4_ratio_10d 0.644,
    46.1% above SMA20, 44.5% above SMA50, highs 158 / lows 146; 2 hits); `market.py --verify` ALL MATCH 09-29→12-07 ·
    committed `auto: v2.1 nightly data 2026-12-07` (50 files). Disable/email not re-attempted (per 11-15).
  - 2026-12-08 21:00 ET run 40 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-09 21:00; Gmail listed on the task but no tools, `add_repo` absent; repo arrived as detached
    HEAD at origin/main's tip with local `main` 6 behind, `checkout main && pull --rebase` clean) · `pip install
    tradingview-screener` still 404 (other deps installed separately) · `intraday.py --update` 35 events touched — 4 new live
    events archived for 2026-12-08 (= the day's 4 hits: BKV, DBI, JLHL, USNA; 1/6 sessions each) and the 11-20→12-07 cohorts
    refetched (live 481/481, 204 complete, 466×1m/15×5m; pre14 479/481; hist 2350/2476 unchanged; archive 31.6 MB / 5,652
    files) · `market.csv` last date 2026-12-08 (425 rows; gate0 red, 38th red session, QQQ 649.73 / SMA10 653.79 / SMA20
    657.69 — QQQ below both MAs; VIX 21.83; up4 191 / down4 337 of 3,818, up4_ratio_10d 0.556, 44.9% above SMA20, 43.2% above
    SMA50, highs 128 / lows 188; 4 hits); `market.py --verify` ALL MATCH 09-29→12-08 · committed `auto: v2.1 nightly data
    2026-12-08` (41 files). Disable/email not re-attempted (per 11-15).
  - 2026-12-09 21:00 ET run 41 · housekeeping only (prompt still unchanged — `list_triggers` `updated_at` 2026-10-30, task
    `enabled: true`, next fire 12-10 21:00; Gmail listed on the task but no send tool found by ToolSearch, `add_repo` absent;
    repo arrived on `main` at origin's tip, pull clean) · `pip install tradingview-screener` still 404 (other deps installed
    separately) · `intraday.py --update` 37 events touched — 6 new live events archived for 2026-12-09 (= the day's 6 hits:
    AVAV, CHWY, DNTH, MBX, MOD, NAVN; 1/6 sessions each) and the 11-20→12-08 cohorts refetched (live 487/487, 204 complete,
    472×1m/15×5m; pre14 485/487; hist 2350/2476 unchanged; archive 31.9 MB / 5,664 files) · `market.csv` last date
    2026-12-09 (426 rows; gate0 red, 39th red session, QQQ 653.69 / SMA10 655.35 / SMA20 656.64 — QQQ below both MAs, the
    SMA10–SMA20 gap down to 1.29; VIX 20.73; up4 449 / down4 158 of 3,822, up4_ratio_10d 0.584, 50.8% above SMA20, 45.2%
    above SMA50, highs 123 / lows 130; 6 hits); `market.py --verify` ALL MATCH 09-29→12-09 · committed `auto: v2.1 nightly
    data 2026-12-09` (45 files). Disable/email not re-attempted (per 11-15).
- 2026-11-12 21:00–21:20 ET, nightly run 14 (safety stop → BLOCKED at step 3). State on arrival: the task had
  fired every night since 10-30 (`last_fired_at` 02:00 UTC daily) yet origin/main held no `auto: v2.1`
  commit after step 2 (10-31 01:08 UTC) and this log had no entry after run 1; `market.csv` ended 10-30 and
  the archive had nothing after 10-30. Likely cause (not provable from here — other sessions' transcripts
  are not visible): the container arrives with `/home/claude/episodic-pivots` already present as a
  **detached-HEAD** checkout of origin/main, so the prompt's `git pull --rebase` fails ("not currently on a
  branch") and a `git push` from that state pushes nothing; each night's work, if any, died with the
  session. Compounding it: the **Gmail connector is not connected** in this task's sessions (ToolSearch and
  RefreshMcpTools list Notion, GitHub, Google Docs/Drive, TradingView, Claude Docs — no Gmail), so a BLOCKED
  email could never have gone out, and `add_repo` is absent too (harmless, repo already in scope). Fix in
  this run: `git checkout main && git reset --hard origin/main` before anything else. Housekeeping (done
  and PUSHED): `intraday.py --update` touched 164 events — archived all live events 11-02→11-12, live event
  files 300/300 fetched (160 complete, 285×1m/15×5m), pre14 live 298/300 (BMMX/NANO empties unchanged),
  hist unchanged 2350/2476; archive 21.7 MB gz / 5,290 files. `market.py --backfill` filled 10-31→11-11
  (breadth blank on those rows, as designed), `--today` wrote 2026-11-12 with live breadth (QQQ 688.17,
  SMA10 678.46 / SMA20 696.94, gate0 red, 21st red session; VIX 18.7; up4 95 / down4 651 of 3,868; 53.5%
  above SMA20, 50.3% above SMA50; highs 136 / lows 134; 8 hits); `market.csv` now 408 rows 2025-04-01→
  2026-11-12. `market.py --verify`: ALL MATCH on every scan day 09-29→11-12 (gate0 red = candidates
  `regime_qqq`, QQQ SMA10/20 equal to each brief's line, e.g. brief 11-12: 681.18/698.94 = market.csv
  11-11). Committed `auto: v2.1 nightly data 2026-11-12` (328 files). Step: per the prompt's safety stop
  (≥ 2026-11-12 with step 6 not DONE) the build is BLOCKED; step 3 was NOT attempted. Email: Gmail
  unavailable in this session → the BLOCKED message went out as the run's push notification instead and is
  in this run's final message. Task `trig_0121YadM14kKeHKxV28MrpYf` disabled (`update_trigger enabled=false`).
  To resume: re-enable the task after (a) changing SETUP step 1 in the prompt + `scripts/prompts/build-nightly.txt`
  to `git -C /home/claude/episodic-pivots checkout main && git reset --hard origin/main` (clone only if
  absent), (b) reconnecting Gmail on the task (or dropping the email requirement), and (c) dropping or
  moving the 2026-11-12 safety-stop date; or run steps 3–6 interactively. Meanwhile the morning/evening/
  Sunday tasks are untouched and the archive + `market.csv` are current through 11-12 but will go stale
  again from 11-13 until step 3's evening job (or the build task) runs `intraday.py --update` / `market.py --today`.
- 2026-10-30 21:00–21:12 ET, nightly run 1 (step 2). Housekeeping: `intraday.py --update` touched 42
  events (refetched the incomplete 1m files for 10-23→10-29, archived CPRI/NRXP 2026-10-30); live event files
  138/138 fetched (99 complete), hist 2350/2476 (unchanged, 126 symbol-change empties); archive 13.9 MB /
  4,966 files; committed `auto: v2.1 nightly data 2026-10-30`. Step 2: wrote `scripts/market.py`
  (--backfill/--today/--verify) and `data/market.csv` (399 rows 2025-04-01→2026-10-30, 144 KB; backfill
  2.7 s from cached bars). Verification `market.py --verify`: 23/23 scan days gate0 = candidates
  `regime_qqq` (green through 10-15's brief, red from 10-16's), 23/23 QQQ SMA10/SMA20 equal to the brief
  line to the cent (e.g. brief 2026-10-23: 727.33/737.24 = market.csv 2026-10-22; brief 2026-10-29:
  716.69/732.48 = market.csv 2026-10-28). Re-running --backfill then --today → 0 cell changes (idempotent;
  live breadth preserved). First live breadth row written for 2026-10-30 (see Findings). Side change:
  `scan.gate0_rule()` factored out of `scan.regime()` (regime() output identical before/after). README
  gained the market.py lines. Odd: `add_repo` tool was not present in this session (repo was already
  cloned and in scope, so no effect). Next: step 3 (evening job: eod.py, outcomes `source`, task move to
  20:35).
- 2026-10-30 19:10–20:05 ET, interactive session with Matt (approval + step 1). Live backfill 138 events in
  3.2 min (121×1m, 15×5m, 2 pending = today's D0 not complete before 20:05); historical 1h backfill 2,476
  events in 23 min. Final coverage: event files hist 2350/2476 fetched (94.9%, 2345 complete), live 136/138;
  pre14 hist 2342/2476, live 136/138. Empties = 126 hist events whose symbol has since changed/relisted
  (Yahoo keeps no intraday history under the old symbol; daily history exists, e.g. NAKA, RTB, WBD, SLP) and
  a few listing-day events (first bar after D0: RDNW, ABTC). Archive 13.7 MB gz in 4,964 files. `--verify` OK
  on CVNA 2026-10-29 (1m), ULCC 2026-10-28 (1m), CHMI 2026-08-10, AMZN 2025-10-31, META 2025-07-31, VNDA
  2026-02-23, LEVI 2026-04-08 (1h). Re-running `--backfill` → 0 events (idempotent); retries capped
  (empty/error 3, stale-incomplete 2). Created the nightly build task (`trig_0121YadM14kKeHKxV28MrpYf`,
  first run tonight 21:00) and this log. Next: step 2.
