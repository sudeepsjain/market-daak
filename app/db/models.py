from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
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
    BASIC = "basic"
    FULL  = "full"
    DEEP  = "deep"


class User(Base):
    __tablename__ = "users"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    telegram_id  = Column(Integer, unique=True, nullable=False, index=True)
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
    telegram_id         = Column(Integer, nullable=False, index=True)
    ticker              = Column(String(32), nullable=False)
    tier                = Column(String(16), default=ReportTier.BASIC)
    language            = Column(String(16), default="english")
    amount_paise        = Column(Integer, nullable=False)
    status              = Column(String(16), default=OrderStatus.PENDING)
    payment_link_url    = Column(Text)
    created_at          = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    paid_at             = Column(DateTime, nullable=True)
    delivered_at        = Column(DateTime, nullable=True)


class Report(Base):
    __tablename__ = "reports"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    order_id     = Column(Integer, nullable=False)
    telegram_id  = Column(Integer, nullable=False)
    ticker       = Column(String(32), nullable=False)
    tier         = Column(String(16))
    generated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
