# Price Data Architecture & Playbook

How MarketDak sources, stores, adjusts, and serves stock prices — and the plan
for fully solving the remaining price issues. Read this before touching anything
under `app/data/` or `app/db/`.

---

## 1. Principles (why it's built this way)

1. **No daily token.** The whole point of leaving Zerodha Kite was to kill the
   midnight-IST token refresh that breaks any cron. Every source here is public.
2. **End-of-day, not live.** Prices are the day's official close from bhavcopy.
   Correct for a cron-driven / report product; removes "market must be open".
3. **Bulk over per-symbol.** One bhavcopy file covers all ~2,400 stocks. Per-symbol
   calls (BSE) are made *only* for the handful with a corporate action.
4. **Store both prices; never lose the raw.** Every bar keeps the point-in-time
   price AND the corp-action-adjusted price. Adjustment is materialized at ingest,
   not computed at read time (no per-action math, no read-time surprises).
5. **Two reliable hosts only.** `nsearchives.nseindia.com` (bhavcopy) and
   `api.bseindia.com` (adjustment). The bot-protected `www.nseindia.com` is used
   only for the corp-actions feed and holiday list — both non-critical (see §7).

---

## 2. Data sources

| Data | Host | Endpoint / file | Reliability |
|---|---|---|---|
| Equity OHLCV (EOD) | `nsearchives.nseindia.com` | `content/cm/BhavCopy_NSE_CM_0_0_0_{YYYYMMDD}_F_0000.csv.zip` | High |
| F&O open interest | `nsearchives.nseindia.com` | `content/fo/BhavCopy_NSE_FO_0_0_0_{YYYYMMDD}_F_0000.csv.zip` | High |
| Adjusted close (→ factor) | `api.bseindia.com` | `StockReachGraph` (per scrip code) | Medium — returned 403 to every request in Dec 2026 |
| BSE scrip master (symbol→code) | `api.bseindia.com` | `ListofScripData` | High, cached monthly |
| Corp-action ex-dates | `www.nseindia.com` | `api/corporates-corporateActions` | Medium (bot-protected) |
| Trading holidays | `www.nseindia.com` | `api/holiday-master?type=trading` (CM segment) | Medium, cached annually |
| Fundamentals / 52w | Screener / yfinance / Tickertape | (unchanged, best-effort) | Medium |

Code: `app/data/bhavcopy.py`, `app/data/bse.py`, `app/data/corp_actions.py`,
`app/data/holidays.py`.

---

## 3. Schema (the source of truth)

`app/db/models.py`.

**`daily_bars`** — one row per symbol per session.
- `open, high, low, close, volume` — **point-in-time** (raw, as traded).
- `open_adj, high_adj, low_adj, close_adj` — **corp-action adjusted** (materialized).
- `adj_factor` — the driver; `*_adj = raw * adj_factor`. `1.0` = no action after
  this bar. Always populated (defaults to raw at insert).
- Unique `(symbol, date)`; indexed `(symbol, date)`.
- **Invariant:** every row has both prices. Reads never compute a factor.

**`corp_actions`** — one row per (symbol, ex-date, action_type).
- `factor` (price multiplier, ≤1), `subject`, `source` (`nse` | `gap` | `bse`).
- Unique `(symbol, ex_date, action_type)`; dedup guard `has_action_on(symbol, ex_date)`
  stops a gap-detected row duplicating a feed row.

**`trading_holidays`** — `holiday_date` PK, from NSE holiday-master. Drives
`next_trading_day()`.

---

## 4. Pipeline

### Backfill (one-time, `backfill_bhavcopy.py`)
```
download ~250 daily bhavcopies → daily_bars (raw)
  → refresh_holidays()
  → ingest_corp_actions(window)          # NSE feed
  → detect_gap_actions(full history)     # BSE-confirmed gaps the feed missed
  → resolve_pending_factors()            # gap-inference fallback factors
  → materialize_adjustments()            # write *_adj + adj_factor
```

### Daily evening (`ingest_latest()`, 20:00 IST)
Runs **in-process** via `app/scheduler.py` (a task in the FastAPI lifespan — one
Railway service, no separate cron). Also runnable standalone: `python ingest_bhavcopy.py`.
```
refresh_holidays()
  → fill sessions missed in the last year, then append latest bhavcopy (raw)
  → warm F&O cache
  → next_td = next_trading_day(today)
  → ingest_corp_actions(today-10d .. next_td)   # further back if sessions were missed
  → detect_gap_actions(on_date=today)           # full history after a catch-up
  → resolve_pending_factors(next_td)
  → materialize_adjustments(next_td)            # pre-apply tomorrow's ex-dates
```
Result: **at start of the next day, adjusted prices already reflect that day's
ex-dates.**

---

## 5. Corporate-action adjustment (the core logic)

`app/data/ingest.py`. Two independent facts per action:

**A. Detection — "is there an action, and on what date?"**
- Primary: NSE corp-actions feed (`ingest_corp_actions`) → ex-dates.
- Backup: bhavcopy-gap detection (`detect_gap_actions`) — a >40% overnight gap with
  no feed record. Confirmed via BSE: if BSE's adjusted close did NOT gap the same
  way (`_bse_factor` materially < 1), it's a real action → added `source='gap'`.
  If BSE gapped too, it was a genuine crash → ignored. BSE-unconfirmed gaps are
  never adjusted (a crash must not be mistaken for a split).

**B. Factor — "by how much?"** (`materialize_adjustments`, per ex-date)
```
factor(ex_date) = (BSE_adj/raw)[prior] / (BSE_adj/raw)[ex]     # exact, from BSE
   fallback → parsed NSE ratio (splits/bonuses)
   fallback → bhavcopy gap  ex_open/prior_close  (resolve_pending_factors)
```
A bar's `adj_factor` = product of `factor(d)` for every ex-date `d > bar.date`.
**Computed per DATE, so two actions on one day apply once** (this fixed a real
per-action compounding bug — do not reintroduce per-action factor multiplication).

**Reads** (`app/data/market.py`):
- `get_quote` → raw `close` (point-in-time). change% compares prior close put on the
  latest basis via `adj_factor`.
- `get_ohlc_history` → `*_adj` columns (adjusted) → feeds `compute_technicals`.

---

## 6. Known price issues & debugging playbook

When a price looks wrong, work down this list.

| Symptom | Likely cause | Check / fix |
|---|---|---|
| Ticker "not found" | SME/illiquid not in report universe, or wrong symbol | `SELECT * FROM daily_bars WHERE symbol=?` — empty = not an NSE-EQ series |
| Fake ~90% cliff in technicals | Corp action not adjusted | `SELECT * FROM corp_actions WHERE symbol=?` — missing → feed & gap both missed it (see §7) |
| Adjusted ≠ expected by a few % | Cross-exchange noise (BSE close ≠ NSE close) | Expected ≤0.4%; clean splits still round to 0.1. Not a bug |
| Whole series off by constant | `adj_factor` wrong / double-applied | `SELECT date, close, close_adj, adj_factor FROM daily_bars WHERE symbol=? ORDER BY date` — factor should be era-constant, flip only at ex-dates |
| Stale prices | Scheduler didn't run | `GET /health` → `data_ok`; `latest_bar_date()`; check the app logs |
| Wrong company's adjustment | BSE ticker collision (mapping by `scrip_id`) | `resolve_code(symbol)` → verify BSE code is the right company (see §8, ISIN) |
| Multi-action still jumpy | Second unrecorded event (demerger/rights) | The 3 residual SME cases; needs the §8 plan |

**Current residual (as of last backfill): 33/123 window gaps unhealed** — 35→33 are
**genuine SME moves** (BSE confirms not corp actions — correctly untouched) plus a
few multi-action SME edge cases outside the report universe. Liquid stocks are fully
covered (VEDL was caught by gap detection).

---

## 7. Failure modes & graceful degradation

- **NSE corp-actions feed 403s** → detection falls back to bhavcopy-gap + BSE. Feed
  is an enhancer, not a hard dependency.
- **NSE holiday API 403s** → cached `trading_holidays` still answers; with an empty
  table, `next_trading_day` degrades to weekends-only (misses holidays, rare).
- **BSE unavailable for a symbol** → factor falls back to parsed NSE ratio, then gap
  inference. Bars stay raw (no adjustment) rather than wrong.
- **bhavcopy missing for a date** (holiday) → walk-back finds the prior session.
- Nothing here mutates raw prices, so any adjustment error is non-destructive and
  fixed by re-running `materialize_adjustments`.

---

## 8. The plan — to fully solve price issues

Prioritized. Each is independent.

1. **ISIN-keyed BSE mapping (correctness).** Today `resolve_code()` maps by ticker
   (`scrip_id`), which can collide across companies. Bhavcopy carries ISIN; store it
   on `daily_bars`/`corp_actions` and prefer ISIN in `resolve_code`. Removes the
   ticker-collision failure mode. **~1 hr. Highest correctness value.**

2. **Feed-independent detection (resilience).** Gap-detection currently only runs on
   symbols already flagged, and detection still leans on the NSE feed. Make the daily
   gap scan authoritative: every session, flag all corp-action-sized gaps, BSE-confirm,
   and add — so the NSE corp-actions feed (bot-protected host) becomes fully optional.
   **~2 hr.**

3. **Rights via TERP (accuracy).** Rights are currently gap/BSE-inferred. Parse the
   rights ratio + issue price from the subject (`"Rights 19:41 @ Premium Rs 89"`) and
   compute the theoretical ex-rights price precisely. **~2 hr.**

4. **Dividend-adjustment decision (policy).** We adjust for splits/bonuses/rights, not
   ordinary dividends (BSE's series folds dividends in — ~<3% for payers). Decide
   whether total-return adjustment is wanted for technicals; document either way.

5. **Monitoring & alerts (ops).** After each ingest, log/alert: symbols with a gap and
   no confirmed factor; `adj_factor` that changed vs yesterday; count of fallback vs
   BSE. Surfaces silent adjustment failures. **~1 hr.**

6. ~~**Tests (regression).**~~ **DONE** — `tests/` (offline, BSE mocked):
   split heal, multi-action applied once (compounding-bug regression), genuine crash
   not adjusted, no-action passthrough, raw-vs-adjusted reads, subject parser,
   next-trading-day, gap-detection confirm/reject/dedup.
   Run: `pip install -r requirements-dev.txt && python -m pytest`.

7. **Postgres migration for prod (deploy).** The Railway cron needs a shared DB —
   move off SQLite (see SETUP.md). Blocks correct production operation of the cron.

Regression tests (#6) are DONE. Do #7 (Postgres deploy) and #1 (ISIN mapping) next —
deployability and correctness. #2 buys full detection resilience; #3–#5 are refinements.

---

## 9. File map

| File | Responsibility |
|---|---|
| `app/data/bhavcopy.py` | Download + parse NSE UDiFF (equity + F&O) |
| `app/data/bse.py` | BSE scrip master + adjusted-close fetch |
| `app/data/corp_actions.py` | NSE corp-actions feed + subject→factor parser |
| `app/data/holidays.py` | NSE holiday calendar + next_trading_day |
| `app/data/ingest.py` | Orchestration: ingest, gap-detect, resolve, materialize |
| `app/data/market.py` | Reads: get_quote (raw), get_ohlc_history (adjusted) |
| `app/data/fo.py` | F&O snapshot (PCR / max-pain / OI) from F&O bhavcopy |
| `app/db/models.py` | `daily_bars`, `corp_actions`, `trading_holidays` schema |
| `app/db/repository.py` | All DB queries |
| `backfill_bhavcopy.py` / `ingest_bhavcopy.py` | CLI entry points |
