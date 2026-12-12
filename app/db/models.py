from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    BigInteger, Boolean, Column, Date, DateTime, Float, Index, Integer, String,
    Text, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class OrderStatus(str, Enum):
    PENDING   = "pending"
    PAID      = "paid"
    DELIVERED = "delivered"
    FAILED    = "failed"
    EXPIRED   = "expired"


class ReportTier(str, Enum):
    FULL  = "full"
    DEEP  = "deep"


class User(Base):
    __tablename__ = "users"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    telegram_id  = Column(BigInteger, unique=True, nullable=False, index=True)
    username     = Column(String(128))
    first_name   = Column(String(128))
    created_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    total_orders = Column(Integer, default=0)
    total_spent  = Column(Float, default=0.0)


class Order(Base):
    __tablename__ = "orders"

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    razorpay_order_id   = Column(String(64), unique=True, nullable=False, index=True)
    razorpay_payment_id = Column(String(64), nullable=True)
    telegram_id         = Column(BigInteger, nullable=False, index=True)
    ticker              = Column(String(32), nullable=False)
    tier                = Column(String(16), default=ReportTier.FULL)
    language            = Column(String(16), default="english")
    amount_paise        = Column(Integer, nullable=False)
    status              = Column(String(16), default=OrderStatus.PENDING)
    payment_link_url    = Column(Text)
    created_at          = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    paid_at             = Column(DateTime, nullable=True)
    delivered_at        = Column(DateTime, nullable=True)


class DailyBar(Base):
    """
    End-of-day OHLCV for one NSE symbol on one trading day.

    Populated from the NSE equity (CM) UDiFF bhavcopy — one row per symbol per
    session. Backfilled once (~250 sessions) then appended daily by the ingest
    cron. Report-time technicals read the last N rows for a symbol; no live
    broker call is involved.
    """
    __tablename__ = "daily_bars"
    __table_args__ = (
        UniqueConstraint("symbol", "date", name="uq_daily_bars_symbol_date"),
        Index("ix_daily_bars_symbol_date", "symbol", "date"),
    )

    id     = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False)
    date   = Column(Date, nullable=False)
    # Point-in-time prices — exactly as traded that session (from bhavcopy).
    open   = Column(Float)
    high   = Column(Float)
    low    = Column(Float)
    close  = Column(Float)
    volume = Column(BigInteger)
    # Corp-action-adjusted prices onto today's basis — materialized at ingest
    # (= raw * adj_factor). These are what technicals read; the raw columns above
    # are the snapshot / "what it actually traded at". Both are stored so reads are
    # plain column selects with no per-action math.
    open_adj  = Column(Float)
    high_adj  = Column(Float)
    low_adj   = Column(Float)
    close_adj = Column(Float)
    # The driver: adjusted = raw * adj_factor. 1.0 = no action after this date.
    # From BSE_adj/raw (exact) or the corp_actions cumulative (fallback).
    adj_factor = Column(Float, nullable=False, default=1.0)


class CorpAction(Base):
    """
    A corporate action (split / bonus / rights) that changes the price basis.

    Sourced from NSE's corporate-actions feed. `factor` is the multiplier applied
    to every bar *before* `ex_date` so the accumulated raw bhavcopy series becomes
    continuous on today's basis (e.g. a 1:10 face-value split → factor 0.1; a 1:1
    bonus → 0.5). Rights are stored with factor NULL (not auto-adjusted).

    Bars are stored raw in daily_bars; adjustment is applied at read time from
    these rows, so this table is the single source of truth for adjustments and
    re-running the fetch is idempotent.
    """
    __tablename__ = "corp_actions"
    __table_args__ = (
        UniqueConstraint("symbol", "ex_date", "action_type", name="uq_corp_actions"),
        Index("ix_corp_actions_symbol", "symbol"),
    )

    id          = Column(Integer, primary_key=True, autoincrement=True)
    symbol      = Column(String(32), nullable=False)
    ex_date     = Column(Date, nullable=False)
    action_type = Column(String(16), nullable=False)  # split | bonus | rights | gap
    factor      = Column(Float)                        # price multiplier; NULL if unknown
    subject     = Column(Text)
    source      = Column(String(8), nullable=False, default="nse")  # nse | gap | bse
    # Vestigial (from an earlier yfinance-reload design); kept to avoid a migration.
    applied     = Column(Boolean, nullable=False, default=False)


class TradingHoliday(Base):
    """
    NSE trading holidays — used to compute the next trading day so the evening
    ingest can look ahead to tomorrow's ex-dates and pre-adjust prices.
    """
    __tablename__ = "trading_holidays"

    holiday_date = Column(Date, primary_key=True)
    description  = Column(String(128))
    exchange     = Column(String(8), default="NSE")


class Report(Base):
    __tablename__ = "reports"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    order_id      = Column(Integer, nullable=False)
    telegram_id   = Column(BigInteger, nullable=False)
    ticker        = Column(String(32), nullable=False)
    tier          = Column(String(16))
    generated_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    model_used    = Column(String(64),  nullable=True)
    retry_count   = Column(Integer,     default=0)
    input_tokens  = Column(Integer,     nullable=True)
    output_tokens = Column(Integer,     nullable=True)
