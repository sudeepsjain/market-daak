"""
HTML section renderers for the Fundamental Analysis report.
"""

from app.report.helpers import (
    AMBER, BORDER, GOLD, GREEN, GREY, LIGHT, NAVY, ORANGE, RED, WHITE,
    esc, no_data, progress_bar, stat_grid, tf, verdict_pill,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt(val, suffix="", decimals=1, prefix="") -> str:
    if val is None:
        return "—"
    try:
        v = float(val)
        return f"{prefix}{v:.{decimals}f}{suffix}"
    except (ValueError, TypeError):
        return str(val)


def _bar_chart(years: list, values: list, color: str, unit: str = "Cr") -> str:
    """Simple CSS horizontal bar chart for trend data."""
    if not years or not values:
        return ""
    valid = [(y, v) for y, v in zip(years, values) if v is not None]
    if not valid:
        return ""
    max_val = max(abs(v) for _, v in valid) or 1
    rows = []
    for year, val in valid:
        pct = min(abs(val) / max_val * 100, 100)
        color_use = RED if val < 0 else color
        rows.append(
            f'<div class="fchart-row">'
            f'<div class="fchart-label">{esc(str(year))}</div>'
            f'<div class="fchart-track">'
            f'<div class="fchart-fill" style="width:{pct:.1f}%;background:{color_use}"></div>'
            f'</div>'
            f'<div class="fchart-val">{_fmt(val, decimals=0)}</div>'
            f'</div>'
        )
    return (
        f'<div class="fchart-unit">₹ {unit}</div>'
        f'<div class="fchart-wrap">{"".join(rows)}</div>'
    )


def _ratio_row(label: str, value: str, benchmark: str = "", signal: str = "") -> str:
    signal_colors = {"good": GREEN, "warn": AMBER, "bad": RED, "": GREY}
    dot = (
        f'<span style="color:{signal_colors.get(signal, GREY)};font-size:18px;line-height:1">●</span>'
        if signal else ""
    )
    bench_html = f'<span class="ratio-bench">Benchmark: {esc(benchmark)}</span>' if benchmark else ""
    return (
        f'<div class="ratio-row">'
        f'<span class="ratio-label">{esc(label)}</span>'
        f'<span class="ratio-value">{esc(value)}</span>'
        f'{dot}{bench_html}'
        f'</div>'
    )


def _signal(val, low_bad=False, good_thresh=None, bad_thresh=None) -> str:
    v = tf(val)
    if v is None:
        return ""
    if good_thresh is not None and bad_thresh is not None:
        if low_bad:
            return "good" if v >= good_thresh else ("warn" if v >= bad_thresh else "bad")
        return "good" if v <= good_thresh else ("warn" if v <= bad_thresh else "bad")
    return ""


# ── Valuation Snapshot ────────────────────────────────────────────────────────

def valuation_snapshot(quote: dict, fundamentals: dict, ai_data: dict) -> str:
    if not fundamentals:
        return no_data("Valuation data unavailable")

    pe      = fundamentals.get("pe_ratio")
    sec_pe  = fundamentals.get("sector_pe")
    pb      = fundamentals.get("pb_ratio")
    ev_eb   = fundamentals.get("ev_ebitda")
    bv      = fundamentals.get("book_value")
    div     = fundamentals.get("dividend_yield")
    net_m   = fundamentals.get("net_margin")
    opm     = fundamentals.get("opm_latest")
    mcap    = fundamentals.get("market_cap")
    verdict = ai_data.get("verdict", "NEUTRAL")

    pe_f     = tf(pe)
    sec_pe_f = tf(sec_pe)
    val_signal = "FAIRLY VALUED"
    val_color  = AMBER
    if pe_f and sec_pe_f:
        ratio = pe_f / sec_pe_f
        if ratio < 0.85:
            val_signal, val_color = "POTENTIALLY UNDERVALUED", GREEN
        elif ratio > 1.20:
            val_signal, val_color = "POTENTIALLY OVERVALUED", RED

    pe_vs = f"{_fmt(pe)} vs sector {_fmt(sec_pe)}" if sec_pe else _fmt(pe)

    specs = [
        ("P/E Ratio",          pe_vs,                        "Price ÷ Earnings",      NAVY),
        ("Price / Book",       _fmt(pb),                     "Price ÷ Book Value",    ORANGE),
        ("EV / EBITDA",        _fmt(ev_eb) if ev_eb else "—","Enterprise multiple",   GOLD),
        ("Book Value / Share", f"₹{_fmt(bv, decimals=0)}",  "Net assets per share",  GREEN),
        ("Dividend Yield",     _fmt(div),                    "Annual div ÷ CMP",      AMBER),
        ("Market Cap",         str(mcap or "—"),             "",                      GREY),
        ("Net Profit Margin",  str(net_m or "—"),            "PAT ÷ Revenue",         GREEN if tf(net_m) and tf(net_m) > 15 else AMBER),
        ("Operating Margin",   str(opm or "—"),              "EBIT ÷ Revenue",        NAVY),
    ]

    pill = verdict_pill(verdict)
    val_badge = (
        f'<span style="display:inline-block;background:{val_color};color:#fff;'
        f'padding:4px 12px;border-radius:20px;font-size:12px;font-weight:700;margin-left:10px">'
        f'{val_signal}</span>'
    )

    return (
        f'<div class="interp-text">'
        f'Valuation vs sector peers: {val_badge} {pill}'
        f'</div>'
        + stat_grid(specs, 4)
    )


# ── 5-Year P&L Trend ──────────────────────────────────────────────────────────

def pl_trend_section(fundamentals: dict) -> str:
    pl = fundamentals.get("pl_trend") if fundamentals else None
    if not pl:
        return no_data("Multi-year P&L data unavailable — Screener data could not be fetched")

    years    = pl.get("years", [])
    sales    = pl.get("sales", [])
    profit   = pl.get("profit", [])
    eps      = pl.get("eps", [])
    op_profit = pl.get("op_profit", [])
    opm      = pl.get("opm", [])
    div_pay  = pl.get("div_payout", [])

    def _cagr(vals):
        clean = [v for v in (vals or []) if v is not None and v > 0]
        if len(clean) < 2:
            return None
        n = len(clean) - 1
        try:
            return ((clean[-1] / clean[0]) ** (1 / n) - 1) * 100
        except (ZeroDivisionError, ValueError):
            return None

    rev_cagr = _cagr(sales)
    pat_cagr = _cagr(profit)
    op_cagr  = _cagr(op_profit)
    eps_cagr = _cagr(eps)

    pills = []
    for label, val, thresh in [
        ("Revenue CAGR", rev_cagr, 10),
        ("PAT CAGR", pat_cagr, 10),
        ("Op. Profit CAGR", op_cagr, 10),
        ("EPS CAGR", eps_cagr, 10),
    ]:
        if val is not None:
            color = GREEN if val >= thresh else (AMBER if val >= 5 else RED)
            pills.append(f'<span class="cagr-pill" style="background:{color}">{label}: {val:.1f}%</span>')

    cagr_html = f'<div class="cagr-strip">{"".join(pills)}</div>' if pills else ""

    # Summary table
    table_rows = ""
    for i, yr in enumerate(years):
        s   = sales[i] if i < len(sales) else None
        op  = op_profit[i] if i < len(op_profit) else None
        p   = profit[i] if i < len(profit) else None
        e   = eps[i] if i < len(eps) else None
        om  = opm[i] if i < len(opm) else None
        dp  = div_pay[i] if i < len(div_pay) else None
        nm  = round(p / s * 100, 1) if s and p else None
        table_rows += (
            f'<tr>'
            f'<td><b>{esc(yr)}</b></td>'
            f'<td>{_fmt(s, decimals=0)}</td>'
            f'<td>{_fmt(op, decimals=0)}</td>'
            f'<td>{_fmt(om, decimals=0)}%</td>'
            f'<td>{_fmt(p, decimals=0)}</td>'
            f'<td>{_fmt(nm)}%</td>'
            f'<td>₹{_fmt(e)}</td>'
            f'<td>{_fmt(dp, decimals=0)}%</td>'
            f'</tr>'
        )

    pl_table = (
        f'<table class="data-table" style="margin:16px 0">'
        f'<thead><tr>'
        f'<th>Year</th><th>Revenue ₹Cr</th><th>Op. Profit ₹Cr</th><th>OPM%</th>'
        f'<th>Net Profit ₹Cr</th><th>Net Margin</th><th>EPS ₹</th><th>Div. Payout%</th>'
        f'</tr></thead><tbody>{table_rows}</tbody></table>'
    )

    return (
        cagr_html
        + pl_table
        + f'<div class="dual-chart" style="margin-top:20px">'
        + f'<div class="chart-col"><div class="chart-title">Revenue (₹ Cr)</div>'
        + _bar_chart(years, sales, NAVY)
        + f'</div>'
        + f'<div class="chart-col"><div class="chart-title">Net Profit (₹ Cr)</div>'
        + _bar_chart(years, profit, GREEN)
        + f'</div></div>'
    )


# ── Balance Sheet Health ──────────────────────────────────────────────────────

def balance_sheet_section(fundamentals: dict) -> str:
    bs = fundamentals.get("balance_sheet_trend") if fundamentals else None
    de = fundamentals.get("debt_to_equity") if fundamentals else None
    de_f = tf(de)

    if not bs:
        # Minimal fallback with just D/E
        if de_f is not None:
            sig = "good" if de_f < 0.5 else ("warn" if de_f < 1.5 else "bad")
            return (
                _ratio_row("Debt / Equity", _fmt(de), "< 0.5 = low debt", sig)
                + no_data("Balance sheet trend unavailable")
            )
        return no_data("Balance sheet data unavailable")

    years = bs.get("years", [])
    assets = bs.get("assets", [])
    borrowings = bs.get("borrowings", [])
    networth = bs.get("networth", [])

    de_sig = "good" if de_f and de_f < 0.5 else ("warn" if de_f and de_f < 1.5 else "bad") if de_f else ""

    return (
        f'<div class="ratio-row">'
        f'<span class="ratio-label">Current D/E Ratio</span>'
        f'<span class="ratio-value" style="color:{"#15803d" if de_sig=="good" else "#b91c1c" if de_sig=="bad" else "#a16207"}">'
        f'{_fmt(de)}</span>'
        f'<span class="ratio-bench">Benchmark: &lt; 0.5 is healthy</span>'
        f'</div>'
        + f'<div class="dual-chart">'
        + f'<div class="chart-col">'
        + f'<div class="chart-title">Total Borrowings (₹ Cr)</div>'
        + _bar_chart(years, borrowings, RED)
        + f'</div>'
        + f'<div class="chart-col">'
        + f'<div class="chart-title">Net Worth (₹ Cr)</div>'
        + _bar_chart(years, networth, NAVY)
        + f'</div>'
        + f'</div>'
    )


# ── Cash Flow Quality ─────────────────────────────────────────────────────────

def cashflow_section(fundamentals: dict) -> str:
    cf = fundamentals.get("cashflow") if fundamentals else None
    if not cf:
        return no_data("Cash flow data unavailable")

    years = cf.get("years", [])
    cfo   = cf.get("cfo", [])
    cfi   = cf.get("cfi", [])

    # FCF = CFO + CFI (CFI is usually negative)
    fcf = []
    for o, i in zip(cfo, cfi):
        if o is not None and i is not None:
            fcf.append(round(o + i, 1))
        else:
            fcf.append(None)

    positive_cfo = sum(1 for v in cfo if v is not None and v > 0)
    quality_note = (
        f"Operating cash flow positive in {positive_cfo} of {len([v for v in cfo if v is not None])} years — "
        + ("strong cash generation." if positive_cfo >= 4 else
           "inconsistent cash flow — verify earnings quality.")
    )

    return (
        f'<div class="interp-text">{esc(quality_note)}</div>'
        + f'<div class="dual-chart">'
        + f'<div class="chart-col">'
        + f'<div class="chart-title">Operating Cash Flow (₹ Cr)</div>'
        + _bar_chart(years, cfo, GREEN)
        + f'</div>'
        + f'<div class="chart-col">'
        + f'<div class="chart-title">Free Cash Flow (₹ Cr)</div>'
        + _bar_chart(years, fcf, NAVY)
        + f'</div>'
        + f'</div>'
    )


# ── Quarterly Results ─────────────────────────────────────────────────────────

def quarterly_results_section(fundamentals: dict) -> str:
    qr = fundamentals.get("quarterly_results") if fundamentals else None
    if not qr:
        return no_data("Quarterly results data unavailable")

    quarters = qr.get("quarters", [])
    sales    = qr.get("sales", [])
    profit   = qr.get("profit", [])
    opm      = qr.get("opm", [])

    if not quarters:
        return no_data("No quarterly data found")

    # Build table
    header = (
        '<table class="data-table">'
        '<thead><tr>'
        '<th>Quarter</th><th>Revenue ₹Cr</th><th>Net Profit ₹Cr</th><th>OPM%</th><th>YoY Growth</th>'
        '</tr></thead><tbody>'
    )

    rows = []
    for i, q in enumerate(quarters):
        s   = sales[i] if i < len(sales) else None
        p   = profit[i] if i < len(profit) else None
        o   = opm[i] if i < len(opm) else None
        # YoY: compare to same quarter 4 periods back
        yoy = None
        if i >= 4 and sales[i - 4] is not None and s is not None and sales[i - 4] != 0:
            yoy = round((s - sales[i - 4]) / abs(sales[i - 4]) * 100, 1)
        yoy_html = (
            f'<span style="color:{"#15803d" if (yoy or 0) >= 0 else "#b91c1c"}">'
            f'{"+" if (yoy or 0) >= 0 else ""}{yoy:.1f}%</span>'
            if yoy is not None else "—"
        )
        rows.append(
            f'<tr>'
            f'<td>{esc(q)}</td>'
            f'<td>{_fmt(s, decimals=0)}</td>'
            f'<td style="color:{"#15803d" if (p or 0) >= 0 else "#b91c1c"}">{_fmt(p, decimals=0)}</td>'
            f'<td>{_fmt(o)}%</td>'
            f'<td>{yoy_html}</td>'
            f'</tr>'
        )

    return header + "".join(rows) + "</tbody></table>"


# ── Return Ratios ─────────────────────────────────────────────────────────────

def return_ratios_section(fundamentals: dict) -> str:
    if not fundamentals:
        return no_data("Return ratios unavailable")

    roe       = fundamentals.get("roe")
    roce      = fundamentals.get("roce")
    de        = fundamentals.get("debt_to_equity")
    eps       = fundamentals.get("eps")
    curr      = fundamentals.get("current_ratio")
    bv        = fundamentals.get("book_value")
    int_cov   = fundamentals.get("interest_coverage")
    net_m     = fundamentals.get("net_margin")
    opm       = fundamentals.get("opm_latest")
    deb_days  = fundamentals.get("debtor_days")
    wc_days   = fundamentals.get("working_capital_days")
    div_yield = fundamentals.get("dividend_yield")

    roe_f  = tf(roe)
    roce_f = tf(roce)
    de_f   = tf(de)

    dupont_note = ""
    if roe_f is not None and de_f is not None:
        if roe_f >= 15 and de_f < 0.5:
            dupont_note = "High ROE with low debt — driven by operational efficiency, not leverage. Quality signal."
        elif roe_f >= 15 and de_f >= 1:
            dupont_note = "ROE is high but leverage elevated — returns partly debt-driven. Check interest coverage."
        elif roe_f < 10:
            dupont_note = "ROE below 10% — capital is not being deployed efficiently."

    rows = [
        _ratio_row("ROE — Return on Equity",        _fmt(roe, suffix="%"),   "≥ 15% = good",     _signal(roe_f,  low_bad=True,  good_thresh=15,  bad_thresh=10)),
        _ratio_row("ROCE — Return on Capital Emp.", _fmt(roce, suffix="%"),  "≥ 15% = good",     _signal(roce_f, low_bad=True,  good_thresh=15,  bad_thresh=10)),
        _ratio_row("Debt / Equity",                 _fmt(de),                "< 0.5 = low debt", _signal(de_f,   low_bad=False, good_thresh=0.5, bad_thresh=1.5)),
        _ratio_row("Interest Coverage",             _fmt(int_cov) + "x" if int_cov else "—", "> 3x = safe",   _signal(tf(int_cov), low_bad=True, good_thresh=3, bad_thresh=1.5)),
        _ratio_row("Operating Margin",              str(opm or "—"),         "Industry varies",  ""),
        _ratio_row("Net Profit Margin",             str(net_m or "—"),       "Higher = better",  ""),
        _ratio_row("EPS (₹ per share)",             _fmt(eps),               "",                 ""),
        _ratio_row("Book Value / Share (₹)",        _fmt(bv, decimals=0),    "",                 ""),
        _ratio_row("Current Ratio",                 _fmt(curr),              "> 1.5 = safe",     _signal(tf(curr), low_bad=True, good_thresh=1.5, bad_thresh=1.0)),
        _ratio_row("Dividend Yield",                str(div_yield or "—"),   "",                 ""),
        _ratio_row("Debtor Days",                   _fmt(deb_days, decimals=0) + " days" if deb_days else "—", "Lower = faster collection", ""),
        _ratio_row("Working Capital Days",          _fmt(wc_days, decimals=0) + " days" if wc_days else "—",  "Lower = efficient",         ""),
    ]

    # Screener pros/cons
    sc_pros = fundamentals.get("screener_pros") or []
    sc_cons = fundamentals.get("screener_cons") or []
    screener_html = ""
    if sc_pros or sc_cons:
        pros_html = "".join(f'<li style="color:{GREEN};margin-bottom:6px">✓ {esc(p)}</li>' for p in sc_pros)
        cons_html = "".join(f'<li style="color:{RED};margin-bottom:6px">✗ {esc(c)}</li>' for c in sc_cons)
        screener_html = (
            f'<div style="margin-top:20px">'
            f'<div style="font-size:12px;font-weight:700;color:#6b7280;margin-bottom:12px;letter-spacing:1px">SCREENER ANALYSIS</div>'
            f'<div class="pro-con-grid">'
            f'<div class="pros-col"><ul class="pc-list">{pros_html}</ul></div>'
            f'<div class="cons-col"><ul class="pc-list">{cons_html}</ul></div>'
            f'</div></div>'
        )

    return (
        (f'<div class="interp-text">{esc(dupont_note)}</div>' if dupont_note else "")
        + f'<div class="ratio-list">{"".join(rows)}</div>'
        + screener_html
    )


# ── Peer Comparison ───────────────────────────────────────────────────────────

def peer_comparison_section(fundamentals: dict) -> str:
    peers = fundamentals.get("peers") if fundamentals else None
    if not peers:
        return no_data("Peer comparison data unavailable")

    header = (
        '<table class="data-table">'
        '<thead><tr>'
        '<th>Company</th><th>P/E</th><th>ROCE%</th><th>Market Cap (₹Cr)</th>'
        '<th>Sales Var%</th><th>Profit Var%</th>'
        '</tr></thead><tbody>'
    )
    rows = "".join(
        f'<tr>'
        f'<td><b>{esc(p["name"])}</b></td>'
        f'<td>{esc(p.get("pe", "—"))}</td>'
        f'<td>{esc(p.get("roce", "—"))}</td>'
        f'<td>{esc(p.get("mcap", "—"))}</td>'
        f'<td>{esc(p.get("sales_var", "—"))}</td>'
        f'<td>{esc(p.get("profit_var", "—"))}</td>'
        f'</tr>'
        for p in peers
    )
    return header + rows + "</tbody></table>"


# ── Shareholding (Fundamental view) ──────────────────────────────────────────

def shareholding_section(fundamentals: dict) -> str:
    if not fundamentals:
        return no_data("Shareholding data unavailable")

    promoter = fundamentals.get("promoter_holding")
    fii      = fundamentals.get("fii_holding")
    dii      = fundamentals.get("dii_holding")
    p_chg    = fundamentals.get("promoter_holding_change")
    f_chg    = fundamentals.get("fii_holding_change")
    quarters = fundamentals.get("shareholding_quarters", [])

    def _chg_html(chg):
        if chg is None:
            return ""
        color = GREEN if chg >= 0 else RED
        arrow = "▲" if chg >= 0 else "▼"
        return f' <span style="color:{color};font-size:12px">{arrow} {abs(chg):.2f}%</span>'

    def _bar(pct_str, color):
        v = tf(pct_str)
        if v is None:
            return ""
        return progress_bar(v, color)

    period = f" ({' → '.join(quarters)})" if quarters else ""

    rows = [
        f'<div class="sh-row"><span class="sh-label">Promoter</span>'
        f'<span class="sh-val">{esc(str(promoter or "—"))}{_chg_html(p_chg)}</span>'
        f'{_bar(promoter, NAVY)}</div>',
        f'<div class="sh-row"><span class="sh-label">FII / Foreign</span>'
        f'<span class="sh-val">{esc(str(fii or "—"))}{_chg_html(f_chg)}</span>'
        f'{_bar(fii, GOLD)}</div>',
        f'<div class="sh-row"><span class="sh-label">DII / Domestic Inst.</span>'
        f'<span class="sh-val">{esc(str(dii or "—"))}</span>'
        f'{_bar(dii, GREEN)}</div>',
    ]

    return (
        f'<div class="section-note">Shareholding pattern{esc(period)}</div>'
        + f'<div class="sh-grid">{"".join(rows)}</div>'
    )


# ── AI Verdict (Fundamental) ──────────────────────────────────────────────────

def fundamental_ai_verdict(ai_data: dict) -> str:
    summary = ai_data.get("summary", "")
    verdict = ai_data.get("verdict", "NEUTRAL")
    verdict_note = ai_data.get("verdict_note", "")
    pros = ai_data.get("pros", [])
    cons = ai_data.get("cons", [])

    pill = verdict_pill(verdict)

    pros_html = "".join(
        f'<li style="color:{GREEN}">✓ {esc(p)}</li>' for p in pros
    )
    cons_html = "".join(
        f'<li style="color:{RED}">✗ {esc(c)}</li>' for c in cons
    )

    return (
        f'<div style="background:linear-gradient(135deg,{NAVY},{NAVY}dd);'
        f'border-radius:14px;padding:24px;color:#fff;margin-bottom:16px">'
        f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:16px">'
        f'<div style="color:{GOLD};font-size:12px;font-weight:700;letter-spacing:1px">FUNDAMENTAL VERDICT</div>'
        f'{pill}'
        f'</div>'
        f'<div style="color:{GOLD};font-style:italic;margin-bottom:16px;font-size:14px">'
        f'{esc(verdict_note)}</div>'
        f'<div style="font-size:14px;line-height:1.7;opacity:.92">{esc(summary)}</div>'
        f'</div>'
        + (
            f'<div class="pro-con-grid">'
            f'<div class="pros-col"><ul class="pc-list">{pros_html}</ul></div>'
            f'<div class="cons-col"><ul class="pc-list">{cons_html}</ul></div>'
            f'</div>'
            if pros or cons else ""
        )
    )


# ── Revenue Segments (from Annual Report) ────────────────────────────────────

def revenue_segments_section(annual_report: dict) -> str:
    geo = annual_report.get("geo_segments", [])
    biz = annual_report.get("biz_segments", [])

    if not geo and not biz:
        return no_data("Revenue segment data not found in annual report")

    def _segment_bars(segments: list, title: str, color: str) -> str:
        if not segments:
            return ""
        max_pct = max((s.get("pct_curr", 0) for s in segments), default=1) or 1
        rows = []
        for seg in segments[:8]:
            name = seg.get("name", "")
            curr = seg.get("pct_curr", 0)
            prev = seg.get("pct_prev")
            bar_w = min(curr / max_pct * 100, 100)
            chg_html = ""
            if prev is not None:
                diff = curr - prev
                chg_color = GREEN if diff >= 0 else RED
                chg_sign = "+" if diff >= 0 else ""
                chg_html = f'<span style="color:{chg_color};font-size:11px;margin-left:6px">{chg_sign}{diff:.1f}%</span>'
            rows.append(
                f'<div class="fchart-row">'
                f'<div class="fchart-label" style="text-align:left;font-size:11px">{esc(name[:25])}</div>'
                f'<div class="fchart-track"><div class="fchart-fill" style="width:{bar_w:.1f}%;background:{color}"></div></div>'
                f'<div class="fchart-val">{curr:.1f}%{chg_html}</div>'
                f'</div>'
            )
        return (
            f'<div class="chart-title">{esc(title)}</div>'
            f'<div class="fchart-wrap">{"".join(rows)}</div>'
        )

    geo_html = _segment_bars(geo, "Revenue by Geography", NAVY)
    biz_html = _segment_bars(biz, "Revenue by Business Segment", ORANGE)

    if geo_html and biz_html:
        return f'<div class="dual-chart">{geo_html}{biz_html}</div>'
    return geo_html or biz_html


# ── Annual Report Highlights ──────────────────────────────────────────────────

def ar_highlights_section(annual_report: dict) -> str:
    highlights = annual_report.get("highlights", [])
    mda = annual_report.get("mda_snippet", "")

    if not highlights and not mda:
        return no_data("No highlights extracted from annual report")

    items = "".join(
        f'<div style="display:flex;gap:12px;padding:9px 0;border-bottom:1px solid {BORDER}">'
        f'<span style="color:{GOLD};flex-shrink:0;font-size:16px">◆</span>'
        f'<span style="font-size:13px;line-height:1.6;color:#1e293b">{esc(h)}</span>'
        f'</div>'
        for h in highlights[:8]
    )

    mda_html = ""
    if mda:
        mda_html = (
            f'<div style="margin-top:16px;padding:16px;background:{LIGHT};'
            f'border-left:4px solid {NAVY};border-radius:0 10px 10px 0">'
            f'<div style="font-size:11px;font-weight:700;color:{GREY};margin-bottom:8px;letter-spacing:1px">FROM MD&A</div>'
            f'<div style="font-size:13px;line-height:1.7;color:#374151">{esc(mda)}</div>'
            f'</div>'
        )

    return f'<div>{items}</div>{mda_html}'
