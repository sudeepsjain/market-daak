"""
Razorpay payment integration.

Creates payment links and verifies webhook signatures.
"""

import hashlib
import hmac
import logging

import razorpay

logger = logging.getLogger(__name__)


def get_razorpay_client():
    from app.config import settings
    return razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))


def create_payment_link(
    ticker: str,
    tier: str,
    amount_paise: int,
    telegram_id: int,
    order_db_id: int | None = None,
) -> dict:
    """
    Create a Razorpay payment link.

    Returns:
        dict with: razorpay_order_id, payment_link_url, amount_paise
    """
    from app.config import settings, TIER_LABELS

    client = get_razorpay_client()

    description = f"{ticker} Stock Report ({TIER_LABELS[tier]})"

    # Create a Razorpay Order (not a payment link — order is cleaner for webhook)
    order_data = {
        "amount": amount_paise,
        "currency": "INR",
        "receipt": f"tg_{telegram_id}_{ticker}_{tier}",
        "notes": {
            "ticker": ticker,
            "tier": tier,
            "telegram_id": str(telegram_id),
        },
    }
    order = client.order.create(data=order_data)

    # Create a Payment Link pointing to this order
    link_data = {
        "amount": amount_paise,
        "currency": "INR",
        "description": description,
        "reference_id": order["id"],
        "notify": {"sms": False, "email": False},
        "callback_url": "https://t.me/MarketDaakBot",
        "callback_method": "get",
        "notes": {
            "ticker": ticker,
            "tier": tier,
            "telegram_id": str(telegram_id),
            "razorpay_order_id": order["id"],
        },
    }
    payment_link = client.payment_link.create(data=link_data)

    return {
        "razorpay_order_id": order["id"],
        "payment_link_url": payment_link["short_url"],
        "amount_paise": amount_paise,
    }


def verify_webhook_signature(payload_body: bytes, signature: str, secret: str) -> bool:
    """
    Verify Razorpay webhook signature.
    Razorpay signs the raw request body with HMAC-SHA256.
    """
    expected = hmac.new(
        secret.encode("utf-8"),
        payload_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def create_refund(razorpay_payment_id: str, amount_paise: int) -> dict:
    """Issue a full refund for a captured payment."""
    client = get_razorpay_client()
    return client.payment.refund(razorpay_payment_id, {"amount": amount_paise})


def verify_payment_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    """
    Verify payment signature on the callback (payment_link callback_url hit).
    """
    from app.config import settings
    client = get_razorpay_client()
    try:
        client.utility.verify_payment_signature({
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": razorpay_payment_id,
            "razorpay_signature": razorpay_signature,
        })
        return True
    except Exception:
        return False
