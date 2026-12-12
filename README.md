# Market Dak

**Plain-language stock reports for Indian retail investors, delivered on Telegram. Pay per report, no subscription.**

Send the bot an NSE ticker, pay a small amount through Razorpay, and get back a self-contained HTML report: price action, fundamentals, options data and news, with an AI-written explanation of what the numbers mean. Reports are available in English and 10 Indian languages.

![Market Dak landing page](docs/images/landing.png)

> [!IMPORTANT]
> Market Dak is **not** a SEBI-registered Investment Adviser or Research Analyst. Reports are generated from publicly available data for educational purposes and are not investment advice.

## Contents

- [What a report looks like](#what-a-report-looks-like)
- [Report types](#report-types)
- [How it works](#how-it-works)
- [Run it locally](#run-it-locally)
- [Configuration](#configuration)
- [Testing](#testing)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Data sources](#data-sources)
- [Known limitations](#known-limitations)

## What a report looks like

| Deep report, English | Full report, Hindi |
|---|---|
| ![Deep report for TCS in English](docs/images/report-deep.png) | ![Full report for TCS in Hindi](docs/images/report-hindi.png) |

Each report is one HTML file with its styles and images embedded, so it opens in any browser straight from Telegram. With the app running, samples are at `/sample/full`, `/sample/deep`, `/sample/fundamental` and `/sample/kyc`.

## Report types

| Type | Price | What it answers | What's inside |
|---|---|---|---|
| `full` (default) | ₹49 | How is this stock doing right now? | Trend, RSI, moving averages, support and resistance, key fundamentals, news sentiment, F&O snapshot, AI summary |
| `deep` | ₹99 | What does the whole picture look like? | Everything in `full`, plus a candlestick chart, MACD, Bollinger Bands and ADX, sector peers, shareholding, options heatmap, bear/base/bull scenarios, risk score, DCF calculator |
| `fundamental` | ₹79 | Is the business financially healthy? | 5-year P&L, balance sheet, cash flow, quarterly results, return ratios, peers, revenue segments, AI verdict |
| `kyc` (Know Your Company) | ₹49 | What does this company actually do? | Business explained simply, strengths, revenue breakdown, management, ownership, key risks, news |

### Bot commands

```text
/report RELIANCE               full report in English
/report RELIANCE hindi         full report in Hindi
/report TCS deep               deep report in English
/report INFY kyc tamil         Know Your Company report in Tamil
/cancel                        cancel unpaid orders
/help                          usage guide
```

**Languages:** Hindi, Tamil, Telugu, Kannada, Malayalam, Marathi, Gujarati, Bengali, Punjabi and Odia. The narrative is translated; numbers and terms such as RSI, P/E and PCR stay in English.

## How it works

One Python process runs three things: the web server, the Telegram bot and a nightly job that loads market prices.

```mermaid
flowchart TD
    U([Telegram user]) -->|"/report TCS deep"| B[Bot]
    B -->|creates order| DB[(Database)]
    B -->|sends payment link| U
    U -->|pays| R[Razorpay]
    R -->|signed webhook| W[FastAPI]
    W -->|claims the order once| DB
    W --> P[Report pipeline]
    DB -->|stored prices| P
    X[Screener, NSE, Google News] --> P
    P --> A[LLM: analyse and translate]
    A --> H[HTML report]
    H -->|sends document| U
    N[NSE daily price files] -->|nightly at 20:00 IST| DB
```

1. **Order.** The bot checks that its services are healthy and that it holds prices for the ticker *before* asking for money, then creates a Razorpay payment link.
2. **Payment.** Razorpay calls `/webhook/razorpay`. The signature is verified, and the order is claimed with a single atomic update, so duplicate webhooks can't produce two reports.
3. **Report.** A [LangGraph](https://github.com/langchain-ai/langgraph) pipeline fetches data in parallel, computes indicators, asks an LLM for the analysis, translates it if needed and renders the HTML.
4. **Delivery.** The file is sent on Telegram. If anything fails, the app attempts a refund and tells the user.

### Where prices come from

Prices come from NSE's *bhavcopy*, the public file the exchange publishes after each trading day. No broker account or access token is needed. **Prices are therefore end-of-day, not live.**

Each day's bar is stored twice: as traded, and adjusted for splits, bonuses and rights issues, so a 1:10 split doesn't look like a 90% crash. If the app was offline, the next nightly run fills in the sessions it missed. [docs/PRICE_DATA.md](docs/PRICE_DATA.md) explains the design in detail.

### Tech stack

| Area | Tools |
|---|---|
| Web and bot | FastAPI, uvicorn, python-telegram-bot |
| AI | LangChain and LangGraph, with Claude and Gemini models |
| Data | pandas, NumPy, httpx, BeautifulSoup, feedparser, yfinance, pdfplumber |
| Charts | Matplotlib |
| Storage | SQLAlchemy (async), with SQLite locally and Postgres in production |
| Payments and hosting | Razorpay, Railway |

## Run it locally

**You need:** Python 3.12, a Telegram bot token from [@BotFather](https://t.me/BotFather), an [Anthropic API key](https://console.anthropic.com/), a [Gemini API key](https://aistudio.google.com/apikey), and Razorpay **test** keys.

```bash
git clone https://github.com/sudeepsjain/market-daak.git
cd market-daak

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then fill in your keys
python backfill_bhavcopy.py        # load about 250 trading days of prices (once)
python check_env.py                # confirm keys and data are ready
```

### Generate a report without Telegram or payments

This is the quickest way to see the project working. It saves the report in `reports/` and makes a few paid LLM calls.

```bash
python test_pipeline.py RELIANCE
python test_pipeline.py INFY kyc hindi
```

### Run the whole app

```bash
python dev.py                      # http://localhost:8000
```

> [!WARNING]
> Use a separate Telegram bot for development. Running locally with the production token takes over its messages and discards any that are waiting.

Razorpay needs a public URL to reach your machine. Run `ngrok http 8000`, set `WEBHOOK_BASE_URL` to the address it gives you, and add `<that address>/webhook/razorpay` in the Razorpay dashboard for the `payment.captured` event. Set the webhook's secret to the same value as `RAZORPAY_KEY_SECRET`, because that is what the app verifies against.

To test delivery without paying, leave `dev.py` running and use:

```bash
python simulate_webhook.py RELIANCE full YOUR_TELEGRAM_ID
```

[SETUP.md](SETUP.md) has a longer step-by-step guide.

## Configuration

Settings are read from `.env`. Never commit that file.

| Variable | Required | Purpose |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Yes | The bot's identity |
| `ANTHROPIC_API_KEY` | Yes | Claude models |
| `GEMINI_API_KEY` | Yes | Gemini models (the default for translation) |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Yes | Payments. Use `rzp_test_` keys in development |
| `WEBHOOK_BASE_URL` | For `dev.py` | Public address of the app |
| `DATABASE_URL` | No | Defaults to a local SQLite file |
| `ANALYSIS_MODEL`, `TRANSLATION_MODEL` | No | Model aliases, listed in [app/llm.py](app/llm.py) |
| `ENABLE_SCHEDULER`, `SCHEDULER_HOUR_IST` | No | Nightly price update (on, 20:00 IST) |
| `ANNUAL_REPORTS_DIR` | No | Where annual-report PDFs are cached |

Prices, report types and languages are defined in [app/config.py](app/config.py).

### HTTP endpoints

| Endpoint | Purpose |
|---|---|
| `GET /` | Landing page |
| `GET /sample/{type}` and `/sample/{type}/{language}` | Sample reports |
| `GET /health` | Whether prices are fresh and the AI models respond |
| `POST /webhook/razorpay` | Payment notifications (signature required) |

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests run offline against an in-memory database. They cover bot commands, order handling, price adjustment, missed-session recovery, the holiday calendar and the scheduler.

## Deployment

The app runs on Railway as one service plus a Postgres database. [DEPLOY.md](DEPLOY.md) is the full runbook. Use Postgres in production: Railway's local disk is wiped on every deploy, which would erase orders stored in SQLite.

## Project structure

```text
app/
  main.py            Web server, webhook, and startup of the bot and scheduler
  config.py          Settings, prices, languages
  payments.py        Razorpay links and refunds
  health.py          Checks run before accepting an order
  scheduler.py       Nightly price update
  llm.py             Model aliases and providers
  landing.py         Landing page
  data/              Prices, fundamentals, news, options, annual reports
  analysis/          Technical indicators, AI analysis, translation
  report/            Pipeline, page sections, charts, styling
  db/                Tables and queries
  samples/           Pre-generated sample reports
bot.py               Telegram command handlers
dev.py               Run everything locally
backfill_bhavcopy.py Load price history (once)
ingest_bhavcopy.py   Run the nightly price update by hand
check_env.py         Check keys and data
test_pipeline.py     Generate a report from the command line
simulate_webhook.py  Send a fake payment to a local server
gen_samples.py       Rebuild the full and deep sample reports
tests/               Automated tests
docs/                Price-data design and images
```

**Where to start reading:** `cmd_report` in [bot.py](bot.py), then `razorpay_webhook` in [app/main.py](app/main.py), then [app/report/pipeline.py](app/report/pipeline.py). That is the path of one order from message to report.

## Data sources

| Data | Source |
|---|---|
| Daily prices, open interest | NSE bhavcopy files |
| Splits, bonuses, rights, holidays | NSE, with BSE adjusted prices as a cross-check |
| Fundamentals, peers, shareholding | Screener.in, yfinance, Tickertape |
| Revenue segments | Company annual reports published on NSE |
| Company background | Wikipedia, Screener.in |
| News | Google News RSS |

These are public pages and files, not contracted data feeds. They can change or block access without notice, so check each provider's terms before relying on them commercially.

## Known limitations

- **End-of-day data only.** There are no intraday prices.
- **BSE cross-checks can be blocked.** BSE sometimes refuses automated requests. Splits and bonuses then use the ratio NSE publishes, but large price gaps that NSE didn't explain stay unadjusted.
- **Translation is partial.** Some labels remain in English in translated reports.
- **No database migrations.** New tables are created automatically; changes to existing columns must be applied by hand.
- **AI text can be wrong.** Check important figures against the source.
