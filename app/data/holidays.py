"""
NSE trading-holiday calendar.

Used to compute the *next trading day* so the evening ingest can look ahead to
tomorrow's ex-dates and pre-adjust prices — i.e. at the start of the ex-date the
adjusted history is already correct.

Holidays are fetched from NSE's holiday-master (Capital Market segment) and cached
in `trading_holidays`. The list is annual, so one successful fetch persists; if a
later fetch 403s, the cached table still answers. With no holidays known, the
calendar degrades gracefully to weekends-only.
"""

import asyncio
import logging
from datetime import date, datetime, timedelta

from app.data.bhavcopy import _client
from app.db import ensure_db, get_holiday_dates, get_session, upsert_holidays

logger = logging.getLogger(__name__)

_NSE_HOLIDAY_URL = "https://www.nseindia.com/api/holiday-master?type=trading"


def fetch_holidays() -> list[dict]:
    """Fetch NSE Capital Market trading holidays. Returns [] on any failure."""
    try:
        client = _client()
        try:
            resp = client.get(_NSE_HOLIDAY_URL)
        finally:
            client.close()
        if resp.status_code != 200:
            logger.warning("NSE holiday fetch → HTTP %s", resp.status_code)
            return []
        data = resp.json()
    except Exception as exc:
        logger.warning("NSE holiday fetch failed: %s", exc)
        return []

    segment = data.get("CM") or []  # CM = Capital Market (equities)
    out: list[dict] = []
    for h in segment:
        try:
            d = datetime.strptime(h["tradingDate"], "%d-%b-%Y").date()
        except (KeyError, ValueError):
            continue
        out.append({
            "holiday_date": d,
            "description":  (h.get("description") or "")[:128],
            "exchange":     "NSE",
        })
    return out


async def refresh_holidays() -> int:
    """Fetch and store any new trading holidays. Returns the count added."""
    await ensure_db()
    holidays = await asyncio.to_thread(fetch_holidays)
    async with get_session() as session:
        n = await upsert_holidays(session, holidays)
    if n:
        logger.info("Trading holidays: %d new stored", n)
    return n


def is_trading_day(d: date, holidays: set) -> bool:
    """Weekday and not a stored holiday."""
    return d.weekday() < 5 and d not in holidays


def next_trading_day(d: date, holidays: set) -> date:
    """First trading day strictly after `d`."""
    nxt = d + timedelta(days=1)
    while not is_trading_day(nxt, holidays):
        nxt += timedelta(days=1)
    return nxt


async def next_trading_day_async(d: date) -> date:
    """DB-backed next_trading_day using the cached holiday calendar."""
    await ensure_db()
    async with get_session() as session:
        holidays = await get_holiday_dates(session)
    return next_trading_day(d, holidays)
