"""
Market data accessors — served from the local daily_bars table (bhavcopy-sourced).

Replaces the Kite Connect quote/history calls. Everything here is end-of-day.

Each bar stores point-in-time (raw) OHLCV plus a materialized `adj_factor`
(= BSE_adj / raw, written at ingest). So:
  • get_quote      → raw prices (what it actually traded at)
  • get_ohlc_history → adjusted prices (raw × adj_factor) — a continuous series
    for technicals, with corporate actions already folded in. No per-action math.
"""

import logging

from app.db import ensure_db, get_recent_bars, get_session

logger = logging.getLogger(__name__)


async def get_quote(ticker: str) -> dict:
    """
    EOD snapshot for `ticker` at **point-in-time** (raw) prices — the latest
    session's actual traded values. change_percent compares against the prior
    close put on the same basis via adj_factor, so an ex-date shows the true move
    rather than a raw split gap.

    Shape matches the old Kite get_quote. Fields bhavcopy doesn't carry
    (intraday average, circuit limits, 52-week range, equity OI) are None/0 —
    the pipeline backfills the 52-week range from fundamentals.
    """
    ticker = ticker.strip().upper()
    await ensure_db()
    async with get_session() as session:
        bars = await get_recent_bars(session, ticker, limit=2)

    if not bars:
        raise ValueError(
            f"No price data for '{ticker}' in daily_bars. "
            f"Run backfill_bhavcopy.py, or the symbol is not an NSE equity."
        )

    latest = bars[-1]
    last_price = latest["close"]                       # raw / point-in-time
    latest_f = latest["adj_factor"] or 1.0
    if len(bars) >= 2:
        prev = bars[-2]
        # put the prior close on the latest bar's basis
        prev_close = round(prev["close"] * (prev["adj_factor"] / latest_f), 2)
    else:
        prev_close = latest["open"]
    change_pct = ((last_price - prev_close) / prev_close * 100) if prev_close else 0.0

    return {
        "ticker":         ticker,
        "last_price":     last_price,
        "open":           latest["open"],
        "high":           latest["high"],
        "low":            latest["low"],
        "prev_close":     prev_close,
        "volume":         latest["volume"],
        "average_price":  None,
        "oi":             0,
        "upper_circuit":  None,
        "lower_circuit":  None,
        "week_high_52":   None,
        "week_low_52":    None,
        "change_percent": round(change_pct, 2),
        "net_change":     round(last_price - prev_close, 2),
        "as_of":          latest["date"],
    }


async def get_ohlc_history(ticker: str, sessions: int = 250) -> list[dict]:
    """
    Up to `sessions` most-recent daily bars for `ticker`, oldest → newest,
    **corp-action adjusted** (raw × adj_factor) so the series is continuous for
    technicals. Each dict: {date, open, high, low, close, volume}.
    """
    ticker = ticker.strip().upper()
    await ensure_db()
    async with get_session() as session:
        bars = await get_recent_bars(session, ticker, limit=sessions)
    return [
        {
            "date":   b["date"],
            "open":   b["open_adj"],
            "high":   b["high_adj"],
            "low":    b["low_adj"],
            "close":  b["close_adj"],
            "volume": b["volume"],
        }
        for b in bars
    ]
