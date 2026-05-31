"""
Daily Kite token refresh — run once a day before market open (8:45 AM IST).

The Kite access token expires at midnight IST every day.

Modes:
  Manual (default): opens browser, waits for request_token paste
  TOTP (--totp):    semi-automated login using pyotp + Zerodha credentials
  Push (--push):    after refreshing, hot-reloads the token into the running
                    Railway web service via POST /admin/kite-token — no redeploy needed

Usage:
    python refresh_kite_token.py                     # manual, update .env only
    python refresh_kite_token.py --totp              # TOTP mode
    python refresh_kite_token.py --totp --push       # TOTP + push to Railway
    python refresh_kite_token.py --push              # manual + push to Railway

For Railway production: run --totp --push from a cron job or Windows Task Scheduler.
Requires KITE_USER_ID, KITE_PASSWORD, KITE_TOTP_SECRET in .env for TOTP mode.
Requires WEBHOOK_BASE_URL and RAZORPAY_KEY_SECRET in .env for --push mode.
"""

import argparse
import os
import re
import sys
import webbrowser
from datetime import datetime, timezone, timedelta
from pathlib import Path

_IST = timezone(timedelta(hours=5, minutes=30))

from dotenv import load_dotenv
load_dotenv()

from kiteconnect import KiteConnect

ENV_FILE = Path(".env")


def _update_env_file(key: str, value: str):
    content = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
    pattern = rf"^{re.escape(key)}=.*$"
    new_line = f"{key}={value}"
    if re.search(pattern, content, flags=re.MULTILINE):
        content = re.sub(pattern, new_line, content, flags=re.MULTILINE)
    else:
        content = content.rstrip("\n") + f"\n{new_line}\n"
    ENV_FILE.write_text(content, encoding="utf-8")
    print(f"  Updated {key} in .env")


def manual_mode(kite: KiteConnect) -> str:
    login_url = kite.login_url()
    print(f"\nOpen this URL in your browser and log in:\n  {login_url}\n")
    webbrowser.open(login_url)
    return input("Paste the request_token from the redirect URL: ").strip()


def totp_mode(kite: KiteConnect) -> str:
    try:
        import pyotp
        import httpx
    except ImportError:
        print("ERROR: pip install pyotp httpx")
        sys.exit(1)

    user_id     = os.getenv("KITE_USER_ID")
    password    = os.getenv("KITE_PASSWORD")
    totp_secret = os.getenv("KITE_TOTP_SECRET")
    api_key     = os.getenv("KITE_API_KEY")

    if not all([user_id, password, totp_secret]):
        print("ERROR: Set KITE_USER_ID, KITE_PASSWORD, KITE_TOTP_SECRET in .env for TOTP mode.")
        sys.exit(1)

    with httpx.Client() as s:
        r = s.post("https://kite.zerodha.com/api/login",
                   data={"user_id": user_id, "password": password})
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "success":
            print(f"Login step 1 failed: {data}"); sys.exit(1)
        request_id = data["data"]["request_id"]

        totp = pyotp.TOTP(totp_secret).now()
        r2 = s.post("https://kite.zerodha.com/api/twofa",
                    data={"user_id": user_id, "request_id": request_id,
                          "twofa_value": totp, "twofa_type": "totp"})
        r2.raise_for_status()
        if r2.json().get("status") != "success":
            print(f"TOTP step failed: {r2.json()}"); sys.exit(1)

        r3 = s.get(f"https://kite.zerodha.com/connect/login?v=3&api_key={api_key}",
                   follow_redirects=False)
        location = r3.headers.get("location", "")
        match = re.search(r"request_token=([^&]+)", location)
        if not match:
            print(f"Could not extract request_token from: {location}"); sys.exit(1)
        return match.group(1)


def push_to_railway(access_token: str):
    """Hot-reload the token into the running Railway web service."""
    import httpx

    base_url = os.getenv("WEBHOOK_BASE_URL", "").rstrip("/")
    secret   = os.getenv("RAZORPAY_KEY_SECRET", "")
    if not base_url or not secret:
        print("  WARNING: WEBHOOK_BASE_URL or RAZORPAY_KEY_SECRET not set — skipping push")
        return

    url = f"{base_url}/admin/kite-token"
    try:
        r = httpx.post(url, json={"access_token": access_token},
                       headers={"X-Admin-Secret": secret}, timeout=10)
        if r.status_code == 200:
            print(f"  Token pushed to Railway web service ({base_url}) ✅")
        else:
            print(f"  Push failed: {r.status_code} {r.text}")
    except Exception as exc:
        print(f"  Push error: {exc}")


def main():
    parser = argparse.ArgumentParser(description="Refresh Kite Connect access token")
    parser.add_argument("--totp", action="store_true", help="Semi-automated TOTP login")
    parser.add_argument("--push", action="store_true",
                        help="Hot-reload token into Railway web service after refresh")
    args = parser.parse_args()

    api_key    = os.getenv("KITE_API_KEY")
    api_secret = os.getenv("KITE_API_SECRET")
    if not api_key or not api_secret:
        print("ERROR: KITE_API_KEY and KITE_API_SECRET must be in .env")
        sys.exit(1)

    kite = KiteConnect(api_key=api_key)
    print("Kite Connect Token Refresh")
    print("=" * 40)

    request_token = totp_mode(kite) if args.totp else manual_mode(kite)

    try:
        session_data = kite.generate_session(request_token, api_secret=api_secret)
        access_token = session_data["access_token"]
        today_ist = datetime.now(_IST).strftime("%Y-%m-%d")
        _update_env_file("KITE_ACCESS_TOKEN", access_token)
        _update_env_file("KITE_TOKEN_DATE", today_ist)
        print(f"\n✅ Token refreshed: {access_token[:8]}...{access_token[-4:]} (date: {today_ist})")

        if args.push:
            push_to_railway(access_token)
        else:
            print("Restart your server to pick up the new token, or use --push to hot-reload.")
    except Exception as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
