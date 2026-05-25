"""
One-time Kite Connect auth helper.

Run this ONCE to get your access token:
    python kite_auth.py

It will open the Kite login URL in your browser.
After you log in and authorize, paste the request_token shown in the redirect URL.
The access_token is printed — add it to your .env.

Access tokens expire at midnight IST daily.
For production, automate refresh via a cron job or scheduled task.
"""

import os
import sys
import webbrowser

from dotenv import load_dotenv
load_dotenv()

from kiteconnect import KiteConnect


def main():
    api_key = os.getenv("KITE_API_KEY")
    api_secret = os.getenv("KITE_API_SECRET")

    if not api_key or not api_secret:
        print("ERROR: Set KITE_API_KEY and KITE_API_SECRET in your .env file first.")
        sys.exit(1)

    kite = KiteConnect(api_key=api_key)
    login_url = kite.login_url()

    print(f"\n1. Opening Kite login URL in your browser...")
    print(f"   {login_url}\n")
    webbrowser.open(login_url)

    print("2. Log in with your Zerodha credentials and authorize the app.")
    print("3. After redirect, copy the 'request_token' from the URL and paste it below.\n")

    request_token = input("Paste request_token here: ").strip()

    try:
        data = kite.generate_session(request_token, api_secret=api_secret)
        access_token = data["access_token"]
        print(f"\n✅ Success! Your access token:")
        print(f"   KITE_ACCESS_TOKEN={access_token}")
        print(f"\nAdd this to your .env file.")
        print(f"Reminder: This token expires at midnight IST. Run this script daily or automate.")
    except Exception as exc:
        print(f"\n❌ Error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
