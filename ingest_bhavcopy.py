#!/usr/bin/env python3
"""
Daily ingest: append the most recent NSE equity bhavcopy to daily_bars and warm
the F&O cache for that session. Idempotent — a session already stored is skipped.

Run each evening after ~19:00 IST (when NSE publishes the day's bhavcopy):

    python ingest_bhavcopy.py

Schedule it with cron / Railway cron / GitHub Actions — no token to refresh.
"""

import asyncio
import logging

from app.data.ingest import ingest_latest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)


def main() -> None:
    rows = asyncio.run(ingest_latest())
    print(f"Ingest done — {rows} new bars stored.")


if __name__ == "__main__":
    main()
