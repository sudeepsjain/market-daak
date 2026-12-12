"""
NSE corporate-actions feed — splits, bonuses, rights (with ex-dates and ratios).

The bhavcopy is unadjusted: a 1:10 split shows up as a raw ~90% overnight drop in
daily_bars, which would wreck any indicator spanning the ex-date. NSE does *not*
adjust the bhavcopy's previous-close either (verified), so the authoritative ratio
has to come from here.

This module fetches the corporate-actions list and parses each `subject` string
into an adjustment `factor` — the multiplier applied to every bar before the
ex-date so the series becomes continuous on today's basis. Adjustment itself
happens at read time (see app/data/market.py); this module only sources the ratios.
"""

import logging
import re
from datetime import date, datetime, timedelta

import httpx

from app.data.bhavcopy import _client

logger = logging.getLogger(__name__)

_CA_URL = (
    "https://www.nseindia.com/api/corporates-corporateActions"
    "?index=equities&from_date={f}&to_date={t}"
)

_CHUNK_DAYS = 45  # NSE caps the range; fetch the window in slices


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_subject(subject: str) -> tuple[str | None, float | None]:
    """
    Map a corporate-action subject line to (action_type, factor).

    Returns (None, None) for actions that don't change the price basis
    (dividends, AGMs, etc.). `factor` is the price multiplier for pre-ex-date bars;
    None means "known action type but ratio unparseable" (e.g. rights).

      "Face Value Split ... From Rs 10/- ... To Re 1/-"  -> ("split", 0.1)
      "Bonus 1:1"                                         -> ("bonus", 0.5)
      "Bonus 2:1"  (2 new per 1 held -> 3 per 1)          -> ("bonus", 0.333333)
      "Rights 1:5 ..."                                    -> ("rights", None)
    """
    s = subject.lower()

    if "split" in s or "sub-division" in s or "sub division" in s:
        m = re.search(r"from\s*(?:rs|re)\.?\s*([\d.]+).*?to\s*(?:rs|re)\.?\s*([\d.]+)", s)
        if m:
            frm, to = float(m.group(1)), float(m.group(2))
            if frm > 0:
                return "split", round(to / frm, 6)
        return "split", None

    if "bonus" in s:
        # "Bonus a:b" = a new shares for every b held -> factor = b / (a + b)
        m = re.search(r"bonus\s*(?:issue\s*)?(\d+)\s*:\s*(\d+)", s)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a + b > 0:
                return "bonus", round(b / (a + b), 6)
        return "bonus", None

    if "right" in s:
        # Rights adjustment needs the rights price + TERP maths — flag, don't guess.
        return "rights", None

    return None, None


def fetch_corp_actions(
    from_date: date,
    to_date: date,
    client: httpx.Client | None = None,
) -> list[dict]:
    """
    Fetch and parse split/bonus/rights corporate actions in [from_date, to_date].

    Returns a list of dicts: symbol, ex_date, action_type, factor, subject.
    Rows that aren't a price-basis action are dropped. Network/parse failures on a
    chunk are logged and skipped (partial results are still returned).
    """
    own_client = client is None
    client = client or _client()
    actions: list[dict] = []
    try:
        cur = from_date
        while cur <= to_date:
            chunk_end = min(cur + timedelta(days=_CHUNK_DAYS), to_date)
            url = _CA_URL.format(f=cur.strftime("%d-%m-%Y"), t=chunk_end.strftime("%d-%m-%Y"))
            try:
                resp = client.get(url)
                rows = resp.json() if resp.status_code == 200 else []
            except Exception as exc:
                logger.warning("Corp-actions fetch failed (%s): %s", url, exc)
                rows = []

            for row in rows if isinstance(rows, list) else []:
                atype, factor = parse_subject(row.get("subject", "") or "")
                if atype is None:
                    continue
                ex_date = _parse_date(row.get("exDate"))
                symbol = (row.get("symbol") or "").strip().upper()
                if not ex_date or not symbol:
                    continue
                actions.append({
                    "symbol":      symbol,
                    "ex_date":     ex_date,
                    "action_type": atype,
                    "factor":      factor,
                    "subject":     (row.get("subject") or "")[:255],
                })
            cur = chunk_end + timedelta(days=1)
    finally:
        if own_client:
            client.close()

    logger.info(
        "Fetched %d price-basis corp actions (%s → %s)",
        len(actions), from_date, to_date,
    )
    return actions
