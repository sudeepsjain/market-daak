"""
Local development runner — the API, Telegram bot and ingest scheduler in one process.

Usage:
    python dev.py

What it does:
  1. Validates .env has all required keys
  2. Prints your webhook / ngrok reminder
  3. Starts uvicorn on http://localhost:8000 (app.main starts the bot + scheduler)

Use a separate test bot token: polling with the production token takes its updates.
Press Ctrl+C to stop everything.
"""

import logging
import os
import sys

from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)


# ── Env check ────────────────────────────────────────────────────────────────

REQUIRED_KEYS = [
    "TELEGRAM_BOT_TOKEN",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET",
    "WEBHOOK_BASE_URL",
]

def check_env():
    missing = [k for k in REQUIRED_KEYS if not os.getenv(k)]
    if missing:
        print("\n❌  Missing required environment variables:")
        for k in missing:
            print(f"     {k}")
        print("\nCopy .env.example to .env and fill in all values.\n")
        sys.exit(1)
    print("✅  All environment variables set.")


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

def main():
    check_env()
    print_ngrok_reminder()

    # app.main's lifespan creates the tables and starts the Telegram bot and the
    # ingest scheduler, so serving the API is all there is to do here. Starting a
    # second bot would make the two fight over Telegram updates.
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()
