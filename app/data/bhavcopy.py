"""
NSE bhavcopy client — end-of-day OHLCV + F&O open-interest with no auth token.

NSE publishes a "UDiFF" (Unified Data Interface File Format) bhavcopy every
trading evening. It is a public zipped CSV covering *every* symbol for that
session, so one download serves reports for all 500 stocks. This replaces Kite
Connect entirely and removes the daily access-token refresh.

Two segments are used:
  • CM (equity)  — per-symbol OPEN/HIGH/LOW/CLOSE/PREV_CLOSE + traded volume.
  • FO (futures & options) — per-contract OPEN INTEREST, strike, expiry, CE/PE.

Files are cached to disk under data_cache/bhavcopy/ so repeated calls on the
same day hit no network. Missing dates (weekends/holidays) 404 — callers walk
back to the previous available session.
"""

import io
import logging
import zipfile
from datetime import date, timedelta
from pathlib import Path

import httpx
import pandas as pd

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "data_cache" / "bhavcopy"

# UDiFF archive URLs — {ymd} is YYYYMMDD.
_CM_URL = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv.zip"
_FO_URL = "https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{ymd}_F_0000.csv.zip"

_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
}

_MAX_LOOKBACK = 7  # trading gap tolerance (long weekends + holidays)


# ── HTTP ──────────────────────────────────────────────────────────────────────

def _client() -> httpx.Client:
    """
    httpx client pre-seeded with NSE cookies.

    The archive host rejects requests that arrive without the cookies the main
    site sets, so we hit the homepage once to collect them before downloading.
    """
    client = httpx.Client(headers=_BROWSER_HEADERS, timeout=30, follow_redirects=True)
    try:
        client.get("https://www.nseindia.com", timeout=15)
    except Exception as exc:  # cookie seeding is best-effort
        logger.debug("NSE cookie seeding failed (continuing): %s", exc)
    return client


def _download_zip(client: httpx.Client, url: str) -> bytes | None:
    """GET a bhavcopy zip. Returns None on 404 (no file for that date) or error."""
    try:
        resp = client.get(url)
    except Exception as exc:
        logger.warning("bhavcopy download error %s: %s", url, exc)
        return None
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        logger.warning("bhavcopy download %s → HTTP %s", url, resp.status_code)
        return None
    return resp.content


def _read_csv_from_zip(zip_bytes: bytes) -> pd.DataFrame:
    """Extract the single CSV inside a bhavcopy zip into a DataFrame."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
        with zf.open(name) as fh:
            df = pd.read_csv(fh)
    df.columns = [c.strip() for c in df.columns]
    return df


# ── Disk cache ────────────────────────────────────────────────────────────────

def _cache_path(segment: str, d: date) -> Path:
    return _CACHE_DIR / f"{segment}_{d:%Y%m%d}.csv.zip"


def _fetch_raw(segment: str, url_tmpl: str, d: date, client: httpx.Client | None) -> bytes | None:
    """Return the raw zip bytes for one segment/date, using the disk cache."""
    cached = _cache_path(segment, d)
    if cached.exists():
        return cached.read_bytes()

    own_client = client is None
    client = client or _client()
    try:
        data = _download_zip(client, url_tmpl.format(ymd=f"{d:%Y%m%d}"))
    finally:
        if own_client:
            client.close()

    if data is not None:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
    return data


# ── Public: equity (CM) ───────────────────────────────────────────────────────

def get_equity_bhavcopy(d: date, client: httpx.Client | None = None) -> pd.DataFrame | None:
    """
    Normalized equity OHLCV for trading date `d`, or None if no file exists.

    Columns: symbol, date, open, high, low, close, prev_close, volume
    (equity series 'EQ' only).
    """
    raw = _fetch_raw("cm", _CM_URL, d, client)
    if raw is None:
        return None
    df = _read_csv_from_zip(raw)

    # UDiFF equity rows carry SctySrs (series). Keep the regular equity series.
    if "SctySrs" in df.columns:
        df = df[df["SctySrs"].astype(str).str.strip() == "EQ"]

    out = pd.DataFrame({
        "symbol":     df["TckrSymb"].astype(str).str.strip().str.upper(),
        "date":       d,
        "open":       pd.to_numeric(df["OpnPric"], errors="coerce"),
        "high":       pd.to_numeric(df["HghPric"], errors="coerce"),
        "low":        pd.to_numeric(df["LwPric"], errors="coerce"),
        "close":      pd.to_numeric(df["ClsPric"], errors="coerce"),
        "prev_close": pd.to_numeric(df["PrvsClsgPric"], errors="coerce"),
        "volume":     pd.to_numeric(df["TtlTradgVol"], errors="coerce"),
    })
    return out.dropna(subset=["close"]).reset_index(drop=True)


# ── Public: F&O (FO) ──────────────────────────────────────────────────────────

def get_fo_bhavcopy(d: date, client: httpx.Client | None = None) -> pd.DataFrame | None:
    """
    Normalized stock-option open interest for trading date `d`, or None.

    Columns: underlying, expiry, strike, option_type (CE/PE), oi, ltp
    (stock options only — instrument type 'STO').
    """
    raw = _fetch_raw("fo", _FO_URL, d, client)
    if raw is None:
        return None
    df = _read_csv_from_zip(raw)

    if "FinInstrmTp" in df.columns:
        df = df[df["FinInstrmTp"].astype(str).str.strip() == "STO"]  # stock options
    df = df[df["OptnTp"].astype(str).str.strip().isin(["CE", "PE"])]

    out = pd.DataFrame({
        "underlying":  df["TckrSymb"].astype(str).str.strip().str.upper(),
        "expiry":      pd.to_datetime(df["XpryDt"], errors="coerce").dt.date,
        "strike":      pd.to_numeric(df["StrkPric"], errors="coerce"),
        "option_type": df["OptnTp"].astype(str).str.strip(),
        "oi":          pd.to_numeric(df["OpnIntrst"], errors="coerce").fillna(0),
        "ltp":         pd.to_numeric(df["ClsPric"], errors="coerce").fillna(0),
    })
    return out.dropna(subset=["strike", "expiry"]).reset_index(drop=True)


# ── Public: latest available session ──────────────────────────────────────────

def latest_equity_bhavcopy(
    upto: date | None = None,
    lookback: int = _MAX_LOOKBACK,
) -> tuple[date, pd.DataFrame] | None:
    """
    Walk back from `upto` (default today) to the most recent session with an
    equity bhavcopy. Returns (trade_date, dataframe) or None if none found.
    """
    upto = upto or date.today()
    client = _client()
    try:
        for i in range(lookback + 1):
            d = upto - timedelta(days=i)
            df = get_equity_bhavcopy(d, client=client)
            if df is not None and not df.empty:
                return d, df
    finally:
        client.close()
    logger.warning("No equity bhavcopy found in the last %d days before %s", lookback, upto)
    return None


def latest_fo_bhavcopy(
    upto: date | None = None,
    lookback: int = _MAX_LOOKBACK,
) -> tuple[date, pd.DataFrame] | None:
    """Most recent session with an F&O bhavcopy. Returns (trade_date, df) or None."""
    upto = upto or date.today()
    client = _client()
    try:
        for i in range(lookback + 1):
            d = upto - timedelta(days=i)
            df = get_fo_bhavcopy(d, client=client)
            if df is not None and not df.empty:
                return d, df
    finally:
        client.close()
    return None
