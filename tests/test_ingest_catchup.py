"""Nightly ingest must back-fill sessions missed while the service was down."""

from datetime import date

import pandas as pd
import pytest
from sqlalchemy import select

import app.data.holidays as holidays
from app.data import ingest
from app.db import get_session, upsert_holidays
from app.db.models import DailyBar

FRI, MON, TUE, WED, THU = (date(2026, 1, d) for d in (16, 19, 20, 21, 22))


def _frame(close):
    return pd.DataFrame([{"symbol": "TCS", "open": close, "high": close, "low": close,
                          "close": close, "volume": 10}])


@pytest.fixture
def feed(monkeypatch):
    """Offline NSE/BSE. Records requested dates and the corp-action window."""
    calls = {"bars": [], "actions": None}

    def equity(d, client=None):
        calls["bars"].append(d)
        return _frame(d.day)

    async def no_refresh():
        return 0

    def actions(frm, to):
        calls["actions"] = (frm, to)
        return []

    monkeypatch.setattr(ingest, "latest_equity_bhavcopy", lambda: (THU, _frame(THU.day)))
    monkeypatch.setattr(ingest, "get_equity_bhavcopy", equity)
    monkeypatch.setattr(ingest, "get_fo_bhavcopy", lambda d, client=None: None)
    monkeypatch.setattr(ingest, "fetch_corp_actions", actions)
    monkeypatch.setattr(ingest, "get_adjusted_closes", lambda *a, **k: {})
    monkeypatch.setattr(holidays, "refresh_holidays", no_refresh)
    return calls


async def _dates():
    async with get_session() as s:
        return list((await s.execute(select(DailyBar.date).order_by(DailyBar.date))).scalars())


async def test_missed_sessions_are_filled(db, feed):
    await ingest.ingest_date(FRI, _frame(1))
    async with get_session() as s:
        await upsert_holidays(s, [{"holiday_date": TUE, "description": "h", "exchange": "NSE"}])

    assert await ingest.ingest_latest() == 3
    assert await _dates() == [FRI, MON, WED, THU]     # weekend + holiday skipped
    assert TUE not in feed["bars"]


async def test_hole_behind_the_latest_bar_is_healed(db, feed):
    """An earlier run may already have stored the newest session past a hole."""
    for d in (FRI, MON, TUE, THU):
        await ingest.ingest_date(d, _frame(1))
    assert await ingest.ingest_latest() == 1
    assert WED in await _dates()


async def test_corp_action_window_covers_the_gap(db, feed):
    old = date(2025, 12, 1)
    await ingest.ingest_date(old, _frame(1))
    await ingest.ingest_latest()
    assert feed["actions"][0] <= date(2025, 12, 2)


async def test_empty_table_stores_only_latest(db, feed):
    """Seeding history stays an explicit backfill, not a side effect of the cron."""
    assert await ingest.ingest_latest() == 1
    assert await _dates() == [THU]
