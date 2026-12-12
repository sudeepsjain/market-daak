"""/report argument handling, driven with a fake Telegram update."""

from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import app.health
import bot
from app.config import TIER_PRICES
from app.db import get_session
from app.db.models import DailyBar, Order


class FakeMessage:
    def __init__(self):
        self.sent = []

    async def reply_text(self, text, **kwargs):
        self.sent.append(text)
        return self

    async def edit_text(self, text, **kwargs):
        self.sent.append(text)


@pytest.fixture
async def report(db, monkeypatch):
    """Returns run(*args) -> (last message, stored orders)."""
    async with get_session() as s:
        s.add(DailyBar(symbol="TCS", date=date(2026, 1, 20), close=100, volume=1))
        await s.commit()

    async def ready(force=False):
        return SimpleNamespace(ready=True, reason="")

    monkeypatch.setattr(app.health, "get_service_status", ready)
    monkeypatch.setattr(bot, "create_payment_link", lambda **kw: {
        "razorpay_order_id": "order_1", "payment_link_url": "https://x",
        "amount_paise": kw["amount_paise"],
    })

    async def run(*args):
        msg = FakeMessage()
        user = SimpleNamespace(id=7_000_000_000, username="u", first_name="U")
        await bot.cmd_report(
            SimpleNamespace(effective_user=user, message=msg), SimpleNamespace(args=list(args)),
        )
        async with get_session() as s:
            return msg.sent[-1], (await s.execute(select(Order))).scalars().all()

    return run


@pytest.mark.parametrize("args, tier, language", [
    (("TCS",),                  "full",        "english"),
    (("TCS", "hindi"),          "full",        "hindi"),   # REGRESSION: UnboundLocalError
    (("TCS", "deep"),           "deep",        "english"),
    (("TCS", "fundamental"),    "fundamental", "english"),  # REGRESSION: tier not accepted
    (("TCS", "kyc"),            "kyc",         "english"),
    (("TCS", "kyc", "hindi"),   "kyc",         "hindi"),
])
async def test_valid_requests_create_order(report, args, tier, language):
    _, orders = await report(*args)
    assert [(o.tier, o.language, o.amount_paise) for o in orders] == [(tier, language, TIER_PRICES[tier])]


async def test_unknown_tier_is_explained(report):
    text, orders = await report("TCS", "bogus")
    assert "Unknown tier or language" in text
    assert orders == []


async def test_unknown_ticker_is_rejected_before_payment(report):
    """Never take money for a symbol we hold no prices for."""
    text, orders = await report("ZZZNOTREAL")
    assert "ZZZNOTREAL" in text
    assert orders == []
