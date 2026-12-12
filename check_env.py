"""
Environment & dependency checker — run before starting for the first time.

    python check_env.py

Checks:
  1. All required .env keys are set (and not placeholder values)
  2. Python packages are importable
  3. NSE bhavcopy is reachable / daily_bars is seeded
  4. Telegram bot token is valid
  5. Razorpay credentials are valid
  6. Anthropic API key is valid
"""

import os
import sys

from dotenv import load_dotenv
load_dotenv()

PASS = "✅"
FAIL = "❌"
WARN = "⚠️ "

errors = []
warnings = []


def check(label: str, ok: bool, detail: str = "", fatal: bool = True):
    if ok:
        print(f"  {PASS}  {label}")
    else:
        marker = FAIL if fatal else WARN
        print(f"  {marker}  {label}" + (f"\n       → {detail}" if detail else ""))
        if fatal:
            errors.append(label)
        else:
            warnings.append(label)


# ── 1. Env keys ──────────────────────────────────────────────────────────────

print("\n[ 1/6 ] Environment variables")

REQUIRED = {
    "TELEGRAM_BOT_TOKEN": "Create a bot via @BotFather on Telegram",
    "ANTHROPIC_API_KEY": "Get from https://console.anthropic.com/",
    "GEMINI_API_KEY": "Get from https://aistudio.google.com/apikey",
    "RAZORPAY_KEY_ID": "Get from Razorpay Dashboard → Settings → API Keys",
    "RAZORPAY_KEY_SECRET": "Get from Razorpay Dashboard → Settings → API Keys",
    "WEBHOOK_BASE_URL": "Your public HTTPS URL (ngrok for local dev)",
}

PLACEHOLDER_PATTERNS = ["your_", "xxx", "changeme", "todo"]

for key, hint in REQUIRED.items():
    val = os.getenv(key, "")
    missing = not val
    placeholder = any(p in val.lower() for p in PLACEHOLDER_PATTERNS)
    check(key, not missing and not placeholder,
          f"Not set. {hint}" if missing else (f"Looks like a placeholder: '{val[:20]}...'" if placeholder else ""))

# ── 2. Python imports ─────────────────────────────────────────────────────────

print("\n[ 2/6 ] Python packages")

PACKAGES = [
    ("telegram", "pip install python-telegram-bot==20.7"),
    ("fastapi", "pip install fastapi==0.111.0"),
    ("uvicorn", "pip install uvicorn[standard]"),
    ("pandas", "pip install pandas"),
    ("anthropic", "pip install anthropic"),
    ("razorpay", "pip install razorpay"),
    ("httpx", "pip install httpx"),
    ("sqlalchemy", "pip install sqlalchemy"),
    ("aiosqlite", "pip install aiosqlite"),
    ("feedparser", "pip install feedparser"),
    ("bs4", "pip install beautifulsoup4"),
    ("pydantic_settings", "pip install pydantic-settings"),
]

for pkg, install_hint in PACKAGES:
    try:
        __import__(pkg)
        check(pkg, True)
    except ImportError:
        check(pkg, False, install_hint)

# ── 3. Market data (NSE bhavcopy) ─────────────────────────────────────────────

print("\n[ 3/6 ] NSE bhavcopy — history seed")

try:
    import asyncio
    from app.db import ensure_db, get_session, latest_bar_date

    async def _check():
        await ensure_db()
        async with get_session() as session:
            return await latest_bar_date(session)

    latest = asyncio.run(_check())
    if latest is not None:
        check(f"daily_bars seeded — latest session {latest}", True)
    else:
        # Table is empty — verify we can at least reach the archive.
        from app.data.bhavcopy import latest_equity_bhavcopy
        res = latest_equity_bhavcopy()
        check(
            "NSE bhavcopy reachable (daily_bars empty)",
            res is not None,
            "Run: python backfill_bhavcopy.py  to seed price history",
            fatal=False,
        )
except Exception as exc:
    check("Market data (bhavcopy)", False,
          f"{exc}\nRun: python backfill_bhavcopy.py")

# ── 4. Telegram bot ───────────────────────────────────────────────────────────

print("\n[ 4/6 ] Telegram bot token")

try:
    import httpx
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    resp = httpx.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10)
    data = resp.json()
    if data.get("ok"):
        bot_name = data["result"]["username"]
        check(f"Telegram bot OK — @{bot_name}", True)
    else:
        check("Telegram bot token", False, str(data.get("description", "Invalid token")))
except Exception as exc:
    check("Telegram bot token", False, str(exc))

# ── 5. Razorpay ───────────────────────────────────────────────────────────────

print("\n[ 5/6 ] Razorpay credentials")

try:
    import razorpay
    client = razorpay.Client(auth=(
        os.getenv("RAZORPAY_KEY_ID", ""),
        os.getenv("RAZORPAY_KEY_SECRET", ""),
    ))
    # Fetch first page of orders — lightweight call to verify auth
    client.order.all({"count": 1})
    key_id = os.getenv("RAZORPAY_KEY_ID", "")
    mode = "TEST" if key_id.startswith("rzp_test_") else "LIVE"
    check(f"Razorpay credentials OK ({mode} mode)", True)
    if mode == "LIVE":
        print(f"       {WARN} You're using LIVE keys. Real money will be charged.")
except Exception as exc:
    check("Razorpay credentials", False, str(exc))

# ── 6. Anthropic ──────────────────────────────────────────────────────────────

print("\n[ 6/6 ] Anthropic API key")

try:
    import anthropic
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))
    # Tiny test call
    msg = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=5,
        messages=[{"role": "user", "content": "hi"}],
    )
    check("Anthropic API key OK", True)
except Exception as exc:
    check("Anthropic API key", False, str(exc))

# ── Summary ───────────────────────────────────────────────────────────────────

print("\n" + "=" * 50)
if not errors and not warnings:
    print(f"{PASS}  All checks passed. Ready to run: python dev.py")
else:
    if errors:
        print(f"{FAIL}  {len(errors)} error(s) must be fixed before starting:")
        for e in errors:
            print(f"     - {e}")
    if warnings:
        print(f"{WARN}  {len(warnings)} warning(s):")
        for w in warnings:
            print(f"     - {w}")
print()

if errors:
    sys.exit(1)
