#!/usr/bin/env python3
"""
One-time backfill: seed daily_bars with the last N trading sessions from NSE
equity bhavcopy. Run once before the first report; safe to re-run (idempotent).

    python backfill_bhavcopy.py            # 250 sessions (default)
    python backfill_bhavcopy.py 300        # custom session count

No Kite token required — bhavcopy is a public end-of-day file.
"""

import asyncio
import logging
import sys

from app.data.ingest import backfill

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)


def main() -> None:
    sessions = int(sys.argv[1]) if len(sys.argv) > 1 else 250
    rows = asyncio.run(backfill(sessions=sessions))
    print(f"Backfill done — {rows} bars stored across ~{sessions} sessions.")


if __name__ == "__main__":
    main()
