"""
Daily Kite token refresh — run this once a day before market open (e.g. 8:45 AM IST).

The Kite access token expires at midnight IST every day.
This script automates the re-login using stored credentials.

IMPORTANT: Kite Connect requires the user to log in interactively via browser.
Full headless automation is against Zerodha's ToS.

Two modes:
  1. Manual (default): prints the login URL, waits for you to paste request_token
  2. With TOTP (semi-auto): uses pyotp + your Zerodha TOTP secret to auto-fill 2FA

The resulting access token is written back into your .env file automatically.

Setup:
    pip install pyotp  (only needed for TOTP mode)

Usage:
    python refresh_kite_token.py            # manual mode
    python refresh_kite_token.py --totp     # TOTP mode (requires KITE_TOTP_SECRET in .env)
"""

import argparse
import os
import re
import sys
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from kiteconnect import KiteConnect


ENV_FILE = Path(".env")


def _update_env_file(key: str, value: str):
    """Update or add a key=value line in .env."""
    content = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
    pattern = rf"^{re.escape(key)}=.*$"
    new_line = f"{key}={value}"
    if re.search(pattern, content, flags=re.MULTILINE):
        content = re.sub(pattern, new_line, content, flags=re.MULTILINE)
    else:
        content = content.rstrip("\n") + f"\n{new_line}\n"
    ENV_FILE.write_text(content, encoding="utf-8")
    print(f"  Updated {key} in .env")


def manual_mode(kite: KiteConnect):
    login_url = kite.login_url()
    print(f"\nOpen this URL in your browser and log in:\n  {login_url}\n")
    webbrowser.open(login_url)
    request_token = input("Paste the request_token from the redirect URL: ").strip()
    return request_token


def totp_mode(kite: KiteConnect):
    """
    Semi-automated login using Zerodha credentials + TOTP.
    Requires: KITE_USER_ID, KITE_PASSWORD, KITE_TOTP_SECRET in .env
    Uses requests to simulate the login flow.
    """
    try:
        import pyotp
        import requests
    except ImportError:
        print("ERROR: Install pyotp and requests: pip install pyotp requests")
        sys.exit(1)

    user_id = os.getenv("KITE_USER_ID")
    password = os.getenv("KITE_PASSWORD")
    totp_secret = os.getenv("KITE_TOTP_SECRET")

    if not all([user_id, password, totp_secret]):
        print("ERROR: Set KITE_USER_ID, KITE_PASSWORD, KITE_TOTP_SECRET in .env for TOTP mode.")
        sys.exit(1)

    session = requests.Session()
    api_key = os.getenv("KITE_API_KEY")

    # Step 1: Initiate login
    login_url = f"https://kite.zerodha.com/api/login"
    r = session.post(login_url, data={"user_id": user_id, "password": password})
    r.raise_for_status()
    data = r.json()
    if data.get("status") != "success":
        print(f"Login step 1 failed: {data}")
        sys.exit(1)
    request_id = data["data"]["request_id"]

    # Step 2: TOTP 2FA
    totp = pyotp.TOTP(totp_secret).now()
    r2 = session.post(
        "https://kite.zerodha.com/api/twofa",
        data={"user_id": user_id, "request_id": request_id, "twofa_value": totp, "twofa_type": "totp"},
    )
    r2.raise_for_status()
    data2 = r2.json()
    if data2.get("status") != "success":
        print(f"TOTP step failed: {data2}")
        sys.exit(1)

    # Step 3: Get request_token from Kite Connect redirect
    connect_url = f"https://kite.zerodha.com/connect/login?v=3&api_key={api_key}"
    r3 = session.get(connect_url, allow_redirects=False)
    location = r3.headers.get("Location", "")
    match = re.search(r"request_token=([^&]+)", location)
    if not match:
        print(f"Could not extract request_token from redirect: {location}")
        sys.exit(1)
    return match.group(1)


def main():
    parser = argparse.ArgumentParser(description="Refresh Kite Connect access token")
    parser.add_argument("--totp", action="store_true", help="Use TOTP for semi-automated login")
    args = parser.parse_args()

    api_key = os.getenv("KITE_API_KEY")
    api_secret = os.getenv("KITE_API_SECRET")
    if not api_key or not api_secret:
        print("ERROR: KITE_API_KEY and KITE_API_SECRET must be set in .env")
        sys.exit(1)

    kite = KiteConnect(api_key=api_key)

    print("Kite Connect Token Refresh")
    print("=" * 40)

    if args.totp:
        print("Mode: TOTP (semi-automated)")
        request_token = totp_mode(kite)
    else:
        print("Mode: Manual")
        request_token = manual_mode(kite)

    try:
        session_data = kite.generate_session(request_token, api_secret=api_secret)
        access_token = session_data["access_token"]

        _update_env_file("KITE_ACCESS_TOKEN", access_token)

        print(f"\nAccess token refreshed successfully.")
        print(f"Token: {access_token[:8]}...{access_token[-4:]}")
        print("Token written to .env. Restart your bot/server to pick it up.")
    except Exception as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
