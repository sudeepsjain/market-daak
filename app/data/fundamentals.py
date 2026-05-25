"""
Fundamentals scraper — Screener.in.

Data pulled:
  market_cap, pe_ratio, sector_pe, book_value,
  dividend_yield, roe, roce, debt_to_equity,
  revenue_growth_yoy, profit_growth_yoy,
  face_value, promoter_holding, eps, current_ratio,
  fii_holding, dii_holding (with quarter changes),
  peers (top 3 sector peers),
  mf_holdings (top 5 MFs if available),
  corporate_events (upcoming result/dividend dates if available)
"""

import logging
import re

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def get_fundamentals(ticker: str) -> dict:
    ticker = ticker.strip().upper()

    soup = None
    for url in [
        f"https://www.screener.in/company/{ticker}/consolidated/",
        f"https://www.screener.in/company/{ticker}/",
    ]:
        try:
            resp = httpx.get(url, headers=_HEADERS, timeout=15, follow_redirects=True)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                break
        except Exception as exc:
            logger.warning("Screener.in fetch error for %s: %s", ticker, exc)
            return _empty()

    if soup is None:
        return _empty()

    result = _empty()

    _parse_top_ratios(soup, result)
    _parse_balance_sheet(soup, result)
    _parse_pl(soup, result)
    _parse_shareholding(soup, result)
    _parse_sector_pe(soup, result)
    _parse_peers(soup, result)
    _parse_mf_holdings(soup, result)
    _parse_corporate_events(soup, result)

    logger.info(
        "Fundamentals for %s — P/E: %s  ROE: %s  D/E: %s  FII: %s  DII: %s",
        ticker, result["pe_ratio"], result["roe"], result["debt_to_equity"],
        result["fii_holding"], result["dii_holding"],
    )
    return result


# ── Section parsers ───────────────────────────────────────────────────────────

def _parse_top_ratios(soup: BeautifulSoup, result: dict):
    for li in soup.select("#top-ratios li"):
        name_el = li.select_one(".name")
        num_el  = li.select_one(".number")
        if not name_el or not num_el:
            continue

        name  = name_el.get_text(strip=True).lower()
        value = num_el.get_text(strip=True).replace(",", "").strip()

        if "market cap" in name:
            result["market_cap"] = f"₹{value} Cr"
        elif "current price" in name:
            result["cmp_screener"] = value
        elif "high / low" in name:
            result["week_hl"] = num_el.get_text(strip=True)
        elif "stock p/e" in name or name == "p/e":
            result["pe_ratio"] = value
        elif "book value" in name:
            result["book_value"] = value
        elif "dividend yield" in name:
            result["dividend_yield"] = f"{value}%"
        elif name == "roce":
            result["roce"] = f"{value}%"
        elif name == "roe":
            result["roe"] = f"{value}%"
        elif "face value" in name:
            result["face_value"] = value
        elif "eps" in name:
            result["eps"] = value


def _parse_balance_sheet(soup: BeautifulSoup, result: dict):
    bs = soup.select_one("#balance-sheet")
    if not bs:
        return

    borrowings = equity_capital = reserves = None

    for row in bs.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label    = cells[0].get_text(strip=True).lower().replace("+", "").strip()
        val_cell = cells[-1] if len(cells) >= 2 else None
        if not val_cell:
            continue
        val = _to_float(val_cell.get_text(strip=True))

        if "borrowings" in label and borrowings is None:
            borrowings = val
        elif "equity capital" in label and equity_capital is None:
            equity_capital = val
        elif "reserves" in label and reserves is None:
            reserves = val

    if borrowings is not None and equity_capital is not None and reserves is not None:
        net_worth = equity_capital + reserves
        if net_worth > 0:
            result["debt_to_equity"] = str(round(borrowings / net_worth, 2))


def _parse_pl(soup: BeautifulSoup, result: dict):
    pl = soup.select_one("#profit-loss")
    if not pl:
        return

    for row in pl.select("tr"):
        cells = row.select("td")
        if len(cells) < 3:
            continue
        label     = cells[0].get_text(strip=True).lower()
        data_cols = cells[1:]
        if len(data_cols) < 2:
            continue
        prev = _to_float(data_cols[-2].get_text(strip=True))
        curr = _to_float(data_cols[-1].get_text(strip=True))

        if prev and curr and prev != 0:
            growth = round((curr - prev) / abs(prev) * 100, 1)
            sign = "+" if growth >= 0 else ""
            if ("sales" in label or "revenue" in label) and result["revenue_growth_yoy"] is None:
                result["revenue_growth_yoy"] = f"{sign}{growth}%"
            elif ("net profit" in label or "pat" in label) and result["profit_growth_yoy"] is None:
                result["profit_growth_yoy"] = f"{sign}{growth}%"
            elif "eps" in label and result["eps"] is None:
                result["eps"] = str(curr)


def _parse_shareholding(soup: BeautifulSoup, result: dict):
    """
    Parse Promoter / FII / DII holdings with last-two-quarter change.
    Screener table: rows = shareholder type, cols = quarters (newest last).
    """
    sh = soup.select_one("#shareholding")
    if not sh:
        return

    # Find the quarter header labels
    headers = [th.get_text(strip=True) for th in sh.select("thead th")]
    # headers[0] is "Shareholding Pattern" / blank; rest are quarter dates
    if len(headers) >= 3:
        result["shareholding_quarters"] = headers[-2:]   # e.g. ["Dec 2024", "Mar 2025"]

    for row in sh.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label    = cells[0].get_text(strip=True).lower()
        data_cols = cells[1:]

        if len(data_cols) < 2:
            # Try to get at least current value
            if data_cols:
                curr_val = _to_float(data_cols[-1].get_text(strip=True))
                if "promoter" in label and curr_val is not None:
                    result["promoter_holding"] = f"{curr_val}%"
            continue

        prev_val = _to_float(data_cols[-2].get_text(strip=True))
        curr_val = _to_float(data_cols[-1].get_text(strip=True))

        if "promoter" in label:
            if curr_val is not None:
                result["promoter_holding"] = f"{curr_val}%"
            if curr_val is not None and prev_val is not None:
                result["promoter_holding_change"] = round(curr_val - prev_val, 2)
        elif any(x in label for x in ("fii", "foreign institution", "foreign portfolio")):
            if curr_val is not None:
                result["fii_holding"] = f"{curr_val}%"
            if curr_val is not None and prev_val is not None:
                result["fii_holding_change"] = round(curr_val - prev_val, 2)
        elif any(x in label for x in ("dii", "domestic institution")):
            if curr_val is not None:
                result["dii_holding"] = f"{curr_val}%"
            if curr_val is not None and prev_val is not None:
                result["dii_holding_change"] = round(curr_val - prev_val, 2)


def _parse_sector_pe(soup: BeautifulSoup, result: dict):
    peers = soup.select_one("#peers")
    if not peers:
        return
    footer_cells = peers.select("tfoot td")
    if len(footer_cells) >= 3:
        val = _to_float(footer_cells[2].get_text(strip=True))
        if val:
            result["sector_pe"] = str(val)


def _parse_peers(soup: BeautifulSoup, result: dict):
    """
    Parse the peers comparison table. Columns vary by company but typically:
    Name | CMP | P/E | Market Cap | Div Yld | NP Qtr | Qtr Profit Var | Sales Qtr | Qtr Sales Var | ROCE
    We grab the first 3 peer rows and extract what we can.
    """
    peers_section = soup.select_one("#peers")
    if not peers_section:
        return

    # Get column headers to map positions
    headers = [th.get_text(strip=True).lower() for th in peers_section.select("thead th")]

    def _col(name_fragments):
        for i, h in enumerate(headers):
            if any(f in h for f in name_fragments):
                return i
        return None

    col_name  = 0
    col_pe    = _col(["p/e", "pe"])
    col_roe   = _col(["roe"])
    col_roce  = _col(["roce"])
    col_rev   = _col(["sales var", "revenue var", "qtr sales var"])
    col_mcap  = _col(["market cap", "mkt cap"])

    peer_list = []
    for row in peers_section.select("tbody tr")[:4]:
        cells = row.select("td")
        if not cells:
            continue
        name = cells[col_name].get_text(strip=True) if col_name < len(cells) else "—"
        if not name or name.lower() in ("median", ""):
            continue

        def _get(col):
            if col is not None and col < len(cells):
                return cells[col].get_text(strip=True).replace(",", "") or "—"
            return "—"

        peer_list.append({
            "name":     name,
            "pe":       _get(col_pe),
            "roe":      _get(col_roe),
            "roce":     _get(col_roce),
            "rev_var":  _get(col_rev),
            "mcap":     _get(col_mcap),
        })

    if peer_list:
        result["peers"] = peer_list[:3]


def _parse_mf_holdings(soup: BeautifulSoup, result: dict):
    """
    Attempt to parse mutual fund holdings from the Screener page.
    This section may not be present in static HTML for all companies.
    """
    # Look for a section with "mutual fund" or "mf" in its heading or id
    mf_section = (
        soup.find(id=re.compile(r"mutual.fund", re.I))
        or soup.find(lambda tag: tag.name in ("section", "div")
                     and tag.get("id", "").lower() in ("mutual-funds", "mf-holdings"))
    )

    if not mf_section:
        # Try finding by heading text
        for heading in soup.find_all(["h2", "h3", "h4"]):
            if "mutual fund" in heading.get_text(strip=True).lower():
                mf_section = heading.find_parent(["section", "div"])
                break

    if not mf_section:
        return

    mf_list = []
    for row in mf_section.select("tr")[:6]:
        cells = row.select("td")
        if len(cells) < 2:
            continue
        name  = cells[0].get_text(strip=True)
        pct   = cells[-1].get_text(strip=True)
        if name and pct and name.lower() != "name":
            mf_list.append({"name": name, "holding_pct": pct})

    if mf_list:
        result["mf_holdings"] = mf_list[:5]


def _parse_corporate_events(soup: BeautifulSoup, result: dict):
    """
    Attempt to parse upcoming corporate events (result dates, dividends, bonus, splits).
    Screener typically shows these in a "Announcements" or events section.
    """
    events = []

    # Look for a "company-announcements" or "corporate-actions" section
    ann_section = (
        soup.find(id=re.compile(r"announce|corporate.action|events", re.I))
        or soup.find(lambda tag: tag.name in ("section", "div")
                     and any(x in tag.get("id", "").lower()
                             for x in ("announce", "event", "corporate")))
    )

    if ann_section:
        for row in ann_section.select("tr")[:5]:
            cells = row.select("td")
            if len(cells) >= 2:
                event_type = cells[0].get_text(strip=True)
                event_date = cells[1].get_text(strip=True) if len(cells) > 1 else "—"
                if event_type and event_type.lower() not in ("type", "event"):
                    events.append({"type": event_type, "date": event_date})

    # Also check for "Quarterly Results" date pattern in the page text
    result_pattern = re.compile(r"(quarterly results?|board meeting)[^\n]*(\d{1,2}\s+\w+\s+20\d\d)", re.I)
    page_text = soup.get_text(" ")
    for m in result_pattern.finditer(page_text):
        events.append({"type": m.group(1).title(), "date": m.group(2)})
        if len(events) >= 3:
            break

    if events:
        result["corporate_events"] = events[:5]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_float(s: str) -> float | None:
    try:
        return float(str(s).replace(",", "").replace("%", "").replace("₹", "").strip())
    except (ValueError, AttributeError):
        return None


def _empty() -> dict:
    return {
        "market_cap":               None,
        "pe_ratio":                 None,
        "sector_pe":                None,
        "book_value":               None,
        "dividend_yield":           None,
        "roe":                      None,
        "roce":                     None,
        "debt_to_equity":           None,
        "revenue_growth_yoy":       None,
        "profit_growth_yoy":        None,
        "face_value":               None,
        "promoter_holding":         None,
        "promoter_holding_change":  None,
        "fii_holding":              None,
        "fii_holding_change":       None,
        "dii_holding":              None,
        "dii_holding_change":       None,
        "shareholding_quarters":    None,
        "eps":                      None,
        "current_ratio":            None,
        "cmp_screener":             None,
        "week_hl":                  None,
        "peers":                    None,
        "mf_holdings":              None,
        "corporate_events":         None,
    }
