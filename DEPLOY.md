# Deploy runbook — Railway (one service + Postgres)

Target footprint: **one app service + one Postgres database.** The web process also
runs the Telegram bot and the daily bhavcopy ingest (both in the FastAPI lifespan),
so there is no separate cron service.

Commands marked **(you run)** are interactive (login/prompts).

---

## 0. Prerequisites
- A Railway account (the classic free tier is gone — you'll be on Trial or Hobby).
- Code pushed to a GitHub repo, or deploy from the local dir with the CLI.

```bash
npm install -g @railway/cli
```

## 1. Log in and create the project  **(you run)**
```bash
railway login
railway init            # creates/links a project
```

## 2. Add the Postgres database
Railway Dashboard → your project → **New → Database → Add PostgreSQL**.
(Or CLI: `railway add --database postgres`.)

This is required for persistence — the default SQLite lives on the container's
**ephemeral** disk and is wiped on every redeploy (you'd lose orders/users, not just
prices).

## 3. Set environment variables
Dashboard → the **app** service → **Variables**. Set:

| Variable | Value |
|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` — reference the plugin (engine.py rewrites `postgresql://` → `postgresql+asyncpg://`) |
| `TELEGRAM_BOT_TOKEN` | from @BotFather |
| `ANTHROPIC_API_KEY` | console.anthropic.com |
| `GEMINI_API_KEY` | aistudio.google.com/apikey |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | Razorpay dashboard |
| `WEBHOOK_BASE_URL` | your Railway URL (fill after first deploy) |

Optional: `ENABLE_SCHEDULER` (default `true`), `SCHEDULER_HOUR_IST` (default `20`),
`ANALYSIS_MODEL`, `TRANSLATION_MODEL`.

## 4. Deploy  **(you run)**
```bash
railway up
```
Start command comes from `railway.json` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
On boot the lifespan runs `create_tables()` — builds the full schema on the fresh
Postgres, no migration step needed.

## 5. Point the webhook
- Copy the deployed URL → set `WEBHOOK_BASE_URL` to it (redeploys).
- Razorpay Dashboard → Webhooks → set URL `https://<your-url>/webhook/razorpay`,
  event `payment.captured`, secret = the same value as `RAZORPAY_KEY_SECRET`.

## 6. Seed price history (once)  **(you run)**
Runs locally but against the prod Postgres (its env injected by `railway run`):
```bash
railway run python backfill_bhavcopy.py 250
```
~250 bhavcopy files + BSE factors + adjusted OHLC. A few minutes; idempotent.

## 7. Verify
```bash
curl https://<your-url>/health        # → "data_ok": true, "ready": true
```
- App logs should show: `In-process ingest scheduler started (20:00 IST daily).`
- Each evening after ~20:00 IST: `Scheduled ingest complete — N new bars`.
- On a fresh boot with a seeded DB, a catch-up ingest runs if `daily_bars` is stale.

---

## Notes
- **Schema changes later:** `create_all` creates missing *tables*, not missing
  *columns* on an existing table. Once Postgres holds data, a new column needs a
  migration (add Alembic, or a one-off `ALTER TABLE`). Not needed for a first deploy.
- **Upgrading an older Postgres database:** `telegram_id` is now 64-bit. Run once:
  `ALTER TABLE users ALTER COLUMN telegram_id TYPE BIGINT;` and the same for `orders`
  and `reports`.
- **Idempotent everywhere:** a stored session is skipped, corp actions dedup,
  non-trading days no-op — so redeploys and double-runs are safe.
- **Too tight for one always-on service + Postgres?** Fallback: keep only the web
  app on Railway and run `ingest_bhavcopy.py` from a **GitHub Actions cron** (free
  compute) against the Railway Postgres.
