"""
FastAPI application — webhook receiver + health endpoints + embedded Telegram bot.

Runs both the FastAPI web server and the Telegram bot in the same process,
so only one Railway service is needed.
"""

import asyncio
import hashlib
import hmac
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from app.config import settings, TIER_LABELS
from app.db import create_tables, get_session, init_db, mark_order_delivered, mark_order_failed, mark_order_paid, get_order_by_razorpay_id, record_report
from app.landing import landing_page_html
from app.report import generate_report

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")

_bot_application = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _bot_application
    init_db(settings.database_url)
    await create_tables()

    _bot_application = await _start_bot()
    logger.info("Market Dak API + bot started.")
    yield

    if _bot_application:
        await _stop_bot(_bot_application)
    logger.info("Market Dak API shutting down.")


async def _start_bot():
    from telegram.ext import Application, CommandHandler, MessageHandler, filters
    from bot import cmd_start, cmd_help, cmd_report, cmd_cancel, unknown_command

    application = Application.builder().token(settings.telegram_bot_token).build()
    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("report", cmd_report))
    application.add_handler(CommandHandler("cancel", cmd_cancel))
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    await application.initialize()
    await application.start()
    await application.updater.start_polling(drop_pending_updates=True)
    logger.info("Telegram bot polling started.")
    return application


async def _stop_bot(application):
    await application.updater.stop()
    await application.stop()
    await application.shutdown()
    logger.info("Telegram bot stopped.")


app = FastAPI(title="Market Dak API", lifespan=lifespan)


# ── Landing page ─────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def landing():
    return HTMLResponse(content=landing_page_html())


# ── Health ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health(force: bool = False):
    """
    Detailed service health. Add ?force=true to bypass cache and re-ping all services.
    Returns 200 always — check the 'ready' field to determine if payments can proceed.
    """
    from app.health import get_service_status
    status = await get_service_status(force=force)
    return status.to_dict()


# ── Sample reports ────────────────────────────────────────────────────────────

_SAMPLES_DIR = Path(__file__).parent / "samples"

@app.get("/sample/{tier}", response_class=HTMLResponse)
async def sample_report(tier: str):
    if tier not in ("full", "deep"):
        raise HTTPException(status_code=404, detail="Unknown tier")
    path = _SAMPLES_DIR / f"{tier}.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Sample not found")
    return HTMLResponse(content=path.read_text(encoding="utf-8"))


@app.get("/sample/{tier}/{language}", response_class=HTMLResponse)
async def sample_report_lang(tier: str, language: str):
    if tier not in ("full", "deep"):
        raise HTTPException(status_code=404, detail="Unknown tier")
    path = _SAMPLES_DIR / f"{tier}_{language}.html"
    if not path.exists():
        path = _SAMPLES_DIR / f"{tier}.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Sample not found")
    return HTMLResponse(content=path.read_text(encoding="utf-8"))


# ── Razorpay Webhook ─────────────────────────────────────────────────────────

@app.post("/webhook/razorpay")
async def razorpay_webhook(request: Request):
    """
    Handle Razorpay server-to-server webhook.
    Event we care about: payment.captured
    """
    body = await request.body()
    signature = request.headers.get("x-razorpay-signature", "")

    # Verify signature
    expected = hmac.new(
        settings.razorpay_key_secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, signature):
        logger.warning("Invalid Razorpay webhook signature")
        raise HTTPException(status_code=400, detail="Invalid signature")

    payload = json.loads(body)
    event = payload.get("event")
    logger.info("Razorpay webhook received: %s", event)

    if event == "payment.captured":
        payment = payload["payload"]["payment"]["entity"]
        razorpay_payment_id = payment["id"]
        notes = payment.get("notes", {})
        razorpay_order_id = notes.get("razorpay_order_id") or payment.get("order_id")
        telegram_id = int(notes.get("telegram_id", 0))

        if not razorpay_order_id or not telegram_id:
            logger.error("Missing order_id or telegram_id in webhook payload")
        else:
            # Respond to Razorpay immediately — report generation takes >5s
            # and Razorpay retries if we don't ack within its timeout.
            asyncio.create_task(
                _deliver_report(razorpay_order_id, razorpay_payment_id, telegram_id)
            )

    return Response(status_code=200)


async def _deliver_report(razorpay_order_id: str, razorpay_payment_id: str, telegram_id: int):
    """Generate and deliver the report. Runs as a background task after webhook ack."""
    async with get_session() as session:
        order = await mark_order_paid(session, razorpay_order_id, razorpay_payment_id)
        if order is None:
            logger.info("Order %s not found or already processed — skipping", razorpay_order_id)
            return

        language = getattr(order, "language", "english") or "english"
        try:
            html_bytes, usage = await generate_report(order.ticker, order.tier, language)
            await _send_report_to_telegram(telegram_id, order.ticker, order.tier, language, html_bytes)
            await mark_order_delivered(session, order.id)
            await record_report(session, order.id, telegram_id, order.ticker, order.tier, **usage)
            logger.info("Report delivered to telegram_id=%d for %s", telegram_id, order.ticker)
        except Exception as exc:
            logger.exception("Failed to generate/deliver report: %s", exc)
            await mark_order_failed(session, order.id)
            refunded = await _issue_refund(order.razorpay_payment_id, order.amount_paise, order.ticker)
            await _notify_failure(telegram_id, order.ticker, refunded)


# ── Kite Auth Callback (one-time, during setup) ───────────────────────────────

@app.get("/kite/callback")
async def kite_callback(request_token: str):
    """Exchange Kite request_token for access_token (visit in browser after Kite login)."""
    from kiteconnect import KiteConnect
    kite = KiteConnect(api_key=settings.kite_api_key)
    try:
        data = kite.generate_session(request_token, api_secret=settings.kite_api_secret)
        access_token = data["access_token"]
        return HTMLResponse(
            f"<h2>Kite Auth Successful</h2>"
            f"<p>Access token: <code>{access_token}</code></p>"
            f"<p>Update <code>KITE_ACCESS_TOKEN</code> in Railway → Variables, then redeploy.</p>"
            f"<p>Token expires at midnight IST — refresh daily.</p>"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ── Kite token hot-reload (daily maintenance without full redeploy) ───────────

@app.post("/admin/kite-token")
async def update_kite_token(request: Request):
    """
    Update the in-memory Kite access token without redeploying.

    POST with header  X-Admin-Secret: <your RAZORPAY_KEY_SECRET>
    Body JSON:        {"access_token": "new_token_here"}

    Use refresh_kite_token.py --push to call this automatically.
    """
    secret = request.headers.get("X-Admin-Secret", "")
    if not hmac.compare_digest(secret, settings.razorpay_key_secret):
        raise HTTPException(status_code=403, detail="Forbidden")

    body = await request.json()
    new_token = body.get("access_token", "").strip()
    if not new_token:
        raise HTTPException(status_code=400, detail="access_token required")

    from datetime import datetime, timezone, timedelta
    from app.data.kite import set_access_token
    from app.health import set_kite_token_date

    set_access_token(new_token)
    today_ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    set_kite_token_date(today_ist)
    logger.info("Kite access token + date updated via admin endpoint (%s)", today_ist)
    return {"status": "ok", "token_date": today_ist}


# ── Internal helpers ─────────────────────────────────────────────────────────

async def _send_report_to_telegram(
    telegram_id: int,
    ticker: str,
    tier: str,
    language: str,
    html_bytes: bytes,
):
    """Send the HTML report to the user via Telegram Bot API."""
    import httpx
    from app.config import SUPPORTED_LANGUAGES

    lang_note = f" • {SUPPORTED_LANGUAGES[language]}" if language in SUPPORTED_LANGUAGES else ""
    caption = (
        f"📊 Your {ticker} report ({TIER_LABELS[tier]}{lang_note}) is ready!\n\n"
        f"⚠️ Not investment advice. Data is for informational purposes only."
    )

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendDocument",
            data={"chat_id": telegram_id, "caption": caption},
            files={"document": (f"{ticker}_report.html", html_bytes, "text/html")},
            timeout=httpx.Timeout(connect=10, read=120, write=120, pool=10),
        )
        response.raise_for_status()


async def _issue_refund(razorpay_payment_id: str | None, amount_paise: int, ticker: str) -> bool:
    """Attempt a Razorpay refund. Returns True if successful."""
    if not razorpay_payment_id:
        logger.warning("No payment ID — cannot refund for %s", ticker)
        return False
    try:
        from app.payments import create_refund
        import asyncio
        refund = await asyncio.get_event_loop().run_in_executor(
            None, lambda: create_refund(razorpay_payment_id, amount_paise)
        )
        logger.info("Refund issued: %s for payment %s (%s)", refund.get("id"), razorpay_payment_id, ticker)
        return True
    except Exception as exc:
        logger.exception("Refund failed for payment %s: %s", razorpay_payment_id, exc)
        return False


async def _notify_failure(telegram_id: int, ticker: str, refunded: bool = False):
    """Notify user if report generation fails."""
    import httpx
    if refunded:
        message = (
            f"⚠️ Sorry, we hit an error generating your {ticker} report. "
            f"Your payment has been fully refunded — it should reflect within 5–7 business days. "
            f"Contact @MarketDakBot if you have questions."
        )
    else:
        message = (
            f"⚠️ Sorry, we hit an error generating your {ticker} report. "
            f"Your payment has been recorded and we'll deliver the report or refund shortly. "
            f"Contact @MarketDakBot if this persists."
        )
    async with httpx.AsyncClient() as client:
        await client.post(
            f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage",
            json={"chat_id": telegram_id, "text": message},
            timeout=10,
        )
