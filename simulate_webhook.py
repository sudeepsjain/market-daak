"""
Webhook simulator — fires a fake Razorpay payment.captured event to your local FastAPI.

Use this to test the full delivery pipeline (PDF generation → Telegram delivery)
WITHOUT a real payment. Run it after `python dev.py` is running.

Usage:
    python simulate_webhook.py RELIANCE basic <your_telegram_id>
    python simulate_webhook.py TCS full 123456789

Your Telegram ID: send /start to @userinfobot on Telegram to find it.

What this does:
  1. Looks up (or creates) a fake pending order in your local DB
  2. Signs a fake Razorpay webhook payload with your RAZORPAY_KEY_SECRET
  3. POSTs it to http://localhost:8000/webhook/razorpay
  4. You should receive the PDF in Telegram within ~15 seconds
"""

import asyncio
import hashlib
import hmac
import json
import sys
import os
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
load_dotenv()

from app.config import settings, TIER_PRICES
from app.db import create_tables, create_order, get_session, init_db


WEBHOOK_URL = "http://localhost:8000/webhook/razorpay"


def _sign(payload_bytes: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()


async def main():
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else "RELIANCE"
    tier = sys.argv[2].lower() if len(sys.argv) > 2 else "basic"
    telegram_id = int(sys.argv[3]) if len(sys.argv) > 3 else 0

    if not telegram_id:
        print("Usage: python simulate_webhook.py TICKER TIER TELEGRAM_ID")
        print("Get your Telegram ID: send /start to @userinfobot")
        sys.exit(1)

    # Fake IDs that look like Razorpay
    fake_order_id = f"order_SIMTEST{datetime.now().strftime('%H%M%S')}"
    fake_payment_id = f"pay_SIMTEST{datetime.now().strftime('%H%M%S')}"

    amount_paise = TIER_PRICES.get(tier, 2900)

    # Insert a pending order into the DB so the webhook handler finds it
    init_db(settings.database_url)
    await create_tables()

    async with get_session() as session:
        order = await create_order(
            session=session,
            razorpay_order_id=fake_order_id,
            telegram_id=telegram_id,
            ticker=ticker,
            tier=tier,
            amount_paise=amount_paise,
            payment_link_url="https://rzp.io/simulated",
        )
        print(f"Created fake order ID={order.id} in DB")

    # Build a realistic Razorpay payment.captured payload
    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": fake_payment_id,
                    "order_id": fake_order_id,
                    "amount": amount_paise,
                    "currency": "INR",
                    "status": "captured",
                    "notes": {
                        "ticker": ticker,
                        "tier": tier,
                        "telegram_id": str(telegram_id),
                        "razorpay_order_id": fake_order_id,
                    },
                    "created_at": int(datetime.now(timezone.utc).timestamp()),
                }
            }
        },
    }

    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    signature = _sign(payload_bytes, settings.razorpay_key_secret)

    print(f"\nFiring webhook: {WEBHOOK_URL}")
    print(f"  Ticker: {ticker}  Tier: {tier}  Telegram ID: {telegram_id}")
    print(f"  Fake order: {fake_order_id}")
    print(f"  Fake payment: {fake_payment_id}\n")

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            WEBHOOK_URL,
            content=payload_bytes,
            headers={
                "Content-Type": "application/json",
                "x-razorpay-signature": signature,
            },
        )

    if resp.status_code == 200:
        print("✅  Webhook accepted (200). Check Telegram — PDF should arrive shortly.")
    else:
        print(f"❌  Webhook returned {resp.status_code}: {resp.text}")


if __name__ == "__main__":
    asyncio.run(main())
