"""
Kite Connect client — singleton wrapper around KiteConnect.
Handles auth token loading and provides typed accessors for
quotes, OHLC history, and instrument lookups.
"""

import os
import logging
from datetime import date, timedelta
from functools import lru_cache

from kiteconnect import KiteConnect

logger = logging.getLogger(__name__)

# Hot-reloadable token — updated by /admin/kite-token without a redeploy
_access_token_override: str | None = None


def set_access_token(token: str) -> None:
    """Override the Kite access token in memory (survives until next restart)."""
    global _access_token_override
    _access_token_override = token
    logger.info("Kite access token updated in memory")


def get_kite() -> KiteConnect:
    """Return an authenticated KiteConnect instance."""
    from app.config import settings

    token = _access_token_override or settings.kite_access_token
    kite = KiteConnect(api_key=settings.kite_api_key)
    kite.set_access_token(token)
    return kite


# ---------------------------------------------------------------------------
# Instrument helpers
# ---------------------------------------------------------------------------

_INSTRUMENTS: dict | None = None


def load_instruments(kite: KiteConnect, exchange: str = "NSE") -> list[dict]:
    """Fetch and cache the full instrument list for an exchange."""
    global _INSTRUMENTS
    if _INSTRUMENTS is None:
        _INSTRUMENTS = {}
        for inst in kite.instruments(exchange):
            _INSTRUMENTS[inst["tradingsymbol"]] = inst
        logger.info("Loaded %d instruments for %s", len(_INSTRUMENTS), exchange)
    return _INSTRUMENTS


def resolve_instrument(kite: KiteConnect, ticker: str) -> dict:
    """
    Resolve a ticker string (e.g. 'RELIANCE') to its instrument dict.
    Raises ValueError if not found.
    """
    instruments = load_instruments(kite)
    ticker_upper = ticker.strip().upper()
    if ticker_upper not in instruments:
        raise ValueError(f"Ticker '{ticker_upper}' not found on NSE. Check the symbol.")
    return instruments[ticker_upper]


# ---------------------------------------------------------------------------
# Quote — snapshot data
# ---------------------------------------------------------------------------

def get_quote(kite: KiteConnect, ticker: str) -> dict:
    """
    Return a structured quote dict for a single NSE ticker.

    Keys returned:
        last_price, open, high, low, close, volume,
        average_price, oi, upper_circuit, lower_circuit,
        week_high_52, week_low_52, change_percent
    """
    exchange_ticker = f"NSE:{ticker.upper()}"
    raw = kite.quote([exchange_ticker])
    data = raw[exchange_ticker]

    ohlc = data.get("ohlc", {})
    last_price = data["last_price"]
    prev_close = ohlc.get("close", last_price)
    change_pct = ((last_price - prev_close) / prev_close * 100) if prev_close else 0.0

    return {
        "ticker": ticker.upper(),
        "last_price": last_price,
        "open": ohlc.get("open"),
        "high": ohlc.get("high"),
        "low": ohlc.get("low"),
        "prev_close": prev_close,
        "volume": data.get("volume", 0),
        "average_price": data.get("average_price", last_price),
        "oi": data.get("oi", 0),
        "upper_circuit": data.get("upper_circuit_limit"),
        "lower_circuit": data.get("lower_circuit_limit"),
        "week_high_52": data.get("week_52_high"),
        "week_low_52": data.get("week_52_low"),
        "change_percent": round(change_pct, 2),
        "net_change": round(last_price - prev_close, 2),
    }


# ---------------------------------------------------------------------------
# OHLC history — for technicals
# ---------------------------------------------------------------------------

def get_ohlc_history(
    kite: KiteConnect,
    ticker: str,
    days: int = 200,
    interval: str = "day",
) -> list[dict]:
    """
    Fetch daily OHLC history for `days` calendar days back.

    Returns a list of dicts: {date, open, high, low, close, volume}
    sorted oldest → newest.
    """
    instrument = resolve_instrument(kite, ticker)
    token = instrument["instrument_token"]

    to_date = date.today()
    from_date = to_date - timedelta(days=days)

    candles = kite.historical_data(
        instrument_token=token,
        from_date=from_date.strftime("%Y-%m-%d"),
        to_date=to_date.strftime("%Y-%m-%d"),
        interval=interval,
    )

    return [
        {
            "date": c["date"],
            "open": c["open"],
            "high": c["high"],
            "low": c["low"],
            "close": c["close"],
            "volume": c["volume"],
        }
        for c in candles
    ]


# ---------------------------------------------------------------------------
# F&O — options chain for a given symbol + expiry
# ---------------------------------------------------------------------------

def get_fo_instruments(kite: KiteConnect, underlying: str) -> list[dict]:
    """
    Return all F&O instruments for a given underlying (e.g. 'RELIANCE').
    Fetches from NFO exchange.
    """
    all_fo = kite.instruments("NFO")
    return [
        inst for inst in all_fo
        if inst["name"] == underlying.upper()
        and inst["instrument_type"] in ("CE", "PE")
    ]


def get_options_quotes(kite: KiteConnect, instruments: list[dict]) -> dict:
    """
    Fetch live quotes for a list of F&O instruments.
    Returns dict keyed by 'NFO:symbol'.
    """
    if not instruments:
        return {}
    keys = [f"NFO:{inst['tradingsymbol']}" for inst in instruments]
    # Kite quote API accepts max 500 symbols
    quotes = {}
    for i in range(0, len(keys), 500):
        batch = keys[i : i + 500]
        quotes.update(kite.quote(batch))
    return quotes
