"""
Report pipeline — async orchestrator that fetches all data in parallel and builds the HTML report.

Call generate_report(ticker, tier, language) -> bytes from bot.py, main.py, and test scripts.
"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path

from app.config import COMPANY_NAMES, SUPPORTED_LANGUAGES
from app.data.fo import get_fo_snapshot
from app.data.fundamentals import get_fundamentals
from app.data.kite import get_kite, get_ohlc_history, get_quote
from app.data.news import fetch_news
from app.analysis.ai import generate_summary
from app.analysis.technicals import compute_technicals
from app.analysis.translate import translate_summary
from app.report.generator import generate_report_html

logger = logging.getLogger(__name__)


async def generate_report(
    ticker: str,
    tier: str = "basic",
    language: str = "english",
) -> bytes:
    """
    Fetch all data in parallel, compute indicators, translate if needed, return HTML bytes.

    Args:
        ticker:   NSE symbol, e.g. 'RELIANCE'
        tier:     'basic' | 'full' | 'deep'
        language: 'english' or any key from SUPPORTED_LANGUAGES (e.g. 'hindi', 'tamil')

    Returns:
        UTF-8 encoded HTML bytes
    """
    ticker   = ticker.strip().upper()
    language = language.strip().lower()
    kite     = get_kite()

    logger.info("Generating %s/%s report for %s", tier, language, ticker)

    # ── Parallel data fetch ───────────────────────────────────────────────
    company_name = COMPANY_NAMES.get(ticker, ticker)

    async def _quote():
        return await asyncio.to_thread(get_quote, kite, ticker)

    async def _ohlc():
        return await asyncio.to_thread(get_ohlc_history, kite, ticker, 250)

    async def _fundamentals():
        return await asyncio.to_thread(get_fundamentals, ticker)

    async def _news():
        return await asyncio.to_thread(fetch_news, company_name, ticker)

    async def _fo():
        if tier not in ("full", "deep"):
            return None
        try:
            return await asyncio.to_thread(get_fo_snapshot, kite, ticker)
        except Exception as exc:
            logger.warning("F&O snapshot failed for %s: %s", ticker, exc)
            return None

    quote, ohlc, fundamentals, news, fo = await asyncio.gather(
        _quote(), _ohlc(), _fundamentals(), _news(), _fo()
    )

    # ── Technicals ────────────────────────────────────────────────────────
    technicals = compute_technicals(ohlc)
    quote["today_volume"] = technicals.get("today_volume", quote.get("volume", 0))
    quote["avg_volume_10"] = technicals.get("avg_volume_10", 0)

    # 52W high/low: Kite quote API doesn't return these — use yfinance values
    if not quote.get("week_high_52") and fundamentals:
        quote["week_high_52"] = fundamentals.get("week_52_high")
        quote["week_low_52"]  = fundamentals.get("week_52_low")

    # ── AI analysis (English) ─────────────────────────────────────────────
    ai_data = await asyncio.to_thread(
        generate_summary, ticker, quote, technicals, news, fo, fundamentals, tier
    )

    # ── Translate summary if requested ────────────────────────────────────
    if language != "english" and language in SUPPORTED_LANGUAGES:
        ai_data["summary"] = await asyncio.to_thread(
            translate_summary, ai_data["summary"], language
        )

    # ── Build HTML ────────────────────────────────────────────────────────
    html_bytes = generate_report_html(
        ticker=ticker,
        company_name=company_name,
        quote=quote,
        technicals=technicals,
        fundamentals=fundamentals,
        news=news,
        ai_data=ai_data,
        tier=tier,
        fo=fo,
        ohlc=ohlc if tier == "deep" else None,
        language=language,
    )

    _save_report(ticker, tier, language, html_bytes)
    logger.info("Report ready for %s (%s/%s) — %d bytes", ticker, tier, language, len(html_bytes))
    return html_bytes


def _save_report(ticker: str, tier: str, language: str, html_bytes: bytes) -> Path:
    reports_dir = Path(__file__).parent.parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    lang_suffix = f"_{language}" if language != "english" else ""
    path = reports_dir / f"{ticker}_{tier}{lang_suffix}_{ts}.html"
    path.write_bytes(html_bytes)
    logger.info("Report saved to %s", path)
    return path
