"""Order lifecycle — a payment must be claimed exactly once."""

from app.db import create_order, get_order_by_razorpay_id, get_session, mark_order_paid
from app.db.models import Order, OrderStatus
from sqlalchemy import BigInteger


async def _order(session, rid="order_1"):
    return await create_order(
        session=session, razorpay_order_id=rid, telegram_id=1, ticker="TCS",
        tier="full", amount_paise=4900, payment_link_url="https://x",
    )


async def test_mark_paid_claims_pending_order(db):
    async with get_session() as s:
        await _order(s)
        order = await mark_order_paid(s, "order_1", "pay_1")
    assert order.status == OrderStatus.PAID
    assert order.razorpay_payment_id == "pay_1"
    assert order.paid_at is not None


async def test_concurrent_duplicate_webhook_claims_once(db):
    """REGRESSION: two webhooks that both read the order as pending must not both
    claim it — that delivered (and paid for) the same report twice."""
    async with get_session() as s1, get_session() as s2:
        await _order(s1)
        # Both handlers have already seen the order as PENDING.
        assert (await get_order_by_razorpay_id(s1, "order_1")).status == OrderStatus.PENDING
        stale = await get_order_by_razorpay_id(s2, "order_1")
        assert stale.status == OrderStatus.PENDING

        assert await mark_order_paid(s1, "order_1", "pay_1") is not None
        assert await mark_order_paid(s2, "order_1", "pay_1") is None


async def test_unknown_order_returns_none(db):
    async with get_session() as s:
        assert await mark_order_paid(s, "order_missing", "pay_1") is None


def test_telegram_ids_are_64_bit():
    """Telegram IDs exceed 32 bits; Postgres rejects them in an INTEGER column."""
    assert isinstance(Order.__table__.c.telegram_id.type, BigInteger)
