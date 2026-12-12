"""
BSE adjusted-price client — the exact corporate-action factor source.

NSE bhavcopy is raw/unadjusted. BSE (a different, non-bot-protected host,
`api.bseindia.com`) serves *split/bonus-adjusted* daily closes for the same
companies. The ratio of BSE's adjusted close to our raw bhavcopy close on any day
is exactly the cumulative corp-action factor for that day — verified to land on
0.1000 before a 1:10 split and 1.0000 after, cleanly flipping at the ex-date.

We don't take BSE's prices (the easy endpoint is close-only, and BSE close differs
from NSE by ~0.1–0.4%). We take the *factor* and apply it to our own bhavcopy OHLC,
keeping NSE's high/low. This needs no token, no NSE corp-actions feed, and no
subject parsing — and it handles splits, bonuses, rights and demergers uniformly.

Symbol → BSE scrip code comes from the scrip master (one cached call, keyed by
ticker and ISIN).
"""

import json
import logging
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "data_cache" / "bse"
_SCRIP_MASTER_CACHE = _CACHE_DIR / "scrip_master.json"
_SCRIP_MASTER_TTL = 30 * 24 * 3600  # refresh monthly

_SCRIP_MASTER_URL = (
    "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w"
    "?Group=&Scripcode=&industry=&segment=Equity&status=Active"
)
_GRAPH_URL = (
    "https://api.bseindia.com/BseIndiaAPI/api/StockReachGraph/w"
    "?scripcode={code}&flag=1&fromdate={f}&todate={t}&seriesid="
)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.bseindia.com/",
}

_scrip_map: dict | None = None  # {"by_ticker": {...}, "by_isin": {...}}


def _client() -> httpx.Client:
    return httpx.Client(headers=_HEADERS, timeout=25, follow_redirects=True)


# ── Scrip master (symbol → BSE code) ──────────────────────────────────────────

def _load_scrip_master(force: bool = False) -> dict:
    global _scrip_map
    if _scrip_map is not None and not force:
        return _scrip_map

    fresh = (
        _SCRIP_MASTER_CACHE.exists()
        and (time.time() - _SCRIP_MASTER_CACHE.stat().st_mtime) < _SCRIP_MASTER_TTL
    )
    if fresh and not force:
        try:
            _scrip_map = json.loads(_SCRIP_MASTER_CACHE.read_text(encoding="utf-8"))
            return _scrip_map
        except Exception:
            pass  # fall through to refetch

    by_ticker, by_isin = {}, {}
    try:
        with _client() as c:
            resp = c.get(_SCRIP_MASTER_URL)
        rows = resp.json() if resp.status_code == 200 else []
        rows = rows if isinstance(rows, list) else rows.get("Table", [])
        for x in rows:
            code = str(x.get("SCRIP_CD", "")).strip()
            ticker = str(x.get("scrip_id", "")).strip().upper()
            isin = str(x.get("ISIN_NUMBER", "")).strip().upper()
            if not code:
                continue
            if ticker:
                by_ticker[ticker] = code
            if isin:
                by_isin[isin] = code
    except Exception as exc:
        logger.warning("BSE scrip master fetch failed: %s", exc)

    if by_ticker:
        _scrip_map = {"by_ticker": by_ticker, "by_isin": by_isin}
        try:
            _CACHE_DIR.mkdir(parents=True, exist_ok=True)
            _SCRIP_MASTER_CACHE.write_text(json.dumps(_scrip_map), encoding="utf-8")
        except Exception as exc:
            logger.debug("Could not cache BSE scrip master: %s", exc)
    elif _SCRIP_MASTER_CACHE.exists():
        # network failed but we have a stale copy — better than nothing
        _scrip_map = json.loads(_SCRIP_MASTER_CACHE.read_text(encoding="utf-8"))
    else:
        _scrip_map = {"by_ticker": {}, "by_isin": {}}
    return _scrip_map


def resolve_code(symbol: str, isin: str | None = None) -> str | None:
    """Map an NSE symbol (or ISIN) to its BSE scrip code, or None if not dual-listed."""
    m = _load_scrip_master()
    if isin:
        code = m["by_isin"].get(isin.strip().upper())
        if code:
            return code
    return m["by_ticker"].get(symbol.strip().upper())


# ── Adjusted closes ───────────────────────────────────────────────────────────

def get_adjusted_closes(
    symbol: str,
    isin: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> dict[date, float]:
    """
    Return {date: adjusted_close} for `symbol` from BSE, or {} if unavailable.

    Defaults to a ~90-day window ending today; pass start/end to bracket an
    ex-date tightly (the factor only needs the days around the action).
    """
    code = resolve_code(symbol, isin)
    if not code:
        return {}
    end = end or date.today()
    start = start or (end - timedelta(days=90))
    url = _GRAPH_URL.format(code=code, f=start.strftime("%Y%m%d"), t=end.strftime("%Y%m%d"))
    try:
        with _client() as c:
            resp = c.get(url)
        if resp.status_code != 200:
            return {}
        raw = resp.json().get("Data")
        points = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except Exception as exc:
        logger.warning("BSE graph fetch failed for %s (code %s): %s", symbol, code, exc)
        return {}

    out: dict[date, float] = {}
    for p in points:
        try:
            d = datetime.strptime(p["dttm"], "%a %b %d %Y %H:%M:%S").date()
            out[d] = float(p["vale1"])
        except (KeyError, ValueError):
            continue
    return out


def nearest(closes: dict[date, float], target: date, forward: bool, span: int = 4) -> float | None:
    """
    Nearest available BSE close to `target` within `span` days, searching forward
    (>= target) or backward (<= target). Handles exchange-holiday misalignment.
    """
    for i in range(span + 1):
        d = target + timedelta(days=i) if forward else target - timedelta(days=i)
        if d in closes:
            return closes[d]
    return None
