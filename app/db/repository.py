from datetime import date, datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CorpAction, DailyBar, Order, OrderStatus, Report, TradingHoliday, User


async def upsert_user(
    session: AsyncSession,
    telegram_id: int,
    username: str | None,
    first_name: str | None,
) -> User:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(telegram_id=telegram_id, username=username, first_name=first_name)
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user


async def create_order(
    session: AsyncSession,
    razorpay_order_id: str,
    telegram_id: int,
    ticker: str,
    tier: str,
    amount_paise: int,
    payment_link_url: str,
    language: str = "english",
) -> Order:
    order = Order(
        razorpay_order_id=razorpay_order_id,
        telegram_id=telegram_id,
        ticker=ticker.upper(),
        tier=tier,
        language=language,
        amount_paise=amount_paise,
        payment_link_url=payment_link_url,
    )
    session.add(order)
    await session.commit()
    await session.refresh(order)
    return order


async def get_order_by_razorpay_id(
    session: AsyncSession,
    razorpay_order_id: str,
) -> Order | None:
    result = await session.execute(
        select(Order).where(Order.razorpay_order_id == razorpay_order_id)
    )
    return result.scalar_one_or_none()


async def get_pending_order(
    session: AsyncSession,
    telegram_id: int,
    ticker: str,
    tier: str,
) -> Order | None:
    result = await session.execute(
        select(Order)
        .where(
            Order.telegram_id == telegram_id,
            Order.ticker == ticker.upper(),
            Order.tier == tier,
            Order.status == OrderStatus.PENDING,
        )
        .order_by(Order.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def mark_order_paid(
    session: AsyncSession,
    razorpay_order_id: str,
    razorpay_payment_id: str,
) -> Order | None:
    """
    Claim a pending order as paid. Returns None if it is unknown or already claimed.

    The status check and write are one UPDATE, so when Razorpay sends duplicate
    webhooks at the same moment only one caller wins and delivers the report.
    """
    result = await session.execute(
        update(Order)
        .where(
            Order.razorpay_order_id == razorpay_order_id,
            Order.status == OrderStatus.PENDING,
        )
        .values(
            status=OrderStatus.PAID,
            razorpay_payment_id=razorpay_payment_id,
            paid_at=datetime.now(timezone.utc),
        )
    )
    await session.commit()
    if result.rowcount == 0:
        return None
    order = await get_order_by_razorpay_id(session, razorpay_order_id)
    await session.refresh(order)
    return order


async def mark_order_delivered(session: AsyncSession, order_id: int) -> None:
    await session.execute(
        update(Order)
        .where(Order.id == order_id)
        .values(status=OrderStatus.DELIVERED, delivered_at=datetime.now(timezone.utc))
    )
    await session.commit()


async def mark_order_failed(session: AsyncSession, order_id: int) -> None:
    await session.execute(
        update(Order).where(Order.id == order_id).values(status=OrderStatus.FAILED)
    )
    await session.commit()


async def expire_order(session: AsyncSession, order_id: int) -> None:
    await session.execute(
        update(Order).where(Order.id == order_id).values(status=OrderStatus.EXPIRED)
    )
    await session.commit()


# ── Daily bars (bhavcopy-sourced OHLCV) ───────────────────────────────────────

async def has_bars_for_date(session: AsyncSession, trade_date: date) -> bool:
    """True if any daily bar already exists for `trade_date` (ingest idempotency)."""
    result = await session.execute(
        select(DailyBar.id).where(DailyBar.date == trade_date).limit(1)
    )
    return result.scalar_one_or_none() is not None


async def get_session_dates(session: AsyncSession, since: date) -> set[date]:
    """Distinct trading dates stored in daily_bars on or after `since`."""
    result = await session.execute(
        select(DailyBar.date).where(DailyBar.date >= since).distinct()
    )
    return set(result.scalars().all())


async def insert_bars(session: AsyncSession, bars: list[dict]) -> int:
    """
    Bulk-insert OHLCV rows. Each dict: symbol, date, open, high, low, close, volume.

    Idempotent at day granularity: callers should skip a date via
    has_bars_for_date() first. Returns the number of rows inserted.
    """
    if not bars:
        return 0
    session.add_all([DailyBar(**b) for b in bars])
    await session.commit()
    return len(bars)


async def get_recent_bars(session: AsyncSession, symbol: str, limit: int = 250) -> list[dict]:
    """
    Return up to `limit` most-recent bars for `symbol`, ordered oldest → newest
    (the order compute_technicals expects).
    """
    result = await session.execute(
        select(DailyBar)
        .where(DailyBar.symbol == symbol.upper())
        .order_by(DailyBar.date.desc())
        .limit(limit)
    )
    rows = list(result.scalars().all())
    rows.reverse()  # oldest → newest

    def _adj(b, raw_key, adj_key):
        # Prefer the materialized adjusted column; fall back to raw if not yet set.
        v = getattr(b, adj_key)
        return v if v is not None else getattr(b, raw_key)

    return [
        {
            "date":       b.date,
            "open":       b.open,
            "high":       b.high,
            "low":        b.low,
            "close":      b.close,
            "volume":     b.volume or 0,
            "open_adj":   _adj(b, "open", "open_adj"),
            "high_adj":   _adj(b, "high", "high_adj"),
            "low_adj":    _adj(b, "low", "low_adj"),
            "close_adj":  _adj(b, "close", "close_adj"),
            "adj_factor": b.adj_factor if b.adj_factor is not None else 1.0,
        }
        for b in rows
    ]


async def get_symbol_bars_raw(session: AsyncSession, symbol: str) -> list[dict]:
    """All bars for a symbol (id, date, OHLC) — used to recompute adjusted prices."""
    result = await session.execute(
        select(DailyBar.id, DailyBar.date, DailyBar.open, DailyBar.high, DailyBar.low, DailyBar.close)
        .where(DailyBar.symbol == symbol.upper())
        .order_by(DailyBar.date)
    )
    return [
        {"id": r.id, "date": r.date, "open": r.open, "high": r.high, "low": r.low, "close": r.close}
        for r in result.all()
    ]


async def set_adjusted_prices(session: AsyncSession, updates: dict[int, dict]) -> int:
    """
    Bulk-write materialized adjustment per bar id. Each value dict carries
    adj_factor + open_adj/high_adj/low_adj/close_adj. Returns rows written.
    """
    for bar_id, vals in updates.items():
        await session.execute(
            update(DailyBar).where(DailyBar.id == bar_id).values(**vals)
        )
    await session.commit()
    return len(updates)


async def latest_bar_date(session: AsyncSession) -> date | None:
    """Most recent trading date present in daily_bars (None if table is empty)."""
    result = await session.execute(select(func.max(DailyBar.date)))
    return result.scalar_one_or_none()


# ── Corporate actions ─────────────────────────────────────────────────────────

async def upsert_corp_actions(session: AsyncSession, actions: list[dict]) -> int:
    """
    Insert corp-action rows, skipping any (symbol, ex_date, action_type) already
    stored — the table's dedup guarantee. Each dict: symbol, ex_date, action_type,
    factor, subject, and optionally source. Returns the number of new rows inserted.
    """
    if not actions:
        return 0
    existing = {
        (r.symbol, r.ex_date, r.action_type)
        for r in (await session.execute(
            select(CorpAction.symbol, CorpAction.ex_date, CorpAction.action_type)
        )).all()
    }
    new = []
    for a in actions:
        key = (a["symbol"], a["ex_date"], a["action_type"])
        if key not in existing:
            existing.add(key)  # the feed can list one action twice in a single fetch
            new.append(a)
    if not new:
        return 0
    session.add_all([CorpAction(**a) for a in new])
    await session.commit()
    return len(new)


async def has_action_on(session: AsyncSession, symbol: str, ex_date: date) -> bool:
    """True if ANY corp action is recorded for (symbol, ex_date) — dedup guard for
    gap-detected candidates so they never duplicate a feed-sourced action."""
    result = await session.execute(
        select(CorpAction.id)
        .where(CorpAction.symbol == symbol.upper(), CorpAction.ex_date == ex_date)
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


# ── Trading-holiday calendar ──────────────────────────────────────────────────

async def upsert_holidays(session: AsyncSession, holidays: list[dict]) -> int:
    """Insert trading holidays, skipping dates already stored. Each dict:
    holiday_date, description, exchange."""
    if not holidays:
        return 0
    existing = {
        r[0] for r in (await session.execute(select(TradingHoliday.holiday_date))).all()
    }
    new = [h for h in holidays if h["holiday_date"] not in existing]
    if not new:
        return 0
    session.add_all([TradingHoliday(**h) for h in new])
    await session.commit()
    return len(new)


async def get_holiday_dates(session: AsyncSession) -> set:
    """All stored trading-holiday dates."""
    result = await session.execute(select(TradingHoliday.holiday_date))
    return {r[0] for r in result.all()}


async def get_corp_actions_for(session: AsyncSession, symbol: str) -> list[dict]:
    """All corp actions for `symbol`, oldest ex_date first."""
    result = await session.execute(
        select(CorpAction)
        .where(CorpAction.symbol == symbol.upper())
        .order_by(CorpAction.ex_date)
    )
    return [
        {
            "ex_date":     c.ex_date,
            "action_type": c.action_type,
            "factor":      c.factor,
            "subject":     c.subject,
            "applied":     c.applied,
        }
        for c in result.scalars().all()
    ]


async def symbols_with_unapplied_actions(session: AsyncSession, upto: date) -> list[str]:
    """Distinct symbols with a not-yet-applied corp action whose ex_date has passed."""
    result = await session.execute(
        select(CorpAction.symbol)
        .where(CorpAction.applied.is_(False), CorpAction.ex_date <= upto)
        .distinct()
    )
    return [r[0] for r in result.all()]


async def mark_actions_applied(session: AsyncSession, symbol: str) -> None:
    """Flag all of `symbol`'s corp actions as applied (bars now hold adjusted history)."""
    await session.execute(
        update(CorpAction).where(CorpAction.symbol == symbol.upper()).values(applied=True)
    )
    await session.commit()


async def replace_symbol_bars(session: AsyncSession, symbol: str, bars: list[dict]) -> int:
    """Delete all stored bars for `symbol` and insert `bars` (used by the yfinance reload)."""
    await session.execute(delete(DailyBar).where(DailyBar.symbol == symbol.upper()))
    if bars:
        session.add_all([DailyBar(**b) for b in bars])
    await session.commit()
    return len(bars)


async def record_report(
    session: AsyncSession,
    order_id: int,
    telegram_id: int,
    ticker: str,
    tier: str,
    model_used: str | None = None,
    retry_count: int = 0,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
) -> Report:
    report = Report(
        order_id=order_id,
        telegram_id=telegram_id,
        ticker=ticker.upper(),
        tier=tier,
        model_used=model_used,
        retry_count=retry_count,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )
    session.add(report)
    await session.commit()
    return report
