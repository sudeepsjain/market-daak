"""
Telegram bot — entry point.

Commands:
  /start               — welcome message
  /report TICKER       — full report (₹49, default)
  /report TICKER deep  — deep report (₹99)
  /cancel              — cancel a pending order
  /help                — usage instructions

Flow:
  1. User sends /report RELIANCE
  2. Bot checks for existing pending order (dedup)
  3. Bot creates Razorpay order + payment link
  4. Bot sends payment link to user
  5. User pays → Razorpay webhook → FastAPI → PDF generated → Bot sends PDF
"""

import asyncio
import logging
import re

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.config import settings, SUPPORTED_LANGUAGES, TIER_LABELS, TIER_PRICES, VALID_TIERS
from app.db import (
    create_tables,
    create_order,
    expire_order,
    get_pending_order,
    get_recent_bars,
    get_session,
    init_db,
    upsert_user,
)
from app.payments import create_payment_link

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

VALID_LANGUAGES = set(SUPPORTED_LANGUAGES.keys())

# Markdown V2 requires escaping these characters
_MDV2_SPECIAL = r"\_*[]()~`>#+-=|{}.!"


def _esc(text: str) -> str:
    """Escape a string for Telegram MarkdownV2."""
    for ch in _MDV2_SPECIAL:
        text = text.replace(ch, f"\\{ch}")
    return text


# ── Handlers ─────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    async with get_session() as session:
        await upsert_user(session, user.id, user.username, user.first_name)

    name = _esc(user.first_name or "there")
    text = (
        f"👋 Welcome to *Market Dak*, {name}\\!\n\n"
        "Get instant NSE stock reports with end\\-of\\-day prices, technicals, fundamentals, F&O snapshots, and AI analysis\\.\n\n"
        "*Reports:*\n"
        "  📊 Full ₹49 — Technicals \\+ Fundamentals \\+ F&O \\+ News \\+ AI Summary\n"
        "  🔬 Deep ₹99 — \\+ Chart \\+ Sector Peers \\+ Shareholding \\+ DCF Calculator\n"
        "  📈 Fundamental ₹79 — 5yr P&L \\+ Cashflow \\+ Ratios \\+ Peers \\+ AI Verdict\n"
        "  🏢 Know Your Co\\. ₹49 — Business profile \\+ Management \\+ Risks\n\n"
        "*Commands:*\n"
        "  `/report RELIANCE` — full report \\(English\\)\n"
        "  `/report RELIANCE hindi` — full report in Hindi\n"
        "  `/report RELIANCE deep` — deep report\n"
        "  `/report RELIANCE fundamental` — fundamental analysis\n"
        "  `/report RELIANCE kyc` — know your company\n"
        "  `/cancel` — cancel a pending unpaid order\n\n"
        "*Languages:* hindi, tamil, telugu, kannada, malayalam,\n"
        "marathi, gujarati, bengali, punjabi, odia\n\n"
        "⚠️ _Not investment advice\\. Data for informational purposes only\\._"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang_list = ", ".join(f"`{l}`" for l in sorted(VALID_LANGUAGES))
    text = (
        "📖 *How to use Market Dak*\n\n"
        "1\\. Send `/report TICKER \\[TIER\\] \\[LANGUAGE\\]`\n"
        "2\\. Pay via the UPI link — report arrives automatically\n\n"
        "*Tiers:*\n"
        "  `full` — ₹49 \\(Technicals \\+ Fundamentals \\+ F&O \\+ News \\+ AI\\)\n"
        "  `deep` — ₹99 \\(\\+ Chart \\+ Sector Peers \\+ Shareholding \\+ DCF\\)\n"
        "  `fundamental` — ₹79 \\(5yr P&L \\+ Cashflow \\+ Ratios \\+ Peers \\+ AI Verdict\\)\n"
        "  `kyc` — ₹49 \\(Business profile \\+ Management \\+ Key Risks\\)\n\n"
        f"*Languages \\(optional\\):* {lang_list}\n\n"
        "*Examples:*\n"
        "  `/report TCS` — full, English\n"
        "  `/report INFY hindi` — full, Hindi\n"
        "  `/report HAL deep` — deep, English\n"
        "  `/report RELIANCE fundamental` — fundamental analysis\n"
        "  `/report TCS kyc hindi` — know your company in Hindi\n\n"
        "⚠️ _Data from NSE end\\-of\\-day bhavcopy\\. Not SEBI registered advice\\._"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN_V2)


async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args

    if not args:
        await update.message.reply_text(
            "Usage: `/report TICKER \\[TIER\\] \\[LANGUAGE\\]`\n"
            "Example: `/report RELIANCE full hindi`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    ticker   = args[0].upper().strip()
    tier     = "full"
    language = "english"

    if len(args) >= 2:
        tier_arg = args[1].lower().strip()
        if tier_arg in VALID_TIERS:
            tier = tier_arg
        elif tier_arg in SUPPORTED_LANGUAGES:
            # /report TICKER LANGUAGE (no tier given) — treat second arg as language
            language = tier_arg
        else:
            await update.message.reply_text(
                f"Unknown tier or language `{_esc(tier_arg)}`\\. Tiers: `full`, `deep`, `fundamental`, `kyc`",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

    if len(args) >= 3:
        lang_arg = args[2].lower().strip()
        if lang_arg not in VALID_LANGUAGES:
            lang_list = ", ".join(f"`{l}`" for l in sorted(VALID_LANGUAGES))
            await update.message.reply_text(
                f"Unknown language `{_esc(lang_arg)}`\\.\nSupported: {lang_list}",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return
        language = lang_arg

    if not re.match(r"^[A-Z0-9&-]{1,20}$", ticker):
        await update.message.reply_text(
            "Invalid ticker\\. Examples: `RELIANCE`, `TCS`, `INFY`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    amount_paise = TIER_PRICES[tier]
    amount_inr = amount_paise // 100

    msg = await update.message.reply_text(
        "⏳ Checking services\\.\\.\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    # ── Service health gate ───────────────────────────────────────────────────
    from app.health import get_service_status
    health = await get_service_status()
    if not health.ready:
        await msg.edit_text(
            "🔧 *Services not active yet*\n\n"
            f"_{_esc(health.reason)}_\n\n"
            "Please try again after *9:15 AM IST*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    await msg.edit_text(
        "⏳ Checking for pending orders\\.\\.\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    async with get_session() as session:
        await upsert_user(session, user.id, user.username, user.first_name)

        # ── Ticker check — never take payment for a report we can't build ─
        if not await get_recent_bars(session, ticker, limit=1):
            await msg.edit_text(
                f"❌ No NSE price data found for `{_esc(ticker)}`\\. "
                "Please check the symbol\\. Examples: `RELIANCE`, `TCS`, `INFY`",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        # ── Duplicate order check ─────────────────────────────────────────
        existing = await get_pending_order(session, user.id, ticker, tier)
        if existing:
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    f"💳 Pay ₹{amount_inr} — existing link",
                    url=existing.payment_link_url,
                )
            ]])
            await msg.edit_text(
                f"📊 *{_esc(ticker)}* — {_esc(TIER_LABELS[tier])}\n\n"
                f"You already have an unpaid order for this\\. Use the link below or\n"
                f"send `/cancel` to create a fresh one\\.\n\n"
                f"_Order ID: `{_esc(existing.razorpay_order_id)}`_",
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=keyboard,
            )
            return

        # ── Create new order ──────────────────────────────────────────────
        await msg.edit_text(
            f"⏳ Creating payment link for *{_esc(ticker)}* \\({_esc(TIER_LABELS[tier])}\\)\\.\\.\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

        try:
            payment_data = await asyncio.to_thread(
                create_payment_link,
                ticker=ticker,
                tier=tier,
                amount_paise=amount_paise,
                telegram_id=user.id,
            )
            order = await create_order(
                session=session,
                razorpay_order_id=payment_data["razorpay_order_id"],
                telegram_id=user.id,
                ticker=ticker,
                tier=tier,
                language=language,
                amount_paise=amount_paise,
                payment_link_url=payment_data["payment_link_url"],
            )
        except ValueError as exc:
            await msg.edit_text(f"❌ {_esc(str(exc))}", parse_mode=ParseMode.MARKDOWN_V2)
            return
        except Exception as exc:
            logger.exception("Payment link creation failed: %s", exc)
            await msg.edit_text(
                "❌ Error creating payment link\\. Please try again in a moment\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            f"💳 Pay ₹{amount_inr} via UPI / Card",
            url=payment_data["payment_link_url"],
        )
    ]])

    lang_display = SUPPORTED_LANGUAGES.get(language, "").capitalize()
    lang_line    = f"\n🌐 Language: *{_esc(lang_display)}*" if lang_display else ""

    await msg.edit_text(
        f"📊 *{_esc(ticker)} Stock Report* — {_esc(TIER_LABELS[tier])}{lang_line}\n\n"
        f"Tap the button below to pay\\. Your report will be sent here *automatically* "
        f"within seconds of payment confirmation\\.\n\n"
        f"_Order ID: `{_esc(order.razorpay_order_id)}`_",
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=keyboard,
    )


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel all pending orders for this user so they can start fresh."""
    user = update.effective_user

    from sqlalchemy import select
    from app.db import Order, OrderStatus

    async with get_session() as session:
        result = await session.execute(
            select(Order)
            .where(
                Order.telegram_id == user.id,
                Order.status == OrderStatus.PENDING,
            )
        )
        pending = result.scalars().all()

        if not pending:
            await update.message.reply_text(
                "No pending orders found\\. You\\'re free to make a new `/report` request\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        for order in pending:
            await expire_order(session, order.id)

        count = len(pending)
        tickers = ", ".join(f"`{o.ticker}`" for o in pending)
        await update.message.reply_text(
            f"✅ Cancelled {count} pending order\\(s\\) for {tickers}\\.\n\n"
            f"You can now run `/report` again\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Unknown command\\. Send /help for usage instructions\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── Main (standalone — use dev.py for combined local dev) ────────────────────

async def main():
    init_db(settings.database_url)
    await create_tables()

    app = Application.builder().token(settings.telegram_bot_token).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    logger.info("Market Dak bot starting...")
    await app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
