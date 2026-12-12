"""
HTML section renderers for the Know Your Company (KYC) report.
"""

from app.report.helpers import (
    AMBER, BORDER, GOLD, GREEN, GREY, LIGHT, NAVY, ORANGE, RED, WHITE,
    esc, no_data, price_date, progress_bar, stat_grid, tf,
)


def _fmt(val, suffix="", decimals=1, prefix="") -> str:
    if val is None:
        return "—"
    try:
        v = float(val)
        return f"{prefix}{v:.{decimals}f}{suffix}"
    except (ValueError, TypeError):
        return str(val)


# ── Company Snapshot ──────────────────────────────────────────────────────────

def company_snapshot(ticker: str, company_name: str, quote: dict, fundamentals: dict) -> str:
    cmp    = quote.get("last_price") or quote.get("cmp")
    chg    = quote.get("change", 0)
    chg_pct = quote.get("change_percent", 0)
    mcap   = fundamentals.get("market_cap") if fundamentals else None
    sector = fundamentals.get("yf_sector", "") if fundamentals else ""
    industry = fundamentals.get("yf_industry", "") if fundamentals else ""
    employees = fundamentals.get("employees") if fundamentals else None
    website  = fundamentals.get("website", "") if fundamentals else ""
    hq_city  = fundamentals.get("hq_city", "") if fundamentals else ""

    chg_color = GREEN if (chg_pct or 0) >= 0 else RED
    chg_sign  = "+" if (chg_pct or 0) >= 0 else ""

    closed_on = price_date(quote)
    chg_tip = f"{chg_sign}{_fmt(chg_pct)}%" + (f" on {closed_on}" if closed_on else "")

    emp_str = f"{employees:,}" if isinstance(employees, int) else "—"

    specs = [
        ("Closing Price", f"₹{_fmt(cmp, decimals=2)}", chg_tip,                             chg_color),
        ("Market Cap",   str(mcap or "—"),             "",                                   NAVY),
        ("Sector",       str(sector or "—"),            str(industry or ""),                  GOLD),
        ("Headquarters", str(hq_city or "—"),          "",                                   GREY),
        ("Employees",    emp_str,                       "Full-time",                          ORANGE),
        ("Website",      (f'<a href="{esc(website)}" target="_blank" style="color:{NAVY}">'
                          f'{esc(website.replace("https://","").rstrip("/"))}</a>'
                          if website else "—"), "", GREY),
    ]

    header = (
        f'<div style="background:linear-gradient(135deg,{NAVY},{NAVY}cc);'
        f'color:#fff;border-radius:14px 14px 0 0;padding:24px 28px 20px">'
        f'<div style="font-size:11px;letter-spacing:2px;color:{GOLD};font-weight:700">KNOW YOUR COMPANY</div>'
        f'<div style="font-size:28px;font-weight:800;margin:6px 0 4px">{esc(company_name)}</div>'
        f'<div style="font-size:14px;opacity:.8">NSE: {esc(ticker)}'
        + (f' &nbsp;|&nbsp; {esc(sector)}' if sector else "")
        + f'</div>'
        f'</div>'
    )

    return header + stat_grid(specs, 3)


# ── What Does This Company Do ─────────────────────────────────────────────────

def what_they_do(ai_data: dict, fundamentals: dict, company_profile: dict) -> str:
    summary    = ai_data.get("summary", "")
    char       = ai_data.get("characterization", "")
    wiki_intro = company_profile.get("wiki_intro", "") if company_profile else ""
    yf_desc    = fundamentals.get("company_description", "") if fundamentals else ""

    # Prefer AI characterization + summary, fall back to wiki/yf
    main_text = char or summary or wiki_intro or yf_desc

    if not main_text:
        return no_data("Company description unavailable")

    background = ""
    if wiki_intro and wiki_intro != main_text:
        # Show first sentence of wiki as historical context
        first_sent = wiki_intro.split(". ")[0] + "." if ". " in wiki_intro else wiki_intro[:200]
        background = (
            f'<div style="margin-top:12px;padding:12px 16px;'
            f'background:{LIGHT};border-left:4px solid {GOLD};border-radius:0 8px 8px 0;'
            f'font-size:13px;color:{GREY}">'
            f'{esc(first_sent)}'
            f'</div>'
        )

    return (
        f'<div style="font-size:15px;line-height:1.8;color:#1e293b">{esc(main_text)}</div>'
        + background
    )


# ── Key Products & Services ───────────────────────────────────────────────────

def products_services(ai_data: dict, fundamentals: dict) -> str:
    pros = ai_data.get("pros", [])  # We repurpose pros as key business highlights for KYC
    sector = fundamentals.get("yf_sector", "") if fundamentals else ""
    industry = fundamentals.get("yf_industry", "") if fundamentals else ""

    items = pros if pros else []

    if not items:
        return no_data("Business segment data unavailable")

    bullets = "".join(
        f'<div style="display:flex;gap:12px;padding:10px 0;border-bottom:1px solid {BORDER}">'
        f'<span style="color:{GOLD};font-size:18px;flex-shrink:0">◆</span>'
        f'<span style="font-size:14px;line-height:1.6">{esc(item)}</span>'
        f'</div>'
        for item in items
    )

    sector_badge = (
        f'<span style="background:{LIGHT};border:1px solid {BORDER};'
        f'border-radius:20px;padding:4px 12px;font-size:12px;color:{NAVY};font-weight:600">'
        f'{esc(sector)}</span>'
        if sector else ""
    )

    return (
        (f'<div style="margin-bottom:16px">{sector_badge}</div>' if sector_badge else "")
        + f'<div>{bullets}</div>'
    )


# ── Who Runs It ───────────────────────────────────────────────────────────────

def management_section(fundamentals: dict, company_profile: dict) -> str:
    # Officers from yfinance (most reliable for listed companies)
    officers   = (fundamentals or {}).get("officers", [])
    # Fallback: names from Screener company profile scrape
    cp_mgmt    = (company_profile or {}).get("management", [])

    mgmt_items = officers or cp_mgmt  # prefer yfinance officers

    if not mgmt_items:
        return no_data("Management data unavailable")

    rows = ""
    for m in mgmt_items[:8]:
        name  = m.get("name") or m.get("name", "")
        role  = m.get("title") or m.get("role", "")
        age   = m.get("age")

        age_badge = (
            f'<span style="background:{LIGHT};border:1px solid {BORDER};'
            f'border-radius:12px;padding:2px 8px;font-size:11px;color:{GREY}">Age {age}</span>'
            if age else ""
        )
        rows += (
            f'<div style="display:flex;justify-content:space-between;align-items:center;'
            f'padding:11px 0;border-bottom:1px solid {BORDER}">'
            f'<div>'
            f'<div style="font-weight:600;font-size:14px;color:#1e293b">{esc(name)}</div>'
            f'<div style="font-size:12px;color:{GREY};margin-top:2px">{esc(role)}</div>'
            f'</div>'
            f'{age_badge}'
            f'</div>'
        )

    return f'<div>{rows}</div>'


# ── Key Risks ─────────────────────────────────────────────────────────────────

def key_risks_section(ai_data: dict, fundamentals: dict) -> str:
    cons = ai_data.get("cons", [])
    de   = tf(fundamentals.get("debt_to_equity") if fundamentals else None)
    promoter = tf(fundamentals.get("promoter_holding") if fundamentals else None)

    # Auto-detected risk flags
    auto_risks = []
    if de is not None and de > 1.5:
        auto_risks.append(f"High leverage: D/E ratio of {de:.2f} — elevated debt risk.")
    if promoter is not None and promoter < 30:
        auto_risks.append(f"Low promoter holding ({promoter:.1f}%) — reduced founder skin in the game.")

    all_risks = list(cons) + auto_risks

    if not all_risks:
        return no_data("Risk data unavailable")

    items = "".join(
        f'<div style="display:flex;gap:12px;padding:10px 0;border-bottom:1px solid {BORDER}">'
        f'<span style="color:{RED};font-size:16px;flex-shrink:0">⚠</span>'
        f'<span style="font-size:14px;line-height:1.6">{esc(risk)}</span>'
        f'</div>'
        for risk in all_risks
    )

    return f'<div>{items}</div>'


# ── Recent News ───────────────────────────────────────────────────────────────

def kyc_news_section(news: dict) -> str:
    articles = news.get("headlines", []) if news else []
    if not articles:
        return no_data("No recent news found")

    items = "".join(
        f'<div style="padding:12px 0;border-bottom:1px solid {BORDER}">'
        f'<div style="font-size:14px;font-weight:600;margin-bottom:4px">'
        f'{esc(a.get("title",""))}</div>'
        f'<div style="font-size:12px;color:{GREY}">'
        f'{esc(a.get("source",""))} &nbsp;•&nbsp; {esc(a.get("published",""))}'
        f'</div>'
        f'</div>'
        for a in articles[:5]
    )

    return f'<div>{items}</div>'


# ── Quick Financials ──────────────────────────────────────────────────────────

def quick_financials(quote: dict, fundamentals: dict) -> str:
    if not fundamentals:
        return no_data("Financial data unavailable")

    rev_growth = fundamentals.get("revenue_growth_yoy")
    pat_growth = fundamentals.get("profit_growth_yoy")
    pe         = fundamentals.get("pe_ratio")
    mcap       = fundamentals.get("market_cap")
    roe        = fundamentals.get("roe")
    de         = fundamentals.get("debt_to_equity")
    roce       = fundamentals.get("roce")
    eps        = fundamentals.get("eps")
    div_yield  = fundamentals.get("dividend_yield")
    pb         = fundamentals.get("pb_ratio")

    def _color(val_str, good_thresh, bad_thresh, low_bad=True):
        v = tf(val_str)
        if v is None:
            return GREY
        if low_bad:
            return GREEN if v >= good_thresh else (RED if v < bad_thresh else AMBER)
        return GREEN if v <= good_thresh else (RED if v > bad_thresh else AMBER)

    specs = [
        ("Revenue Growth", str(rev_growth or "—"), "YoY",          _color(rev_growth, 10, 0)),
        ("Profit Growth",  str(pat_growth or "—"), "YoY",          _color(pat_growth, 10, 0)),
        ("P/E Ratio",      str(pe or "—"),         "vs sector",    NAVY),
        ("P/B Ratio",      str(pb or "—"),         "",             NAVY),
        ("ROE",            str(roe or "—"),         "≥15% is good", _color(roe, 15, 10)),
        ("ROCE",           str(roce or "—"),        "≥15% is good", _color(roce, 15, 10)),
        ("D/E Ratio",      str(de or "—"),          "<0.5 healthy", _color(de, 0.5, 1.5, low_bad=False)),
        ("EPS",            str(eps or "—"),         "₹ per share",  GOLD),
        ("Div Yield",      str(div_yield or "—"),   "",             GREY),
        ("Market Cap",     str(mcap or "—"),        "",             GOLD),
    ]

    return (
        f'<div class="section-note">Key financial metrics — for detailed analysis, get the Fundamental Report (₹79)</div>'
        + stat_grid(specs, 3)
    )


# ── Shareholding Pattern ──────────────────────────────────────────────────────

def shareholding_section(fundamentals: dict) -> str:
    if not fundamentals:
        return no_data("Shareholding data unavailable")

    def _p(val):
        if val is None:
            return None
        try:
            return float(str(val).replace("%", "").strip())
        except (ValueError, TypeError):
            return None

    promoter = _p(fundamentals.get("promoter_holding"))
    fii      = _p(fundamentals.get("fii_holding"))
    dii      = _p(fundamentals.get("dii_holding"))
    p_chg    = fundamentals.get("promoter_holding_change")
    fii_chg  = fundamentals.get("fii_holding_change")
    dii_chg  = fundamentals.get("dii_holding_change")
    pledge   = _p(fundamentals.get("promoter_pledge"))
    quarters = fundamentals.get("shareholding_quarters", [])

    known = [x for x in [promoter, fii, dii] if x is not None]
    public = round(100 - sum(known), 2) if len(known) == 3 else None

    if not known:
        return no_data("Shareholding data unavailable")

    def _chg_badge(chg):
        if chg is None:
            return ""
        chg = float(chg)
        color = GREEN if chg >= 0 else RED
        arrow = "▲" if chg >= 0 else "▼"
        return (f' <span style="color:{color};font-size:11px;font-weight:600">'
                f'{arrow} {abs(chg):.2f}%</span>')

    categories = [
        ("Promoters",         promoter, "#0a2463", p_chg,   "Company founders/management group"),
        ("Foreign Inst. (FII)", fii,    "#e67e22", fii_chg, "Foreign institutional investors"),
        ("Domestic Inst. (DII)", dii,   "#27ae60", dii_chg, "Mutual funds, insurance, banks"),
        ("Retail / Public",   public,   "#94a3b8", None,    "Individual shareholders & others"),
    ]

    rows = ""
    for label, pct, color, chg, note in categories:
        if pct is None:
            continue
        bar_width = min(100, max(1, pct))
        rows += (
            f'<div style="margin-bottom:14px">'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:5px">'
            f'<span style="font-size:13px;font-weight:600;color:#1e293b">{esc(label)}</span>'
            f'<span style="font-size:16px;font-weight:800;color:{color}">'
            f'{pct:.2f}%{_chg_badge(chg)}</span>'
            f'</div>'
            f'<div style="height:10px;background:#f1f5f9;border-radius:6px;overflow:hidden">'
            f'<div style="width:{bar_width}%;height:100%;background:{color};border-radius:6px;'
            f'transition:width .5s ease"></div>'
            f'</div>'
            f'<div style="font-size:11px;color:{GREY};margin-top:3px">{esc(note)}</div>'
            f'</div>'
        )

    pledge_html = ""
    if pledge is not None and pledge > 0:
        pledge_color = RED if pledge > 20 else (AMBER if pledge > 5 else GREEN)
        pledge_html = (
            f'<div style="margin-top:12px;padding:10px 14px;background:#fff7ed;'
            f'border:1px solid #fed7aa;border-radius:8px;font-size:13px">'
            f'⚠ <strong>Promoter Pledge:</strong> '
            f'<span style="color:{pledge_color};font-weight:700">{pledge:.2f}%</span>'
            f' of promoter holding is pledged — elevated risk if stock falls sharply.'
            f'</div>'
        )

    quarter_note = ""
    if quarters:
        qtext = f"As of {quarters[-1]}" if len(quarters) == 1 else f"{quarters[0]} → {quarters[-1]}"
        quarter_note = f'<div class="section-note">{esc(qtext)}</div>'

    # Interpretation
    interp = ""
    if promoter is not None:
        if promoter >= 50:
            interp = "Promoter-controlled company — high founder conviction, less public float."
        elif promoter >= 30:
            interp = "Significant promoter stake with strong institutional interest."
        elif promoter < 20:
            interp = "Low promoter holding — company largely owned by institutions and public."
    if fii is not None and fii >= 30:
        interp += " High FII interest — considered attractive by global investors."
    if dii is not None and dii >= 30:
        interp += " Strong domestic institutional presence — well-covered by mutual funds."

    interp_html = (
        f'<div style="margin-top:14px;padding:12px 16px;background:{LIGHT};'
        f'border-left:4px solid {GOLD};border-radius:0 8px 8px 0;'
        f'font-size:13px;line-height:1.6;color:#374151">{esc(interp)}</div>'
        if interp else ""
    )

    return quarter_note + f'<div>{rows}</div>' + pledge_html + interp_html


# ── Revenue Trend (mini) ──────────────────────────────────────────────────────

def revenue_trend_mini(fundamentals: dict) -> str:
    if not fundamentals:
        return no_data("Financial data unavailable")

    pt = fundamentals.get("pl_trend", {})
    years  = pt.get("years", [])
    sales  = pt.get("sales", [])
    profit = pt.get("profit", [])
    opm    = pt.get("opm", [])

    # Take last 4 years (or fewer)
    n = min(len(years), len(sales), len(profit), 4)
    if n < 2:
        return no_data("Historical financial data unavailable")

    years  = years[-n:]
    sales  = sales[-n:]
    profit = profit[-n:]
    opm    = opm[-n:] if opm else [None] * n

    def _cr(val):
        if val is None:
            return "—"
        try:
            v = float(val)
            if v >= 1_00_000:
                return f"₹{v/1_00_000:.1f}L Cr"
            elif v >= 1_000:
                return f"₹{v/1_000:.0f}K Cr"
            return f"₹{v:.0f} Cr"
        except (ValueError, TypeError):
            return "—"

    def _growth(prev, curr):
        if prev is None or curr is None or prev == 0:
            return ""
        try:
            g = (float(curr) - float(prev)) / abs(float(prev)) * 100
            color = GREEN if g >= 0 else RED
            sign  = "+" if g >= 0 else ""
            return f'<span style="color:{color};font-size:11px;font-weight:600">{sign}{g:.1f}%</span>'
        except (ValueError, TypeError):
            return ""

    header = (
        f'<div class="data-table" style="margin-top:4px">'
        f'<table style="width:100%;border-collapse:collapse">'
        f'<thead><tr>'
        f'<th style="text-align:left;padding:9px 12px;font-size:12px">Year</th>'
        f'<th style="text-align:right;padding:9px 12px;font-size:12px">Revenue</th>'
        f'<th style="text-align:right;padding:9px 12px;font-size:12px">Growth</th>'
        f'<th style="text-align:right;padding:9px 12px;font-size:12px">Net Profit</th>'
        f'<th style="text-align:right;padding:9px 12px;font-size:12px">OPM%</th>'
        f'</tr></thead><tbody>'
    )

    rows = ""
    for i, (yr, sal, pft, om) in enumerate(zip(years, sales, profit, opm)):
        prev_sal = sales[i-1] if i > 0 else None
        g = _growth(prev_sal, sal)
        opm_str = f"{om:.0f}%" if om is not None else "—"
        bg = "#f8fafc" if i % 2 == 0 else "#fff"
        rows += (
            f'<tr style="background:{bg}">'
            f'<td style="padding:8px 12px;font-size:13px;font-weight:600">{esc(str(yr))}</td>'
            f'<td style="padding:8px 12px;font-size:13px;text-align:right">{esc(_cr(sal))}</td>'
            f'<td style="padding:8px 12px;font-size:12px;text-align:right">{g if i > 0 else "—"}</td>'
            f'<td style="padding:8px 12px;font-size:13px;text-align:right">{esc(_cr(pft))}</td>'
            f'<td style="padding:8px 12px;font-size:13px;text-align:right">{esc(opm_str)}</td>'
            f'</tr>'
        )

    return header + rows + '</tbody></table></div>'


# ── News (rich) ───────────────────────────────────────────────────────────────

def kyc_news_section(news: dict) -> str:
    articles = news.get("headlines", []) if news else []
    if not articles:
        return no_data("No recent news found")

    items = ""
    for a in articles[:8]:
        title   = a.get("title", "")
        source  = a.get("source", "")
        pub     = a.get("published", "")
        snippet = a.get("snippet", "") or a.get("description", "")

        source_badge = (
            f'<span style="background:{NAVY};color:#fff;border-radius:4px;'
            f'padding:2px 7px;font-size:10px;font-weight:600">{esc(source)}</span>'
            if source else ""
        )
        pub_html = f'<span style="color:{GREY};font-size:11px">{esc(pub)}</span>' if pub else ""
        snippet_html = (
            f'<div style="font-size:12px;color:#6b7280;margin-top:4px;line-height:1.5">'
            f'{esc(snippet[:180])}{"…" if len(snippet) > 180 else ""}</div>'
            if snippet else ""
        )

        items += (
            f'<div style="padding:14px 0;border-bottom:1px solid {BORDER}">'
            f'<div style="font-size:14px;font-weight:600;color:#1e293b;margin-bottom:6px;'
            f'line-height:1.5">{esc(title)}</div>'
            f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">'
            f'{source_badge}{pub_html}'
            f'</div>'
            + snippet_html +
            f'</div>'
        )

    return f'<div>{items}</div>'


# ── Screener Pros (business strengths) ───────────────────────────────────────

def business_strengths(fundamentals: dict, ai_data: dict) -> str:
    screener_pros = (fundamentals or {}).get("screener_pros", [])
    ai_pros       = (ai_data or {}).get("pros", [])
    items = screener_pros or ai_pros

    if not items:
        return no_data("Business strengths data unavailable")

    bullets = "".join(
        f'<div style="display:flex;gap:12px;padding:10px 0;border-bottom:1px solid {BORDER}">'
        f'<span style="color:{GREEN};font-size:16px;flex-shrink:0">✓</span>'
        f'<span style="font-size:14px;line-height:1.6">{esc(item)}</span>'
        f'</div>'
        for item in items[:8]
    )
    return f'<div>{bullets}</div>'
