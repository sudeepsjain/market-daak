"""Trading-calendar logic — next_trading_day / is_trading_day. Pure, no I/O."""

from datetime import date

from app.data.holidays import is_trading_day, next_trading_day

# 2026-08-15 (Independence Day) is a Saturday; use a real weekday holiday instead.
HOLIDAYS = {date(2026, 1, 26), date(2026, 3, 6), date(2026, 8, 17)}


def test_weekday_is_trading_day():
    assert is_trading_day(date(2026, 7, 3), HOLIDAYS)  # Friday


def test_weekend_is_not_trading_day():
    assert not is_trading_day(date(2026, 7, 4), HOLIDAYS)  # Saturday
    assert not is_trading_day(date(2026, 7, 5), HOLIDAYS)  # Sunday


def test_holiday_is_not_trading_day():
    assert not is_trading_day(date(2026, 1, 26), HOLIDAYS)


def test_next_trading_day_skips_weekend():
    # Friday → Monday
    assert next_trading_day(date(2026, 7, 3), HOLIDAYS) == date(2026, 7, 6)


def test_next_trading_day_skips_holiday_then_weekend():
    # Fri 2026-01-23 → Sat/Sun → Mon 2026-01-26 is a holiday → Tue 2026-01-27
    assert next_trading_day(date(2026, 1, 23), HOLIDAYS) == date(2026, 1, 27)


def test_next_trading_day_is_strictly_after():
    d = date(2026, 7, 6)  # a Monday, trading day
    assert next_trading_day(d, HOLIDAYS) > d
