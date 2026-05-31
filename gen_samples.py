"""
Batch-generate sample reports for all 11 languages × 2 tiers.

Data is fetched once; only the AI summary translation varies per language.
Output: app/samples/{tier}_{language}.html  (22 files)
        app/samples/{tier}.html             (English alias, for backwards compat)

Usage:
    python gen_samples.py
    python gen_samples.py RELIANCE          # different ticker
"""

import asyncio
import copy
import sys
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

from pathlib import Path

from app.config import COMPANY_NAMES, SUPPORTED_LANGUAGES
from app.data.fo import get_fo_snapshot
from app.data.fundamentals import get_fundamentals
from app.data.kite import get_kite, get_ohlc_history, get_quote
from app.data.news import fetch_news
from app.analysis.ai import generate_summary
from app.analysis.technicals import compute_technicals
from app.analysis.translate import translate_ai_data, get_usage_summary
from app.report.generator import generate_report_html

TICKER      = sys.argv[1].upper() if len(sys.argv) > 1 else "INFY"
TIERS       = ["full", "deep"]
SAMPLES_DIR = Path("app/samples")
ALL_LANGS   = ["english"] + list(SUPPORTED_LANGUAGES.keys())


async def main():
    SAMPLES_DIR.mkdir(exist_ok=True)
    kite         = get_kite()
    company_name = COMPANY_NAMES.get(TICKER, TICKER)

    print(f"Fetching market data for {TICKER} ({company_name})…")

    quote, ohlc, fundamentals, news = await asyncio.gather(
        asyncio.to_thread(get_quote, kite, TICKER),
        asyncio.to_thread(get_ohlc_history, kite, TICKER, 250),
        asyncio.to_thread(get_fundamentals, TICKER),
        asyncio.to_thread(fetch_news, company_name, TICKER),
    )

    try:
        fo = await asyncio.to_thread(get_fo_snapshot, kite, TICKER)
    except Exception as exc:
        print(f"  ⚠ F&O fetch failed ({exc}) — continuing without F&O data")
        fo = None

    technicals = compute_technicals(ohlc)
    quote["today_volume"]  = technicals.get("today_volume", quote.get("volume", 0))
    quote["avg_volume_10"] = technicals.get("avg_volume_10", 0)
    if not quote.get("week_high_52") and fundamentals:
        quote["week_high_52"] = fundamentals.get("week_52_high")
        quote["week_low_52"]  = fundamentals.get("week_52_low")

    print("Market data fetched.\n")

    for tier in TIERS:
        print(f"── Tier: {tier} ──────────────────────────────")
        print(f"  Generating English AI summary… ", end="", flush=True)
        ai_data_en = await asyncio.to_thread(
            generate_summary, TICKER, quote, technicals, news, fo, fundamentals, tier
        )
        print("done")

        for lang in ALL_LANGS:
            print(f"  [{lang:10s}] translating… ", end="", flush=True)
            ai_data = copy.deepcopy(ai_data_en)
            if lang != "english":
                ai_data = await asyncio.to_thread(
                    translate_ai_data, ai_data_en, lang
                )
            print("rendering… ", end="", flush=True)
            html_bytes = generate_report_html(
                ticker=TICKER,
                company_name=company_name,
                quote=quote,
                technicals=technicals,
                fundamentals=fundamentals,
                news=news,
                ai_data=ai_data,
                tier=tier,
                fo=fo,
                ohlc=ohlc if tier == "deep" else None,
                language=lang,
            )
            out = SAMPLES_DIR / f"{tier}_{lang}.html"
            out.write_bytes(html_bytes)
            print(f"✓  {len(html_bytes):,} bytes → {out.name}")

        # Keep backwards-compatible default (English)
        default = SAMPLES_DIR / f"{tier}.html"
        default.write_bytes((SAMPLES_DIR / f"{tier}_english.html").read_bytes())
        print(f"  → {tier}.html updated (English alias)\n")

    print("✅ All samples generated in app/samples/")

    u = get_usage_summary()
    print(f"\n── Gemini API Usage ─────────────────────────")
    print(f"  Calls        : {u['calls']}")
    print(f"  Input tokens : {u['input_tokens']:,}")
    print(f"  Output tokens: {u['output_tokens']:,}")
    print(f"  Total tokens : {u['total_tokens']:,}")
    print(f"  Est. cost    : ${u['estimated_usd']:.4f} USD  (@ $0.15/M in, $0.60/M out)")


if __name__ == "__main__":
    asyncio.run(main())
