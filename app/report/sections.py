"""
HTML section renderers — one function per report section.
All functions return an HTML string fragment.
"""

from app.report.helpers import (
    AMBER, BORDER, DARK, GREEN, GREY, LIGHT, MID, NAVY,
    ORANGE, RED, TEAL, WHITE,
    esc, no_data, stat_grid, tf,
)


# ── 1. Price snapshot ─────────────────────────────────────────────────────────

def price_snapshot(quote: dict) -> str:
    change    = quote.get("change_percent", 0) or 0
    net       = quote.get("net_change", 0) or 0
    sign      = "+" if change >= 0 else ""
    chg_color = GREEN if change >= 0 else RED

    stats = [
        ("Day High",   f"₹{quote['high']:,.2f}"        if quote.get("high")          else "—", GREEN),
        ("Day Low",    f"₹{quote['low']:,.2f}"          if quote.get("low")           else "—", RED),
        ("52W High",   f"₹{quote['week_high_52']:,.2f}" if quote.get("week_high_52")  else "—", TEAL),
        ("52W Low",    f"₹{quote['week_low_52']:,.2f}"  if quote.get("week_low_52")   else "—", TEAL),
        ("Prev Close", f"₹{quote['prev_close']:,.2f}"   if quote.get("prev_close")    else "—", GREY),
        ("Open",       f"₹{quote['open']:,.2f}"         if quote.get("open")          else "—", GREY),
    ]
    stats_html = "".join(
        f'<div class="hero-stat">'
        f'<div class="hero-stat-label">{lbl}</div>'
        f'<div class="hero-stat-value" style="color:{clr}">{val}</div>'
        f'</div>'
        for lbl, val, clr in stats
    )

    return f"""
<div class="price-hero">
  <div class="hero-cmp">
    <div class="hero-cmp-label">Current Market Price</div>
    <div class="hero-cmp-price">₹{quote['last_price']:,.2f}</div>
    <div class="hero-cmp-change" style="color:{chg_color}">{sign}{net:,.2f} ({sign}{change}%)</div>
  </div>
  <div class="hero-stats">{stats_html}</div>
</div>"""


# ── 2. Volume signal ──────────────────────────────────────────────────────────

def volume_signal(quote: dict, t: dict) -> str:
    ratio   = t.get("volume_ratio", 1.0) or 1.0
    signal  = t.get("volume_signal", "Normal")
    today   = t.get("today_volume", 0)
    avg10   = t.get("avg_volume_10", 0)

    sig_color = GREEN if signal == "High" else (RED if signal == "Low" else GREY)
    bar_pct   = min(ratio / 3.0 * 100, 100)

    desc = (
        "Volume is significantly above average — strong conviction behind today's move."
        if signal == "High" else
        "Volume is below average — limited participation, signal may be weak."
        if signal == "Low" else
        "Volume is in the normal range."
    )

    return f"""
<div class="vol-bar-wrap">
  <span class="vol-badge" style="background:{sig_color}">{signal}</span>
  <div class="vol-ratio-bar">
    <div style="font-size:11px;font-weight:700;color:{MID}">{ratio}x today's avg (10-day)</div>
    <div class="vol-bar-track">
      <div class="vol-bar-fill" style="width:{bar_pct:.0f}%;background:{sig_color}"></div>
    </div>
  </div>
  <div class="vol-detail">
    <div>Today: <b>{today:,}</b> shares</div>
    <div>10-day avg: <b>{avg10:,}</b> shares</div>
  </div>
</div>
<div style="font-size:11px;color:{MID};margin-bottom:8px;font-style:italic">{desc}</div>"""


# ── 3. Trend indicators ───────────────────────────────────────────────────────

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
        ("MA 20 (20-day avg)",   fp(t.get("ma20")),
         f"Price is <b style='color:{pvm20_c}'>{pvm20}</b> this level"),
        ("MA 50 (50-day avg)",   fp(t.get("ma50")),
         f"Price is <b style='color:{pvm50_c}'>{pvm50}</b> this level"),
        ("MA 200 (200-day avg)", fp(t.get("ma200")) if t.get("ma200") else "N/A (need more data)",
         "Institutional benchmark — trend filter"),
    ]
    rows_html = "".join(
        f'<tr><td class="lbl">{lbl}</td><td class="val"><b>{val}</b></td><td>{tip}</td></tr>'
        for lbl, val, tip in ma_rows
    )

    rsi_explanation = (
        f"RSI of <b>{rsi}</b> signals <b style='color:{rsi_c}'>{rsi_sig}</b> territory. "
        + ("Above 70 = stock may be overbought (overextended upside)." if rsi and rsi >= 70 else
           "Below 30 = stock may be oversold (potential bounce zone)." if rsi and rsi <= 30 else
           "Between 30–70 = momentum is in neutral/healthy range.")
        if rsi else "RSI data unavailable."
    )

    return f"""
<div class="trend-pills">{pills_html}</div>
<table class="ma-table">{rows_html}</table>
<div style="font-size:11px;color:{MID};margin-bottom:8px;font-style:italic">{rsi_explanation}</div>"""


# ── 4. Support & Resistance ───────────────────────────────────────────────────

def support_resistance(t: dict) -> str:
    sup = t.get("support")
    res = t.get("resistance")
    atr = t.get("atr14")
    cmp = t.get("cmp")

    sup_dist = f"{((cmp - sup) / sup * 100):.1f}% above" if sup and cmp else "—"
    res_dist = f"{((res - cmp) / cmp * 100):.1f}% below" if res and cmp else "—"

    cards = [
        ("Support Level",    f"₹{sup:,.2f}" if sup else "—",
         f"Price floor (last 20 sessions). CMP is {sup_dist}.",           GREEN),
        ("Resistance Level", f"₹{res:,.2f}" if res else "—",
         f"Price ceiling (last 20 sessions). {res_dist} upside.",          RED),
        ("ATR (14)",         f"₹{atr:,.2f}" if atr else "—",
         "Average daily price swing — higher = more volatile.",            GREY),
    ]
    return stat_grid(cards, 3)


# ── 5. Fundamentals ───────────────────────────────────────────────────────────

def fundamentals_section(f: dict) -> str:
    def v(key): return esc(str(f.get(key))) if f.get(key) is not None else "—"

    pe     = tf(f.get("pe_ratio"))
    sec_pe = tf(f.get("sector_pe"))
    pe_c   = GREEN if (pe and sec_pe and pe < sec_pe) else (RED if (pe and sec_pe and pe > sec_pe) else MID)
    pe_val = f'<span style="color:{pe_c};font-weight:700">{v("pe_ratio")}</span>'

    de    = tf(f.get("debt_to_equity"))
    de_c  = GREEN if de is not None and de < 0.5 else (AMBER if de is not None and de < 1.5 else RED)
    de_val = f'<span style="color:{de_c};font-weight:700">{v("debt_to_equity")}</span>' if de is not None else "—"

    roe_f = tf(str(f.get("roe", "")).replace("%", ""))
    roe_c = GREEN if roe_f and roe_f >= 20 else (AMBER if roe_f and roe_f >= 12 else (RED if roe_f else MID))
    roe_val = f'<span style="color:{roe_c};font-weight:700">{v("roe")}</span>'

    cards = [
        ("Market Cap", v("market_cap"),  "Total company value",                                  TEAL),
        ("P/E Ratio",  pe_val,           f"Sector avg P/E: {v('sector_pe')} — green = cheaper", pe_c or TEAL),
        ("ROE",        roe_val,          ">20% = strong  •  >12% = adequate  •  <12% = weak",   roe_c or GREY),
        ("D/E Ratio",  de_val,           "<0.5 = low debt  •  >1.5 = high debt",                 de_c or GREY),
        ("EPS (TTM)",  v("eps"),         "Profit per share, last 12 months",                     TEAL),
    ]
    return stat_grid(cards, 3)


# ── 6. Financial health ───────────────────────────────────────────────────────

def financial_health(f: dict) -> str:
    def v(key): return esc(str(f.get(key))) if f.get(key) is not None else "—"

    rev_g  = tf(str(f.get("revenue_growth_yoy", "")).replace("%", "").replace("+", ""))
    prof_g = tf(str(f.get("profit_growth_yoy", "")).replace("%", "").replace("+", ""))
    ph_f   = tf(str(f.get("promoter_holding", "")).replace("%", ""))

    rev_c  = GREEN if rev_g and rev_g > 10 else (AMBER if rev_g and rev_g > 0 else (RED if rev_g is not None else GREY))
    prof_c = GREEN if prof_g and prof_g > 10 else (AMBER if prof_g and prof_g > 0 else (RED if prof_g is not None else GREY))
    ph_c   = GREEN if ph_f and ph_f >= 55 else (AMBER if ph_f and ph_f >= 35 else (RED if ph_f else GREY))

    cards = [
        ("Revenue Growth YoY",
         f'<span style="color:{rev_c};font-weight:700">{v("revenue_growth_yoy")}</span>',
         "Sales growth vs same period last year", rev_c or GREY),
        ("Profit Growth YoY",
         f'<span style="color:{prof_c};font-weight:700">{v("profit_growth_yoy")}</span>',
         "Net profit growth vs last year", prof_c or GREY),
        ("Promoter Holding",
         f'<span style="color:{ph_c};font-weight:700">{v("promoter_holding")}</span>',
         "% owned by founders/management. >55% = high confidence", ph_c or GREY),
    ]
    return stat_grid(cards, 3)


# ── 7. News ───────────────────────────────────────────────────────────────────

def news_section(news: dict) -> str:
    label   = news.get("sentiment_label", "—")
    sent_c  = GREEN if label == "Positive" else (RED if label == "Negative" else GREY)
    pos     = news.get("positive_count", 0)
    neg     = news.get("negative_count", 0)
    neu     = news.get("neutral_count", 0)

    counts = (
        f'<span style="color:{GREEN}">▲ {pos} positive</span>&nbsp;&nbsp;'
        f'<span style="color:{RED}">▼ {neg} negative</span>&nbsp;&nbsp;'
        f'<span style="color:{GREY}">— {neu} neutral</span>'
    )
    headlines = news.get("headlines", [])[:3]
    items_html = ""
    for h in headlines:
        sent   = h.get("sentiment", "neutral")
        dot_c  = GREEN if sent == "positive" else (RED if sent == "negative" else "#94a3b8")
        title  = esc(h.get("title", ""))
        source = esc(h.get("source", ""))
        pub    = esc(str(h.get("published", "")))
        items_html += (
            f'<div class="news-item">'
            f'<span style="color:{dot_c}">●</span>&nbsp;{title}'
            f'&nbsp;<span style="color:#94a3b8">— {source} &nbsp; {pub}</span>'
            f'</div>'
        )

    return (
        f'<div class="news-bar">'
        f'<span>Overall: <b style="color:{sent_c}">{esc(label)}</b></span>'
        f'<span>{counts}</span>'
        f'</div>'
        f'{items_html}'
    )


# ── 8. F&O snapshot (basic version for full tier) ─────────────────────────────

def fo_section_basic(fo: dict) -> str:
    pcr     = fo.get("pcr", 0)
    pcr_sig = fo.get("pcr_signal", "Neutral")
    pcr_c   = GREEN if pcr >= 1.2 else (RED if pcr < 0.8 else AMBER)
    pcr_val = f'<span style="color:{pcr_c};font-weight:700">{pcr}</span>'

    mp     = fo.get("max_pain")
    mp_str = f"₹{mp:,.0f}" if mp else "—"
    ce_str = f"₹{fo['highest_oi_ce']:,.0f}" if fo.get("highest_oi_ce") else "—"
    pe_str = f"₹{fo['highest_oi_pe']:,.0f}" if fo.get("highest_oi_pe") else "—"

    cards = [
        ("PCR (Put/Call Ratio)", pcr_val,  f"Signal: {esc(pcr_sig)}  •  >1.2 = bullish  •  <0.8 = caution", pcr_c or TEAL),
        ("Max Pain Strike",      mp_str,   "Price where most option contracts expire worthless",              NAVY),
        ("Highest OI Call (CE)", ce_str,   "Key resistance level from options market",                        RED),
        ("Highest OI Put (PE)",  pe_str,   "Key support level from options market",                           GREEN),
    ]
    note = (
        'PCR &gt; 1.2 = more bearish hedges = often a bullish sign. '
        'Max Pain = where most options expire worthless — market tends to gravitate here near expiry.'
    )
    return f'<div class="fo-note">{note}</div>' + stat_grid(cards, 4)


# ── 10. Extended technicals (deep) ────────────────────────────────────────────

def extended_technicals(t: dict) -> str:
    def fp(v): return f"₹{v:,.2f}" if v else "—"

    macd_h = t.get("macd_hist") or 0
    macd_c = GREEN if macd_h > 0 else RED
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

    sk, sd = t.get("stoch_k"), t.get("stoch_d")
    stch_c = RED if sk and sk >= 80 else (GREEN if sk and sk <= 20 else TEAL)
    stch_val = (
        f'<span style="color:{stch_c};font-weight:700">K: {sk if sk else "—"}</span>'
        f' / D: {sd if sd else "—"} ({t.get("stoch_signal","—")})'
    )

    cmp = t.get("cmp")
    bbu = t.get("bb_upper")
    bbl = t.get("bb_lower")
    bbm = t.get("bb_mid")
    bb_pos = ""
    if cmp and bbu and bbl:
        if cmp >= bbu:
            bb_pos = f" — <span style='color:{RED}'>Near upper band (overbought)</span>"
        elif cmp <= bbl:
            bb_pos = f" — <span style='color:{GREEN}'>Near lower band (oversold)</span>"
        else:
            bb_pos = f" — <span style='color:{TEAL}'>Inside bands (normal range)</span>"
    bb_val = f"{fp(bbl)} / {fp(bbm)} / {fp(bbu)}{bb_pos}"

    cards = [
        ("MACD (12,26,9)",            macd_val, "Positive histogram = buying pressure",  macd_c or TEAL),
        ("ADX (14)",                  adx_val,  ">25 = strong trend, <20 = weak/ranging", adx_c),
        ("Stochastic RSI",            stch_val, "K>80 = overbought, K<20 = oversold",    stch_c),
        ("Bollinger Bands (Lo/Mid/Hi)", bb_val, "Band width shows volatility",            TEAL),
    ]
    return stat_grid(cards, 2)


# ── 11. Sector comparison (deep) ─────────────────────────────────────────────

def sector_comparison(f: dict) -> str:
    peers = f.get("peers")
    if not peers:
        return no_data("Sector peer data not available for this stock. Try again later.")

    co_pe  = tf(f.get("pe_ratio"))
    sec_pe = tf(f.get("sector_pe"))
    if co_pe and sec_pe and sec_pe != 0:
        delta     = (co_pe - sec_pe) / sec_pe * 100
        val_label = "Undervalued" if delta <= -10 else ("Premium" if delta >= 10 else "In-line")
        val_c     = GREEN if delta <= -10 else (RED if delta >= 10 else AMBER)
        sign      = "+" if delta >= 0 else ""
        gauge = (
            f'<div style="background:#f0f7ff;border:1px solid {BORDER};border-radius:5px;'
            f'padding:8px 12px;margin-bottom:8px;font-size:12px">'
            f'This stock P/E: <b>{f.get("pe_ratio","—")}</b> &nbsp;|&nbsp; '
            f'Sector median P/E: <b>{f.get("sector_pe","—")}</b> &nbsp;|&nbsp; '
            f'<span style="color:{val_c};font-weight:700">{sign}{delta:.1f}% — {val_label}</span>'
            f'</div>'
        )
    else:
        gauge = ""

    rows = "".join(
        f'<tr>'
        f'<td><b>{esc(peer.get("name","—"))}</b></td>'
        f'<td>{esc(peer.get("pe","—"))}</td>'
        f'<td>{esc(peer.get("roe","—"))}</td>'
        f'<td>{esc(peer.get("roce","—"))}</td>'
        f'<td>{esc(peer.get("rev_var","—"))}</td>'
        f'</tr>'
        for peer in peers
    )
    table = (
        f'<table class="peers-table">'
        f'<thead><tr>'
        f'<th>Company</th><th>P/E</th><th>ROE (%)</th><th>ROCE (%)</th><th>Revenue Var %</th>'
        f'</tr></thead>'
        f'<tbody>{rows}</tbody>'
        f'</table>'
    )
    return gauge + table


# ── 12. Shareholding trend (deep) ─────────────────────────────────────────────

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

    cards_html = (
        sh_card("Promoter Holding", "promoter_holding", "promoter_holding_change", NAVY)
        + sh_card("FII Holding",    "fii_holding",      "fii_holding_change",      TEAL)
        + sh_card("DII Holding",    "dii_holding",      "dii_holding_change",      ORANGE)
    )
    note = (
        f'<div style="font-size:11px;color:{GREY};font-style:italic;margin-bottom:6px">'
        f'Shareholding as of latest available quarter. Quarterly change shown vs previous quarter.</div>'
    )
    return note + f'<div class="sh-grid">{cards_html}</div>'


# ── 13. Mutual fund exposure (deep) ──────────────────────────────────────────

def mf_exposure(f: dict) -> str:
    mf = f.get("mf_holdings")
    if not mf:
        return no_data(
            "Mutual fund holdings data not available from current data source (Screener.in). "
            "Check screener.in directly for MF exposure details."
        )
    rows = "".join(
        f'<tr><td>{esc(h.get("name","—"))}</td><td>{esc(h.get("holding_pct","—"))}</td></tr>'
        for h in mf
    )
    return (
        f'<table class="mf-table">'
        f'<thead><tr><th>Mutual Fund</th><th>Holdings %</th></tr></thead>'
        f'<tbody>{rows}</tbody>'
        f'</table>'
    )


# ── 14. Corporate events (deep) ───────────────────────────────────────────────

def corporate_events(f: dict) -> str:
    events = f.get("corporate_events")
    if not events:
        return no_data(
            "Corporate events data (results, dividends, splits) not available from current data source. "
            "Check NSE/BSE website for upcoming corporate actions."
        )
    rows = "".join(
        f'<tr><td>{esc(e.get("type","—"))}</td><td>{esc(e.get("date","—"))}</td></tr>'
        for e in events
    )
    return (
        f'<table class="events-table">'
        f'<thead><tr><th>Event</th><th>Date</th></tr></thead>'
        f'<tbody>{rows}</tbody>'
        f'</table>'
    )


# ── 15. Options heatmap (deep) ────────────────────────────────────────────────

def options_heatmap(fo: dict, quote: dict) -> str:
    heatmap  = fo.get("oi_heatmap", [])
    if not heatmap:
        return no_data("Options heatmap data not available.")

    cmp      = quote.get("last_price", 0)
    max_pain = fo.get("max_pain")

    nearby = [r for r in heatmap if not cmp or abs(r["strike"] - cmp) / cmp <= 0.12]
    nearby = sorted(nearby, key=lambda x: x["strike"])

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
        s      = row["strike"]
        ce     = row["ce_oi"]
        pe     = row["pe_oi"]
        is_atm = bool(cmp) and abs(s - cmp) / cmp < 0.01
        is_mp  = bool(max_pain) and abs(s - max_pain) < 1

        row_cls    = "hm-atm" if is_atm else ""
        mp_cls     = " hm-max-pain" if is_mp else ""
        ce_pct     = ce / max_ce * 100
        pe_pct     = pe / max_pe * 100
        ce_bg      = f"linear-gradient(to right,#fecaca {ce_pct:.0f}%,#fff0f0 {ce_pct:.0f}%)"
        pe_bg      = f"linear-gradient(to right,#bbf7d0 {pe_pct:.0f}%,#f0fdf4 {pe_pct:.0f}%)"
        atm_label  = " ◄ ATM" if is_atm else (" ◄ Max Pain" if is_mp else "")
        label_clr  = "#f59e0b" if (is_atm or is_mp) else MID

        rows_html += (
            f'<tr class="{row_cls}{mp_cls}">'
            f'<td style="color:{RED};font-size:11px;background:{ce_bg}">{ce:,}</td>'
            f'<td style="font-weight:700;font-size:12px;text-align:center;color:{label_clr}">'
            f'₹{s:,.0f}{atm_label}</td>'
            f'<td style="color:{GREEN};font-size:11px;background:{pe_bg}">{pe:,}</td>'
            f'</tr>'
        )

    legend = (
        f'<div style="font-size:10px;color:{GREY};margin-bottom:6px;font-style:italic">'
        f'<span style="color:{RED}">■</span> Call OI (CE) = potential resistance &nbsp;|&nbsp; '
        f'<span style="color:{GREEN}">■</span> Put OI (PE) = potential support &nbsp;|&nbsp; '
        f'<span style="color:#f59e0b">◄ ATM</span> = near current price &nbsp;|&nbsp; '
        f'Outlined row = Max Pain (₹{max_pain:,.0f})'
        f'</div>'
        if max_pain else
        f'<div style="font-size:10px;color:{GREY};margin-bottom:6px;font-style:italic">'
        f'<span style="color:{RED}">■</span> Call OI = resistance zone &nbsp;|&nbsp; '
        f'<span style="color:{GREEN}">■</span> Put OI = support zone'
        f'</div>'
    )
    return (
        legend
        + '<div class="heatmap-wrap">'
        + '<table class="heatmap">'
        + '<thead><tr><th>Call OI (CE)</th><th>Strike</th><th>Put OI (PE)</th></tr></thead>'
        + f'<tbody>{rows_html}</tbody></table></div>'
    )


# ── 16. Risk flags (deep) ─────────────────────────────────────────────────────

def risk_flags(quote: dict, t: dict, f: dict) -> str:
    flags = []

    rsi = t.get("rsi14")
    if rsi and rsi >= 75:
        flags.append(("danger", "⚠️", "RSI Overbought",
                       f"RSI at {rsi} — significantly above 70. Stock may be overextended and due for a pullback."))
    elif rsi and rsi >= 70:
        flags.append(("warn", "⚠️", "RSI in Overbought Zone",
                       f"RSI at {rsi} — above 70. Watch for momentum slowdown."))
    elif rsi and rsi <= 25:
        flags.append(("ok", "💡", "RSI Deeply Oversold",
                       f"RSI at {rsi} — below 25. Potential bounce zone, but trend may still be weak."))
    elif rsi and rsi <= 30:
        flags.append(("ok", "💡", "RSI in Oversold Zone",
                       f"RSI at {rsi} — below 30. May indicate selling exhaustion."))

    de = tf(f.get("debt_to_equity"))
    if de is not None and de >= 2.0:
        flags.append(("danger", "🚨", "Very High Debt",
                       f"D/E ratio of {de} is very high. Company is heavily leveraged — increases risk in downturns."))
    elif de is not None and de >= 1.5:
        flags.append(("warn", "⚠️", "High Debt",
                       f"D/E ratio of {de} is above 1.5. Monitor the company's ability to service debt."))
    elif de is not None and de < 0.5:
        flags.append(("ok", "✅", "Low Debt",
                       f"D/E ratio of {de} is very healthy (<0.5). Strong balance sheet."))

    vr = t.get("volume_ratio", 1.0) or 1.0
    if vr < 0.5:
        flags.append(("warn", "⚠️", "Very Thin Volume",
                       f"Volume is only {vr}x the 10-day average. Low conviction — any move may not be reliable."))
    elif vr >= 2.0:
        flags.append(("ok", "💡", "Very High Volume",
                       f"Volume is {vr}x the 10-day average. Strong market participation."))

    trend = t.get("trend_signal")
    if trend == "Bearish":
        flags.append(("warn", "⚠️", "Bearish Trend",
                       "Stock is trading below MA20, MA50, and MA200. All major moving averages are against the price."))
    elif trend == "Bullish":
        flags.append(("ok", "✅", "Bullish Trend",
                       "Stock is trading above all key moving averages — positive technical setup."))

    cmp       = quote.get("last_price")
    week_low  = quote.get("week_low_52")
    week_high = quote.get("week_high_52")
    if cmp and week_low and (cmp - week_low) / week_low < 0.05:
        flags.append(("danger", "🚨", "Near 52-Week Low",
                       f"CMP ₹{cmp:,.2f} is within 5% of 52W low ₹{week_low:,.2f}. Significant downside pressure."))
    elif cmp and week_high and (week_high - cmp) / week_high < 0.03:
        flags.append(("ok", "💡", "Near 52-Week High",
                       f"CMP ₹{cmp:,.2f} is within 3% of 52W high ₹{week_high:,.2f}. Watch for resistance."))

    ph_chg  = f.get("promoter_holding_change")
    if ph_chg is not None and ph_chg < -2:
        flags.append(("warn", "⚠️", "Promoter Selling",
                       f"Promoter holding dropped by {abs(ph_chg):.2f}% last quarter. Watch for further declines."))
    elif ph_chg is not None and ph_chg > 1:
        flags.append(("ok", "✅", "Promoter Buying",
                       f"Promoter holding increased by {ph_chg:.2f}% last quarter — positive signal."))

    fii_chg = f.get("fii_holding_change")
    if fii_chg is not None and fii_chg < -1.5:
        flags.append(("warn", "⚠️", "FII Outflow",
                       f"FII holding fell by {abs(fii_chg):.2f}% last quarter — foreign institutions reducing exposure."))
    elif fii_chg is not None and fii_chg > 1.5:
        flags.append(("ok", "✅", "FII Inflow",
                       f"FII holding increased by {fii_chg:.2f}% last quarter — foreign institutions accumulating."))

    if not flags:
        flags.append(("ok", "✅", "No Major Risk Flags Detected",
                       "All auto-detected signals are within normal ranges."))

    cls_map = {"danger": "risk-danger", "warn": "risk-warn", "ok": "risk-ok"}
    items = "".join(
        f'<div class="risk-item {cls_map.get(level, "risk-ok")}">'
        f'<div class="risk-icon">{icon}</div>'
        f'<div class="risk-text"><b>{esc(title)}</b><span>{esc(desc)}</span></div>'
        f'</div>'
        for level, icon, title, desc in flags
    )
    return f'<div class="risk-list">{items}</div>'
