"""
HTML report orchestrator — assembles all sections into a single self-contained HTML page.
"""

import logging
from datetime import datetime

from app.config import SUPPORTED_LANGUAGES, TIER_LABELS
from app.report.charts import candlestick_chart_base64
from app.report.helpers import (
    GOLD, GREY, NAVY, ORANGE, TEAL, WHITE,
    esc, image_base64, locked_section,
)
from app.report.sections import (
    ai_summary_section,
    candlestick_html,
    company_characterization,
    corporate_events,
    dcf_calculator,
    extended_technicals,
    financials_section,
    fo_section_basic,
    hero_section,
    key_metrics_strip,
    mf_exposure,
    news_section,
    options_heatmap,
    pros_cons_section,
    risk_flags,
    risk_meter_section,
    scenario_section,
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
    company_name: str,
    quote: dict,
    technicals: dict,
    fundamentals: dict,
    news: dict,
    ai_data: dict,
    tier: str = "basic",
    fo: dict | None = None,
    ohlc: list[dict] | None = None,
    language: str = "english",
) -> bytes:
    html = _build_html(
        ticker, company_name, quote, technicals,
        fundamentals, news, ai_data, tier, fo, ohlc, language,
    )
    return html.encode("utf-8")


def _build_html(
    ticker: str,
    company_name: str,
    quote: dict,
    technicals: dict,
    fundamentals: dict,
    news: dict,
    ai_data: dict,
    tier: str,
    fo: dict | None,
    ohlc: list[dict] | None,
    language: str,
) -> str:
    p = []
    p.append(_head(ticker, tier))
    p.append("<body>")
    p.append(_disclaimer_banner())
    p.append(_sticky_nav(ticker, tier, language))
    p.append('<div class="container">')

    # ── Overview ──────────────────────────────────────────────────────────────
    p.append('<section id="overview">')
    p.append(hero_section(ticker, company_name, quote, technicals, fundamentals, ai_data, tier))
    char_html = company_characterization(ai_data, fundamentals)
    if char_html:
        p.append(char_html)
    p.append(key_metrics_strip(quote, technicals, fundamentals))
    p.append("</section>")

    # ── Technicals ────────────────────────────────────────────────────────────
    p.append('<section id="technicals">')
    p.append(_section_heading("Price Action", "Volume, trend, moving averages & key levels"))
    p.append(volume_signal(quote, technicals))
    p.append(trend_indicators(technicals))
    p.append(support_resistance(technicals))

    if tier == "deep":
        p.append(_section_heading("Extended Technicals", "MACD, Bollinger Bands, ADX, Stochastic RSI"))
        p.append(extended_technicals(technicals))
        if ohlc:
            chart_b64 = candlestick_chart_base64(ohlc, ticker)
            if chart_b64:
                p.append(_section_heading("Price Chart", "3-month candlestick with MA20 &amp; MA50"))
                p.append(candlestick_html(chart_b64))
    elif tier == "full":
        p.append(locked_section(
            _section_heading("Extended Technicals", "MACD, Bollinger Bands, ADX, Stochastic RSI")
            + extended_technicals(technicals),
            "Deep", "₹99",
        ))
    p.append("</section>")

    # ── Fundamentals ──────────────────────────────────────────────────────────
    p.append('<section id="fundamentals">')
    p.append(_section_heading("Fundamentals", "Financials, valuations, growth &amp; ownership"))

    fund_html  = financials_section(fundamentals)
    pc_html    = pros_cons_section(ai_data)

    if tier in ("full", "deep"):
        p.append(fund_html)
        if pc_html:
            p.append(pc_html)
    else:
        p.append(locked_section(fund_html + pc_html, "Full", "₹49"))

    if tier == "deep":
        p.append(_section_heading("Sector Comparison", "How this stock ranks vs peers"))
        p.append(sector_comparison(fundamentals))
        p.append(_section_heading("Shareholding Trend", "Promoter / FII / DII — quarterly changes"))
        p.append(shareholding_trend(fundamentals))
        p.append(_section_heading("Mutual Fund Exposure", "Top MFs holding this stock"))
        p.append(mf_exposure(fundamentals))
    elif tier == "full":
        p.append(locked_section(
            _section_heading("Sector Comparison", "How this stock ranks vs peers")
            + sector_comparison(fundamentals)
            + _section_heading("Shareholding Trend", "Promoter / FII / DII — quarterly changes")
            + shareholding_trend(fundamentals)
            + _section_heading("Mutual Fund Exposure", "Top MFs holding this stock")
            + mf_exposure(fundamentals),
            "Deep", "₹99",
        ))

    p.append("</section>")

    # ── News & F&O ────────────────────────────────────────────────────────────
    p.append('<section id="news">')
    p.append(_section_heading("News &amp; Market Sentiment", "Headlines &amp; options positioning"))

    news_fo_html = news_section(news)
    if fo:
        news_fo_html += fo_section_basic(fo)

    if tier in ("full", "deep"):
        p.append(news_fo_html)
        if tier == "deep" and fo:
            p.append(_section_heading("Options Heatmap", "OI by strike — where money is positioned"))
            p.append(options_heatmap(fo, quote))
    else:
        p.append(locked_section(news_fo_html, "Full", "₹49"))

    p.append("</section>")

    # ── Outlook / Scenarios ───────────────────────────────────────────────────
    p.append('<section id="outlook">')
    if tier == "deep":
        p.append(_section_heading("Scenario Analysis", "Bear / Base / Bull outlook"))
        p.append(scenario_section(technicals, fundamentals))
    elif tier == "full":
        p.append(locked_section(
            _section_heading("Scenario Analysis", "Bear / Base / Bull outlook")
            + scenario_section(technicals, fundamentals),
            "Deep", "₹99",
        ))
    p.append("</section>")

    # ── AI Summary ────────────────────────────────────────────────────────────
    p.append('<section id="ai-analysis">')
    p.append(ai_summary_section(ai_data, tier, language))
    p.append("</section>")

    # ── Risk ──────────────────────────────────────────────────────────────────
    p.append('<section id="risks">')
    risk_html = risk_meter_section(quote, technicals, fundamentals)

    if tier == "deep":
        p.append(_section_heading("Risk Assessment", "Auto-detected signals &amp; risk score"))
        p.append(risk_html)
        if fundamentals:
            p.append(_section_heading("Corporate Events", "Upcoming results, dividends, splits"))
            p.append(corporate_events(fundamentals))
    elif tier == "full":
        p.append(locked_section(
            _section_heading("Risk Assessment", "Auto-detected signals &amp; risk score")
            + risk_html,
            "Deep", "₹99",
        ))

    p.append("</section>")

    # ── DCF Calculator (Deep only) ────────────────────────────────────────────
    if tier == "deep":
        p.append('<section id="dcf">')
        p.append(_section_heading("DCF Calculator", "Interactive scenario-based target price estimator"))
        p.append(dcf_calculator(quote, fundamentals))
        p.append("</section>")

    p.append(_footer())
    p.append("</div></body></html>")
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


# ── Disclaimer banner ─────────────────────────────────────────────────────────

def _disclaimer_banner() -> str:
    return (
        '<div class="disclaimer-banner">'
        '<strong>&#9888; Educational Use Only:</strong> Market Daak is NOT a SEBI-registered '
        'Investment Adviser or Research Analyst. This report does not constitute investment advice. '
        'Please consult a SEBI-registered professional before making investment decisions.'
        '</div>'
    )


# ── Sticky nav ────────────────────────────────────────────────────────────────

def _sticky_nav(ticker: str, tier: str, language: str) -> str:
    tier_colors = {"basic": TEAL, "full": ORANGE, "deep": GOLD}
    tier_labels = {"basic": "BASIC", "full": "FULL", "deep": "DEEP"}
    badge_color = tier_colors.get(tier, TEAL)
    badge_label = tier_labels.get(tier, tier.upper())

    icon_b64 = image_base64("Logo.png")
    logo_inner = (
        f'<img src="data:image/png;base64,{icon_b64}" style="height:26px;width:auto">'
        if icon_b64
        else '<div class="nav-logo-icon">MD</div>'
    )

    # Nav links — always rendered (locked sections still have anchors)
    links = [
        ("#overview",    "Overview"),
        ("#technicals",  "Technicals"),
        ("#fundamentals","Fundamentals"),
        ("#news",        "News & F&O"),
        ("#outlook",     "Scenarios"),
        ("#ai-analysis", "AI Analysis"),
        ("#risks",       "Risk"),
    ]
    if tier == "deep":
        links.append(("#dcf", "DCF"))

    links_html = "".join(
        f'<a href="{href}">{label}</a>' for href, label in links
    )

    lang_name = SUPPORTED_LANGUAGES.get(language, "")
    lang_badge = (
        f'<span class="nav-badge" style="background:#475569">{lang_name.upper()}</span>'
        if lang_name else ""
    )

    return f"""
<nav class="sticky-nav">
  <div class="nav-inner">
    <a class="nav-logo" href="#overview">{logo_inner}&nbsp;Market Daak</a>
    <div class="nav-links">{links_html}</div>
    <div class="nav-badges">
      <span class="nav-badge" style="background:{badge_color}">{badge_label}</span>
      {lang_badge}
    </div>
  </div>
</nav>"""


# ── Section heading ───────────────────────────────────────────────────────────

def _section_heading(title: str, subtitle: str = "") -> str:
    sub_html = f'<div class="section-sub">{subtitle}</div>' if subtitle else ""
    return (
        f'<div class="section-block">'
        f'<div class="section-label">Market Daak</div>'
        f'<div class="section-title">{title}</div>'
        f'{sub_html}'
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
    Please consult a SEBI-registered professional before making any investment decisions.
  </div>
</div>"""
