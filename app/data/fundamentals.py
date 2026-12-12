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
    _parse_pl_trend(soup, result)
    _parse_quarterly_results(soup, result)
    _parse_cashflow(soup, result)
    _parse_balance_sheet_trend(soup, result)
    _parse_ratios_table(soup, result)
    _parse_screener_pros_cons(soup, result)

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

    # Screener industry page: headers are in first tbody row (th or td), not thead
    all_rows = table.find_all("tr")
    if not all_rows:
        return
    header_row = all_rows[0]
    raw_hdrs = [c.get_text(strip=True).lower() for c in header_row.find_all(["th", "td"])]
    # Strip embedded units like "Rs.", "Cr.", "%" from header text
    import re as _re
    raw_hdrs = [_re.sub(r"rs\.?|cr\.?|%", "", h).strip() for h in raw_hdrs]
    headers = raw_hdrs
    data_rows = all_rows[1:]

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

    for row in data_rows:
        cells = row.find_all(["td", "th"])
        if len(cells) < 3:
            continue
        name = cells[1].get_text(strip=True)
        if not name or name.lower() in ("median", "s.no.", "name", ""):
            continue
        # Skip the stock itself
        name_link = cells[1].find("a")
        href = (name_link.get("href", "") if name_link else "").upper()
        if ticker_upper in href:
            continue

        def _get(col):
            if col is not None and col < len(cells):
                v = cells[col].get_text(strip=True).replace(",", "")
                return v if v and v not in ("-", "") else "—"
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
        # Compute sector PE as median of peers with valid PE
        if result.get("sector_pe") is None and col_pe is not None:
            pe_vals = sorted([_to_float(p["pe"]) for p in peer_list if _to_float(p["pe"]) is not None])
            if pe_vals:
                mid = len(pe_vals) // 2
                sector_pe = pe_vals[mid] if len(pe_vals) % 2 else round((pe_vals[mid-1] + pe_vals[mid]) / 2, 1)
                result["sector_pe"] = str(sector_pe)


def _parse_pl_trend(soup: BeautifulSoup, result: dict):
    """Parse 5-year annual P&L: Sales, Operating Profit, Net Profit, EPS, OPM%, Interest, Depreciation, Dividend Payout, CAGRs."""
    pl = soup.select_one("#profit-loss")
    if not pl:
        return

    headers = [th.get_text(strip=True) for th in pl.select("thead th")]
    years = headers[1:]

    sales_row = op_row = opm_row = other_inc = interest_row = dep_row = profit_row = eps_row = div_payout = None
    cagr_sales = cagr_profit = cagr_eps = {}

    for row in pl.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label = cells[0].get_text(strip=True)
        label_l = label.lower()
        vals_raw = [c.get_text(strip=True) for c in cells[1:]]
        vals = [_to_float(v) for v in vals_raw]

        if ("sales" in label_l or "revenue" in label_l) and "growth" not in label_l and sales_row is None:
            sales_row = vals
        elif "operating profit" in label_l and op_row is None:
            op_row = vals
        elif "opm" in label_l and opm_row is None:
            opm_row = vals
        elif "other income" in label_l and other_inc is None:
            other_inc = vals
        elif "interest" in label_l and interest_row is None:
            interest_row = vals
        elif "depreciation" in label_l and dep_row is None:
            dep_row = vals
        elif ("net profit" in label_l or label_l.startswith("pat")) and profit_row is None:
            profit_row = vals
        elif "eps" in label_l and eps_row is None:
            eps_row = vals
        elif "dividend payout" in label_l and div_payout is None:
            div_payout = vals
        # CAGR rows (label is e.g. "10 Years:", "5 Years:", "3 Years:", "TTM:")
        elif re.search(r"\d+\s*years?:", label_l) or "ttm" in label_l:
            # We'll skip these detailed CAGR rows — handled separately
            pass

    if years and sales_row:
        n = min(len(years), len(sales_row), 5)
        result["pl_trend"] = {
            "years":        years[-n:],
            "sales":        sales_row[-n:],
            "op_profit":    op_row[-n:] if op_row else [None] * n,
            "opm":          opm_row[-n:] if opm_row else [None] * n,
            "profit":       profit_row[-n:] if profit_row else [None] * n,
            "eps":          eps_row[-n:] if eps_row else [None] * n,
            "interest":     interest_row[-n:] if interest_row else [None] * n,
            "depreciation": dep_row[-n:] if dep_row else [None] * n,
            "div_payout":   div_payout[-n:] if div_payout else [None] * n,
        }
        # Latest year interest coverage = Operating Profit / Interest
        if op_row and interest_row:
            op_last = op_row[-1]
            int_last = interest_row[-1]
            if op_last and int_last and int_last > 0:
                result["interest_coverage"] = round(op_last / int_last, 1)
        # Latest net margin
        if sales_row[-1] and profit_row and profit_row[-1]:
            result["net_margin"] = f"{round(profit_row[-1] / sales_row[-1] * 100, 1)}%"
        # Latest OPM
        if opm_row and opm_row[-1] is not None:
            result["opm_latest"] = f"{opm_row[-1]:.0f}%"


def _parse_ratios_table(soup: BeautifulSoup, result: dict):
    """Parse efficiency ratios: Debtor Days, Working Capital Days, ROCE trend."""
    ratios = soup.select_one("#ratios")
    if not ratios:
        return
    for row in ratios.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label = cells[0].get_text(strip=True).lower()
        vals = [_to_float(c.get_text(strip=True)) for c in cells[1:]]
        last = next((v for v in reversed(vals) if v is not None), None)
        if "debtor days" in label and last is not None:
            result["debtor_days"] = last
        elif "working capital days" in label and last is not None:
            result["working_capital_days"] = last
        elif "cash conversion" in label and last is not None:
            result["cash_conversion_cycle"] = last


def _parse_screener_pros_cons(soup: BeautifulSoup, result: dict):
    """Parse Screener's machine-generated pros and cons from #analysis section."""
    analysis = soup.find(id="analysis")
    if not analysis:
        return
    text = analysis.get_text(" ", strip=True)
    # Split on Pros/Cons markers
    pros, cons = [], []
    if "Pros" in text and "Cons" in text:
        pros_text = text.split("Pros")[1].split("Cons")[0] if "Pros" in text else ""
        cons_text = text.split("Cons")[1] if "Cons" in text else ""
        # Each bullet is a sentence ending with period
        for sent in re.split(r"(?<=[.!])\s+", pros_text.strip()):
            s = sent.strip()
            if len(s) > 20 and not s.startswith("*"):
                pros.append(s)
        for sent in re.split(r"(?<=[.!])\s+", cons_text.strip()):
            s = sent.strip()
            if len(s) > 20 and not s.startswith("*"):
                cons.append(s)
    if pros:
        result["screener_pros"] = pros[:5]
    if cons:
        result["screener_cons"] = cons[:5]


def _parse_quarterly_results(soup: BeautifulSoup, result: dict):
    """Parse last 8 quarters of results: Sales, Net Profit, OPM%."""
    qr = soup.select_one("#quarters")
    if not qr:
        return

    headers = [th.get_text(strip=True) for th in qr.select("thead th")]
    quarters = headers[1:]

    sales_row = profit_row = opm_row = None
    for row in qr.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label = cells[0].get_text(strip=True).lower()
        if ("sales" in label or "revenue" in label) and sales_row is None:
            sales_row = [_to_float(c.get_text(strip=True)) for c in cells[1:]]
        elif ("net profit" in label or "pat" in label) and profit_row is None:
            profit_row = [_to_float(c.get_text(strip=True)) for c in cells[1:]]
        elif "opm" in label and opm_row is None:
            opm_row = [_to_float(c.get_text(strip=True)) for c in cells[1:]]

    if quarters and sales_row:
        n = min(len(quarters), len(sales_row), 8)
        result["quarterly_results"] = {
            "quarters": quarters[-n:],
            "sales":    sales_row[-n:],
            "profit":   profit_row[-n:] if profit_row else [None] * n,
            "opm":      opm_row[-n:] if opm_row else [None] * n,
        }


def _parse_cashflow(soup: BeautifulSoup, result: dict):
    """Parse cash flow statement: CFO, CFI, CFF for last 5 years."""
    cf = soup.select_one("#cash-flow")
    if not cf:
        return

    headers = [th.get_text(strip=True) for th in cf.select("thead th")]
    years = headers[1:]

    cfo = cfi = cff = None
    for row in cf.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label = cells[0].get_text(strip=True).lower()
        if "operating" in label and cfo is None:
            cfo = [_to_float(c.get_text(strip=True)) for c in cells[1:]]
        elif "investing" in label and cfi is None:
            cfi = [_to_float(c.get_text(strip=True)) for c in cells[1:]]
        elif "financing" in label and cff is None:
            cff = [_to_float(c.get_text(strip=True)) for c in cells[1:]]

    if years and cfo:
        n = min(len(years), len(cfo), 5)
        result["cashflow"] = {
            "years": years[-n:],
            "cfo":   cfo[-n:],
            "cfi":   cfi[-n:] if cfi else [None] * n,
            "cff":   cff[-n:] if cff else [None] * n,
        }


def _parse_balance_sheet_trend(soup: BeautifulSoup, result: dict):
    """Parse 5-year balance sheet trend: Total Assets, Borrowings, Net Worth."""
    bs = soup.select_one("#balance-sheet")
    if not bs:
        return

    headers = [th.get_text(strip=True) for th in bs.select("thead th")]
    years = headers[1:]

    assets = borrowings = networth = None
    for row in bs.select("tr"):
        cells = row.select("td")
        if not cells:
            continue
        label = cells[0].get_text(strip=True).lower().replace("+", "").strip()
        vals = [_to_float(c.get_text(strip=True)) for c in cells[1:]]
        if "total assets" in label and assets is None:
            assets = vals
        elif "borrowings" in label and borrowings is None:
            borrowings = vals
        elif "equity capital" in label:
            equity_cap = vals
        elif "reserves" in label and networth is None:
            # net worth = equity capital + reserves — compute if possible
            try:
                networth = [
                    round((equity_cap[i] or 0) + (v or 0), 1)
                    for i, v in enumerate(vals)
                ]
            except Exception:
                pass

    if years and (assets or borrowings):
        n = min(len(years), 5)
        if assets:
            n = min(n, len(assets))
        result["balance_sheet_trend"] = {
            "years":      years[-n:],
            "assets":     assets[-n:] if assets else [None] * n,
            "borrowings": borrowings[-n:] if borrowings else [None] * n,
            "networth":   networth[-n:] if networth else [None] * n,
        }


def _fetch_yf_extras(ticker: str, result: dict) -> None:
    """
    Fetch 52-week high/low, company description, sector, industry,
    P/B ratio, employees, and website from yfinance.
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
        result["yf_sector"]    = info.get("sector", "")
        result["yf_industry"]  = info.get("industryDisp") or info.get("industry", "")
        result["pb_ratio"]     = info.get("priceToBook")
        ev_eb = info.get("enterpriseToEbitda")
        # yfinance sometimes returns absurd values — cap at 200 as sanity check
        result["ev_ebitda"]    = round(ev_eb, 1) if ev_eb and 0 < ev_eb < 200 else None
        result["employees"]    = info.get("fullTimeEmployees")
        result["website"]      = info.get("website", "")
        result["hq_city"]      = info.get("city", "")
        result["hq_country"]   = info.get("country", "")
        result["founded"]      = info.get("founded")  # rarely populated
        # Key management / officers
        raw_officers = info.get("companyOfficers", [])
        officers = []
        for o in raw_officers[:8]:
            name  = o.get("name", "").strip()
            title = o.get("title", "").strip()
            age   = o.get("age")
            if name and title:
                officers.append({"name": name, "title": title, "age": age})
        if officers:
            result["officers"] = officers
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
        # Extended fields for fundamental & kyc reports
        "pl_trend":                 None,
        "quarterly_results":        None,
        "cashflow":                 None,
        "balance_sheet_trend":      None,
        "pb_ratio":                 None,
        "ev_ebitda":                None,
        "employees":                None,
        "website":                  None,
        "hq_city":                  None,
        "hq_country":               None,
        "founded":                  None,
        "interest_coverage":        None,
        "net_margin":               None,
        "opm_latest":               None,
        "debtor_days":              None,
        "working_capital_days":     None,
        "cash_conversion_cycle":    None,
        "screener_pros":            None,
        "screener_cons":            None,
        "officers":                 [],
    }
