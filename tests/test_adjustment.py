"""
Corp-action adjustment — materialize_adjustments + market reads.

DB-backed but fully offline: BSE is mocked so tests are deterministic. Covers the
split heal, the multi-action compounding regression (must apply once, not squared),
BSE-unavailable fallback, no-action passthrough, and raw-vs-adjusted reads.
"""

from datetime import date

import pytest

from app.data import ingest
from app.data.ingest import materialize_adjustments
from app.data.market import get_ohlc_history, get_quote
from app.db import get_session
from app.db.models import CorpAction, DailyBar


async def _add_bars(rows):
    """rows: list of (symbol, date, open, high, low, close). volume=1000."""
    async with get_session() as s:
        for sym, d, o, h, l, c in rows:
            s.add(DailyBar(symbol=sym, date=d, open=o, high=h, low=l, close=c, volume=1000))
        await s.commit()


async def _add_action(symbol, ex_date, action_type, factor, subject="test"):
    async with get_session() as s:
        s.add(CorpAction(symbol=symbol, ex_date=ex_date, action_type=action_type,
                         factor=factor, subject=subject, source="nse"))
        await s.commit()


def _mock_bse(monkeypatch, data: dict):
    """data: {symbol: {date: adjusted_close}}. Patches the name ingest calls."""
    def fake(symbol, isin=None, start=None, end=None):
        return dict(data.get(symbol.upper(), {}))
    monkeypatch.setattr(ingest, "get_adjusted_closes", fake)


D_PRIOR = date(2026, 1, 17)
D_EX    = date(2026, 1, 20)
D_POST  = date(2026, 1, 21)
UPTO    = date(2026, 1, 31)


async def test_split_heals_via_bse(db, monkeypatch):
    # Raw 1:10 cliff: 1000 -> 100. BSE adjusted is continuous (~100 throughout).
    await _add_bars([
        ("SPLITME", D_PRIOR, 1000, 1010, 990, 1000),
        ("SPLITME", D_EX,     100,  103,  99,  100),
        ("SPLITME", D_POST,   108,  112, 107,  110),
    ])
    await _add_action("SPLITME", D_EX, "split", 0.1)
    _mock_bse(monkeypatch, {"SPLITME": {D_PRIOR: 100.0, D_EX: 100.0, D_POST: 110.0}})

    await materialize_adjustments(UPTO)

    async with get_session() as s:
        bars = {b.date: b for b in (await s.execute(
            __import__("sqlalchemy").select(DailyBar).where(DailyBar.symbol == "SPLITME")
        )).scalars()}
    # Pre-ex bar adjusted onto today's basis (× ~0.1); ex/post untouched.
    assert bars[D_PRIOR].adj_factor == pytest.approx(0.1, abs=1e-3)
    assert bars[D_PRIOR].close_adj == pytest.approx(100.0, abs=0.5)
    assert bars[D_PRIOR].high_adj == pytest.approx(101.0, abs=0.5)  # 1010 × 0.1
    assert bars[D_EX].adj_factor == pytest.approx(1.0)
    assert bars[D_POST].adj_factor == pytest.approx(1.0)


async def test_multi_action_same_day_applied_once(db, monkeypatch):
    """REGRESSION: two actions on one ex-date must apply the COMBINED factor once,
    not compound to factor². Bonus 0.5 × split 0.2 = 0.1 → pre-ex factor 0.1, not 0.01."""
    await _add_bars([
        ("MULTI", D_PRIOR, 1000, 1000, 1000, 1000),
        ("MULTI", D_EX,     100,  100,  100,  100),
    ])
    await _add_action("MULTI", D_EX, "bonus", 0.5)
    await _add_action("MULTI", D_EX, "split", 0.2)
    _mock_bse(monkeypatch, {"MULTI": {D_PRIOR: 100.0, D_EX: 100.0}})

    await materialize_adjustments(UPTO)

    async with get_session() as s:
        bar = (await s.execute(
            __import__("sqlalchemy").select(DailyBar)
            .where(DailyBar.symbol == "MULTI", DailyBar.date == D_PRIOR)
        )).scalar_one()
    assert bar.adj_factor == pytest.approx(0.1, abs=1e-3)   # combined, applied once
    assert bar.adj_factor > 0.05                            # NOT 0.01 (the bug)


async def test_multi_action_fallback_without_bse(db, monkeypatch):
    """Same multi-action correctness when BSE can't serve the symbol — the
    corp_actions factors are PRODUCTed per date, still applied once."""
    await _add_bars([
        ("MULTIFB", D_PRIOR, 1000, 1000, 1000, 1000),
        ("MULTIFB", D_EX,     100,  100,  100,  100),
    ])
    await _add_action("MULTIFB", D_EX, "bonus", 0.5)
    await _add_action("MULTIFB", D_EX, "split", 0.2)
    _mock_bse(monkeypatch, {})  # BSE returns nothing → fallback path

    await materialize_adjustments(UPTO)

    async with get_session() as s:
        bar = (await s.execute(
            __import__("sqlalchemy").select(DailyBar)
            .where(DailyBar.symbol == "MULTIFB", DailyBar.date == D_PRIOR)
        )).scalar_one()
    assert bar.adj_factor == pytest.approx(0.1, abs=1e-6)   # 0.5 × 0.2, once


async def test_no_action_reads_raw(db, monkeypatch):
    """A stock with no corp action: adjusted history == raw (factor 1.0)."""
    await _add_bars([
        ("PLAIN", D_PRIOR, 100, 105, 98, 102),
        ("PLAIN", D_EX,    102, 106, 100, 104),
    ])
    _mock_bse(monkeypatch, {})
    await materialize_adjustments(UPTO)  # PLAIN has no action → untouched

    oh = await get_ohlc_history("PLAIN", 250)
    assert [b["close"] for b in oh] == [102, 104]   # equals raw
    q = await get_quote("PLAIN")
    assert q["last_price"] == 104


async def test_quote_raw_history_adjusted(db, monkeypatch):
    """get_quote returns point-in-time (raw); get_ohlc_history returns adjusted."""
    await _add_bars([
        ("SPLITME", D_PRIOR, 1000, 1010, 990, 1000),
        ("SPLITME", D_EX,     100,  103,  99,  100),
    ])
    await _add_action("SPLITME", D_EX, "split", 0.1)
    _mock_bse(monkeypatch, {"SPLITME": {D_PRIOR: 100.0, D_EX: 100.0}})
    await materialize_adjustments(UPTO)

    q = await get_quote("SPLITME")
    assert q["last_price"] == 100          # raw / point-in-time

    oh = await get_ohlc_history("SPLITME", 250)
    prior = next(b for b in oh if b["date"] == D_PRIOR)
    assert prior["close"] == pytest.approx(100.0, abs=0.5)   # adjusted, not 1000
