"""
Bhavcopy-gap detection — catches actions the NSE feed missed, BSE-confirmed.

A large overnight gap is only added as a corp action when BSE's adjusted close did
NOT gap the same way (real action); a genuine crash (BSE dropped too) is rejected;
and a gap already recorded is not duplicated.
"""

from datetime import date

from sqlalchemy import select

from app.data import ingest
from app.data.ingest import detect_gap_actions
from app.db import get_session
from app.db.models import CorpAction, DailyBar

D_PRIOR = date(2026, 2, 10)
D_EX    = date(2026, 2, 11)
UPTO    = date(2026, 2, 28)


async def _add_bars(symbol, prior_close, ex_close):
    async with get_session() as s:
        s.add(DailyBar(symbol=symbol, date=D_PRIOR, open=prior_close, high=prior_close,
                       low=prior_close, close=prior_close, volume=1000))
        s.add(DailyBar(symbol=symbol, date=D_EX, open=ex_close, high=ex_close,
                       low=ex_close, close=ex_close, volume=1000))
        await s.commit()


def _mock_bse(monkeypatch, data):
    monkeypatch.setattr(ingest, "get_adjusted_closes",
                        lambda symbol, isin=None, start=None, end=None: dict(data.get(symbol.upper(), {})))


async def _actions(symbol):
    async with get_session() as s:
        return (await s.execute(select(CorpAction).where(CorpAction.symbol == symbol))).scalars().all()


async def test_real_action_confirmed_and_added(db, monkeypatch):
    # Raw gaps 1000→100; BSE adjusted is continuous (~100) → it's a real split.
    await _add_bars("GAPYES", 1000, 100)
    _mock_bse(monkeypatch, {"GAPYES": {D_PRIOR: 100.0, D_EX: 100.0}})

    added = await detect_gap_actions(upto=UPTO)

    assert added == 1
    acts = await _actions("GAPYES")
    assert len(acts) == 1
    assert acts[0].source == "gap"
    assert acts[0].factor < 0.2          # ~0.1


async def test_genuine_crash_rejected(db, monkeypatch):
    # Raw gaps 1000→500 AND BSE gaps 1000→500 too → genuine move, not an action.
    await _add_bars("GAPNO", 1000, 500)
    _mock_bse(monkeypatch, {"GAPNO": {D_PRIOR: 1000.0, D_EX: 500.0}})

    added = await detect_gap_actions(upto=UPTO)

    assert added == 0
    assert await _actions("GAPNO") == []


async def test_bse_unavailable_not_added(db, monkeypatch):
    # Big gap but BSE can't confirm → never adjust (could be a crash).
    await _add_bars("GAPUNK", 1000, 100)
    _mock_bse(monkeypatch, {})  # no BSE data

    added = await detect_gap_actions(upto=UPTO)
    assert added == 0
    assert await _actions("GAPUNK") == []


async def test_dedup_does_not_duplicate_existing(db, monkeypatch):
    await _add_bars("GAPDUP", 1000, 100)
    async with get_session() as s:  # feed already recorded this action
        s.add(CorpAction(symbol="GAPDUP", ex_date=D_EX, action_type="split",
                         factor=0.1, subject="feed", source="nse"))
        await s.commit()
    _mock_bse(monkeypatch, {"GAPDUP": {D_PRIOR: 100.0, D_EX: 100.0}})

    added = await detect_gap_actions(upto=UPTO)

    assert added == 0
    acts = await _actions("GAPDUP")
    assert len(acts) == 1                # still just the feed row
    assert acts[0].source == "nse"


async def test_on_date_filters_to_that_session(db, monkeypatch):
    # Gap lands on D_EX; scanning a different on_date must find nothing.
    await _add_bars("GAPYES", 1000, 100)
    _mock_bse(monkeypatch, {"GAPYES": {D_PRIOR: 100.0, D_EX: 100.0}})

    added = await detect_gap_actions(on_date=date(2026, 2, 12), upto=UPTO)
    assert added == 0
