# MarketDak — Day 2 Setup Guide

## Step 0 — Prerequisites

```bash
pip install -r requirements.txt
cp .env.example .env
```

---

## Step 1 — Get your Kite access token

```bash
python kite_auth.py
```

Log in with your Zerodha credentials. Paste the `request_token` from the redirect URL.
Copy the printed `KITE_ACCESS_TOKEN` into your `.env`.

> **Tokens expire at midnight IST daily.** Run `python refresh_kite_token.py` each morning,
> or automate it with Windows Task Scheduler / cron.

---

## Step 2 — Create a Telegram bot

1. Open Telegram → search **@BotFather**
2. Send `/newbot` and follow prompts
3. Copy the token → add to `.env` as `TELEGRAM_BOT_TOKEN`

Set the bot commands (paste into BotFather → `/setcommands`):

```
start - Welcome message and how to use
report - Get a stock report (e.g. /report RELIANCE full)
cancel - Cancel a pending unpaid order
help - Usage instructions
```

---

## Step 3 — Razorpay setup (use TEST keys first)

1. Sign up at [razorpay.com](https://razorpay.com)
2. Dashboard → Settings → API Keys → **Generate Test Keys**
3. Add `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to `.env`
4. Test keys start with `rzp_test_` — no real money involved

**Configure the webhook** (after Step 4 gives you a public URL):

- Dashboard → Settings → Webhooks → Add New Webhook
- URL: `https://YOUR_URL/webhook/razorpay`
- Events: check **payment.captured** only
- Secret: any random string → add as `RAZORPAY_WEBHOOK_SECRET` in `.env`

> Note: currently the webhook secret is `RAZORPAY_KEY_SECRET`. If you want a separate
> webhook secret, update `app/main.py` line ~59 to use a dedicated env var.

---

## Step 4 — Local dev with ngrok

Razorpay needs a public HTTPS URL to fire webhooks. ngrok makes your localhost public.

```bash
# In a separate terminal — keep this running
ngrok http 8000
```

Copy the `https://xxxx.ngrok-free.app` URL → add to `.env` as `WEBHOOK_BASE_URL`.

---

## Step 5 — Validate everything

```bash
python check_env.py
```

All 6 checks must pass before proceeding.

---

## Step 6 — Run locally

```bash
# Single command — starts FastAPI + Telegram bot together
python dev.py
```

You'll see:
```
✅  All environment variables set.
INFO  uvicorn — Application startup complete.
INFO  MarketDak bot starting...
```

---

## Step 7 — Test without paying (smoke test)

Get your Telegram ID: send `/start` to **@userinfobot** on Telegram.

```bash
# In a second terminal (while dev.py is running)
python simulate_webhook.py RELIANCE basic YOUR_TELEGRAM_ID
```

You should receive the PDF in Telegram within ~15 seconds.

---

## Step 8 — Test a real ₹1 payment (Razorpay test mode)

1. Send `/report RELIANCE` to your bot
2. Tap the payment link
3. Use Razorpay test card: `4111 1111 1111 1111` / any future date / CVV `123`
4. Or test UPI: `success@razorpay`
5. PDF should arrive in Telegram

---

## Step 9 — Deploy to Railway

```bash
# Install Railway CLI
npm install -g @railway/cli
railway login
railway init
railway up
```

Set environment variables in Railway Dashboard → Variables (copy from your `.env`).

Railway needs **two services**:
- `web`: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- `bot`: `python run_bot.py`

Or use the provided `Procfile` and `railway.json`.

After deploy, update `WEBHOOK_BASE_URL` in Railway env vars to your Railway URL
(e.g. `https://marketdak-production.up.railway.app`).

Update the webhook URL in Razorpay Dashboard too.

---

## Daily ops (while on free Railway tier)

```bash
# Each morning before 9:15 AM IST — refresh Kite token
python refresh_kite_token.py --totp   # if TOTP configured
# or
python refresh_kite_token.py          # manual mode
```

For Railway: set this as a cron job or trigger it manually via Railway CLI.

---

## Switch from TEST to LIVE Razorpay

1. Complete Razorpay KYC
2. Dashboard → Settings → API Keys → Generate Live Keys
3. Replace `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in `.env` / Railway vars
4. Live keys start with `rzp_live_`
5. Update the webhook in Razorpay Dashboard with live secret
