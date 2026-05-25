"""
Local development runner — starts FastAPI + Telegram bot in a single process.

Usage:
    python dev.py

What it does:
  1. Validates .env has all required keys
  2. Starts uvicorn (FastAPI) on port 8000 in a background thread
  3. Prints your ngrok URL reminder
  4. Starts the Telegram bot (async polling)

Press Ctrl+C to stop everything.

Requires: uvicorn running internally (no separate terminal needed)
"""

import asyncio
import logging
import os
import sys
import threading

from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger("dev")


# ── Env check ────────────────────────────────────────────────────────────────

REQUIRED_KEYS = [
    "KITE_API_KEY", "KITE_API_SECRET", "KITE_ACCESS_TOKEN",
    "TELEGRAM_BOT_TOKEN",
    "ANTHROPIC_API_KEY",
    "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET",
    "WEBHOOK_BASE_URL",
]

def check_env():
    missing = [k for k in REQUIRED_KEYS if not os.getenv(k)]
    if missing:
        print("\n❌  Missing required environment variables:")
        for k in missing:
            print(f"     {k}")
        print("\nCopy .env.example to .env and fill in all values.")
        print("Run python kite_auth.py to get your KITE_ACCESS_TOKEN.\n")
        sys.exit(1)
    print("✅  All environment variables set.")


# ── FastAPI in a background thread ───────────────────────────────────────────

def _run_uvicorn():
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        log_level="info",
        reload=False,  # reload doesn't work well in threads
    )


def start_api_server():
    t = threading.Thread(target=_run_uvicorn, daemon=True, name="uvicorn")
    t.start()
    logger.info("FastAPI started on http://localhost:8000")
    return t


# ── Ngrok reminder ───────────────────────────────────────────────────────────

def print_ngrok_reminder():
    webhook_url = os.getenv("WEBHOOK_BASE_URL", "")
    print("\n" + "=" * 60)
    print("  LOCAL DEV — RAZORPAY WEBHOOK SETUP")
    print("=" * 60)
    if "localhost" in webhook_url or "127.0.0.1" in webhook_url or not webhook_url.startswith("https"):
        print("\n  ⚠️  WEBHOOK_BASE_URL is not a public HTTPS URL.")
        print("  Razorpay can't reach localhost. You need ngrok:\n")
        print("    1. Install: https://ngrok.com/download")
        print("    2. Run in a NEW terminal: ngrok http 8000")
        print("    3. Copy the https://xxxx.ngrok.io URL")
        print("    4. Update WEBHOOK_BASE_URL in .env")
        print("    5. Add it to Razorpay Dashboard → Webhooks")
        print("       URL: https://xxxx.ngrok.io/webhook/razorpay")
        print("       Events: payment.captured\n")
    else:
        print(f"\n  Webhook URL: {webhook_url}/webhook/razorpay")
        print("  Make sure this is set in Razorpay Dashboard → Webhooks")
        print("  Events: payment.captured\n")
    print("=" * 60 + "\n")


# ── Main ─────────────────────────────────────────────────────────────────────

async def main():
    check_env()

    from app.config import settings
    from app.db import create_tables, init_db

    # Init DB (shared between bot + API — SQLite WAL handles concurrent access)
    init_db(settings.database_url)
    await create_tables()

    # Start FastAPI in background thread
    start_api_server()

    # Small delay to let uvicorn bind before bot starts polling
    await asyncio.sleep(1.5)

    print_ngrok_reminder()

    # Start Telegram bot (blocking)
    from telegram.ext import (
        Application,
        CommandHandler,
        MessageHandler,
        filters,
    )
    from bot import (
        cmd_start, cmd_help, cmd_report, cmd_cancel, unknown_command,
    )

    app = Application.builder().token(settings.telegram_bot_token).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    # Note: /status handler removed — add back if you implement cmd_status in bot.py
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    logger.info("Telegram bot starting...")
    await app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
