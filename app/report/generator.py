"""
HTML report orchestrator — assembles all sections into a single self-contained HTML page.
"""

import logging
from datetime import datetime

from app.config import SUPPORTED_LANGUAGES, TIER_LABELS
from app.report.charts import candlestick_chart_base64
from app.report.helpers import GOLD, GREY, NAVY, ORANGE, TEAL, WHITE, esc, image_base64
from app.report.sections import (
    corporate_events,
    extended_technicals,
    financial_health,
    fo_section_basic,
    fundamentals_section,
    mf_exposure,
    news_section,
    options_heatmap,
    price_snapshot,
    risk_flags,
    sector_comparison,
    shareholding_trend,
    support_resistance,
    trend_indicators,
    volume_signal,
)
from app.report.styles import CSS

logger = logging.getLogger(__name__)


def generate_report_html(
    ticker: str,
    quote: dict,
    technicals: dict,
    fundamentals: dict,
    news: dict,
    ai_summary: str,
    tier: str = "basic",
    fo: dict | None = None,
    ohlc: list[dict] | None = None,
    language: str = "english",
) -> bytes:
    html = _build_html(ticker, quote, technicals, fundamentals, news, ai_summary, tier, fo, ohlc, language)
    return html.encode("utf-8")


def _build_html(
    ticker: str,
    quote: dict,
    technicals: dict,
    fundamentals: dict,
    news: dict,
    ai_summary: str,
    tier: str,
    fo: dict | None,
    ohlc: list[dict] | None,
    language: str = "english",
) -> str:
    p = []
    p.append(_head(ticker, tier))
    p.append('<body><div class="page">')
    p.append(_header(ticker, quote, tier, language))

    # ── BASIC sections (all tiers) ────────────────────────────────────────
    p.append(_section_hdr("1", "PRICE SNAPSHOT", "CMP, change, 52W range, day range"))
    p.append(price_snapshot(quote))

    p.append(_section_hdr("2", "VOLUME SIGNAL", "Today vs 10-day average volume"))
    p.append(volume_signal(quote, technicals))

    p.append(_section_hdr("3", "TREND INDICATORS", "RSI(14), MA20, MA50 — price position"))
    p.append(trend_indicators(technicals))

    p.append(_section_hdr("4", "SUPPORT &amp; RESISTANCE", "Nearest price floors and ceilings"))
    p.append(support_resistance(technicals))

    # ── FULL sections ─────────────────────────────────────────────────────
    if tier in ("full", "deep"):
        p.append(_section_hdr("5", "FUNDAMENTALS", "P/E, Sector P/E, ROE, D/E, Market Cap"))
        p.append(fundamentals_section(fundamentals))

        p.append(_section_hdr("6", "FINANCIAL HEALTH", "Growth metrics &amp; promoter confidence"))
        p.append(financial_health(fundamentals))

        p.append(_section_hdr("7", "NEWS SENTIMENT", "Last 3 days — mood of the market"))
        p.append(news_section(news))

        if fo:
            expiry = esc(str(fo.get("expiry", "—")))
            p.append(_section_hdr("8", "F&amp;O SNAPSHOT", f"PCR, Max Pain, top OI strikes  |  Expiry: {expiry}"))
            p.append(fo_section_basic(fo))

    # ── DEEP sections ─────────────────────────────────────────────────────
    if tier == "deep":
        if ohlc:
            chart_b64 = candlestick_chart_base64(ohlc, ticker)
            if chart_b64:
                p.append(_section_hdr("9", "PRICE CHART", "3-month candlestick with MA20 &amp; MA50"))
                p.append(
                    f'<div style="margin:8px 0">'
                    f'<img src="data:image/png;base64,{chart_b64}" '
                    f'style="width:100%;border-radius:6px;display:block">'
                    f'</div>'
                )

        p.append(_section_hdr("10", "EXTENDED TECHNICALS", "MACD, Bollinger Bands, ADX, Stochastic RSI"))
        p.append(extended_technicals(technicals))

        p.append(_section_hdr("11", "SECTOR COMPARISON", "Stock vs top peers on key ratios"))
        p.append(sector_comparison(fundamentals))

        p.append(_section_hdr("12", "SHAREHOLDING TREND", "Promoter / FII / DII — current &amp; last quarter change"))
        p.append(shareholding_trend(fundamentals))

        p.append(_section_hdr("13", "MUTUAL FUND EXPOSURE", "Top MFs holding this stock"))
        p.append(mf_exposure(fundamentals))

        p.append(_section_hdr("14", "CORPORATE EVENTS", "Upcoming results, dividends, splits"))
        p.append(corporate_events(fundamentals))

        if fo:
            p.append(_section_hdr("15", "OPTIONS HEATMAP", "OI by strike — where money is positioned"))
            p.append(options_heatmap(fo, quote))

        p.append(_section_hdr("16", "RISK FLAGS", "Auto-detected signals that need attention"))
        p.append(risk_flags(quote, technicals, fundamentals))

    # ── AI summary (all tiers, different depth) ────────────────────────────
    base_label = {
        "basic": "🤖  AI SNAPSHOT",
        "full":  "🤖  AI MARKET SUMMARY",
        "deep":  "🤖  AI DEEP NARRATIVE",
    }.get(tier, "🤖  AI SUMMARY")
    lang_display = SUPPORTED_LANGUAGES.get(language, "").upper()
    ai_label = f"{base_label}  •  {lang_display}" if lang_display else base_label
    p.append(
        f'<div class="ai-box">'
        f'<div class="ai-label">{ai_label}</div>'
        f'<div class="ai-body">{esc(ai_summary)}</div>'
        f'</div>'
    )

    p.append(_footer())
    p.append('</div></body></html>')
    return "".join(p)


# ── HTML head ─────────────────────────────────────────────────────────────────

def _head(ticker: str, tier: str) -> str:
    tier_title = {"basic": "Basic", "full": "Full", "deep": "Deep"}.get(tier, tier.title())
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        f'<meta charset="UTF-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'<title>Market Daak — {esc(ticker)} {tier_title} Report</title>\n'
        f'<style>{CSS}</style>\n'
        f'</head>'
    )


# ── Branded header ────────────────────────────────────────────────────────────

def _header(ticker: str, quote: dict, tier: str, language: str = "english") -> str:
    tier_colors = {"basic": TEAL, "full": ORANGE, "deep": GOLD}
    tier_labels = {"basic": "BASIC ₹29", "full": "FULL ₹49", "deep": "DEEP ₹99"}
    badge_color = tier_colors.get(tier, TEAL)
    badge_label = tier_labels.get(tier, tier.upper())

    icon_b64  = image_base64("Logo.png")
    tlogo_b64 = image_base64("text-logo.png")

    logo_html = (
        f'<div class="brand-logo" style="background:none;padding:0">'
        f'<img src="data:image/png;base64,{icon_b64}" style="height:38px;width:auto"></div>'
        if icon_b64
        else '<div class="brand-logo">MD</div>'
    )
    wordmark_html = (
        f'<div><img src="data:image/png;base64,{tlogo_b64}" style="height:28px;width:auto"></div>'
        if tlogo_b64
        else (
            f'<div><div class="brand-name">Market Daak</div>'
            f'<div class="brand-tag">Your instant NSE stock intelligence</div></div>'
        )
    )

    lang_name    = SUPPORTED_LANGUAGES.get(language, "")
    lang_badge   = (
        f'&nbsp;<span class="tier-badge" style="background:#475569;font-size:9px">'
        f'{lang_name.upper()}</span>'
        if lang_name else ""
    )
    generated = datetime.now().strftime("%d %b %Y, %I:%M %p")
    return f"""
<div class="header">
  <div class="brand">
    {logo_html}
    {wordmark_html}
  </div>
  <div class="ticker-area">
    <div class="ticker-name">{esc(ticker)}</div>
    <div>
      <span class="tier-badge" style="background:{badge_color}">{badge_label}</span>
      {lang_badge}
    </div>
    <div style="font-size:10px;color:{GREY};margin-top:3px">{generated}</div>
  </div>
</div>"""


# ── Section header ────────────────────────────────────────────────────────────

def _section_hdr(num: str, title: str, subtitle: str) -> str:
    return (
        f'<div class="sec-hdr">'
        f'<span class="sec-num">{num}</span>'
        f'<span class="sec-title">{title}</span>'
        f'<span class="sec-sub">{subtitle}</span>'
        f'</div>'
    )


# ── Footer ────────────────────────────────────────────────────────────────────

def _footer() -> str:
    generated = datetime.now().strftime("%d %b %Y, %I:%M %p IST")
    return f"""
<div class="footer">
  <div class="footer-main">
    <span>Market Daak &nbsp;•&nbsp; marketdaak.in &nbsp;•&nbsp; Generated: {generated}</span>
    <span class="not-advice">NOT SEBI REGISTERED ADVICE</span>
  </div>
  <div class="disclaimer">
    This report is generated using publicly available market data and AI summarisation.
    It does not constitute investment advice. Market Daak is not a SEBI-registered Investment Adviser
    or Research Analyst. Past performance is not indicative of future results.
    Please consult a SEBI-registered professional before making investment decisions.
  </div>
</div>"""
