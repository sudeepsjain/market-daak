# Market Daak 📊

**Instant NSE stock reports delivered on Telegram — pay per report, no subscription.**

Users send a Telegram command, pay via Razorpay UPI/card, and receive a self-contained HTML report within seconds. Reports are tier-priced and available in 10 Indian languages.

---

## Report Tiers

| | Basic ₹29 | Full ₹49 | Deep ₹99 |
|---|---|---|---|
| Price Snapshot (CMP, 52W range) | ✅ | ✅ | ✅ |
| Volume Signal (vs 10-day avg) | ✅ | ✅ | ✅ |
| Trend Indicators (RSI, MA20/50/200) | ✅ | ✅ | ✅ |
| Support & Resistance (ATR) | ✅ | ✅ | ✅ |
| AI Summary | 1 line | 4–5 lines | 8–10 lines |
| Fundamentals (P/E, ROE, D/E, EPS) | | ✅ | ✅ |
| Financial Health (revenue/profit growth) | | ✅ | ✅ |
| News Sentiment (last 3 days) | | ✅ | ✅ |
| F&O Snapshot (PCR, Max Pain, top OI) | | ✅ | ✅ |
| Candlestick Chart (3-month, MA overlays) | | | ✅ |
| Extended Technicals (MACD, BB, ADX, StochRSI) | | | ✅ |
| Sector Comparison (peer P/E, ROE, ROCE) | | | ✅ |
| Shareholding Trend (Promoter/FII/DII) | | | ✅ |
| Mutual Fund Exposure | | | ✅ |
| Corporate Events (results, dividends, splits) | | | ✅ |
| Options Heatmap (OI by strike) | | | ✅ |
| Risk Flags (auto-detected) | | | ✅ |

---

## Language Support

The AI summary is translated into 10 Indian languages using Claude Haiku. All technical terms (RSI, MACD, PCR, MA50, P/E, etc.) and numbers stay in English — only the narrative text is translated.

`hindi` · `tamil` · `telugu` · `kannada` · `malayalam` · `marathi` · `gujarati` · `bengali` · `punjabi` · `odia`

**Bot usage:**
```
/report RELIANCE              → basic, English
/report TCS full              → full, English
/report HAL deep hindi        → deep, Hindi
/report INFY basic tamil      → basic, Tamil
```

---

## Architecture

```
Telegram User
     │  /report TICKER TIER LANG
     ▼
 bot.py  ──────────────────────────────────────────────┐
  • Parses command                                      │
  • Creates Razorpay order + payment link               │
  • Stores order in SQLite (ticker, tier, language)     │
  • Sends payment link to user                          │
                                                        │
User pays ──► Razorpay ──► POST /webhook/razorpay       │
                                    │                   │
                               app/main.py              │
                                    │                   │
                          app/report/pipeline.py        │
                           asyncio.gather() ────────────┘
                            ├─ Kite Connect (live quote + OHLC)
                            ├─ Screener.in (fundamentals, peers,
                            │              shareholding, MF, events)
                            ├─ Google News RSS (sentiment)
                            └─ Kite F&O instruments (PCR, Max Pain, OI)
                                    │
                          app/analysis/technicals.py
                          app/analysis/ai.py  (Claude Haiku)
                          app/analysis/translate.py (Claude Haiku)
                                    │
                          app/report/generator.py
                           → Self-contained HTML (all assets base64)
                                    │
                         Telegram sendDocument API
                                    │
                              User receives report
```

---

## Stack

| Layer | Technology |
|---|---|
| Bot | python-telegram-bot |
| API / Webhook | FastAPI + uvicorn |
| Market data | Kite Connect (Zerodha) |
| Fundamentals | Screener.in (httpx + BeautifulSoup) |
| News | Google News RSS (feedparser) |
| AI | Claude Haiku (Anthropic) |
| Chart | Matplotlib (base64 PNG embedded) |
| Payments | Razorpay |
| Database | SQLite via SQLAlchemy async + aiosqlite |
| Deploy | Railway |

---

## Project Structure

```
market-daak/
├── app/
│   ├── config.py          # Tiers, prices, languages — single source of truth
│   ├── main.py            # FastAPI app (webhook receiver)
│   ├── payments.py        # Razorpay order + payment link creation
│   ├── db/
│   │   ├── models.py      # User, Order, Report ORM models
│   │   ├── engine.py      # Async engine + session factory
│   │   └── repository.py  # All DB operations
│   ├── data/
│   │   ├── kite.py        # Live quotes, OHLC history, F&O instruments
│   │   ├── fo.py          # F&O snapshot (PCR, Max Pain, OI heatmap)
│   │   ├── fundamentals.py # Screener.in scraper
│   │   └── news.py        # Google News RSS + sentiment
│   ├── analysis/
│   │   ├── technicals.py  # RSI, MA, MACD, BB, ADX, StochRSI, ATR
│   │   ├── ai.py          # Tier-aware Claude AI summary
│   │   └── translate.py   # 10-language translation (preserves financial terms)
│   └── report/
│       ├── helpers.py     # Brand colours, esc(), stat_grid(), image_base64()
│       ├── styles.py      # Complete CSS (single string constant)
│       ├── charts.py      # Candlestick chart → base64 PNG
│       ├── sections.py    # 16 HTML section renderers
│       ├── generator.py   # Assembles sections into final HTML
│       └── pipeline.py    # Async orchestrator (asyncio.gather for parallel fetch)
├── bot.py                 # Telegram bot entry point
├── dev.py                 # Local dev: FastAPI + bot in one process
├── test_pipeline.py       # CLI test without Telegram/payments
├── simulate_webhook.py    # Fire a fake paid webhook locally
├── kite_auth.py           # One-time Kite token exchange
├── refresh_kite_token.py  # Daily token refresh
├── run_bot.py             # Production bot entry point (Railway)
├── images/                # Logo.png, text-logo.png (embedded as base64)
├── Procfile               # Railway process definitions
├── railway.json           # Railway config
└── requirements.txt
```

---

## Quick Start

### 1. Prerequisites

```bash
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` — see [Environment Variables](#environment-variables) below.

### 2. Get a Kite access token

```bash
python kite_auth.py
```

Log in with Zerodha credentials, paste the `request_token` from the redirect URL. Copy the printed `KITE_ACCESS_TOKEN` into `.env`.

> **Tokens expire at midnight IST.** Run `python refresh_kite_token.py` each morning or automate with cron / Task Scheduler.

### 3. Run locally

```bash
# Starts FastAPI (port 8000) + Telegram bot in one process
python dev.py
```

For Razorpay webhooks to reach localhost, run ngrok in a separate terminal:

```bash
ngrok http 8000
```

Copy the `https://xxxx.ngrok-free.app` URL into `.env` as `WEBHOOK_BASE_URL`.

### 4. Test without paying

```bash
# Generate a report directly (no Telegram, no payment)
python test_pipeline.py RELIANCE basic
python test_pipeline.py TCS full
python test_pipeline.py HAL deep hindi

# Simulate a paid webhook (dev.py must be running)
python simulate_webhook.py RELIANCE basic YOUR_TELEGRAM_ID
```

---

## Environment Variables

```env
# Kite Connect (Zerodha) — token refreshed daily
KITE_API_KEY=
KITE_API_SECRET=
KITE_ACCESS_TOKEN=

# Telegram
TELEGRAM_BOT_TOKEN=

# Anthropic (Claude Haiku — AI summary + translation)
ANTHROPIC_API_KEY=

# Razorpay (use rzp_test_ keys during development)
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=

# App
WEBHOOK_BASE_URL=https://your-app.railway.app
DATABASE_URL=sqlite+aiosqlite:///./stockbot.db
```

---

## Deployment (Railway)

```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

Set all environment variables in Railway Dashboard → Variables.

Railway runs two processes (defined in `Procfile`):
- **web** — FastAPI webhook receiver
- **bot** — Telegram polling bot

After deploy, update `WEBHOOK_BASE_URL` in Railway and in the Razorpay Dashboard → Webhooks.

---

## Telegram Bot Commands

```
/start                       Welcome message
/report TICKER               Basic report (₹29, English)
/report TICKER TIER          e.g. /report TCS full
/report TICKER TIER LANGUAGE e.g. /report HAL deep hindi
/cancel                      Cancel pending unpaid orders
/help                        Usage guide with all options
```

---

## Data Sources

| Data | Source | Notes |
|---|---|---|
| Live quotes, OHLC | Kite Connect (Zerodha) | Requires paid Zerodha account |
| F&O chain, OI | Kite Connect | NSE F&O instruments |
| Fundamentals, peers | Screener.in | Public scraping (no API key needed) |
| News & sentiment | Google News RSS | feedparser, no API key needed |
| AI summary + translation | Anthropic Claude Haiku | Pay-per-token |

---

## Disclaimer

Market Daak is not a SEBI-registered Investment Adviser or Research Analyst. Reports are generated from publicly available data for informational purposes only and do not constitute investment advice. Past performance is not indicative of future results.
