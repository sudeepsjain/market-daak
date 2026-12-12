"""
HTML report orchestrator — assembles all sections into a single self-contained HTML page.
"""

import logging
import re
from datetime import datetime

from app.analysis.translate import batch_translate_texts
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
from app.report.report_labels import get_labels
from app.report.styles import CSS
from app.report.sections_fundamental import (
    ar_highlights_section,
    balance_sheet_section,
    cashflow_section,
    fundamental_ai_verdict,
    peer_comparison_section,
    pl_trend_section,
    quarterly_results_section,
    return_ratios_section,
    revenue_segments_section,
    shareholding_section,
    valuation_snapshot,
)
from app.report.sections_kyc import (
    business_strengths,
    company_snapshot,
    key_risks_section,
    kyc_news_section,
    management_section,
    products_services,
    quick_financials,
    revenue_trend_mini,
    shareholding_section,
    what_they_do,
)

logger = logging.getLogger(__name__)


def generate_report_html(
    ticker: str,
    company_name: str,
    quote: dict,
    technicals: dict,
    fundamentals: dict,
    news: dict,
    ai_data: dict,
    tier: str = "full",
    fo: dict | None = None,
    ohlc: list[dict] | None = None,
    language: str = "english",
    company_profile: dict | None = None,
    annual_report: dict | None = None,
) -> bytes:
    if tier == "fundamental":
        html = _build_fundamental_html(
            ticker, company_name, quote, fundamentals, ai_data,
            annual_report or {}, language,
        )
    elif tier == "kyc":
        html = _build_kyc_html(
            ticker, company_name, quote, fundamentals, news, ai_data,
            company_profile or {}, annual_report or {}, language,
        )
    else:
        html = _build_html(
            ticker, company_name, quote, technicals,
            fundamentals, news, ai_data, tier, fo, ohlc, language,
        )
    return html.encode("utf-8")


def _build_fundamental_html(
    ticker: str,
    company_name: str,
    quote: dict,
    fundamentals: dict,
    ai_data: dict,
    annual_report: dict,
    language: str,
) -> str:
    lb = get_labels(language)
    p = []
    p.append(_head(ticker, "fundamental"))
    p.append("<body>")
    p.append(_disclaimer_banner())
    p.append(_sticky_nav_simple(ticker, "fundamental", language))
    p.append('<div class="container">')

    p.append('<section id="overview">')
    p.append(_section_heading("Fundamental Analysis", f"{esc(company_name)} — ₹79 Deep Dive"))
    p.append(valuation_snapshot(quote, fundamentals, ai_data))
    p.append("</section>")

    p.append('<section id="pl-trend">')
    p.append(_section_heading("Revenue & Profit Trend", "5-year annual performance"))
    p.append(pl_trend_section(fundamentals))
    p.append("</section>")

    p.append('<section id="balance-sheet">')
    p.append(_section_heading("Balance Sheet Health", "Debt, net worth & leverage"))
    p.append(balance_sheet_section(fundamentals))
    p.append("</section>")

    p.append('<section id="cashflow">')
    p.append(_section_heading("Cash Flow Quality", "Operating vs free cash flow"))
    p.append(cashflow_section(fundamentals))
    p.append("</section>")

    p.append('<section id="quarterly">')
    p.append(_section_heading("Quarterly Results", "Last 8 quarters — revenue, profit, margins"))
    p.append(quarterly_results_section(fundamentals))
    p.append("</section>")

    p.append('<section id="ratios">')
    p.append(_section_heading("Return Ratios", "ROE, ROCE, D/E and earnings quality"))
    p.append(return_ratios_section(fundamentals))
    p.append("</section>")

    p.append('<section id="peers">')
    p.append(_section_heading("Peer Comparison", "How it ranks vs sector peers"))
    p.append(peer_comparison_section(fundamentals))
    p.append("</section>")

    p.append('<section id="shareholding">')
    p.append(_section_heading("Shareholding Pattern", "Promoter / FII / DII ownership"))
    p.append(shareholding_section(fundamentals))
    p.append("</section>")

    # Annual report segments (if available)
    if annual_report and (annual_report.get("geo_segments") or annual_report.get("biz_segments")):
        p.append('<section id="segments">')
        p.append(_section_heading("Revenue Segments", f"From Annual Report {annual_report.get('pdf_file','')[:30]}"))
        p.append(revenue_segments_section(annual_report))
        p.append("</section>")

    if annual_report and annual_report.get("highlights"):
        p.append('<section id="ar-highlights">')
        p.append(_section_heading("Annual Report Highlights", "Key numbers from the annual report"))
        p.append(ar_highlights_section(annual_report))
        p.append("</section>")

    p.append('<section id="verdict">')
    p.append(_section_heading("AI Fundamental Verdict", "Based on financial data only"))
    p.append(fundamental_ai_verdict(ai_data))
    p.append("</section>")

    p.append(_footer())
    p.append("</div></body></html>")
    html = "".join(p)
    if language != "english":
        html = _translate_interp_panels(html, language)
    return html


def _build_kyc_html(
    ticker: str,
    company_name: str,
    quote: dict,
    fundamentals: dict,
    news: dict,
    ai_data: dict,
    company_profile: dict,
    annual_report: dict,
    language: str,
) -> str:
    p = []
    p.append(_head(ticker, "kyc"))
    p.append("<body>")
    p.append(_disclaimer_banner())
    p.append(_sticky_nav_simple(ticker, "kyc", language))
    p.append('<div class="container">')

    p.append('<section id="overview">')
    p.append(company_snapshot(ticker, company_name, quote, fundamentals))
    p.append("</section>")

    p.append('<section id="business">')
    p.append(_section_heading("What Does This Company Do?", "Plain-language business explanation"))
    p.append(what_they_do(ai_data, fundamentals, company_profile))
    p.append("</section>")

    p.append('<section id="strengths">')
    p.append(_section_heading("Business Strengths", "Why this company stands out"))
    p.append(business_strengths(fundamentals, ai_data))
    p.append("</section>")

    p.append('<section id="products">')
    p.append(_section_heading("Key Business Highlights", "Revenue drivers and competitive edge"))
    p.append(products_services(ai_data, fundamentals))
    p.append("</section>")

    if annual_report and (annual_report.get("geo_segments") or annual_report.get("biz_segments")):
        p.append('<section id="segments">')
        p.append(_section_heading("Revenue Breakdown", f"Source: Annual Report {annual_report.get('pdf_file','')[:30]}"))
        p.append(revenue_segments_section(annual_report))
        p.append("</section>")

    p.append('<section id="management">')
    p.append(_section_heading("Who Runs It?", "Promoter holding & board"))
    p.append(management_section(fundamentals, company_profile))
    p.append("</section>")

    p.append('<section id="shareholding">')
    p.append(_section_heading("Shareholding Pattern", "Who owns this company"))
    p.append(shareholding_section(fundamentals))
    p.append("</section>")

    p.append('<section id="financials">')
    p.append(_section_heading("Quick Financials", "Key numbers at a glance"))
    p.append(quick_financials(quote, fundamentals))
    p.append("</section>")

    p.append('<section id="trend">')
    p.append(_section_heading("Revenue & Profit Trend", "4-year financial history"))
    p.append(revenue_trend_mini(fundamentals))
    p.append("</section>")

    p.append('<section id="risks">')
    p.append(_section_heading("Key Risks", "What could go wrong"))
    p.append(key_risks_section(ai_data, fundamentals))
    p.append("</section>")

    p.append('<section id="news">')
    p.append(_section_heading("Recent News", "Latest headlines"))
    p.append(kyc_news_section(news))
    p.append("</section>")

    p.append(_footer())
    p.append("</div></body></html>")
    html = "".join(p)
    if language != "english":
        html = _translate_interp_panels(html, language)
    return html


def _sticky_nav_simple(ticker: str, tier: str, language: str) -> str:
    """Simplified sticky nav for fundamental and kyc reports."""
    tier_colors = {"fundamental": GOLD, "kyc": TEAL}
    tier_labels = {"fundamental": "FUNDAMENTAL", "kyc": "KNOW YOUR CO."}
    badge_color = tier_colors.get(tier, GOLD)
    badge_label = tier_labels.get(tier, tier.upper())

    icon_b64 = image_base64("Logo.png")
    logo_inner = (
        f'<img src="data:image/png;base64,{icon_b64}" style="height:26px;width:auto">'
        if icon_b64 else '<div class="nav-logo-icon">MD</div>'
    )

    nav_links = {
        "fundamental": [
            ("#overview",     "Valuation"),
            ("#pl-trend",     "P&L Trend"),
            ("#balance-sheet","Balance Sheet"),
            ("#cashflow",     "Cash Flow"),
            ("#quarterly",    "Quarterly"),
            ("#ratios",       "Ratios"),
            ("#peers",        "Peers"),
            ("#verdict",      "AI Verdict"),
        ],
        "kyc": [
            ("#overview",     "Overview"),
            ("#business",     "Business"),
            ("#segments",     "Revenue"),
            ("#management",   "Management"),
            ("#shareholding", "Ownership"),
            ("#financials",   "Financials"),
            ("#trend",        "Trend"),
            ("#risks",        "Risks"),
            ("#news",         "News"),
        ],
    }

    links_html = "".join(
        f'<a href="{href}">{label}</a>'
        for href, label in nav_links.get(tier, [])
    )

    lang_name = SUPPORTED_LANGUAGES.get(language, "")
    lang_badge = (
        f'<span class="nav-badge" style="background:#475569">{lang_name.upper()}</span>'
        if lang_name else ""
    )

    return f"""
<nav class="sticky-nav">
  <div class="nav-inner">
    <a class="nav-logo" href="#overview">{logo_inner}&nbsp;Market Dak</a>
    <div class="nav-links">{links_html}</div>
    <div class="nav-badges">
      <span class="nav-badge" style="background:{badge_color}">{badge_label}</span>
      {lang_badge}
    </div>
  </div>
</nav>"""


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
    lb = get_labels(language)
    p = []
    p.append(_head(ticker, tier))
    p.append("<body>")
    p.append(_disclaimer_banner())
    p.append(_sticky_nav(ticker, tier, language, lb))
    p.append('<div class="container">')

    # ── Overview ──────────────────────────────────────────────────────────────
    p.append('<section id="overview">')
    p.append(hero_section(ticker, company_name, quote, technicals, fundamentals, ai_data, tier, language))
    char_html = company_characterization(ai_data, fundamentals, language)
    if char_html:
        p.append(char_html)
    p.append(key_metrics_strip(quote, technicals, fundamentals))
    p.append("</section>")

    # ── Technicals ────────────────────────────────────────────────────────────
    p.append('<section id="technicals">')
    p.append(_section_heading(lb["sec_price_action"], "Volume, trend, moving averages & key levels"))
    p.append(volume_signal(quote, technicals))
    p.append(trend_indicators(technicals))
    p.append(support_resistance(technicals))

    if tier == "deep":
        p.append(_section_heading(lb["sec_ext_tech"], "MACD, Bollinger Bands, ADX, Stochastic RSI"))
        p.append(extended_technicals(technicals))
        if ohlc:
            chart_b64 = candlestick_chart_base64(ohlc, ticker)
            if chart_b64:
                p.append(_section_heading(lb["sec_price_chart"], "3-month candlestick with MA20 &amp; MA50"))
                p.append(candlestick_html(chart_b64))
    elif tier == "full":
        p.append(locked_section(
            _section_heading(lb["sec_ext_tech"], "MACD, Bollinger Bands, ADX, Stochastic RSI")
            + extended_technicals(technicals),
            "Deep", "₹99",
        ))
    p.append("</section>")

    # ── Fundamentals ──────────────────────────────────────────────────────────
    p.append('<section id="fundamentals">')
    p.append(_section_heading(lb["sec_fundamentals"], "Financials, valuations, growth &amp; ownership"))

    fund_html  = financials_section(fundamentals)
    pc_html    = pros_cons_section(ai_data, language)

    p.append(fund_html)
    if pc_html:
        p.append(pc_html)

    if tier == "deep":
        p.append(_section_heading(lb["sec_sector"], "How this stock ranks vs peers"))
        p.append(sector_comparison(fundamentals))
        p.append(_section_heading(lb["sec_shareholding"], "Promoter / FII / DII — quarterly changes"))
        p.append(shareholding_trend(fundamentals))
        p.append(_section_heading(lb["sec_mf"], "Top MFs holding this stock"))
        p.append(mf_exposure(fundamentals))
    elif tier == "full":
        p.append(locked_section(
            _section_heading(lb["sec_sector"], "How this stock ranks vs peers")
            + sector_comparison(fundamentals)
            + _section_heading(lb["sec_shareholding"], "Promoter / FII / DII — quarterly changes")
            + shareholding_trend(fundamentals)
            + _section_heading(lb["sec_mf"], "Top MFs holding this stock")
            + mf_exposure(fundamentals),
            "Deep", "₹99",
        ))

    p.append("</section>")

    # ── News & F&O ────────────────────────────────────────────────────────────
    p.append('<section id="news">')
    p.append(_section_heading(lb["sec_news"], "Headlines &amp; options positioning"))

    news_fo_html = news_section(news)
    if fo:
        news_fo_html += fo_section_basic(fo)

    p.append(news_fo_html)
    if tier == "deep" and fo:
        p.append(_section_heading(lb["sec_options"], "OI by strike — where money is positioned"))
        p.append(options_heatmap(fo, quote))

    p.append("</section>")

    # ── Outlook / Scenarios ───────────────────────────────────────────────────
    p.append('<section id="outlook">')
    if tier == "deep":
        p.append(_section_heading(lb["sec_scenarios"], "Bear / Base / Bull outlook"))
        p.append(scenario_section(technicals, fundamentals))
    elif tier == "full":
        p.append(locked_section(
            _section_heading(lb["sec_scenarios"], "Bear / Base / Bull outlook")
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
        p.append(_section_heading(lb["sec_risk"], "Auto-detected signals &amp; risk score"))
        p.append(risk_html)
        if fundamentals:
            p.append(_section_heading(lb["sec_events"], "Upcoming results, dividends, splits"))
            p.append(corporate_events(fundamentals))
    elif tier == "full":
        p.append(locked_section(
            _section_heading(lb["sec_risk"], "Auto-detected signals &amp; risk score")
            + risk_html,
            "Deep", "₹99",
        ))

    p.append("</section>")

    # ── DCF Calculator (Deep only) ────────────────────────────────────────────
    if tier == "deep":
        p.append('<section id="dcf">')
        p.append(_section_heading(lb["sec_dcf"], "Interactive scenario-based target price estimator"))
        p.append(dcf_calculator(quote, fundamentals))
        p.append("</section>")

    p.append(_footer())
    p.append("</div></body></html>")
    html = "".join(p)
    if language != "english":
        html = _translate_interp_panels(html, language)
    return html


# ── Interpretation panel translation ─────────────────────────────────────────

def _translate_interp_panels(html: str, language: str) -> str:
    """
    Batch-translate all user-readable English text blocks in one API call.
    Targets: interpretation panels, F&O note, section subtitles, stat tips,
    risk flag labels, MA table tips, and DCF explanatory text.
    """
    patterns = [
        re.compile(r'<div class="interp-text">(.*?)</div>',    re.DOTALL),
        re.compile(r'<div class="fo-note">(.*?)</div>',        re.DOTALL),
        re.compile(r'<div class="section-sub">(.*?)</div>',    re.DOTALL),
        re.compile(r'<div class=stat-tip>(.*?)</div>',         re.DOTALL),
        re.compile(r'<div class="risk-text">(.*?)</div>',      re.DOTALL),
        re.compile(r'<td class="ma-tip">(.*?)</td>',           re.DOTALL),
        re.compile(r'<div class="dcf-intro">(.*?)</div>',      re.DOTALL),
        re.compile(r'<div class="dcf-note">(.*?)</div>',       re.DOTALL),
        re.compile(r'<div class="dcf-assumptions">(.*?)</div>', re.DOTALL),
        re.compile(r'<div class="section-note"[^>]*>(.*?)</div>', re.DOTALL),
    ]

    all_matches = sorted(
        [m for pat in patterns for m in pat.finditer(html)],
        key=lambda m: m.start(),
    )
    if not all_matches:
        return html

    texts = [m.group(1) for m in all_matches]
    translated = batch_translate_texts(texts, language)

    # Rebuild HTML, substituting translated content
    parts = []
    prev = 0
    for m, trans in zip(all_matches, translated):
        parts.append(html[prev:m.start(1)])
        parts.append(trans)
        prev = m.end(1)
    parts.append(html[prev:])
    return "".join(parts)


# ── HTML head ─────────────────────────────────────────────────────────────────

def _head(ticker: str, tier: str) -> str:
    tier_title = {
        "basic": "Basic", "full": "Full", "deep": "Deep",
        "fundamental": "Fundamental Analysis", "kyc": "Know Your Company",
    }.get(tier, tier.title())
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        f'<meta charset="UTF-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'<title>Market Dak — {esc(ticker)} {tier_title}</title>\n'
        f'<style>{CSS}{_EXTRA_CSS}</style>\n'
        f'</head>'
    )


_EXTRA_CSS = """
/* ── Data table ─────────────────────────────────────────────────── */
.data-table{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.data-table thead tr{background:#0a2463;color:#fff}
.data-table thead th{padding:10px 12px;text-align:left;font-weight:700;font-size:12px;white-space:nowrap}
.data-table tbody tr{border-bottom:1px solid #e2e8f0;transition:background .15s}
.data-table tbody tr:hover{background:#f8fafc}
.data-table tbody tr:last-child{border-bottom:none}
.data-table td{padding:9px 12px;color:#1e293b;vertical-align:middle}
.data-table td:first-child{font-weight:600;color:#374151}
/* ── Bar charts ─────────────────────────────────────────────────── */
.fchart-wrap{display:flex;flex-direction:column;gap:5px;margin:8px 0}
.fchart-row{display:grid;grid-template-columns:80px 1fr 72px;align-items:center;gap:10px}
.fchart-label{font-size:12px;color:#6b7280;text-align:right;white-space:nowrap}
.fchart-track{background:#e8edf5;border-radius:6px;height:22px;overflow:hidden}
.fchart-fill{height:100%;border-radius:6px;transition:width .4s ease}
.fchart-val{font-size:12px;font-weight:700;color:#1e293b}
.fchart-unit{font-size:11px;color:#9ca3af;margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.dual-chart{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin:16px 0}
.chart-col{}
.chart-title{font-size:12px;font-weight:700;color:#0a2463;margin-bottom:8px;text-transform:uppercase;letter-spacing:.5px;border-bottom:2px solid #e2e8f0;padding-bottom:4px}
/* ── CAGR pills ─────────────────────────────────────────────────── */
.cagr-strip{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px}
.cagr-pill{color:#fff;padding:5px 14px;border-radius:20px;font-size:12px;font-weight:700;letter-spacing:.3px}
/* ── Ratio list ─────────────────────────────────────────────────── */
.ratio-list{display:flex;flex-direction:column;background:#fff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden}
.ratio-row{display:flex;align-items:center;gap:12px;padding:11px 16px;border-bottom:1px solid #f1f5f9;flex-wrap:wrap}
.ratio-row:last-child{border-bottom:none}
.ratio-row:nth-child(even){background:#fafbfc}
.ratio-label{flex:1;font-size:13px;color:#374151;min-width:200px;font-weight:500}
.ratio-value{font-size:15px;font-weight:800;color:#0a2463;min-width:70px}
.ratio-bench{font-size:11px;color:#94a3b8;margin-left:auto}
/* ── Shareholding ───────────────────────────────────────────────── */
.sh-grid{display:flex;flex-direction:column;gap:12px;margin:12px 0}
.sh-row{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:10px 0;border-bottom:1px solid #f1f5f9}
.sh-label{min-width:160px;font-size:13px;color:#374151;font-weight:600}
.sh-val{font-size:15px;font-weight:800;color:#0a2463;min-width:90px}
/* ── Section note ───────────────────────────────────────────────── */
.section-note{font-size:12px;color:#94a3b8;padding:6px 0 12px;font-style:italic}
/* ── KYC header ─────────────────────────────────────────────────── */
.kyc-stat-card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px}
.kyc-stat-label{font-size:11px;color:#94a3b8;text-transform:uppercase;letter-spacing:.5px;margin-bottom:4px}
.kyc-stat-value{font-size:16px;font-weight:800;color:#0a2463}
.kyc-stat-sub{font-size:11px;color:#6b7280;margin-top:2px}
@media(max-width:600px){
  .dual-chart{grid-template-columns:1fr}
  .fchart-row{grid-template-columns:60px 1fr 64px}
  .data-table{font-size:11px}
  .data-table td,.data-table th{padding:7px 8px}
  .ratio-label{min-width:140px;font-size:12px}
}
"""


# ── Disclaimer banner ─────────────────────────────────────────────────────────

def _disclaimer_banner() -> str:
    return (
        '<div class="disclaimer-banner">'
        '<strong>&#9888; Educational Use Only:</strong> Market Dak is NOT a SEBI-registered '
        'Investment Adviser or Research Analyst. This report does not constitute investment advice. '
        'Please consult a SEBI-registered professional before making investment decisions.'
        '</div>'
    )


# ── Sticky nav ────────────────────────────────────────────────────────────────

def _sticky_nav(ticker: str, tier: str, language: str, lb: dict | None = None) -> str:
    if lb is None:
        from app.report.report_labels import get_labels
        lb = get_labels(language)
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
        ("#overview",    lb["nav_overview"]),
        ("#technicals",  lb["nav_technicals"]),
        ("#fundamentals", lb["nav_fundamentals"]),
        ("#news",        lb["nav_news"]),
        ("#outlook",     lb["nav_scenarios"]),
        ("#ai-analysis", lb["nav_ai"]),
        ("#risks",       lb["nav_risk"]),
    ]
    if tier == "deep":
        links.append(("#dcf", lb["nav_dcf"]))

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
    <a class="nav-logo" href="#overview">{logo_inner}&nbsp;Market Dak</a>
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
        f'<div class="section-label">Market Dak</div>'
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
    <span>Market Dak &nbsp;•&nbsp; marketdak.in &nbsp;•&nbsp; Generated: {generated}</span>
    <span class="not-advice">NOT SEBI REGISTERED ADVICE</span>
  </div>
  <div class="disclaimer">
    This report is generated using publicly available market data and AI summarisation.
    It does not constitute investment advice. Market Dak is not a SEBI-registered Investment Adviser
    or Research Analyst. Past performance is not indicative of future results.
    Please consult a SEBI-registered professional before making any investment decisions.
  </div>
</div>"""
