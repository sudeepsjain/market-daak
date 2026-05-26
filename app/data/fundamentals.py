"""
Fundamentals scraper — Screener.in + yfinance + Tickertape.

Data pulled:
  market_cap, pe_ratio, sector_pe, book_value, dividend_yield,
  roe, roce, debt_to_equity, revenue_growth_yoy, profit_growth_yoy,
  face_value, promoter_holding, eps, current_ratio,
  fii_holding, dii_holding (with quarter changes),
  peers — from Screener.in industry comparison page (top 5 peers by market cap),
  mf_breakdown — aggregate institutional ownership from Tickertape,
  company_description — long business summary from yfinance,
  week_52_high / week_52_low — 52-week range from yfinance,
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
    _parse_peers_via_industry_page(soup, result, ticker)
    _parse_corporate_events(soup, result)

    # Supplementary sources
    _fetch_yf_extras(ticker, result)
    _fetch_tickertape_holdings(ticker, result)

    logger.info(
        "Fundamentals for %s — P/E: %s  ROE: %s  D/E: %s  FII: %s  DII: %s  52W: %s–%s",
        ticker, result["pe_ratio"], result["roe"], result["debt_to_equity"],
        result["fii_holding"], result["dii_holding"],
        result.get("week_52_high"), result.get("week_52_low"),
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


def _parse_peers_via_industry_page(soup: BeautifulSoup, result: dict, ticker: str):
    """
    Fetch peer comparison data from the Screener.in industry comparison page.

    The company page loads peers via JavaScript, but the industry market page
    (linked from #peers section with title="Industry") has a static HTML table
    with: Name, CMP, P/E, Market Cap, NP Qtr, Qtr Profit Var%, Sales Qtr,
    Qtr Sales Var%, ROCE%.
    """
    peers_section = soup.find(id="peers")
    if not peers_section:
        return

    industry_link = peers_section.find("a", attrs={"title": "Industry"})
    if not industry_link:
        return

    industry_url = f"https://www.screener.in{industry_link['href']}"
    try:
        resp = httpx.get(industry_url, headers=_HEADERS, timeout=12, follow_redirects=True)
        if resp.status_code != 200:
            return
        isoup = BeautifulSoup(resp.text, "html.parser")
        table = isoup.find("table")
        if not table:
            return
    except Exception as exc:
        logger.warning("Industry page fetch failed (%s): %s", industry_url, exc)
        return

    # Headers are duplicated (table repeated in HTML) — only use first half
    raw_hdrs = [th.get_text(strip=True).lower() for th in table.select("thead th")]
    n = len(raw_hdrs) // 2 if len(raw_hdrs) > 5 else len(raw_hdrs)
    headers = raw_hdrs[:n]

    def _col(fragments):
        for i, h in enumerate(headers):
            if any(f in h for f in fragments):
                return i
        return None

    col_pe          = _col(["p/e"])
    col_mcap        = _col(["mar cap", "mkt cap", "market cap"])
    col_roce        = _col(["roce"])
    col_sales_var   = _col(["qtr sales var", "sales var"])
    col_profit_var  = _col(["qtr profit var", "profit var"])

    ticker_upper = ticker.upper()
    peer_list = []

    for row in table.select("tbody tr"):
        cells = row.select("td")
        if len(cells) < 2:
            continue
        name = cells[1].get_text(strip=True)
        if not name or name.lower() in ("median", ""):
            continue
        # Skip the stock itself (check name link href)
        name_link = cells[1].find("a")
        href = (name_link.get("href", "") if name_link else "").upper()
        if ticker_upper in href:
            continue

        def _get(col):
            if col is not None and col < len(cells):
                v = cells[col].get_text(strip=True).replace(",", "")
                return v if v else "—"
            return "—"

        peer_list.append({
            "name":        name,
            "pe":          _get(col_pe),
            "mcap":        _get(col_mcap),
            "roce":        _get(col_roce),
            "sales_var":   _get(col_sales_var),
            "profit_var":  _get(col_profit_var),
        })
        if len(peer_list) >= 5:
            break

    if peer_list:
        result["peers"] = peer_list
        logger.info("Peers fetched for %s: %d peers", ticker, len(peer_list))


def _fetch_yf_extras(ticker: str, result: dict) -> None:
    """
    Fetch 52-week high/low, company description, sector, and industry from yfinance.
    Falls back silently on any error.
    """
    try:
        import yfinance as yf
        info = yf.Ticker(f"{ticker}.NS").info
        result["week_52_high"] = info.get("fiftyTwoWeekHigh")
        result["week_52_low"]  = info.get("fiftyTwoWeekLow")
        desc = info.get("longBusinessSummary", "")
        if desc:
            result["company_description"] = desc
        result["yf_sector"]   = info.get("sector", "")
        result["yf_industry"] = info.get("industryDisp") or info.get("industry", "")
    except Exception as exc:
        logger.warning("yfinance extras failed for %s: %s", ticker, exc)


def _fetch_tickertape_holdings(ticker: str, result: dict) -> None:
    """
    Fetch aggregate institutional ownership breakdown from Tickertape.
    Uses Tickertape search to resolve the NSE ticker to a Tickertape `sid`,
    then fetches the holdings breakdown.
    Stores mf_breakdown dict: promoter, mutual_fund, insurance,
    foreign_inst, retail, other_di (all as % floats).
    """
    try:
        tt_headers = {"User-Agent": "Mozilla/5.0"}

        # Step 1: resolve ticker → Tickertape sid
        search = httpx.get(
            f"https://api.tickertape.in/search?text={ticker}",
            headers=tt_headers, timeout=8,
        )
        if search.status_code != 200:
            return
        sdata = search.json()
        stocks = (sdata.get("data") or {}).get("stocks", [])
        # Find the exact-match or first stock whose NSE ticker matches
        sid = None
        for s in stocks[:5]:
            if s.get("ticker", "").upper() == ticker.upper() or s.get("match") == "EXACT":
                sid = s.get("sid")
                break
        if not sid and stocks:
            sid = stocks[0].get("sid")  # best guess
        if not sid:
            return

        # Step 2: fetch holdings using sid
        resp = httpx.get(
            f"https://api.tickertape.in/stocks/holdings/{sid}",
            headers=tt_headers, timeout=10,
        )
        if resp.status_code != 200:
            return
        data = resp.json()
        if not data.get("success") or not data.get("data"):
            return
        latest = data["data"][-1]["data"]
        result["mf_breakdown"] = {
            "promoter":    round(latest.get("pmPctT",   0), 1),
            "mutual_fund": round(latest.get("mfPctT",   0), 1),
            "insurance":   round(latest.get("isPctT",   0), 1),
            "foreign_inst":round(latest.get("fiPctT",   0), 1),
            "retail":      round(latest.get("rhPctT",   0), 1),
            "other_di":    round(latest.get("othDiPctT",0), 1),
        }
        logger.info("Tickertape holdings for %s (sid=%s): MF=%.1f%%", ticker, sid, result["mf_breakdown"]["mutual_fund"])
    except Exception as exc:
        logger.warning("Tickertape holdings failed for %s: %s", ticker, exc)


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
        "mf_breakdown":             None,
        "company_description":      None,
        "week_52_high":             None,
        "week_52_low":              None,
        "yf_sector":                None,
        "yf_industry":              None,
        "corporate_events":         None,
    }
