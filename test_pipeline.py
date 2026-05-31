"""
Quick local test — runs the full pipeline without payments or Telegram.

Usage:
    python test_pipeline.py RELIANCE
    python test_pipeline.py TCS full
    python test_pipeline.py HAL deep hindi
    python test_pipeline.py INFY basic tamil
"""

import asyncio
import sys
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

from pathlib import Path
from app.report import generate_report


async def main():
    ticker   = sys.argv[1].upper() if len(sys.argv) > 1 else "RELIANCE"
    tier     = sys.argv[2].lower() if len(sys.argv) > 2 else "basic"
    language = sys.argv[3].lower() if len(sys.argv) > 3 else "english"

    print(f"Generating {tier}/{language} report for {ticker}...")
    html_bytes, usage = await generate_report(ticker, tier, language)

    reports_dir = Path("reports")
    lang_suffix = f"_{language}" if language != "english" else ""
    pattern = f"{ticker}_{tier}{lang_suffix}_*.html"
    saved = sorted(reports_dir.glob(pattern))[-1]
    print(f"✅ Report saved to {saved}  ({len(html_bytes):,} bytes)")
    print(f"   model={usage['model_used']}  retries={usage['retry_count']}  tokens={usage['input_tokens']}in/{usage['output_tokens']}out")


if __name__ == "__main__":
    asyncio.run(main())
