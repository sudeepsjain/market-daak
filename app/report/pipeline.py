"""
Report pipeline — LangGraph state machine that fetches data, runs AI, translates, and builds HTML.

Graph:  fetch_data → compute_technicals → ai_analysis → [translate] → build_html → END

Call generate_report(ticker, tier, language) -> bytes from bot.py, main.py, and test scripts.
"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, END

from app.config import COMPANY_NAMES, SUPPORTED_LANGUAGES
from app.data.annual_report import get_annual_report_data
from app.data.company import get_company_profile
from app.data.fo import get_fo_snapshot
from app.data.fundamentals import get_fundamentals
from app.data.market import get_ohlc_history, get_quote
from app.data.news import fetch_news
import app.analysis.ai as _ai_mod
import app.analysis.translate as _tr_mod
from app.analysis.ai import generate_summary
from app.analysis.technicals import compute_technicals
from app.analysis.translate import translate_ai_data
from app.report.generator import generate_report_html

logger = logging.getLogger(__name__)


# ── State ─────────────────────────────────────────────────────────────────────

class ReportState(TypedDict, total=False):
    # Inputs (required)
    ticker: str
    tier: str
    language: str
    # Populated by fetch_data node
    company_name: str
    quote: dict
    ohlc: list
    fundamentals: dict | None
    news: dict
    fo: dict | None
    company_profile: dict | None
    annual_report: dict | None
    # Populated by compute_technicals node
    technicals: dict
    # Populated by ai_analysis node
    ai_data: dict
    # Populated by build_html node
    html_bytes: bytes


# ── Nodes ─────────────────────────────────────────────────────────────────────

async def _fetch_data(state: ReportState) -> dict:
    ticker = state["ticker"]
    tier   = state["tier"]
    company_name = COMPANY_NAMES.get(ticker, ticker)

    async def _quote():
        return await get_quote(ticker)

    async def _ohlc():
        if tier in ("fundamental", "kyc"):
            return []
        return await get_ohlc_history(ticker, 250)

    async def _fundamentals():
        return await asyncio.to_thread(get_fundamentals, ticker)

    async def _news():
        return await asyncio.to_thread(fetch_news, company_name, ticker)

    async def _fo():
        if tier not in ("full", "deep"):
            return None
        try:
            return await asyncio.to_thread(get_fo_snapshot, ticker)
        except Exception as exc:
            logger.warning("F&O snapshot failed for %s: %s", ticker, exc)
            return None

    async def _company_profile():
        if tier != "kyc":
            return None
        try:
            return await asyncio.to_thread(get_company_profile, ticker, company_name)
        except Exception as exc:
            logger.warning("Company profile fetch failed for %s: %s", ticker, exc)
            return {}

    async def _annual_report():
        if tier not in ("fundamental", "kyc"):
            return None
        try:
            return await asyncio.to_thread(get_annual_report_data, ticker)
        except Exception as exc:
            logger.warning("Annual report fetch failed for %s: %s", ticker, exc)
            return {}

    quote, ohlc, fundamentals, news, fo, company_profile, annual_report = await asyncio.gather(
        _quote(), _ohlc(), _fundamentals(), _news(), _fo(), _company_profile(), _annual_report()
    )

    return {
        "company_name":    company_name,
        "quote":           quote,
        "ohlc":            ohlc,
        "fundamentals":    fundamentals,
        "news":            news,
        "fo":              fo,
        "company_profile": company_profile,
        "annual_report":   annual_report,
    }


async def _compute_technicals(state: ReportState) -> dict:
    if state["tier"] in ("fundamental", "kyc"):
        # No candlestick data needed — return minimal technicals
        fundamentals = state.get("fundamentals") or {}
        quote = dict(state["quote"])
        quote["week_high_52"] = fundamentals.get("week_52_high")
        quote["week_low_52"]  = fundamentals.get("week_52_low")
        return {"technicals": {}, "quote": quote}

    technicals = await asyncio.to_thread(compute_technicals, state["ohlc"])

    quote = dict(state["quote"])
    quote["today_volume"]  = technicals.get("today_volume", quote.get("volume", 0))
    quote["avg_volume_10"] = technicals.get("avg_volume_10", 0)

    fundamentals = state.get("fundamentals")
    if not quote.get("week_high_52") and fundamentals:
        quote["week_high_52"] = fundamentals.get("week_52_high")
        quote["week_low_52"]  = fundamentals.get("week_52_low")

    return {"technicals": technicals, "quote": quote}


async def _ai_analysis(state: ReportState) -> dict:
    ai_data = await asyncio.to_thread(
        generate_summary,
        state["ticker"],
        state["quote"],
        state["technicals"],
        state["news"],
        state.get("fo"),
        state.get("fundamentals"),
        state["tier"],
    )
    return {"ai_data": ai_data}


async def _translate(state: ReportState) -> dict:
    ai_data = await asyncio.to_thread(
        translate_ai_data, state["ai_data"], state["language"]
    )
    return {"ai_data": ai_data}


async def _build_html(state: ReportState) -> dict:
    html_bytes = await asyncio.to_thread(
        generate_report_html,
        ticker=state["ticker"],
        company_name=state["company_name"],
        quote=state["quote"],
        technicals=state["technicals"],
        fundamentals=state.get("fundamentals"),
        news=state["news"],
        ai_data=state["ai_data"],
        tier=state["tier"],
        fo=state.get("fo"),
        ohlc=state["ohlc"] if state["tier"] == "deep" else None,
        language=state["language"],
        company_profile=state.get("company_profile"),
        annual_report=state.get("annual_report"),
    )
    return {"html_bytes": html_bytes}


# ── Routing ───────────────────────────────────────────────────────────────────

def _route_translation(state: ReportState) -> str:
    lang = state.get("language", "english")
    return "translate" if lang != "english" and lang in SUPPORTED_LANGUAGES else "build_html"


# ── Graph assembly ────────────────────────────────────────────────────────────

def _build_graph() -> StateGraph:
    g = StateGraph(ReportState)

    g.add_node("fetch_data",          _fetch_data)
    g.add_node("compute_technicals",  _compute_technicals)
    g.add_node("ai_analysis",         _ai_analysis)
    g.add_node("translate",           _translate)
    g.add_node("build_html",          _build_html)

    g.set_entry_point("fetch_data")
    g.add_edge("fetch_data",         "compute_technicals")
    g.add_edge("compute_technicals", "ai_analysis")
    g.add_conditional_edges(
        "ai_analysis",
        _route_translation,
        {"translate": "translate", "build_html": "build_html"},
    )
    g.add_edge("translate",  "build_html")
    g.add_edge("build_html", END)

    return g


_pipeline = _build_graph().compile()


# ── Public API ────────────────────────────────────────────────────────────────

async def generate_report(
    ticker: str,
    tier: str = "full",
    language: str = "english",
) -> tuple[bytes, dict]:
    """
    Run the full report pipeline and return (html_bytes, usage_stats).

    usage_stats keys: model_used, retry_count, input_tokens, output_tokens
    Graph: fetch_data → compute_technicals → ai_analysis → [translate] → build_html
    Model selection is driven by ANALYSIS_MODEL and TRANSLATION_MODEL env vars.
    """
    from app.config import settings

    ticker   = ticker.strip().upper()
    language = language.strip().lower()

    _ai_mod.reset_usage()
    _tr_mod.reset_usage()

    logger.info("Generating %s/%s report for %s", tier, language, ticker)

    result = await _pipeline.ainvoke({
        "ticker":   ticker,
        "tier":     tier,
        "language": language,
    })

    html_bytes = result["html_bytes"]
    _save_report(ticker, tier, language, html_bytes)
    logger.info("Report ready for %s (%s/%s) — %d bytes", ticker, tier, language, len(html_bytes))

    ai_usage = _ai_mod.get_usage()
    tr_usage = _tr_mod.get_usage_summary()
    usage_stats = {
        "model_used":    settings.analysis_model,
        "retry_count":   tr_usage["retry_count"],
        "input_tokens":  ai_usage["input_tokens"]  + tr_usage["input_tokens"],
        "output_tokens": ai_usage["output_tokens"] + tr_usage["output_tokens"],
    }
    return html_bytes, usage_stats


def _save_report(ticker: str, tier: str, language: str, html_bytes: bytes) -> Path:
    reports_dir = Path(__file__).parent.parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    ts          = datetime.now().strftime("%Y%m%d_%H%M%S")
    lang_suffix = f"_{language}" if language != "english" else ""
    path        = reports_dir / f"{ticker}_{tier}{lang_suffix}_{ts}.html"
    path.write_bytes(html_bytes)
    logger.info("Report saved to %s", path)
    return path
