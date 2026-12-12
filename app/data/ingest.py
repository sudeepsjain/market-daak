"""
Bhavcopy → daily_bars ingest, plus corporate-action adjustment.

Two entry points used by the CLI scripts:
  • backfill(sessions)  — one-time seed of the last N trading sessions.
  • ingest_latest()     — daily evening append of the most recent session (cron).

The evening flow, in order: append raw bhavcopy → refresh the NSE holiday calendar
→ pull corp actions through the *next trading day* → detect any bhavcopy gap the
feed missed (BSE-confirmed) → resolve fallback factors → materialize adjusted OHLC
up to the next trading day. So at start-of-day the adjusted prices already reflect
tomorrow's ex-dates. Idempotent at day granularity — re-running is safe.

Each bar carries both point-in-time (raw) and corp-action-adjusted OHLC. get_quote
reads raw; get_ohlc_history (technicals) reads adjusted.
"""

import asyncio
import logging
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import select, update

from app.data.bhavcopy import _client, get_equity_bhavcopy, get_fo_bhavcopy, latest_equity_bhavcopy
from app.data.bse import get_adjusted_closes, nearest
from app.data.corp_actions import fetch_corp_actions
from app.db import (
    ensure_db, get_holiday_dates, get_session, get_session_dates, get_symbol_bars_raw, has_action_on, has_bars_for_date,
    insert_bars, set_adjusted_prices, upsert_corp_actions,
)
from app.db.models import CorpAction, DailyBar

logger = logging.getLogger(__name__)

# A corp-action adjustment factor is always ≤ 1 (splits/bonuses/rights dilute the
# historical price). Allow a hair over 1 for tiny actions swamped by an up-day.
_FACTOR_MAX = 1.05

# How far back the nightly ingest looks for sessions it missed. Reports read ~250
# sessions, so a hole older than a year no longer affects them.
_CATCH_UP_DAYS = 365


async def ingest_corp_actions(from_date: date, to_date: date) -> int:
    """Fetch split/bonus/rights corp actions in the range and store new ones."""
    await ensure_db()
    actions = await asyncio.to_thread(fetch_corp_actions, from_date, to_date)
    async with get_session() as session:
        n = await upsert_corp_actions(session, actions)
    logger.info("Corp actions: %d new stored (of %d fetched)", n, len(actions))
    return n


def _bse_factor(raw_close: dict, bse: dict, ex_date: date, prior: date | None) -> float | None:
    """
    Exact factor from BSE adjusted close vs our raw bhavcopy close:

        factor = (bse[prior] / raw[prior]) / (bse[ex] / raw[ex])

    Both cum ratios come straight from the exchange, so this isolates the single
    action even when others exist. Returns None if BSE lacks either date.
    """
    if prior is None:
        return None
    raw_ex, raw_prior = raw_close.get(ex_date), raw_close.get(prior)
    if not raw_ex or not raw_prior:
        return None
    bse_ex = bse.get(ex_date) or nearest(bse, ex_date, forward=True)
    bse_prior = bse.get(prior) or nearest(bse, prior, forward=False)
    if not bse_ex or not bse_prior:
        return None
    f = (bse_prior / raw_prior) / (bse_ex / raw_ex)
    return round(f, 6) if 0 < f <= _FACTOR_MAX else None


def _gap_factor(items: list, a, raw_open: dict, raw_close: dict, prior: date | None) -> float | None:
    """Fallback: infer factor from the bhavcopy ex-date gap, isolating same-date known factors."""
    if prior is None:
        return None
    ref = raw_open.get(a.ex_date) or raw_close.get(a.ex_date)
    pc = raw_close.get(prior)
    if not ref or not pc or pc <= 0:
        return None
    known = 1.0
    for o in items:
        if o.id != a.id and o.factor is not None and o.ex_date == a.ex_date:
            known *= o.factor
    residual = (ref / pc) / known
    if not (0 < residual <= _FACTOR_MAX):
        return None
    unknown_same = sum(1 for o in items if o.factor is None and o.ex_date == a.ex_date)
    return round(residual ** (1 / max(unknown_same, 1)), 6)


async def resolve_pending_factors(upto: date | None = None) -> tuple[int, int]:
    """
    Fill corp_actions.factor for actions the NSE subject didn't yield (rights,
    demergers) by inferring from the bhavcopy ex-date gap. This is the *fallback*
    record used only when BSE can't serve a symbol during materialization — BSE
    provides the exact factor otherwise. Returns (resolved, skipped).
    """
    await ensure_db()
    upto = upto or date.today()
    async with get_session() as session:
        acts = (await session.execute(
            select(CorpAction).where(CorpAction.ex_date <= upto)
        )).scalars().all()

    by_symbol: dict[str, list] = defaultdict(list)
    for a in acts:
        by_symbol[a.symbol].append(a)

    resolved = skipped = 0
    for sym, items in by_symbol.items():
        if all(a.factor is not None for a in items):
            continue
        async with get_session() as session:
            rows = (await session.execute(
                select(DailyBar.date, DailyBar.open, DailyBar.close)
                .where(DailyBar.symbol == sym)
            )).all()
        raw_open = {d: o for d, o, c in rows}
        raw_close = {d: c for d, o, c in rows}
        bar_dates = sorted(raw_close)

        for a in items:
            if a.factor is not None:
                continue
            prior = max((d for d in bar_dates if d < a.ex_date), default=None)
            f = _gap_factor(items, a, raw_open, raw_close, prior)
            if f is None:
                skipped += 1
                continue
            async with get_session() as session:
                await session.execute(
                    update(CorpAction).where(CorpAction.id == a.id).values(factor=f)
                )
                await session.commit()
            a.factor = f
            resolved += 1

    if resolved or skipped:
        logger.info("Factor resolution (gap fallback): %d inferred, %d skipped", resolved, skipped)
    return resolved, skipped


async def materialize_adjustments(upto: date | None = None) -> tuple[int, int]:
    """
    Materialize each bar's adjusted OHLC (open_adj/high_adj/low_adj/close_adj) and
    adj_factor, so reads are plain column selects with no per-action compounding.

    For each symbol with a corp action, the factor for each ex-date is BSE's exact
    boundary ratio `(BSE_adj/raw)[prior] / (BSE_adj/raw)[ex]` (one call per symbol,
    api.bseindia.com). A bar's factor is the product of the date-factors for ex-dates
    *after* it — computed per DATE, so multiple actions on one day apply once, not
    compounded. `upto` may be a *future* trading day: actions with ex_date ≤ upto are
    pre-applied so start-of-day prices are already adjusted. Falls back to the
    corp_actions cumulative when BSE can't serve a date. Returns (via_bse, via_fallback).
    """
    await ensure_db()
    upto = upto or date.today()
    async with get_session() as session:
        acts = (await session.execute(
            select(CorpAction).where(CorpAction.ex_date <= upto)
        )).scalars().all()

    by_symbol: dict[str, list] = defaultdict(list)
    for a in acts:
        by_symbol[a.symbol].append(a)

    via_bse = via_fallback = 0
    for sym, items in by_symbol.items():
        async with get_session() as session:
            bars = await get_symbol_bars_raw(session, sym)  # id,date,open,high,low,close
        if not bars:
            continue
        bar_dates = [b["date"] for b in bars]
        raw_close = {b["date"]: b["close"] for b in bars}
        ex_dates = sorted({a.ex_date for a in items})

        bse = await asyncio.to_thread(
            get_adjusted_closes, sym, None,
            min(ex_dates) - timedelta(days=12), max(ex_dates) + timedelta(days=8),
        )

        used_bse = False
        date_factor: dict[date, float] = {}
        for d in ex_dates:
            prior = max((x for x in bar_dates if x < d), default=None)
            f = _bse_factor(raw_close, bse, d, prior)
            if f is not None:
                used_bse = True
            else:
                fs = [a.factor for a in items if a.ex_date == d and a.factor is not None]
                f = round(_product(fs), 6) if fs else 1.0
            date_factor[d] = f

        updates = {}
        for b in bars:
            cum = 1.0
            for d in ex_dates:
                if b["date"] < d:
                    cum *= date_factor[d]
            cum = round(cum, 6)
            updates[b["id"]] = {
                "adj_factor": cum,
                "open_adj":   None if b["open"]  is None else round(b["open"]  * cum, 2),
                "high_adj":   None if b["high"]  is None else round(b["high"]  * cum, 2),
                "low_adj":    None if b["low"]   is None else round(b["low"]   * cum, 2),
                "close_adj":  None if b["close"] is None else round(b["close"] * cum, 2),
            }

        async with get_session() as session:
            await set_adjusted_prices(session, updates)
        via_bse += used_bse
        via_fallback += (not used_bse)

    logger.info(
        "Materialized adjusted OHLC: %d symbols via BSE, %d via corp_actions fallback",
        via_bse, via_fallback,
    )
    return via_bse, via_fallback


async def detect_gap_actions(on_date: date | None = None, upto: date | None = None) -> int:
    """
    Bhavcopy-gap detection — catch corp actions the NSE feed missed.

    Scans daily_bars for corp-action-sized overnight gaps (close/prev outside
    0.6–1.6×) with no corp_actions record, then confirms each via BSE: if BSE's
    adjusted close did NOT gap the same way (factor materially < 1), it's a real
    action → insert as corp_actions(source='gap'); if BSE gapped too, it was a
    genuine move → ignore. BSE-unconfirmed candidates are never adjusted (a crash
    must not be mistaken for a split). `on_date` limits to gaps landing that day
    (daily cron); omit it to scan the whole history (backfill).
    Returns the number of confirmed actions added.
    """
    await ensure_db()
    upto = upto or date.today()
    async with get_session() as session:
        rows = (await session.execute(
            select(DailyBar.symbol, DailyBar.date, DailyBar.close)
            .where(DailyBar.date <= upto).order_by(DailyBar.symbol, DailyBar.date)
        )).all()

    by_symbol: dict[str, list] = defaultdict(list)
    for sym, d, c in rows:
        by_symbol[sym].append((d, c))

    candidates: list[tuple] = []  # (symbol, ex_date, prior_date, prior_close, close)
    for sym, seq in by_symbol.items():
        for i in range(1, len(seq)):
            (pd_, pc), (d, c) = seq[i - 1], seq[i]
            if on_date is not None and d != on_date:
                continue
            if pc and c and pc > 0 and (c / pc < 0.6 or c / pc > 1.6):
                candidates.append((sym, d, pd_, pc, c))

    checked = added = 0
    for sym, exd, prior, pc, c in candidates:
        async with get_session() as session:
            if await has_action_on(session, sym, exd):
                continue  # already recorded (dedup) — feed or a prior gap run
        checked += 1
        bse = await asyncio.to_thread(
            get_adjusted_closes, sym, None, exd - timedelta(days=10), exd + timedelta(days=6),
        )
        f = _bse_factor({exd: c, prior: pc}, bse, exd, prior)
        if f is None or f > 0.95:
            continue  # BSE couldn't confirm, or it gapped too (genuine move)
        async with get_session() as session:
            await upsert_corp_actions(session, [{
                "symbol": sym, "ex_date": exd, "action_type": "gap",
                "factor": f, "subject": "bhavcopy gap, BSE-confirmed", "source": "gap",
            }])
        added += 1

    if checked:
        logger.info("Gap detection: %d candidates checked, %d confirmed via BSE", checked, added)
    return added


def _product(xs: list[float]) -> float:
    p = 1.0
    for x in xs:
        p *= x
    return p


def _bars_from_df(df: pd.DataFrame, trade_date: date) -> list[dict]:
    """Convert a normalized equity bhavcopy frame into daily_bars insert dicts."""
    bars: list[dict] = []
    for row in df.itertuples(index=False):
        close = row.close
        if pd.isna(close):
            continue
        o = None if pd.isna(row.open) else float(row.open)
        h = None if pd.isna(row.high) else float(row.high)
        l = None if pd.isna(row.low)  else float(row.low)
        c = float(close)
        # adj columns start equal to raw (adj_factor 1.0); materialize_adjustments
        # overrides them for symbols with a corp action, so every bar always carries
        # both a point-in-time and an adjusted price.
        bars.append({
            "symbol": row.symbol, "date": trade_date,
            "open": o, "high": h, "low": l, "close": c,
            "volume": 0 if pd.isna(row.volume) else int(row.volume),
            "open_adj": o, "high_adj": h, "low_adj": l, "close_adj": c,
            "adj_factor": 1.0,
        })
    return bars


async def ingest_date(trade_date: date, df: pd.DataFrame) -> int:
    """Insert one session's bars unless that date is already stored. Returns rows added."""
    await ensure_db()
    async with get_session() as session:
        if await has_bars_for_date(session, trade_date):
            logger.info("daily_bars already has %s — skipping", trade_date)
            return 0
        bars = _bars_from_df(df, trade_date)
        n = await insert_bars(session, bars)
    logger.info("Ingested %d bars for %s", n, trade_date)
    return n


async def _missing_sessions(trade_date: date) -> list[date]:
    """
    Trading days before `trade_date` with no stored bars, oldest first.

    Looks between the earliest stored session (within _CATCH_UP_DAYS) and
    `trade_date`, so it heals holes left by downtime even if a newer session was
    stored since. Empty when the table is empty — seeding is backfill()'s job.
    """
    from app.data.holidays import is_trading_day

    async with get_session() as session:
        stored = await get_session_dates(session, trade_date - timedelta(days=_CATCH_UP_DAYS))
        holidays = await get_holiday_dates(session)
    if not stored:
        return []
    first = min(stored)
    days = (first + timedelta(days=i) for i in range((trade_date - first).days))
    return [d for d in days if d not in stored and is_trading_day(d, holidays)]


async def ingest_latest() -> int:
    """
    Evening cron: append the latest bhavcopy, then bring corp-action adjustments up
    to date INCLUDING the next trading day — so at start-of-day the adjusted prices
    already reflect tomorrow's ex-dates.

    Steps: holiday calendar → bhavcopy (plus any sessions missed while the service
    was down) → F&O cache → corp actions (through the next trading day) →
    bhavcopy-gap detection on the new sessions → factor resolution →
    materialize adjusted OHLC up to the next trading day.
    """
    from app.data.holidays import next_trading_day_async, refresh_holidays

    # Downloads are blocking; keep them off the event loop the web service runs on.
    result = await asyncio.to_thread(latest_equity_bhavcopy)
    if result is None:
        logger.warning("No recent equity bhavcopy to ingest")
        return 0
    trade_date, df = result

    await refresh_holidays()
    n = 0
    filled: list[date] = []
    for d in await _missing_sessions(trade_date):
        missed = await asyncio.to_thread(get_equity_bhavcopy, d)
        if missed is None or missed.empty:
            continue  # a holiday we don't know about, or a failed download (retried next run)
        n += await ingest_date(d, missed)
        filled.append(d)
    if filled:
        logger.info("Caught up %d missed sessions (%s → %s)", len(filled), filled[0], filled[-1])
    n += await ingest_date(trade_date, df)
    await asyncio.to_thread(get_fo_bhavcopy, trade_date)  # warm F&O cache for report-time snapshots

    next_td = await next_trading_day_async(trade_date)

    # Corp actions across recent history AND up to the next trading day (ex-dates
    # are announced ahead), so tomorrow's action is known tonight.
    # Reach further back when sessions were missed: their ex-dates were missed too.
    since = min([trade_date - timedelta(days=10), *filled])
    await ingest_corp_actions(since, next_td)
    # Catch any action the feed missed, confirmed via BSE: today's session normally,
    # the whole history after a catch-up.
    await detect_gap_actions(on_date=None if filled else trade_date, upto=trade_date)
    # Resolve fallback factors, then materialize adjusted OHLC through next_td
    # (future ex-dates pre-applied from the parsed ratio).
    await resolve_pending_factors(next_td)
    await materialize_adjustments(next_td)
    return n


async def backfill(sessions: int = 250, upto: date | None = None) -> int:
    """
    Seed daily_bars with the last `sessions` trading sessions.

    Walks calendar days back from `upto` (default today), downloading each
    available equity bhavcopy, until `sessions` sessions with data are ingested
    or we exhaust ~2× that many calendar days (holiday headroom).
    """
    await ensure_db()
    upto = upto or date.today()
    client = _client()
    ingested_sessions = 0
    total_rows = 0
    earliest = upto
    max_calendar_days = sessions * 2 + 30
    try:
        for i in range(max_calendar_days):
            if ingested_sessions >= sessions:
                break
            d = upto - timedelta(days=i)
            df = get_equity_bhavcopy(d, client=client)
            if df is None or df.empty:
                continue
            n = await ingest_date(d, df)
            ingested_sessions += 1
            total_rows += n
            earliest = d
            logger.info("Backfill progress: %d/%d sessions", ingested_sessions, sessions)
    finally:
        client.close()
    logger.info("Backfill complete: %d sessions, %d rows", ingested_sessions, total_rows)

    # Seed the holiday calendar, corp actions across the window, gap-detect any the
    # feed missed (full-history scan), resolve fallback factors, then materialize
    # adjusted OHLC across all affected symbols.
    from app.data.holidays import refresh_holidays
    await refresh_holidays()
    await ingest_corp_actions(earliest, upto)
    await detect_gap_actions(upto=upto)
    await resolve_pending_factors(upto)
    await materialize_adjustments(upto)
    return total_rows
