"""
Technicals calculator — pure pandas/numpy, no pandas-ta dependency.

Takes OHLC history (list of dicts from app.data.market.get_ohlc_history)
and returns a dict of indicators used in the report.
"""

import numpy as np
import pandas as pd


def compute_technicals(ohlc: list[dict]) -> dict:
    if len(ohlc) < 50:
        raise ValueError("Need at least 50 candles for reliable technicals.")

    df = pd.DataFrame(ohlc)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    close = df["close"]
    high  = df["high"]
    low   = df["low"]
    vol   = df["volume"]

    cmp = round(float(close.iloc[-1]), 2)

    # ── RSI(14) ────────────────────────────────────────────────────────────
    rsi14 = _rsi(close, 14)

    # ── Moving averages ────────────────────────────────────────────────────
    ma20  = round(float(close.rolling(20).mean().iloc[-1]), 2)
    ma50  = round(float(close.rolling(50).mean().iloc[-1]), 2)
    ma200 = round(float(close.rolling(200).mean().iloc[-1]), 2) if len(df) >= 200 else None

    price_vs_ma20 = "above" if cmp > ma20 else "below"
    price_vs_ma50 = "above" if cmp > ma50 else "below"

    above = sum([cmp > ma20, cmp > ma50, bool(ma200 and cmp > ma200)])
    trend_signal = "Bullish" if above >= 2 else ("Bearish" if above == 0 else "Neutral")

    # ── Support / Resistance (last 20 sessions) ────────────────────────────
    recent     = df.tail(20)
    support    = round(float(recent["low"].min()), 2)
    resistance = round(float(recent["high"].max()), 2)

    # ── Volume — 10-day avg for signal, 20-day for context ────────────────
    avg_vol_20   = float(vol.tail(20).mean())
    avg_vol_10   = float(vol.tail(10).mean())
    today_vol    = int(vol.iloc[-1])
    volume_ratio = round(today_vol / avg_vol_10, 2) if avg_vol_10 > 0 else 1.0
    volume_signal = "High" if volume_ratio >= 1.5 else ("Low" if volume_ratio < 0.7 else "Normal")

    # ── MACD(12,26,9) ──────────────────────────────────────────────────────
    ema12       = close.ewm(span=12, adjust=False).mean()
    ema26       = close.ewm(span=26, adjust=False).mean()
    macd_line   = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    macd_hist   = macd_line - signal_line

    macd_val = round(float(macd_line.iloc[-1]), 2)
    macd_sig = round(float(signal_line.iloc[-1]), 2)
    macd_h   = round(float(macd_hist.iloc[-1]), 2)

    # ── Bollinger Bands(20, 2σ) ────────────────────────────────────────────
    sma20    = close.rolling(20).mean()
    std20    = close.rolling(20).std()
    bb_upper = round(float((sma20 + 2 * std20).iloc[-1]), 2)
    bb_mid   = round(float(sma20.iloc[-1]), 2)
    bb_lower = round(float((sma20 - 2 * std20).iloc[-1]), 2)

    # ── ATR(14) ────────────────────────────────────────────────────────────
    atr14 = _atr(high, low, close, 14)

    # ── ADX(14) ────────────────────────────────────────────────────────────
    adx14, plus_di, minus_di = _adx(high, low, close, 14)

    # ── Stochastic RSI ─────────────────────────────────────────────────────
    stoch_k, stoch_d = _stoch_rsi(close)

    return {
        "cmp":             cmp,
        "rsi14":           rsi14,
        "rsi_signal":      _rsi_label(rsi14),
        "ma20":            ma20,
        "ma50":            ma50,
        "ma200":           ma200,
        "price_vs_ma20":   price_vs_ma20,
        "price_vs_ma50":   price_vs_ma50,
        "trend_signal":    trend_signal,
        "support":         support,
        "resistance":      resistance,
        "avg_volume_20":   int(avg_vol_20),
        "avg_volume_10":   int(avg_vol_10),
        "today_volume":    today_vol,
        "volume_ratio":    volume_ratio,
        "volume_signal":   volume_signal,
        "macd":            macd_val,
        "macd_signal":     macd_sig,
        "macd_hist":       macd_h,
        "macd_bias":       "Bullish" if macd_h > 0 else "Bearish",
        "bb_upper":        bb_upper,
        "bb_mid":          bb_mid,
        "bb_lower":        bb_lower,
        "atr14":           atr14,
        "adx14":           adx14,
        "plus_di":         plus_di,
        "minus_di":        minus_di,
        "adx_signal":      _adx_label(adx14),
        "stoch_k":         stoch_k,
        "stoch_d":         stoch_d,
        "stoch_signal":    _stoch_label(stoch_k, stoch_d),
    }


# ── Indicator helpers ─────────────────────────────────────────────────────────

def _rsi(close: pd.Series, period: int = 14) -> float | None:
    delta    = close.diff()
    gain     = delta.clip(lower=0)
    loss     = (-delta).clip(lower=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs  = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return round(float(val), 1) if not np.isnan(val) else None


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> float | None:
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)
    atr = tr.ewm(com=period - 1, min_periods=period).mean()
    val = atr.iloc[-1]
    return round(float(val), 2) if not np.isnan(val) else None


def _adx(
    high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
) -> tuple[float | None, float | None, float | None]:
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)

    up_move   = high.diff()
    down_move = -low.diff()

    plus_dm = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0),
        index=high.index,
    )
    minus_dm = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0),
        index=high.index,
    )

    atr_s    = tr.ewm(com=period - 1, min_periods=period).mean()
    plus_di  = 100 * plus_dm.ewm(com=period - 1, min_periods=period).mean() / atr_s.replace(0, np.nan)
    minus_di = 100 * minus_dm.ewm(com=period - 1, min_periods=period).mean() / atr_s.replace(0, np.nan)

    dx  = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(com=period - 1, min_periods=period).mean()

    def _safe(s):
        v = s.iloc[-1]
        return round(float(v), 1) if not np.isnan(v) else None

    return _safe(adx), _safe(plus_di), _safe(minus_di)


def _stoch_rsi(
    close: pd.Series,
    rsi_period: int = 14,
    stoch_period: int = 14,
    smooth_k: int = 3,
    smooth_d: int = 3,
) -> tuple[float | None, float | None]:
    delta    = close.diff()
    gain     = delta.clip(lower=0)
    loss     = (-delta).clip(lower=0)
    avg_gain = gain.ewm(com=rsi_period - 1, min_periods=rsi_period).mean()
    avg_loss = loss.ewm(com=rsi_period - 1, min_periods=rsi_period).mean()
    rs       = avg_gain / avg_loss.replace(0, np.nan)
    rsi_s    = 100 - (100 / (1 + rs))

    rsi_min = rsi_s.rolling(stoch_period).min()
    rsi_max = rsi_s.rolling(stoch_period).max()
    stoch   = (rsi_s - rsi_min) / (rsi_max - rsi_min).replace(0, np.nan) * 100

    k = stoch.rolling(smooth_k).mean()
    d = k.rolling(smooth_d).mean()

    def _safe(s):
        v = s.iloc[-1]
        return round(float(v), 1) if not np.isnan(v) else None

    return _safe(k), _safe(d)


def _rsi_label(rsi: float | None) -> str:
    if rsi is None: return "N/A"
    if rsi >= 70:   return "Overbought"
    if rsi <= 30:   return "Oversold"
    if rsi >= 55:   return "Bullish"
    if rsi <= 45:   return "Bearish"
    return "Neutral"


def _adx_label(adx: float | None) -> str:
    if adx is None: return "N/A"
    if adx >= 25:   return "Strong Trend"
    if adx >= 20:   return "Developing"
    return "Weak / Ranging"


def _stoch_label(k: float | None, d: float | None) -> str:
    if k is None: return "N/A"
    if k >= 80:   return "Overbought"
    if k <= 20:   return "Oversold"
    return "Neutral"
