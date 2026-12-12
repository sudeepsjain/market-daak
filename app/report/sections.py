"""
HTML section renderers — one function per report section.
All functions return an HTML string fragment.
"""

from app.report.helpers import (
    AMBER, BORDER, DARK, GREEN, GREY, GOLD, LIGHT, MID, NAVY,
    ORANGE, RED, TEAL, WHITE,
    esc, no_data, price_date, stat_grid, tf,
    verdict_pill, progress_bar, parse_mcap_cr, risk_gauge_svg,
)
from app.report.report_labels import get_labels


# ── Hero section ──────────────────────────────────────────────────────────────

def hero_section(
    ticker: str,
    company_name: str,
    quote: dict,
    technicals: dict,
    fundamentals: dict,
    ai_data: dict,
    tier: str,
    language: str = "english",
) -> str:
    lbl       = get_labels(language)
    change    = quote.get("change_percent", 0) or 0
    net       = quote.get("net_change", 0) or 0
    sign      = "+" if change >= 0 else ""
    chg_color = "#4ade80" if change >= 0 else "#f87171"
    cmp       = quote.get("last_price", 0)
    closed_on = price_date(quote)
    cmp_label = lbl["close_label"] + (f" · {closed_on}" if closed_on else "")

    vdict = ai_data.get("verdict", "NEUTRAL")
    verdict_html = verdict_pill(vdict)

    stat_boxes = [
        (lbl["day_high"],  f"₹{quote['high']:,.2f}"        if quote.get("high")         else "—", ""),
        (lbl["day_low"],   f"₹{quote['low']:,.2f}"          if quote.get("low")          else "—", ""),
        (lbl["week_high"], f"₹{quote['week_high_52']:,.2f}" if quote.get("week_high_52") else "—", ""),
        (lbl["week_low"],  f"₹{quote['week_low_52']:,.2f}"  if quote.get("week_low_52")  else "—", ""),
    ]
    boxes_html = "".join(
        f'<div class="hero-stat-box">'
        f'<div class="hero-stat-box-label">{lbl}</div>'
        f'<div class="hero-stat-box-value">{val}</div>'
        f'{"<div class=hero-stat-box-sub>" + esc(sub) + "</div>" if sub else ""}'
        f'</div>'
        for lbl, val, sub in stat_boxes
    )

    display_name = company_name if company_name != ticker else ""

    return f"""
<div class="hero">
  <div class="hero-inner">
    <div class="hero-top">
      <div class="hero-company">
        <div class="hero-ticker">{esc(ticker)}</div>
        {"<div class='hero-company-name'>" + esc(display_name) + "</div>" if display_name else ""}
        {verdict_html}
      </div>
      <div class="hero-cmp-block">
        <div class="hero-cmp-label">{cmp_label}</div>
        <div class="hero-cmp-price">₹{cmp:,.2f}</div>
        <div class="hero-cmp-change" style="color:{chg_color}">
          {sign}{net:,.2f} &nbsp;({sign}{change}%)
        </div>
      </div>
    </div>
    <div class="hero-stats">{boxes_html}</div>
  </div>
</div>"""


# ── Key metrics strip ─────────────────────────────────────────────────────────

def key_metrics_strip(quote: dict, technicals: dict, fundamentals: dict) -> str:
    cmp    = quote.get("last_price", 0)
    mcap   = fundamentals.get("market_cap", "—") if fundamentals else "—"
    pe     = fundamentals.get("pe_ratio", "—") if fundamentals else "—"
    sec_pe = fundamentals.get("sector_pe") if fundamentals else None
    vr     = technicals.get("volume_ratio", 1.0) or 1.0
    vol_sig = technicals.get("volume_signal", "Normal")
    vol_color = "#dcfce7" if vol_sig == "High" else ("#fee2e2" if vol_sig == "Low" else "#f0f7ff")

    pe_f   = tf(pe)
    sec_pe_f = tf(sec_pe)
    pe_color = NAVY
    pe_sub = ""
    if pe_f and sec_pe_f:
        if pe_f < sec_pe_f:
            pe_color = GREEN
            pe_sub = f"vs sector {sec_pe_f:.1f} — cheaper"
        elif pe_f > sec_pe_f:
            pe_color = RED
            pe_sub = f"vs sector {sec_pe_f:.1f} — premium"
        else:
            pe_sub = f"in line with sector"

    def metric(icon_bg: str, icon: str, label: str, value: str, sub: str = "") -> str:
        return (
            f'<div class="metric-card">'
            f'<div class="metric-icon" style="background:{icon_bg}">{icon}</div>'
            f'<div class="metric-body">'
            f'<div class="metric-label">{esc(label)}</div>'
            f'<div class="metric-value">{value}</div>'
            f'{"<div class=metric-sub>" + esc(sub) + "</div>" if sub else ""}'
            f'</div>'
            f'</div>'
        )

    return (
        f'<div class="metrics-strip">'
        + metric("#dbeafe", "🏢", "Market Cap", esc(str(mcap)), "NSE listed")
        + metric("#fef9c3", "📊", "P/E Ratio", f'<span style="color:{pe_color}">{esc(str(pe))}</span>', pe_sub)
        + metric("#dcfce7", "📅", "52W Range",
                 f"₹{quote.get('week_low_52') or 0:,.0f} – ₹{quote.get('week_high_52') or 0:,.0f}",
                 f"CMP ₹{cmp:,.0f}")
        + metric(vol_color, "📈", "Volume Signal", esc(vol_sig), f"{vr:.1f}x 10-day avg")
        + f'</div>'
    )


# ── Company characterization ──────────────────────────────────────────────────

def company_characterization(ai_data: dict, fundamentals: dict | None = None, language: str = "english") -> str:
    char = ai_data.get("characterization", "")
    # Supplement with yfinance long business summary if available and char is short
    yf_desc = (fundamentals or {}).get("company_description", "")
    if yf_desc and (not char or len(char) < 100):
        char = yf_desc[:600]  # Use yfinance description as fallback
    if not char:
        return ""
    vnote = ai_data.get("verdict_note", "")
    note_html = (
        f'<div style="font-size:11px;color:{GOLD};opacity:.8;margin-top:8px">{esc(vnote)}</div>'
        if vnote else ""
    )
    sector = (fundamentals or {}).get("yf_sector", "")
    industry = (fundamentals or {}).get("yf_industry", "")
    sector_html = (
        f'<div style="font-size:11px;color:rgba(255,255,255,.5);margin-top:6px">'
        f'Sector: {esc(sector)} &nbsp;•&nbsp; Industry: {esc(industry)}'
        f'</div>'
        if sector or industry else ""
    )
    lbl = get_labels(language)
    return (
        f'<div class="char-box">'
        f'<div class="char-box-label">&#128202; {lbl["about_company"]}</div>'
        f'<div class="char-box-text">{esc(char)}</div>'
        f'{sector_html}'
        f'{note_html}'
        f'</div>'
    )


# ── Volume signal ─────────────────────────────────────────────────────────────

def volume_signal(quote: dict, t: dict) -> str:
    ratio   = t.get("volume_ratio", 1.0) or 1.0
    signal  = t.get("volume_signal", "Normal")
    today   = t.get("today_volume", 0)
    avg10   = t.get("avg_volume_10", 0)
    sig_color = GREEN if signal == "High" else (RED if signal == "Low" else GREY)
    bar_pct   = min(ratio / 3.0 * 100, 100)
    if signal == "High" and ratio >= 2.5:
        desc = (
            f"Volume is running at <b>{ratio:.1f}x</b> the 10-day average — exceptionally strong participation. "
            f"This level of activity usually reflects institutional buying or selling, or a significant news catalyst. "
            f"High-volume price moves are significantly more reliable than low-volume ones: the market is telling you something with conviction. "
            f"Watch whether price can hold its direction through the session close."
        )
    elif signal == "High":
        desc = (
            f"Volume at <b>{ratio:.1f}x</b> the 10-day average shows meaningfully above-average market interest in today's session. "
            f"This raises the credibility of the price move — more participants are involved, which typically means the direction has better follow-through potential. "
            f"Above-average volume is one of the key confirmation signals technical traders look for."
        )
    elif signal == "Low":
        desc = (
            f"Volume at only <b>{ratio:.1f}x</b> the 10-day average means today's session has thin participation. "
            f"Low-volume moves are unreliable: without sufficient buyers or sellers backing the move, prices often reverse once normal activity resumes. "
            f"Be cautious about reading too much into today's direction until volume confirms with a higher-activity session."
        )
    else:
        desc = (
            f"Volume at <b>{ratio:.1f}x</b> the 10-day average is within the normal range — no unusual institutional activity today. "
            f"The price move reflects ordinary retail-driven trading without a strong directional signal from large players. "
            f"This is a baseline session: neither confirming nor contradicting the existing trend."
        )
    return f"""
<div class="vol-bar-wrap">
  <span class="vol-badge" style="background:{sig_color}">{signal}</span>
  <div class="vol-ratio-bar">
    <div style="font-size:11px;font-weight:700;color:{MID}">{ratio:.1f}x today's avg (10-day)</div>
    <div class="vol-bar-track">
      <div class="vol-bar-fill" style="width:{bar_pct:.0f}%;background:{sig_color}"></div>
    </div>
  </div>
  <div class="vol-detail">
    <div>Today: <b>{today:,}</b> shares</div>
    <div>10-day avg: <b>{avg10:,}</b> shares</div>
  </div>
</div>
<div class="interp-panel"><span class="interp-icon">📊</span><div class="interp-text">{desc}</div></div>"""


# ── Trend indicators ──────────────────────────────────────────────────────────

def trend_indicators(t: dict) -> str:
    trend   = t.get("trend_signal", "Neutral")
    rsi     = t.get("rsi14")
    rsi_sig = t.get("rsi_signal", "Neutral")
    trend_c = GREEN if trend == "Bullish" else (RED if trend == "Bearish" else GREY)
    rsi_c   = RED if rsi and rsi >= 70 else (GREEN if rsi and rsi <= 30 else TEAL)
    pvm20   = (t.get("price_vs_ma20") or "—").capitalize()
    pvm50   = (t.get("price_vs_ma50") or "—").capitalize()
    pvm20_c = GREEN if pvm20 == "Above" else (RED if pvm20 == "Below" else GREY)
    pvm50_c = GREEN if pvm50 == "Above" else (RED if pvm50 == "Below" else GREY)

    def fp(v): return f"₹{v:,.2f}" if v else "—"

    pills = [
        (trend_c,  f"Overall: {trend}"),
        (rsi_c,    f"RSI(14): {rsi if rsi else '—'} — {rsi_sig}"),
        (pvm20_c,  f"vs MA20: {pvm20}"),
        (pvm50_c,  f"vs MA50: {pvm50}"),
    ]
    pills_html = "".join(
        f'<span class="trend-pill" style="background:{c}">{lbl}</span>'
        for c, lbl in pills
    )
    ma_rows = [
        ("MA 20",   fp(t.get("ma20")),   f"Price is <b style='color:{pvm20_c}'>{pvm20}</b> this level"),
        ("MA 50",   fp(t.get("ma50")),   f"Price is <b style='color:{pvm50_c}'>{pvm50}</b> this level"),
        ("MA 200",  fp(t.get("ma200")) if t.get("ma200") else "N/A",
         "Institutional benchmark — long-term trend filter"),
    ]
    rows_html = "".join(
        f'<tr><td class="lbl">{lbl}</td><td class="val"><b>{val}</b></td><td class="ma-tip">{tip}</td></tr>'
        for lbl, val, tip in ma_rows
    )
    if rsi:
        if rsi >= 75:
            rsi_note = (
                f"RSI at <b>{rsi}</b> is deeply overbought — the stock has risen too fast and momentum is stretched. "
                f"Stocks rarely stay above RSI 70 for long without a pullback or consolidation. "
                f"This doesn't mean sell immediately, but chasing the price at these RSI levels carries elevated risk of mean-reversion."
            )
        elif rsi >= 70:
            rsi_note = (
                f"RSI at <b>{rsi}</b> is in overbought territory (above 70). "
                f"Momentum is strong, but the stock may be due for a pause or shallow pullback to digest gains. "
                f"Overbought doesn't mean reversal — in strong uptrends, RSI can stay elevated for weeks."
            )
        elif rsi <= 25:
            rsi_note = (
                f"RSI at <b>{rsi}</b> is deeply oversold — sellers have driven the stock well below fair value on momentum metrics. "
                f"Historically, RSI below 30 precedes a bounce or at least a stabilisation period. "
                f"This is a potential value entry zone for contrarian traders, though always confirm with support levels before acting."
            )
        elif rsi <= 30:
            rsi_note = (
                f"RSI at <b>{rsi}</b> signals oversold conditions — selling pressure has been dominant. "
                f"Stocks in this zone often attract buyers looking for a bounce. "
                f"Watch for a candlestick reversal pattern or volume pickup as a confirmation signal."
            )
        else:
            rsi_note = (
                f"RSI at <b>{rsi}</b> is in the neutral 30–70 zone ({rsi_sig.lower()} bias). "
                f"No extreme overbought or oversold conditions — the stock has room to move in either direction. "
                f"Direction will likely be determined by the next high-volume session or a news catalyst."
            )
    else:
        rsi_note = "RSI data unavailable for this session."

    cmp_t = t.get("cmp")
    ma200 = t.get("ma200")
    if pvm20 == "Above" and pvm50 == "Above":
        above_ma200 = cmp_t and ma200 and cmp_t > ma200
        ma_note = (
            f"Price is above both MA20 and MA50 — a bullish MA stack. Short-term momentum (MA20) aligns with medium-term trend (MA50). "
            f"In uptrends, dips to the MA20 are often bought — it acts as a dynamic support level. "
            f"{'The stock is also above MA200, confirming a long-term institutional uptrend.' if above_ma200 else 'A close above MA200 would confirm a long-term uptrend, further strengthening this setup.'}"
        )
    elif pvm20 == "Below" and pvm50 == "Below":
        ma_note = (
            f"Price is below both MA20 and MA50 — a bearish MA stack with short and medium-term momentum both negative. "
            f"In downtrends, bounces to the MA20 are often sold — it acts as overhead resistance. "
            f"A sustained close above MA20 followed by a reclaim of MA50 would be the first real signal of trend reversal."
        )
    elif pvm20 == "Above" and pvm50 == "Below":
        ma_note = (
            f"Price has crossed above MA20 but is still below MA50 — an early recovery signal. "
            f"This is a transitional phase: short-term momentum has turned positive, but the medium-term trend is still against the stock. "
            f"A clean close above MA50 on strong volume would be a meaningful confirmation of trend change."
        )
    else:
        ma_note = (
            f"Price is below MA20 but still above MA50 — short-term weakness within a longer-term uptrend. "
            f"This is often a normal pullback. The MA50 level is the key line to watch as support. "
            f"A breakdown below MA50 would be a more serious deterioration of the technical setup."
        )

    return f"""
<div class="trend-pills">{pills_html}</div>
<table class="ma-table">{rows_html}</table>
<div class="interp-panel"><span class="interp-icon">📉</span><div class="interp-text">{rsi_note}</div></div>
<div class="interp-panel" style="margin-top:8px"><span class="interp-icon">📈</span><div class="interp-text">{ma_note}</div></div>"""


# ── Support & Resistance ──────────────────────────────────────────────────────

def support_resistance(t: dict) -> str:
    sup = t.get("support")
    res = t.get("resistance")
    atr = t.get("atr14")
    cmp = t.get("cmp")
    sup_dist = f"{((cmp - sup) / sup * 100):.1f}% above" if sup and cmp else "—"
    res_dist = f"{((res - cmp) / cmp * 100):.1f}% upside" if res and cmp else "—"
    cards = [
        ("Support Level",    f"₹{sup:,.2f}" if sup else "—",
         f"Price floor (last 20 sessions). CMP is {sup_dist}.", GREEN),
        ("Resistance Level", f"₹{res:,.2f}" if res else "—",
         f"Price ceiling (last 20 sessions). {res_dist} away.",  RED),
        ("ATR (14)",         f"₹{atr:,.2f}" if atr else "—",
         "Average daily price range — higher = more volatile.",  GREY),
    ]
    if sup and res and cmp:
        range_width = res - sup
        range_pct   = range_width / cmp * 100 if cmp else 0
        sr_note = (
            f"<b>Support ₹{sup:,.2f}</b> is the level where buyers have historically stepped in during this stock's recent trading. "
            f"A dip to this zone is often a tradeable bounce point — stop losses are typically placed just below it. "
            f"<b>Resistance ₹{res:,.2f}</b> is where sellers have capped price in recent sessions. "
            f"A clean breakout above resistance on high volume is the most actionable bullish signal. "
            f"The trading range between support and resistance is <b>₹{range_width:,.2f} ({range_pct:.1f}%)</b>. "
            + (f"ATR of ₹{atr:,.2f} means the stock typically moves ₹{atr:,.2f} per day — use this for stop-loss sizing." if atr else "")
        )
    else:
        sr_note = (
            "Support and resistance levels mark where price has historically reversed direction. "
            "Support = floor where buyers step in; Resistance = ceiling where sellers emerge. "
            "Breakouts above resistance or breakdowns below support, on high volume, are the key tradeable signals."
        )
    return stat_grid(cards, 3) + f'<div class="interp-panel"><span class="interp-icon">🎯</span><div class="interp-text">{sr_note}</div></div>'


# ── Financials (replaces fundamentals_section + financial_health) ──────────────

def financials_section(f: dict) -> str:
    if not f:
        return no_data("Fundamental data not available.")

    def v(key): return esc(str(f.get(key))) if f.get(key) is not None else "—"

    # Revenue growth bar
    rev_g  = tf(str(f.get("revenue_growth_yoy", "")).replace("%", "").replace("+", ""))
    prof_g = tf(str(f.get("profit_growth_yoy", "")).replace("%", "").replace("+", ""))
    rev_c  = GREEN if rev_g and rev_g > 10 else (AMBER if rev_g and rev_g > 0 else (RED if rev_g is not None else GREY))
    prof_c = GREEN if prof_g and prof_g > 10 else (AMBER if prof_g and prof_g > 0 else (RED if prof_g is not None else GREY))
    rev_pct  = min(abs(rev_g),  100) if rev_g  is not None else 0
    prof_pct = min(abs(prof_g), 100) if prof_g is not None else 0

    def bar_row(name, val_str, pct, color):
        return (
            f'<div class="fin-bar-row">'
            f'<div class="fin-bar-header">'
            f'<span class="fin-bar-name">{esc(name)}</span>'
            f'<span class="fin-bar-val" style="color:{color}">{val_str}</span>'
            f'</div>'
            f'<div class="fin-bar-track">'
            f'<div class="fin-bar-fill" style="width:{pct:.1f}%;background:{color}"></div>'
            f'</div>'
            f'</div>'
        )

    bars_html = (
        f'<div class="fin-bars-wrap">'
        + bar_row("Revenue Growth (YoY)", v("revenue_growth_yoy"), rev_pct, rev_c)
        + bar_row("Profit Growth (YoY)",  v("profit_growth_yoy"), prof_pct, prof_c)
        + f'</div>'
    )

    # Key ratios
    pe    = tf(f.get("pe_ratio"))
    sec_pe= tf(f.get("sector_pe"))
    pe_c  = GREEN if (pe and sec_pe and pe < sec_pe) else (RED if (pe and sec_pe and pe > sec_pe) else MID)
    pe_val = f'<span style="color:{pe_c};font-weight:700">{v("pe_ratio")}</span>'

    de    = tf(f.get("debt_to_equity"))
    de_c  = GREEN if de is not None and de < 0.5 else (AMBER if de is not None and de < 1.5 else (RED if de is not None else GREY))
    de_val = f'<span style="color:{de_c};font-weight:700">{v("debt_to_equity")}</span>' if de is not None else "—"

    roe_f = tf(str(f.get("roe", "")).replace("%", ""))
    roe_c = GREEN if roe_f and roe_f >= 20 else (AMBER if roe_f and roe_f >= 12 else (RED if roe_f else MID))
    roe_val = f'<span style="color:{roe_c};font-weight:700">{v("roe")}</span>'

    roce_f = tf(str(f.get("roce", "")).replace("%", ""))
    roce_c = GREEN if roce_f and roce_f >= 15 else (AMBER if roce_f and roce_f >= 10 else (RED if roce_f else MID))
    roce_val = f'<span style="color:{roce_c};font-weight:700">{v("roce")}</span>'

    ph_f  = tf(str(f.get("promoter_holding", "")).replace("%", ""))
    ph_c  = GREEN if ph_f and ph_f >= 55 else (AMBER if ph_f and ph_f >= 35 else (RED if ph_f else GREY))
    ph_val = f'<span style="color:{ph_c};font-weight:700">{v("promoter_holding")}</span>'

    cards = [
        ("Market Cap",     v("market_cap"),   "Total company value",                      TEAL),
        ("P/E Ratio",      pe_val,            f"Sector P/E: {v('sector_pe')}",            pe_c or TEAL),
        ("ROE",            roe_val,           ">20% strong  •  >12% adequate  •  <12% weak", roe_c or GREY),
        ("ROCE",           roce_val,          ">15% efficient capital use",               roce_c or GREY),
        ("D/E Ratio",      de_val,            "<0.5 low debt  •  >1.5 high debt",         de_c or GREY),
        ("Promoter Hold.", ph_val,            ">55% = high promoter confidence",          ph_c or GREY),
        ("EPS (TTM)",      v("eps"),          "Earnings per share, last 12 months",       TEAL),
        ("Book Value",     v("book_value"),   "Net assets per share",                     GREY),
        ("Div. Yield",     v("dividend_yield"), "Annual dividend as % of price",          AMBER),
    ]

    # Build contextual interpretation paragraph
    interp_parts = []
    if pe and sec_pe:
        diff_pct = (pe - sec_pe) / sec_pe * 100
        if diff_pct <= -15:
            interp_parts.append(
                f"At a P/E of <b>{pe:.1f}x</b> vs sector average <b>{sec_pe:.1f}x</b>, this stock trades at a "
                f"<b style='color:{GREEN}'>{abs(diff_pct):.0f}% discount</b> to its peers. "
                f"A discount this wide could signal undervaluation, a temporary earnings dip, or a structural concern — "
                f"the revenue and profit growth bars above help distinguish which."
            )
        elif diff_pct >= 15:
            interp_parts.append(
                f"At a P/E of <b>{pe:.1f}x</b> vs sector average <b>{sec_pe:.1f}x</b>, this stock commands a "
                f"<b style='color:{RED}'>{diff_pct:.0f}% premium</b> to peers. "
                f"Premium valuations are justified only by consistently superior growth — "
                f"check the revenue and profit bars above to see if growth delivery supports the price."
            )
        else:
            interp_parts.append(
                f"P/E of <b>{pe:.1f}x</b> is broadly in line with the sector average of <b>{sec_pe:.1f}x</b> ({diff_pct:+.0f}%). "
                f"No significant premium or discount — the market is pricing this stock in line with its peers."
            )
    if roe_f:
        if roe_f >= 20:
            interp_parts.append(f"ROE of <b>{roe_f:.1f}%</b> is strong (benchmark: 20%+) — the company generates excellent returns on shareholder capital.")
        elif roe_f >= 12:
            interp_parts.append(f"ROE of <b>{roe_f:.1f}%</b> is adequate — decent but not exceptional capital efficiency.")
        else:
            interp_parts.append(f"ROE of <b>{roe_f:.1f}%</b> is below the 12% adequacy threshold — the business is not generating strong returns on equity.")
    if de is not None:
        if de < 0.3:
            interp_parts.append(f"D/E ratio of <b>{de:.2f}</b> signals a virtually debt-free balance sheet — low financial risk and strong debt headroom.")
        elif de >= 2.0:
            interp_parts.append(f"D/E ratio of <b>{de:.2f}</b> is high — the company is significantly leveraged. Monitor interest coverage and cash flow quality closely.")

    valuation_note = " ".join(interp_parts) if interp_parts else (
        "P/E, ROE, and D/E together tell you whether a stock is cheap, whether the business is efficient, "
        "and whether the balance sheet is safe. Cross-reference all three for a complete fundamental picture."
    )
    return bars_html + stat_grid(cards, 3) + f'<div class="interp-panel"><span class="interp-icon">🏦</span><div class="interp-text">{valuation_note}</div></div>'


# backward compat alias
def fundamentals_section(f: dict) -> str:
    return financials_section(f)


def financial_health(f: dict) -> str:
    return financials_section(f)


# ── Pros & Cons ───────────────────────────────────────────────────────────────

def pros_cons_section(ai_data: dict, language: str = "english") -> str:
    pros = ai_data.get("pros", [])
    cons = ai_data.get("cons", [])
    if not pros and not cons:
        return ""

    lbl = get_labels(language)

    def items(lst, icon, icon_color):
        if not lst:
            return f'<li class="pc-list"><span class="pc-icon" style="color:{GREY}">—</span><span>No data available</span></li>'
        return "".join(
            f'<li><span class="pc-icon" style="color:{icon_color}">{icon}</span><span>{esc(p)}</span></li>'
            for p in lst
        )

    return (
        f'<div class="pro-con-grid">'
        f'<div class="pros-col">'
        f'<div class="pc-heading" style="color:{GREEN}">&#10003; {lbl["strengths"]}</div>'
        f'<ul class="pc-list">{items(pros, "✓", GREEN)}</ul>'
        f'</div>'
        f'<div class="cons-col">'
        f'<div class="pc-heading" style="color:{RED}">&#10007; {lbl["risks"]}</div>'
        f'<ul class="pc-list">{items(cons, "✗", RED)}</ul>'
        f'</div>'
        f'</div>'
    )


# ── News ──────────────────────────────────────────────────────────────────────

def news_section(news: dict) -> str:
    label   = news.get("sentiment_label", "—")
    sent_c  = GREEN if label == "Positive" else (RED if label == "Negative" else GREY)
    pos = news.get("positive_count", 0)
    neg = news.get("negative_count", 0)
    neu = news.get("neutral_count", 0)
    counts = (
        f'<span style="color:{GREEN}">▲ {pos} positive</span>&nbsp;&nbsp;'
        f'<span style="color:{RED}">▼ {neg} negative</span>&nbsp;&nbsp;'
        f'<span style="color:{GREY}">— {neu} neutral</span>'
    )
    headlines = news.get("headlines", [])[:5]

    def _dot(sent):
        return "#27ae60" if sent == "positive" else ("#e74c3c" if sent == "negative" else "#94a3b8")

    items_html = "".join(
        f'<div class="news-item">'
        f'<span style="color:{_dot(h.get("sentiment","neutral"))}">'
        f'●</span>&nbsp;{esc(h.get("title",""))}'
        f'&nbsp;<span style="color:#94a3b8;font-size:11px">— {esc(h.get("source",""))} &nbsp; {esc(str(h.get("published","")))}</span>'
        f'</div>'
        for h in headlines
    )
    total = pos + neg + neu
    if label == "Positive":
        news_interp = (
            f"News sentiment is <b style='color:{GREEN}'>positive</b> — {pos} of {total} recent articles carry an optimistic tone. "
            f"Positive news flow often provides a near-term tailwind for price, as retail investors react to headlines. "
            f"However, if the stock has already rallied significantly, positive news may already be priced in."
        )
    elif label == "Negative":
        news_interp = (
            f"News sentiment is <b style='color:{RED}'>negative</b> — {neg} of {total} recent articles carry a cautious or bearish tone. "
            f"Negative sentiment can create short-term selling pressure, especially if the stock is already in a downtrend. "
            f"Watch for stabilisation: stocks that hold price well despite bad news often signal strong underlying demand."
        )
    else:
        news_interp = (
            f"News sentiment is broadly <b>neutral</b> across {total} recent articles. "
            f"No major positive or negative catalyst is dominating the narrative right now. "
            f"Price action in this environment is more likely to be driven by technicals and broader market movement than stock-specific news."
        )
    return (
        f'<div class="news-bar">'
        f'<span>Overall sentiment: <b style="color:{sent_c}">{esc(label)}</b></span>'
        f'<span>{counts}</span>'
        f'</div>'
        f'{items_html}'
        f'<div class="interp-panel" style="margin-top:10px"><span class="interp-icon">📰</span><div class="interp-text">{news_interp}</div></div>'
    )


# ── F&O snapshot ──────────────────────────────────────────────────────────────

def fo_section_basic(fo: dict) -> str:
    pcr     = fo.get("pcr", 0)
    pcr_sig = fo.get("pcr_signal", "Neutral")
    pcr_c   = GREEN if pcr >= 1.2 else (RED if pcr < 0.8 else AMBER)
    pcr_val = f'<span style="color:{pcr_c};font-weight:700">{pcr}</span>'
    mp      = fo.get("max_pain")
    mp_str  = f"₹{mp:,.0f}" if mp else "—"
    ce_str  = f"₹{fo['highest_oi_ce']:,.0f}" if fo.get("highest_oi_ce") else "—"
    pe_str  = f"₹{fo['highest_oi_pe']:,.0f}" if fo.get("highest_oi_pe") else "—"
    cards = [
        ("PCR (Put/Call)",    pcr_val,  f"Signal: {esc(pcr_sig)}  •  >1.2 = bullish", pcr_c or TEAL),
        ("Max Pain Strike",   mp_str,   "Price where most options expire worthless",   NAVY),
        ("Highest OI Call",   ce_str,   "Key resistance level from options market",     RED),
        ("Highest OI Put",    pe_str,   "Key support level from options market",        GREEN),
    ]
    if pcr >= 1.5:
        pcr_interp = (
            f"PCR of <b>{pcr}</b> is notably high — far more puts (hedges/bearish bets) than calls are open. "
            f"Paradoxically, very high PCR is often a contrarian <b style='color:{GREEN}'>bullish signal</b>: when everyone hedges aggressively, market makers typically push price up to expire those puts worthless. "
            f"This is the 'max pain' mechanism in action."
        )
    elif pcr >= 1.2:
        pcr_interp = (
            f"PCR of <b>{pcr}</b> signals a modest put-heavy market — slightly more bearish hedging than call buying. "
            f"A PCR above 1.0 is generally considered <b style='color:{GREEN}'>mildly bullish</b> by options flow analysts, "
            f"as it suggests participants are hedging existing long positions rather than betting on a crash."
        )
    elif pcr < 0.7:
        pcr_interp = (
            f"PCR of <b>{pcr}</b> is quite low — significantly more calls than puts are open. "
            f"Heavy call buying can indicate complacency and overconfidence. "
            f"This is a <b style='color:{RED}'>cautionary signal</b>: when retail traders pile into calls without hedging, reversals often follow."
        )
    else:
        pcr_interp = (
            f"PCR of <b>{pcr}</b> is in the neutral zone. "
            f"Roughly balanced put and call open interest suggests no strong directional bias from options traders. "
            f"Watch the Max Pain level — as expiry approaches, price tends to migrate toward ₹{mp:,.0f} where most contracts expire worthless."
        )
    mp_note = (
        f"The <b>Max Pain</b> strike of <b>₹{mp:,.0f}</b> is where the maximum number of options (both calls and puts) expire worthless. "
        f"Market makers, who are short options, benefit from price landing near this level on expiry. "
        f"In the week leading up to expiry, price often gravitates toward max pain."
    ) if mp else ""
    note = pcr_interp + (" " + mp_note if mp_note else "")
    return f'<div class="fo-note">{note}</div>' + stat_grid(cards, 4)


# ── Risk meter ────────────────────────────────────────────────────────────────

def risk_meter_section(quote: dict, technicals: dict, fundamentals: dict) -> str:
    score = _compute_risk_score(quote, technicals, fundamentals or {})
    gauge = risk_gauge_svg(score)

    if score < 30:
        band_text = (
            f"Risk score of <b>{score}/100</b> — <b style='color:{GREEN}'>Low Risk</b>. "
            f"Technical and fundamental signals are broadly healthy. No major red flags detected. "
            f"Lower-risk setups still require position sizing discipline — they reduce probability of loss, not certainty."
        )
    elif score < 55:
        band_text = (
            f"Risk score of <b>{score}/100</b> — <b style='color:#f59e0b'>Moderate Risk</b>. "
            f"Some caution signals are present but no extreme readings. "
            f"This is a normal range for most actively traded stocks. Standard risk management applies."
        )
    elif score < 70:
        band_text = (
            f"Risk score of <b>{score}/100</b> — <b style='color:{ORANGE}'>Elevated Risk</b>. "
            f"Multiple risk factors have triggered. Tighter stop-losses and smaller position sizes are appropriate. "
            f"Review the specific flags below to understand which risks are most material."
        )
    else:
        band_text = (
            f"Risk score of <b>{score}/100</b> — <b style='color:{RED}'>High Risk</b>. "
            f"Significant risk signals are present across technical and/or fundamental indicators. "
            f"Exercise strong caution. If you hold this stock, ensure your downside is protected with a clear exit plan."
        )

    flags_html = risk_flags(quote, technicals, fundamentals or {})
    return (
        f'<div class="risk-meter-wrap">'
        f'{gauge}'
        f'</div>'
        f'<div class="interp-panel"><span class="interp-icon">⚠️</span><div class="interp-text">{band_text}</div></div>'
        + flags_html
    )


def _compute_risk_score(quote: dict, technicals: dict, f: dict) -> int:
    score = 35

    rsi = technicals.get("rsi14")
    if rsi:
        if rsi >= 75:   score += 20
        elif rsi >= 70: score += 12
        elif rsi <= 25: score += 10
        elif rsi <= 30: score += 5

    de = tf(f.get("debt_to_equity"))
    if de is not None:
        if de >= 2.0:   score += 20
        elif de >= 1.5: score += 12
        elif de >= 1.0: score += 6
        elif de < 0.3:  score -= 10

    trend = technicals.get("trend_signal")
    if trend == "Bearish":  score += 15
    elif trend == "Bullish": score -= 8

    cmp      = quote.get("last_price")
    week_low = quote.get("week_low_52")
    if cmp and week_low and week_low > 0:
        pct_from_low = (cmp - week_low) / week_low
        if pct_from_low < 0.05:   score += 15
        elif pct_from_low < 0.10: score += 8

    vr = technicals.get("volume_ratio", 1.0) or 1.0
    if vr < 0.5: score += 5

    ph_chg = f.get("promoter_holding_change")
    if ph_chg is not None and ph_chg < -2: score += 5

    return max(0, min(100, score))


# ── Scenario section ──────────────────────────────────────────────────────────

def scenario_section(technicals: dict, fundamentals: dict) -> str:
    cmp = technicals.get("cmp", 0)
    if not cmp:
        return no_data("Price data required for scenario analysis.")

    sup = technicals.get("support") or (cmp * 0.9)
    res = technicals.get("resistance") or (cmp * 1.15)

    bear_target = max(sup, cmp * 0.85)
    base_target = cmp + (res - cmp) * 0.65
    bull_target = res * 1.05

    def upside(target):
        pct = (target - cmp) / cmp * 100
        sign = "+" if pct >= 0 else ""
        color = GREEN if pct >= 0 else RED
        return f'<div class="sc-upside" style="color:{color}">{sign}{pct:.1f}% vs CMP</div>'

    def card(cls: str, label: str, icon: str, target: float, assumption: str, horizon: str) -> str:
        return (
            f'<div class="scenario-card {cls}">'
            f'<div class="sc-title">{icon} {label}</div>'
            f'<div class="sc-target">₹{target:,.0f}</div>'
            + upside(target)
            + f'<div class="sc-row"><span class="sc-key">Assumption</span><span class="sc-val">{esc(assumption)}</span></div>'
            + f'<div class="sc-row"><span class="sc-key">Horizon</span><span class="sc-val">{esc(horizon)}</span></div>'
            + f'</div>'
        )

    rev_g = tf(str((fundamentals or {}).get("revenue_growth_yoy", "")).replace("%", "").replace("+", ""))
    base_note = f"{rev_g:.0f}% rev growth" if rev_g else "trend continuation"

    scenario_interp = (
        f"<b>How these scenarios are calculated:</b> "
        f"The <b>Bear Case</b> (₹{bear_target:,.0f}) assumes the stock tests its recent support level "
        f"(₹{sup:,.0f}) — what typically happens during market corrections or disappointing earnings. "
        f"The <b>Base Case</b> (₹{base_target:,.0f}) assumes the current trend continues and the stock moves "
        f"~65% of the way toward resistance over 3–6 months — a realistic continuation scenario. "
        f"The <b>Bull Case</b> (₹{bull_target:,.0f}) assumes a breakout above resistance "
        f"(₹{res:,.0f}) with momentum follow-through — the optimistic but historically achievable scenario. "
        f"These are probability-weighted reference points, not price targets or investment recommendations."
    )
    return (
        f'<div class="interp-panel" style="margin-bottom:16px"><span class="interp-icon">📋</span><div class="interp-text">{scenario_interp}</div></div>'
        + f'<div class="scenario-grid">'
        + card("bear", "Bear Case", "▼", bear_target, "Support holds / macro headwinds", "1–3 months")
        + card("base", "Base Case", "●", base_target, base_note, "3–6 months")
        + card("bull", "Bull Case", "▲", bull_target, "Resistance breakout + momentum", "3–6 months")
        + f'</div>'
        + f'<div class="section-note" style="font-size:10px;color:{GREY};font-style:italic;margin-bottom:8px">'
        + f'Scenario targets are technical projections based on support/resistance levels. '
        + f'Not financial advice. Actual outcomes may vary significantly.</div>'
    )


# ── DCF Calculator (Deep only, interactive JS) ────────────────────────────────

def dcf_calculator(quote: dict, fundamentals: dict) -> str:
    cmp    = quote.get("last_price", 0) or 0
    pe_raw = (fundamentals or {}).get("pe_ratio")
    pe     = tf(pe_raw) or 25.0

    rev_g  = tf(str((fundamentals or {}).get("revenue_growth_yoy", "")).replace("%", "").replace("+", ""))
    default_cagr = max(0, min(40, int(rev_g))) if rev_g else 12

    # Implied EPS
    eps = cmp / pe if pe else 0

    return f"""
<div class="dcf-calc-card">
  <div class="dcf-intro">
    Estimate a target price using a simplified EPS-based DCF.
    Adjust the sliders to model bull, base, and bear outcomes over a 3-year horizon.
    The bear/bull scenarios automatically apply ±8% / +10% to your base CAGR assumption.
  </div>
  <div class="dcf-assumptions">
    <b>Fixed inputs:</b> &nbsp;
    Current CMP = ₹{cmp:,.2f} &nbsp;|&nbsp;
    Implied EPS = ₹{eps:,.2f} (CMP ÷ P/E {pe:.1f}) &nbsp;|&nbsp;
    Horizon = 3 years &nbsp;|&nbsp;
    Discount rate = 12% WACC (not applied in this simplified model — terminal P/E approach)
  </div>
  <div class="dcf-sliders">
    <div class="dcf-slider-row">
      <div class="dcf-slider-header">
        <span class="dcf-slider-label">Base EPS CAGR (%)</span>
        <span class="dcf-slider-val" id="show-cagr">{default_cagr}%</span>
      </div>
      <input type="range" id="sl-cagr" min="0" max="40" step="1"
             value="{default_cagr}" oninput="calcDCF()">
    </div>
    <div class="dcf-slider-row">
      <div class="dcf-slider-header">
        <span class="dcf-slider-label">Exit P/E Multiple</span>
        <span class="dcf-slider-val" id="show-exitpe">{pe:.0f}x</span>
      </div>
      <input type="range" id="sl-exitpe" min="5" max="80" step="1"
             value="{pe:.0f}" oninput="calcDCF()">
    </div>
  </div>
  <div class="dcf-output-grid">
    <div class="dcf-result-card bear">
      <div class="dcf-result-label" style="color:{RED}">▼ Bear Case</div>
      <div class="dcf-result-price" id="price-bear" style="color:{RED}">—</div>
      <div class="dcf-result-upside" id="upside-bear">—</div>
    </div>
    <div class="dcf-result-card base">
      <div class="dcf-result-label" style="color:{NAVY}">● Base Case</div>
      <div class="dcf-result-price" id="price-base" style="color:{NAVY}">—</div>
      <div class="dcf-result-upside" id="upside-base">—</div>
    </div>
    <div class="dcf-result-card bull">
      <div class="dcf-result-label" style="color:{GREEN}">▲ Bull Case</div>
      <div class="dcf-result-price" id="price-bull" style="color:{GREEN}">—</div>
      <div class="dcf-result-upside" id="upside-bull">—</div>
    </div>
  </div>
  <div class="dcf-note">
    Simplified model: Target = EPS × (1+CAGR)³ × Exit P/E. Bear CAGR = base−8%, Bull CAGR = base+10%.
    Not financial advice. Use as one of many inputs, not a standalone signal.
  </div>
</div>
<script>
(function() {{
  var CMP = {cmp};
  var PE  = {pe};
  var EPS = PE > 0 ? CMP / PE : 0;
  function fmt(n) {{
    return '₹' + Math.round(n).toLocaleString('en-IN');
  }}
  function pctFmt(n) {{
    var s = n >= 0 ? '+' : '';
    return s + n.toFixed(1) + '%';
  }}
  window.calcDCF = function() {{
    var baseCagr  = parseFloat(document.getElementById('sl-cagr').value)   / 100;
    var exitPE    = parseFloat(document.getElementById('sl-exitpe').value);
    document.getElementById('show-cagr').textContent   = (baseCagr * 100).toFixed(0) + '%';
    document.getElementById('show-exitpe').textContent = exitPE.toFixed(0) + 'x';
    var scenarios = [
      {{ key: 'bear', cagr: Math.max(0, baseCagr - 0.08) }},
      {{ key: 'base', cagr: baseCagr }},
      {{ key: 'bull', cagr: baseCagr + 0.10 }},
    ];
    scenarios.forEach(function(sc) {{
      var eps3   = EPS * Math.pow(1 + sc.cagr, 3);
      var target = eps3 * exitPE;
      var upside = (target - CMP) / CMP * 100;
      document.getElementById('price-'  + sc.key).textContent  = fmt(target);
      var uEl = document.getElementById('upside-' + sc.key);
      uEl.textContent = pctFmt(upside);
      uEl.style.color = upside >= 0 ? '{GREEN}' : '{RED}';
    }});
  }};
  calcDCF();
}})();
</script>"""


# ── AI Summary section ────────────────────────────────────────────────────────

def ai_summary_section(ai_data: dict, tier: str, language: str) -> str:
    from app.config import SUPPORTED_LANGUAGES
    base_label = {
        "basic": "AI SNAPSHOT",
        "full":  "AI MARKET SUMMARY",
        "deep":  "AI DEEP NARRATIVE",
    }.get(tier, "AI SUMMARY")
    tier_desc = {
        "basic": "A concise technical snapshot generated by Claude AI based on price, volume, and momentum data.",
        "full":  "A comprehensive AI-generated summary covering technicals, fundamentals, news sentiment, and F&amp;O signals.",
        "deep":  "A detailed AI-generated pre-trade dossier synthesizing all available data — technicals, fundamentals, shareholding, news, and options flow.",
    }.get(tier, "AI-generated market analysis.")
    lang_display = SUPPORTED_LANGUAGES.get(language, "").upper()
    ai_label = f"&#129302; {base_label}{'  •  ' + lang_display if lang_display else ''}"
    summary = ai_data.get("summary", "")
    return (
        f'<div class="ai-box">'
        f'<div class="ai-label">{ai_label}</div>'
        f'<div style="font-size:10px;color:rgba(255,255,255,.4);margin-bottom:10px;font-style:normal">{tier_desc}</div>'
        f'<div class="ai-body">{esc(summary)}</div>'
        f'</div>'
    )


# ── Candlestick chart wrapper ─────────────────────────────────────────────────

def candlestick_html(chart_b64: str) -> str:
    return (
        f'<div style="margin:12px 0;border-radius:{8}px;overflow:hidden">'
        f'<img src="data:image/png;base64,{chart_b64}" '
        f'style="width:100%;display:block;border-radius:8px">'
        f'</div>'
    )


# ── Extended technicals (deep) ────────────────────────────────────────────────

def extended_technicals(t: dict) -> str:
    def fp(v): return f"₹{v:,.2f}" if v else "—"

    macd_h  = t.get("macd_hist") or 0
    macd_c  = GREEN if macd_h > 0 else RED
    macd_val = (
        f'<span style="color:{macd_c};font-weight:700">{t.get("macd","—")}</span> '
        f'/ Sig: {t.get("macd_signal","—")} / Hist: {t.get("macd_hist","—")}'
    )
    adx   = t.get("adx14")
    adx_c = GREEN if adx and adx >= 25 else (AMBER if adx and adx >= 20 else GREY)
    adx_val = (
        f'<span style="color:{adx_c};font-weight:700">{adx if adx else "—"}</span> '
        f'({t.get("adx_signal","—")}) &nbsp; +DI: {t.get("plus_di","—")} / -DI: {t.get("minus_di","—")}'
    )
    sk, sd  = t.get("stoch_k"), t.get("stoch_d")
    stch_c  = RED if sk and sk >= 80 else (GREEN if sk and sk <= 20 else TEAL)
    stch_val = (
        f'<span style="color:{stch_c};font-weight:700">K: {sk if sk else "—"}</span>'
        f' / D: {sd if sd else "—"} ({t.get("stoch_signal","—")})'
    )
    cmp, bbu, bbl = t.get("cmp"), t.get("bb_upper"), t.get("bb_lower")
    bb_pos = ""
    if cmp and bbu and bbl:
        if cmp >= bbu:   bb_pos = f" — <span style='color:{RED}'>Near upper band (overbought)</span>"
        elif cmp <= bbl: bb_pos = f" — <span style='color:{GREEN}'>Near lower band (oversold)</span>"
        else:            bb_pos = f" — <span style='color:{TEAL}'>Inside bands (normal range)</span>"
    bb_val = f"{fp(bbl)} / {fp(t.get('bb_mid'))} / {fp(bbu)}{bb_pos}"

    cards = [
        ("MACD (12,26,9)",      macd_val, "Positive histogram = buying pressure",   macd_c or TEAL),
        ("ADX (14)",            adx_val,  ">25 = strong trend, <20 = ranging",       adx_c),
        ("Stochastic RSI",      stch_val, "K>80 = overbought, K<20 = oversold",      stch_c),
        ("Bollinger Bands",     bb_val,   "Band width shows current volatility",      TEAL),
    ]
    return stat_grid(cards, 2)


# ── Sector comparison (deep) ──────────────────────────────────────────────────

def sector_comparison(f: dict) -> str:
    peers = f.get("peers")
    if not peers:
        return no_data("Sector peer data not available for this stock.")
    co_pe  = tf(f.get("pe_ratio"))
    sec_pe = tf(f.get("sector_pe"))
    gauge = ""
    if co_pe and sec_pe and sec_pe != 0:
        delta     = (co_pe - sec_pe) / sec_pe * 100
        val_label = "Undervalued" if delta <= -10 else ("Premium" if delta >= 10 else "In-line")
        val_c     = GREEN if delta <= -10 else (RED if delta >= 10 else AMBER)
        sign      = "+" if delta >= 0 else ""
        gauge = (
            f'<div style="background:#f0f7ff;border:1px solid {BORDER};border-radius:8px;'
            f'padding:10px 14px;margin-bottom:10px;font-size:12px">'
            f'Stock P/E: <b>{f.get("pe_ratio","—")}</b> &nbsp;|&nbsp; '
            f'Sector P/E: <b>{f.get("sector_pe","—")}</b> &nbsp;|&nbsp; '
            f'<span style="color:{val_c};font-weight:700">{sign}{delta:.1f}% — {val_label}</span>'
            f'</div>'
        )
    # Support both old format (roe/rev_var) and new format (mcap/sales_var/profit_var)
    has_new_fmt = any("sales_var" in p for p in peers)

    if has_new_fmt:
        rows = "".join(
            f'<tr>'
            f'<td><b>{esc(p.get("name","—"))}</b></td>'
            f'<td>{esc(p.get("pe","—"))}</td>'
            f'<td>{esc(p.get("mcap","—"))}</td>'
            f'<td>{esc(p.get("roce","—"))}</td>'
            f'<td style="color:{"#27ae60" if (p.get("profit_var","—") not in ("—","") and _safe_float(p.get("profit_var","")) and _safe_float(p.get("profit_var","")) > 0) else "#e74c3c"}">'
            f'{esc(p.get("profit_var","—"))}%</td>'
            f'<td style="color:{"#27ae60" if (p.get("sales_var","—") not in ("—","") and _safe_float(p.get("sales_var","")) and _safe_float(p.get("sales_var","")) > 0) else "#e74c3c"}">'
            f'{esc(p.get("sales_var","—"))}%</td>'
            f'</tr>'
            for p in peers
        )
        tbl = (
            f'<table class="peers-table">'
            f'<thead><tr><th>Company</th><th>P/E</th><th>Mkt Cap (Cr)</th><th>ROCE%</th><th>Profit Var%</th><th>Sales Var%</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
        )
    else:
        rows = "".join(
            f'<tr>'
            f'<td><b>{esc(p.get("name","—"))}</b></td>'
            f'<td>{esc(p.get("pe","—"))}</td>'
            f'<td>{esc(p.get("roe","—"))}</td>'
            f'<td>{esc(p.get("roce","—"))}</td>'
            f'<td>{esc(p.get("rev_var","—"))}</td>'
            f'</tr>'
            for p in peers
        )
        tbl = (
            f'<table class="peers-table">'
            f'<thead><tr><th>Company</th><th>P/E</th><th>ROE%</th><th>ROCE%</th><th>Rev Var%</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
        )

    return gauge + tbl


def _safe_float(s: str) -> float | None:
    try:
        return float(str(s).replace(",", "").replace("%", "").strip())
    except (ValueError, TypeError):
        return None


# ── Shareholding trend (deep) ─────────────────────────────────────────────────

def shareholding_trend(f: dict) -> str:
    qtrs = f.get("shareholding_quarters")
    hdr  = f"vs {qtrs[-2]}" if qtrs and len(qtrs) >= 2 else "vs prev quarter"

    def sh_card(label, val_key, chg_key, accent):
        val = f.get(val_key)
        chg = f.get(chg_key)
        if val is None:
            return (
                f'<div class="sh-card" style="border-top:3px solid {GREY}">'
                f'<div class="sh-label">{label}</div>'
                f'<div class="sh-value" style="color:{GREY}">—</div>'
                f'<div class="sh-change" style="color:{GREY}">No data</div>'
                f'</div>'
            )
        chg_html = ""
        if chg is not None:
            c     = GREEN if chg > 0 else (RED if chg < 0 else GREY)
            arrow = "▲" if chg > 0 else ("▼" if chg < 0 else "—")
            chg_html = f'<div class="sh-change" style="color:{c}">{arrow} {abs(chg):.2f}% {hdr}</div>'
        return (
            f'<div class="sh-card" style="border-top:3px solid {accent}">'
            f'<div class="sh-label">{label}</div>'
            f'<div class="sh-value">{esc(str(val))}</div>'
            f'{chg_html}'
            f'</div>'
        )

    note = (
        f'<div class="section-note" style="font-size:11px;color:{GREY};font-style:italic;margin-bottom:10px">'
        f'Shareholding as of latest available quarter. Change shown vs previous quarter.</div>'
    )
    cards = (
        sh_card("Promoter Holding", "promoter_holding", "promoter_holding_change", NAVY)
        + sh_card("FII Holding",    "fii_holding",      "fii_holding_change",      TEAL)
        + sh_card("DII Holding",    "dii_holding",      "dii_holding_change",      ORANGE)
    )
    return note + f'<div class="sh-grid">{cards}</div>'


# ── Mutual fund exposure (deep) ───────────────────────────────────────────────

def mf_exposure(f: dict) -> str:
    breakdown = f.get("mf_breakdown")

    # If we have the institutional breakdown from Tickertape, show a rich breakdown
    if breakdown:
        mf_pct   = breakdown.get("mutual_fund", 0)
        fi_pct   = breakdown.get("foreign_inst", 0)
        ins_pct  = breakdown.get("insurance",   0)
        ret_pct  = breakdown.get("retail",      0)
        prm_pct  = breakdown.get("promoter",    0)
        oth_pct  = breakdown.get("other_di",    0)

        def _bar(label, pct, color):
            bar_w = min(pct / 50 * 100, 100)  # scale: 50% = full bar
            return (
                f'<div class="fin-bar-row">'
                f'<div class="fin-bar-header">'
                f'<span class="fin-bar-name">{label}</span>'
                f'<span class="fin-bar-val" style="color:{color}">{pct:.1f}%</span>'
                f'</div>'
                f'<div class="fin-bar-track">'
                f'<div class="fin-bar-fill" style="width:{bar_w:.0f}%;background:{color}"></div>'
                f'</div>'
                f'</div>'
            )

        bars = (
            _bar("Promoters", prm_pct, NAVY)
            + _bar("Foreign Institutions (FII)", fi_pct, TEAL)
            + _bar("Mutual Funds", mf_pct, GOLD)
            + _bar("Insurance Companies", ins_pct, ORANGE)
            + _bar("Retail Investors", ret_pct, GREEN)
            + (_bar("Other Domestic Inst.", oth_pct, GREY) if oth_pct > 0.5 else "")
        )

        total_inst = fi_pct + mf_pct + ins_pct + oth_pct
        interp = (
            f"Mutual Funds hold <b>{mf_pct:.1f}%</b> of this company, "
            f"making them a significant institutional participant. "
            f"Total domestic institutional ownership (MF + Insurance + Other DI) is "
            f"<b>{mf_pct + ins_pct + oth_pct:.1f}%</b>. "
            f"FII (foreign institutions) hold <b>{fi_pct:.1f}%</b>. "
            f"High institutional ownership generally implies better liquidity and research coverage, "
            f"but also means institutional selling can move the price sharply."
        )
        return (
            f'<div class="fin-bars-wrap">{bars}</div>'
            f'<div class="interp-panel"><span class="interp-icon">🏛️</span><div class="interp-text">{interp}</div></div>'
            f'<div class="section-note" style="font-size:10px;color:{GREY};font-style:italic;margin-top:4px">'
            f'Source: Tickertape quarterly disclosure data. '
            f'For individual MF scheme holdings, check Groww, Zerodha Kite, or Moneycontrol.</div>'
        )

    # Fallback: no data
    return no_data(
        "Institutional ownership data not available for this stock. "
        "Check Groww, Zerodha, or Moneycontrol for mutual fund holdings."
    )


# ── Corporate events (deep) ───────────────────────────────────────────────────

def corporate_events(f: dict) -> str:
    events = f.get("corporate_events")
    if not events:
        return no_data("Corporate events data not available. Check NSE/BSE for upcoming actions.")
    rows = "".join(
        f'<tr><td>{esc(e.get("type","—"))}</td><td>{esc(e.get("date","—"))}</td></tr>'
        for e in events
    )
    return (
        f'<table class="events-table">'
        f'<thead><tr><th>Event</th><th>Date</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>'
    )


# ── Options heatmap (deep) ────────────────────────────────────────────────────

def options_heatmap(fo: dict, quote: dict) -> str:
    heatmap  = fo.get("oi_heatmap", [])
    if not heatmap:
        return no_data("Options heatmap data not available.")
    cmp      = quote.get("last_price", 0)
    max_pain = fo.get("max_pain")
    nearby   = [r for r in heatmap if not cmp or abs(r["strike"] - cmp) / cmp <= 0.12]
    nearby   = sorted(nearby, key=lambda x: x["strike"])
    if len(nearby) > 25:
        atm_idx = min(range(len(nearby)), key=lambda i: abs(nearby[i]["strike"] - cmp))
        lo      = max(0, atm_idx - 12)
        nearby  = nearby[lo: lo + 25]
    if not nearby:
        nearby = sorted(heatmap, key=lambda x: x["strike"])[:25]
    max_ce = max((r["ce_oi"] for r in nearby), default=1) or 1
    max_pe = max((r["pe_oi"] for r in nearby), default=1) or 1
    rows_html = ""
    for row in nearby:
        s       = row["strike"]
        ce      = row["ce_oi"]
        pe      = row["pe_oi"]
        is_atm  = bool(cmp) and abs(s - cmp) / cmp < 0.01
        is_mp   = bool(max_pain) and abs(s - max_pain) < 1
        row_cls = "hm-atm" if is_atm else ""
        mp_cls  = " hm-max-pain" if is_mp else ""
        ce_pct  = ce / max_ce * 100
        pe_pct  = pe / max_pe * 100
        ce_bg   = f"linear-gradient(to right,#fecaca {ce_pct:.0f}%,#fff0f0 {ce_pct:.0f}%)"
        pe_bg   = f"linear-gradient(to right,#bbf7d0 {pe_pct:.0f}%,#f0fdf4 {pe_pct:.0f}%)"
        lbl     = " ◄ ATM" if is_atm else (" ◄ Max Pain" if is_mp else "")
        lbl_c   = "#f59e0b" if (is_atm or is_mp) else MID
        rows_html += (
            f'<tr class="{row_cls}{mp_cls}">'
            f'<td style="color:{RED};font-size:11px;background:{ce_bg}">{ce:,}</td>'
            f'<td style="font-weight:700;font-size:12px;text-align:center;color:{lbl_c}">₹{s:,.0f}{lbl}</td>'
            f'<td style="color:{GREEN};font-size:11px;background:{pe_bg}">{pe:,}</td>'
            f'</tr>'
        )
    legend = (
        f'<div style="font-size:10px;color:{GREY};margin-bottom:8px;font-style:italic">'
        f'<span style="color:{RED}">■</span> Call OI = resistance &nbsp;|&nbsp; '
        f'<span style="color:{GREEN}">■</span> Put OI = support &nbsp;|&nbsp; '
        f'<span style="color:#f59e0b">◄ ATM</span> = near current price'
        + (f' &nbsp;|&nbsp; Outlined = Max Pain (₹{max_pain:,.0f})' if max_pain else "")
        + '</div>'
    )
    return (
        legend
        + '<div class="heatmap-wrap">'
        + '<table class="heatmap">'
        + '<thead><tr><th>Call OI (CE)</th><th>Strike</th><th>Put OI (PE)</th></tr></thead>'
        + f'<tbody>{rows_html}</tbody></table></div>'
    )


# ── Risk flags (deep) ─────────────────────────────────────────────────────────

def risk_flags(quote: dict, t: dict, f: dict) -> str:
    flags = []
    rsi = t.get("rsi14")
    if rsi and rsi >= 75:
        flags.append(("danger", "⚠️", "RSI Overbought",
                       f"RSI at {rsi} — significantly above 70. Stock may be overextended."))
    elif rsi and rsi >= 70:
        flags.append(("warn", "⚠️", "RSI in Overbought Zone",
                       f"RSI at {rsi} — above 70. Watch for momentum slowdown."))
    elif rsi and rsi <= 25:
        flags.append(("ok", "💡", "RSI Deeply Oversold",
                       f"RSI at {rsi} — below 25. Potential bounce zone."))
    elif rsi and rsi <= 30:
        flags.append(("ok", "💡", "RSI in Oversold Zone",
                       f"RSI at {rsi} — below 30. Selling exhaustion possible."))

    de = tf(f.get("debt_to_equity"))
    if de is not None and de >= 2.0:
        flags.append(("danger", "🚨", "Very High Debt",
                       f"D/E ratio of {de} is very high. Heavily leveraged — increases risk."))
    elif de is not None and de >= 1.5:
        flags.append(("warn", "⚠️", "High Debt",
                       f"D/E ratio of {de} is above 1.5. Monitor debt serviceability."))
    elif de is not None and de < 0.5:
        flags.append(("ok", "✅", "Low Debt", f"D/E of {de} — strong balance sheet."))

    vr = t.get("volume_ratio", 1.0) or 1.0
    if vr < 0.5:
        flags.append(("warn", "⚠️", "Thin Volume",
                       f"Volume is {vr}x the 10-day average. Low conviction — move may not sustain."))
    elif vr >= 2.0:
        flags.append(("ok", "💡", "High Volume",
                       f"Volume is {vr}x the 10-day average. Strong market participation."))

    trend = t.get("trend_signal")
    if trend == "Bearish":
        flags.append(("warn", "⚠️", "Bearish Trend",
                       "Stock is below MA20, MA50, MA200. All major averages are against price."))
    elif trend == "Bullish":
        flags.append(("ok", "✅", "Bullish Trend",
                       "Stock is above all key moving averages — positive technical setup."))

    cmp       = quote.get("last_price")
    week_low  = quote.get("week_low_52")
    week_high = quote.get("week_high_52")
    if cmp and week_low and (cmp - week_low) / week_low < 0.05:
        flags.append(("danger", "🚨", "Near 52-Week Low",
                       f"CMP ₹{cmp:,.2f} is within 5% of 52W low ₹{week_low:,.2f}. Heavy downside pressure."))
    elif cmp and week_high and (week_high - cmp) / week_high < 0.03:
        flags.append(("ok", "💡", "Near 52-Week High",
                       f"CMP ₹{cmp:,.2f} is within 3% of 52W high ₹{week_high:,.2f}. Watch for resistance."))

    ph_chg  = f.get("promoter_holding_change")
    if ph_chg is not None and ph_chg < -2:
        flags.append(("warn", "⚠️", "Promoter Selling",
                       f"Promoter holding dropped {abs(ph_chg):.2f}% last quarter."))
    elif ph_chg is not None and ph_chg > 1:
        flags.append(("ok", "✅", "Promoter Buying",
                       f"Promoter holding increased {ph_chg:.2f}% last quarter — positive signal."))

    fii_chg = f.get("fii_holding_change")
    if fii_chg is not None and fii_chg < -1.5:
        flags.append(("warn", "⚠️", "FII Outflow",
                       f"FII holding fell {abs(fii_chg):.2f}% — foreign institutions reducing exposure."))
    elif fii_chg is not None and fii_chg > 1.5:
        flags.append(("ok", "✅", "FII Inflow",
                       f"FII holding increased {fii_chg:.2f}% — foreign institutions accumulating."))

    if not flags:
        flags.append(("ok", "✅", "No Major Risk Flags",
                       "All auto-detected signals are within normal ranges."))

    cls_map = {"danger": "risk-danger", "warn": "risk-warn", "ok": "risk-ok"}
    items = "".join(
        f'<div class="risk-item {cls_map.get(lvl, "risk-ok")}">'
        f'<div class="risk-icon">{icon}</div>'
        f'<div class="risk-text"><b>{esc(title)}</b><span>{esc(desc)}</span></div>'
        f'</div>'
        for lvl, icon, title, desc in flags
    )
    return f'<div class="risk-list">{items}</div>'


# ── Legacy alias (price_snapshot kept for any other callers) ──────────────────

def price_snapshot(quote: dict) -> str:
    change    = quote.get("change_percent", 0) or 0
    net       = quote.get("net_change", 0) or 0
    sign      = "+" if change >= 0 else ""
    chg_color = GREEN if change >= 0 else RED
    stats = [
        ("Day High",   f"₹{quote['high']:,.2f}"        if quote.get("high")         else "—", GREEN),
        ("Day Low",    f"₹{quote['low']:,.2f}"          if quote.get("low")          else "—", RED),
        ("52W High",   f"₹{quote['week_high_52']:,.2f}" if quote.get("week_high_52") else "—", TEAL),
        ("52W Low",    f"₹{quote['week_low_52']:,.2f}"  if quote.get("week_low_52")  else "—", TEAL),
        ("Prev Close", f"₹{quote['prev_close']:,.2f}"   if quote.get("prev_close")   else "—", GREY),
        ("Open",       f"₹{quote['open']:,.2f}"         if quote.get("open")         else "—", GREY),
    ]
    stats_html = "".join(
        f'<div class="hero-stat"><div class="hero-stat-label">{lbl}</div>'
        f'<div class="hero-stat-value" style="color:{clr}">{val}</div></div>'
        for lbl, val, clr in stats
    )
    return f"""
<div class="price-hero">
  <div class="hero-cmp">
    <div class="hero-cmp-label">Closing Price</div>
    <div class="hero-cmp-price">₹{quote['last_price']:,.2f}</div>
    <div class="hero-cmp-change" style="color:{chg_color}">{sign}{net:,.2f} ({sign}{change}%)</div>
  </div>
  <div class="hero-stats">{stats_html}</div>
</div>"""
