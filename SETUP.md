# Market Dak — Setup Guide

## Step 0 — Prerequisites

```bash
pip install -r requirements.txt
cp .env.example .env
```

---

## Step 1 — Seed price history from NSE bhavcopy

No broker account or access token is needed — market data comes from NSE's public
end-of-day bhavcopy files. Seed ~250 sessions of history once:

```bash
python backfill_bhavcopy.py          # ~250 sessions (default)
```

This populates the `daily_bars` table for every NSE equity. It's idempotent, so
re-running is safe. After that, append each new session daily (see *Daily ops* below).

> **No midnight token refresh.** Bhavcopy is published every trading evening and
> requires no authentication.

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
- Secret: the same value as `RAZORPAY_KEY_SECRET` — the app verifies webhook
  signatures with it (see `razorpay_webhook` in `app/main.py`)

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

> Use a separate bot token for development. Polling with the production token takes
> over its messages and discards any that are waiting.

```bash
# Single command — starts FastAPI + Telegram bot together
python dev.py
```

You'll see:
```
✅  All environment variables set.
INFO  app.main — Telegram bot polling started.
INFO  app.main — Market Dak API + bot started.
```

---

## Step 7 — Test without paying (smoke test)

Get your Telegram ID: send `/start` to **@userinfobot** on Telegram.

```bash
# In a second terminal (while dev.py is running)
python simulate_webhook.py RELIANCE full YOUR_TELEGRAM_ID
```

You should receive the HTML report in Telegram, usually within 10–20 seconds
(longer for translated reports).

---

## Step 8 — Test a payment (Razorpay test mode, no real money)

1. Send `/report RELIANCE` to your bot
2. Tap the payment link
3. Use Razorpay test card: `4111 1111 1111 1111` / any future date / CVV `123`
4. Or test UPI: `success@razorpay`
5. The report should arrive in Telegram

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

**One service.** `uvicorn app.main:app` (from `railway.json`) runs everything in a
single process — the API, the Telegram bot, AND the daily bhavcopy ingest scheduler
(all started in the FastAPI lifespan). No separate cron service, so this fits the
tightest Railway plan.

After deploy, update `WEBHOOK_BASE_URL` in Railway env vars to your Railway URL
(e.g. `https://marketdak-production.up.railway.app`) and update the webhook URL in
the Razorpay Dashboard.

### Persist the database (Postgres)

The default SQLite lives on the container's ephemeral disk — **wiped on every
redeploy**, which would lose orders/users (and the price history). Use the Railway
Postgres plugin:

1. Railway project → **New → Database → Add PostgreSQL**.
2. On the web service, set `DATABASE_URL = ${{Postgres.DATABASE_URL}}`
   (Variables → reference the plugin). `engine.py` auto-rewrites
   `postgresql://` → `postgresql+asyncpg://`.
3. Seed price history once against Postgres (run locally with the prod DB injected):
   ```bash
   railway run python backfill_bhavcopy.py 250
   ```

(One app service + one Postgres database. Nothing else.)

---

## Daily ops — the in-process ingest scheduler

The web process runs the evening ingest itself: a background task in the FastAPI
lifespan (`app/scheduler.py`) that, each day at **20:00 IST**, appends the latest
bhavcopy, refreshes the holiday calendar + corporate actions (through the next
trading day), gap-detects, and materializes adjusted OHLC. On startup it also does
a catch-up run if `daily_bars` is stale (missed run / fresh deploy). All on the two
reliable hosts — `nsearchives` (prices) and `api.bseindia.com` (adjustment).

Nothing to configure — it's on by default. Env toggles (optional):

```
ENABLE_SCHEDULER=false     # disable the in-process ingest (e.g. local dev)
SCHEDULER_HOUR_IST=20      # change the run hour
```

Why 20:00 IST: NSE publishes the day's bhavcopy by ~18:30 IST; 20:00 leaves margin.
Everything is **idempotent** — a stored session is skipped, corp actions dedup, and
non-trading days no-op — so daily runs and any double-run are safe. Sessions missed
while the app was down (up to a year back) are filled in on the next run.

Check it worked: logs print `Scheduled ingest complete — N new bars`, and
`GET /health` shows `data_ok: true` (stale if the latest bar is >5 days old).

---

## Switch from TEST to LIVE Razorpay

1. Complete Razorpay KYC
2. Dashboard → Settings → API Keys → Generate Live Keys
3. Replace `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in `.env` / Railway vars
4. Live keys start with `rzp_live_`
5. Update the webhook in Razorpay Dashboard with live secret
