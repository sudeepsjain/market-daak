"""
In-process daily-ingest scheduler.

Runs the evening bhavcopy ingest INSIDE the web service — one Railway service, no
separate cron. A background task started in the FastAPI lifespan sleeps until the
next run time (default 20:00 IST, after NSE publishes the day's bhavcopy), runs
`ingest_latest()`, then repeats every 24h. On startup it also does a catch-up run
if daily_bars is stale (missed run / fresh deploy).

Everything downstream is idempotent — `ingest_latest` skips an already-stored
session and dedups corp actions — so running daily (incl. weekends/holidays, which
no-op) and any accidental double-run are both safe.
"""

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))


def next_run_at(now: datetime, hour: int, minute: int = 0) -> datetime:
    """The next datetime at hour:minute on or after `now` (same day if still ahead)."""
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


async def _run_ingest() -> None:
    from app.data.ingest import ingest_latest
    try:
        n = await ingest_latest()
        logger.info("Scheduled ingest complete — %d new bars", n)
    except Exception as exc:  # never let a bad night kill the loop
        logger.exception("Scheduled ingest failed: %s", exc)


async def _catch_up_if_stale() -> None:
    """Run one ingest now if daily_bars is behind (fresh deploy / missed run)."""
    from app.db import ensure_db, get_session, latest_bar_date
    await ensure_db()
    async with get_session() as session:
        latest = await latest_bar_date(session)
    if latest is None:
        logger.warning("daily_bars is empty — run `python backfill_bhavcopy.py` once to seed history")
        return
    if (date.today() - latest).days >= 1:
        logger.info("daily_bars stale (latest=%s) — running catch-up ingest", latest)
        await _run_ingest()


async def scheduler_loop(hour: int = 20, minute: int = 0) -> None:
    """Catch up if stale, then run ingest every day at hour:minute IST until cancelled."""
    try:
        await _catch_up_if_stale()
        while True:
            now = datetime.now(IST)
            target = next_run_at(now, hour, minute)
            delay = (target - now).total_seconds()
            logger.info("Next scheduled ingest at %s IST (in %.1f h)", target.strftime("%Y-%m-%d %H:%M"), delay / 3600)
            await asyncio.sleep(delay)
            await _run_ingest()
    except asyncio.CancelledError:
        logger.info("Ingest scheduler stopped.")
        raise
