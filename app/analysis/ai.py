"""
AI Summary — Claude Haiku (cheapest Anthropic model).

Tier-aware: basic = 1 sentence, full = 4-5 sentences, deep = 8-10 sentences.
"""

import logging

import anthropic

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a concise financial data analyst summarizing NSE stock data for Indian retail traders. "
    "Write in plain English. No jargon. Do NOT say buy, sell, hold, or recommend anything. "
    "Do NOT make price predictions. Only summarize what the data shows. "
    "No sign-off, no disclaimer at the end."
)

_TEMPLATES = {
    "basic": {
        "instructions": "Write exactly 1 sentence summarizing the key signal from the price and technical data.",
        "max_tokens": 80,
    },
    "full": {
        "instructions": (
            "Write 4-5 sentences covering: (1) price momentum and trend, "
            "(2) key technical reading, (3) fundamental snapshot, "
            "(4) news sentiment, (5) F&O signal if available."
        ),
        "max_tokens": 220,
    },
    "deep": {
        "instructions": (
            "Write 8-10 sentences as a full pre-trade dossier: "
            "(1) overall trend and momentum, (2) RSI + MACD reading, "
            "(3) volume signal, (4) support/resistance context, "
            "(5) fundamental health (P/E vs sector, ROE, D/E), "
            "(6) shareholding and institutional activity, "
            "(7) news sentiment, (8) F&O positioning, "
            "(9) key risk flags, (10) summary of the overall picture. "
            "Be specific with numbers from the data."
        ),
        "max_tokens": 500,
    },
}


def generate_summary(
    ticker: str,
    quote: dict,
    technicals: dict,
    news: dict,
    fo: dict | None = None,
    fundamentals: dict | None = None,
    tier: str = "basic",
) -> str:
    from app.config import settings

    cfg = _TEMPLATES.get(tier, _TEMPLATES["basic"])

    fo_line = ""
    if fo:
        fo_line = f"\nF&O: PCR={fo['pcr']} ({fo['pcr_signal']}), Max Pain=₹{fo.get('max_pain', '—')}"

    fund_lines = ""
    if fundamentals and tier in ("full", "deep"):
        fund_lines = (
            f"\nFundamentals: P/E={fundamentals.get('pe_ratio','—')} "
            f"(Sector P/E={fundamentals.get('sector_pe','—')}), "
            f"ROE={fundamentals.get('roe','—')}, "
            f"D/E={fundamentals.get('debt_to_equity','—')}, "
            f"Market Cap={fundamentals.get('market_cap','—')}"
        )
        if tier == "deep":
            fund_lines += (
                f"\nRevenue Growth YoY={fundamentals.get('revenue_growth_yoy','—')}, "
                f"Profit Growth YoY={fundamentals.get('profit_growth_yoy','—')}"
                f"\nPromoter Holding={fundamentals.get('promoter_holding','—')} "
                f"(change: {fundamentals.get('promoter_holding_change','—')}%), "
                f"FII={fundamentals.get('fii_holding','—')} "
                f"(change: {fundamentals.get('fii_holding_change','—')}%), "
                f"DII={fundamentals.get('dii_holding','—')} "
                f"(change: {fundamentals.get('dii_holding_change','—')}%)"
            )

    adx_line = ""
    if tier == "deep":
        adx_line = (
            f"\nADX={technicals.get('adx14','—')} ({technicals.get('adx_signal','—')}), "
            f"+DI={technicals.get('plus_di','—')}, -DI={technicals.get('minus_di','—')}"
            f"\nStochRSI K={technicals.get('stoch_k','—')}, D={technicals.get('stoch_d','—')} "
            f"({technicals.get('stoch_signal','—')})"
            f"\nBB Upper=₹{technicals.get('bb_upper','—')}, BB Lower=₹{technicals.get('bb_lower','—')}"
            f"\nMACD={technicals.get('macd','—')}, Signal={technicals.get('macd_signal','—')}, "
            f"Hist={technicals.get('macd_hist','—')} ({technicals.get('macd_bias','—')})"
        )

    prompt = f"""{cfg['instructions']}

Stock: {ticker}
CMP: ₹{quote['last_price']}  |  Change: {quote['change_percent']}%  |  Prev Close: ₹{quote.get('prev_close','—')}
RSI(14): {technicals.get('rsi14','—')} ({technicals.get('rsi_signal','—')})
Trend: Price is {technicals.get('price_vs_ma50','—')} MA50, {technicals.get('price_vs_ma20','—')} MA20 — {technicals.get('trend_signal','—')}
Volume: {technicals.get('volume_ratio','—')}x 10-day avg ({technicals.get('volume_signal','—')})
Support: ₹{technicals.get('support','—')}  |  Resistance: ₹{technicals.get('resistance','—')}{adx_line}{fo_line}
News: {news.get('sentiment_label','—')} ({news.get('positive_count',0)} positive, {news.get('negative_count',0)} negative){fund_lines}"""

    try:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=cfg["max_tokens"],
            system=_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        return msg.content[0].text.strip()

    except Exception as exc:
        logger.warning("AI summary failed: %s — using fallback", exc)
        return _fallback(ticker, technicals, news, tier)


def _fallback(ticker: str, technicals: dict, news: dict, tier: str) -> str:
    trend    = technicals.get("trend_signal", "Neutral")
    rsi_sig  = technicals.get("rsi_signal", "Neutral")
    news_lbl = news.get("sentiment_label", "Neutral")
    base = (
        f"{ticker} is showing a {trend.lower()} technical setup with RSI indicating "
        f"{rsi_sig.lower()} momentum. "
        f"Recent news sentiment is {news_lbl.lower()}. "
        f"Key levels: support ₹{technicals.get('support','—')}, "
        f"resistance ₹{technicals.get('resistance','—')}."
    )
    if tier == "basic":
        return f"{ticker} is {trend.lower()} with RSI at {technicals.get('rsi14','—')} ({rsi_sig.lower()})."
    return base
