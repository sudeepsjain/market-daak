from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Order, OrderStatus, Report, User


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
    order = await get_order_by_razorpay_id(session, razorpay_order_id)
    if order is None:
        return None
    if order.status != OrderStatus.PENDING:
        return None  # already paid/delivered — duplicate webhook, skip
    order.status = OrderStatus.PAID
    order.razorpay_payment_id = razorpay_payment_id
    order.paid_at = datetime.now(timezone.utc)
    await session.commit()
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


async def record_report(
    session: AsyncSession,
    order_id: int,
    telegram_id: int,
    ticker: str,
    tier: str,
) -> Report:
    report = Report(
        order_id=order_id,
        telegram_id=telegram_id,
        ticker=ticker.upper(),
        tier=tier,
    )
    session.add(report)
    await session.commit()
    return report
