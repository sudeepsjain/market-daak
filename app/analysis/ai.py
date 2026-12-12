"""
AI stock analysis — LangChain-backed, model selected via ANALYSIS_MODEL env var.

Returns a structured dict with summary, characterization, pros, cons, verdict.
"""

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser

from app.llm import get_llm

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a concise financial data analyst summarizing NSE stock data for Indian retail traders. "
    "Write in plain English. No jargon. Do NOT say buy, sell, hold, or recommend anything. "
    "Do NOT make price predictions. Only summarize what the data shows. "
    "Respond ONLY with a valid JSON object — no markdown, no commentary outside the JSON."
)

_TIER_CFG = {
    "full": {
        "summary_inst": (
            "Write 5-7 sentences covering: (1) price momentum and trend direction with specific MA context, "
            "(2) RSI reading and what it implies for short-term momentum, "
            "(3) volume signal and what it says about conviction, "
            "(4) fundamental snapshot — is the stock cheap or expensive vs sector, "
            "(5) news sentiment and what it means for near-term price action, "
            "(6) F&O signal if available — PCR and max pain context, "
            "(7) one sentence on the overall picture and what to watch. "
            "Be specific — quote actual numbers from the data."
        ),
        "max_tokens": 950,
    },
    "deep": {
        "summary_inst": (
            "Write 10-12 sentences as a comprehensive pre-trade dossier for a serious retail investor: "
            "(1) overall trend strength and momentum — mention specific MAs, "
            "(2) RSI and MACD reading with exact numbers, "
            "(3) volume signal — institutional vs retail activity inference, "
            "(4) support and resistance context — distance from each level, "
            "(5) fundamental health — P/E vs sector with exact values, ROE vs 15% benchmark, D/E quality, "
            "(6) revenue and profit growth trajectory from the data, "
            "(7) shareholding trend — promoter/FII changes and what they signal, "
            "(8) news sentiment with specific article count breakdown, "
            "(9) F&O positioning — PCR interpretation, max pain gravity, key OI strikes, "
            "(10) ADX and Bollinger Bands reading for trend quality and volatility, "
            "(11) key risk flags — what could go wrong in the next 4-8 weeks, "
            "(12) final synthesis — what the data as a whole suggests for a patient investor. "
            "Be specific — quote every number you can. No vague phrases."
        ),
        "max_tokens": 1500,
    },
    "fundamental": {
        "summary_inst": (
            "Write 8-10 sentences as a pure fundamental analysis verdict for a long-term investor: "
            "(1) valuation verdict — is the stock cheap, fair, or expensive using P/E vs sector P/E and P/B, "
            "(2) business quality — ROE and ROCE with 15% benchmark comparison and what it means, "
            "(3) revenue and profit growth trend — quote multi-year numbers if available, "
            "(4) balance sheet strength — D/E ratio, borrowing trend, net worth growth, "
            "(5) cash flow quality — is operating cash flow in line with reported profits, "
            "(6) earnings quality — EPS trend and consistency, "
            "(7) dividend track record and what it signals about management confidence, "
            "(8) promoter holding trend — rising or falling, pledging concerns if any, "
            "(9) biggest risk to the fundamental thesis — debt, slowing growth, or margin pressure, "
            "(10) final verdict: UNDERVALUED / FAIRLY VALUED / OVERVALUED based solely on fundamentals. "
            "Be precise — quote every ratio you can. No price predictions."
        ),
        "max_tokens": 1200,
    },
    "kyc": {
        "summary_inst": (
            "Write 6-8 sentences explaining this company in plain language for someone who just heard the name: "
            "(1) what the company does in one sentence — the core business, "
            "(2) how it makes money — key revenue streams or segments, "
            "(3) who its customers are — retail, B2B, government, export, "
            "(4) what makes this company different from competitors — moat or key advantage, "
            "(5) the biggest risk to this business — regulatory, competition, raw material, debt, "
            "(6) a quick financial health check — profitable, debt level, growing or shrinking, "
            "(7) who controls the company — promoter/family/government/MNC and their track record, "
            "(8) one sentence on why an investor would or would not be interested in this business. "
            "Write as if explaining to someone with no stock market knowledge. No jargon."
        ),
        "max_tokens": 900,
    },
}

_json_parser = JsonOutputParser()

_usage: dict[str, int] = {"input_tokens": 0, "output_tokens": 0}


def reset_usage() -> None:
    _usage["input_tokens"] = _usage["output_tokens"] = 0


def get_usage() -> dict:
    return dict(_usage)


def generate_summary(
    ticker: str,
    quote: dict,
    technicals: dict,
    news: dict,
    fo: dict | None = None,
    fundamentals: dict | None = None,
    tier: str = "full",
) -> dict:
    """
    Generate a structured AI analysis dict:
    {
        "summary": str,
        "characterization": str,
        "pros": list[str],
        "cons": list[str],
        "verdict": str,        # "BULLISH" | "BEARISH" | "NEUTRAL"
        "verdict_note": str,
    }
    Model is selected from ANALYSIS_MODEL env var via app/llm.py.
    """
    from app.config import settings

    cfg = _TIER_CFG.get(tier, _TIER_CFG["full"])
    data_block = _build_data_block(ticker, quote, technicals, news, fo, fundamentals, tier)

    prompt = f"""{cfg['summary_inst']}

{data_block}

Respond with ONLY this JSON (no extra text, no markdown):
{{
  "summary": "<narrative per the instruction above>",
  "characterization": "<3-5 sentences: what does this company do in plain English, which sector it operates in (e.g. IT services, FMCG, banking), its approximate scale/market position in India, what product or service it is best known for, and one observation about its financial profile visible in the data above>",
  "verdict": "<BULLISH or BEARISH or NEUTRAL based strictly on the technical data above>",
  "verdict_note": "<1-2 sentences explaining the verdict with specific data points>",
  "pros": [
    "<strength 1: 20-25 words, cite actual numbers from the data above>",
    "<strength 2: 20-25 words>",
    "<strength 3: 20-25 words>",
    "<strength 4: 20-25 words>"
  ],
  "cons": [
    "<risk 1: 20-25 words, cite actual numbers from the data above>",
    "<risk 2: 20-25 words>",
    "<risk 3: 20-25 words>",
    "<risk 4: 20-25 words>"
  ]
}}"""

    try:
        llm = get_llm(settings.analysis_model)
        messages = [
            SystemMessage(content=_SYSTEM),
            HumanMessage(content=prompt),
        ]
        response = llm.invoke(messages)
        raw = response.content if hasattr(response, "content") else str(response)
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            meta = response.usage_metadata
            _usage["input_tokens"]  += meta.get("input_tokens", 0)
            _usage["output_tokens"] += meta.get("output_tokens", 0)
        return _parse_response(raw, ticker, technicals, news, tier)

    except Exception as exc:
        logger.warning("AI summary failed (%s): %s — using fallback", settings.analysis_model, exc)
        return _fallback_dict(ticker, technicals, news, tier)


def _build_data_block(
    ticker: str,
    quote: dict,
    technicals: dict,
    news: dict,
    fo: dict | None,
    fundamentals: dict | None,
    tier: str,
) -> str:
    fo_line = ""
    if fo:
        fo_line = f"\nF&O: PCR={fo.get('pcr','—')} ({fo.get('pcr_signal','—')}), Max Pain=₹{fo.get('max_pain','—')}"

    fund_lines = ""
    if fundamentals:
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
                f"\nPromoter={fundamentals.get('promoter_holding','—')} "
                f"(chg: {fundamentals.get('promoter_holding_change','—')}%), "
                f"FII={fundamentals.get('fii_holding','—')} "
                f"(chg: {fundamentals.get('fii_holding_change','—')}%)"
            )

    adx_line = ""
    if tier == "deep":
        adx_line = (
            f"\nADX={technicals.get('adx14','—')} ({technicals.get('adx_signal','—')}), "
            f"+DI={technicals.get('plus_di','—')}, -DI={technicals.get('minus_di','—')}"
            f"\nMACD={technicals.get('macd','—')}, Hist={technicals.get('macd_hist','—')} "
            f"({technicals.get('macd_bias','—')})"
            f"\nBB Upper=₹{technicals.get('bb_upper','—')}, BB Lower=₹{technicals.get('bb_lower','—')}"
        )

    return (
        f"Stock: {ticker}\n"
        f"CMP: ₹{quote.get('last_price','—')}  |  Change: {quote.get('change_percent','—')}%  "
        f"|  Prev Close: ₹{quote.get('prev_close','—')}\n"
        f"52W High: ₹{quote.get('week_high_52','—')}  |  52W Low: ₹{quote.get('week_low_52','—')}\n"
        f"RSI(14): {technicals.get('rsi14','—')} ({technicals.get('rsi_signal','—')})\n"
        f"Trend: {technicals.get('trend_signal','—')} — Price vs MA20: {technicals.get('price_vs_ma20','—')}, "
        f"vs MA50: {technicals.get('price_vs_ma50','—')}\n"
        f"Volume: {technicals.get('volume_ratio','—')}x 10-day avg ({technicals.get('volume_signal','—')})\n"
        f"Support: ₹{technicals.get('support','—')}  |  Resistance: ₹{technicals.get('resistance','—')}"
        f"{adx_line}{fo_line}\n"
        f"News: {news.get('sentiment_label','—')} "
        f"({news.get('positive_count',0)} positive, {news.get('negative_count',0)} negative)"
        f"{fund_lines}"
    )


def _parse_response(raw: str, ticker: str, technicals: dict, news: dict, tier: str) -> dict:
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(raw[start:end])
            result = _fallback_dict(ticker, technicals, news, tier)
            if data.get("summary"):
                result["summary"] = str(data["summary"])
            if data.get("characterization"):
                result["characterization"] = str(data["characterization"])
            if data.get("verdict") in ("BULLISH", "BEARISH", "NEUTRAL"):
                result["verdict"] = data["verdict"]
            if data.get("verdict_note"):
                result["verdict_note"] = str(data["verdict_note"])
            if isinstance(data.get("pros"), list):
                result["pros"] = [str(p) for p in data["pros"][:4]]
            if isinstance(data.get("cons"), list):
                result["cons"] = [str(c) for c in data["cons"][:4]]
            return result
    except Exception as exc:
        logger.warning("AI response parse failed: %s", exc)
    return _fallback_dict(ticker, technicals, news, tier)


def _fallback_dict(ticker: str, technicals: dict, news: dict, tier: str) -> dict:
    trend    = technicals.get("trend_signal", "Neutral")
    rsi_sig  = technicals.get("rsi_signal", "Neutral")
    rsi14    = technicals.get("rsi14", "—")
    news_lbl = news.get("sentiment_label", "Neutral")
    sup      = technicals.get("support", "—")
    res      = technicals.get("resistance", "—")

    verdict = (
        "BULLISH" if trend == "Bullish"
        else "BEARISH" if trend == "Bearish"
        else "NEUTRAL"
    )

    return {
        "summary": (
            f"{ticker} is showing a {trend.lower()} technical setup with RSI at {rsi14} "
            f"({rsi_sig.lower()}). "
            f"Recent news sentiment is {news_lbl.lower()}. "
            f"Key support at ₹{sup} and resistance at ₹{res}."
        ),
        "characterization": f"{ticker} is an NSE-listed stock. Data shown is for informational purposes only.",
        "verdict": verdict,
        "verdict_note": f"Based on {trend.lower()} trend signals and RSI at {rsi14}.",
        "pros": [
            f"Technical trend is {trend.lower()}",
            f"RSI at {rsi14} — {rsi_sig.lower()} zone",
            f"News sentiment is {news_lbl.lower()}",
            f"Support level at ₹{sup}",
        ],
        "cons": [
            "Data limited to available sources",
            "Past technicals do not guarantee future performance",
            f"Resistance at ₹{res} may cap upside",
            "Always verify with fundamentals before acting",
        ],
    }
