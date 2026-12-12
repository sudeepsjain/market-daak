"""In-process scheduler — next-run timing + startup catch-up."""

from datetime import date, datetime, timedelta

from app.db import get_session
from app.db.models import DailyBar
from app.scheduler import IST, _catch_up_if_stale, next_run_at


def test_next_run_later_today_when_ahead():
    now = datetime(2026, 7, 6, 8, 0, tzinfo=IST)
    assert next_run_at(now, 20) == datetime(2026, 7, 6, 20, 0, tzinfo=IST)


def test_next_run_tomorrow_when_past():
    now = datetime(2026, 7, 6, 21, 30, tzinfo=IST)
    assert next_run_at(now, 20) == datetime(2026, 7, 7, 20, 0, tzinfo=IST)


def test_next_run_rolls_over_at_exact_time():
    now = datetime(2026, 7, 6, 20, 0, tzinfo=IST)
    assert next_run_at(now, 20) == datetime(2026, 7, 7, 20, 0, tzinfo=IST)


async def _patch_ingest(monkeypatch, calls):
    import app.data.ingest as ing
    async def fake():
        calls.append(1)
        return 0
    monkeypatch.setattr(ing, "ingest_latest", fake)


async def test_catch_up_empty_does_not_run(db, monkeypatch):
    calls = []
    await _patch_ingest(monkeypatch, calls)
    await _catch_up_if_stale()
    assert calls == []          # empty table → warn, don't ingest


async def test_catch_up_stale_runs(db, monkeypatch):
    calls = []
    await _patch_ingest(monkeypatch, calls)
    async with get_session() as s:
        s.add(DailyBar(symbol="X", date=date.today() - timedelta(days=10),
                       open=1, high=1, low=1, close=1, volume=1))
        await s.commit()
    await _catch_up_if_stale()
    assert calls == [1]         # stale → one catch-up run


async def test_catch_up_fresh_does_not_run(db, monkeypatch):
    calls = []
    await _patch_ingest(monkeypatch, calls)
    async with get_session() as s:
        s.add(DailyBar(symbol="X", date=date.today(),
                       open=1, high=1, low=1, close=1, volume=1))
        await s.commit()
    await _catch_up_if_stale()
    assert calls == []          # up to date → no run
