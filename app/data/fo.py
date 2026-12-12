"""
F&O Snapshot — PCR, Max Pain, top OI strikes.

Built from the NSE F&O (FO) UDiFF bhavcopy — end-of-day open interest per
contract. OI is inherently an EOD figure, so this is if anything more correct
than sampling live quotes, and it needs no broker auth or token refresh.
This remains the hardest-to-replicate feature: exchange OI data, not something
web scraping or ChatGPT surfaces.
"""

import logging
from collections import defaultdict
from datetime import date

from app.data.bhavcopy import latest_fo_bhavcopy

logger = logging.getLogger(__name__)


def get_fo_snapshot(underlying: str, upto: date | None = None) -> dict | None:
    """
    Compute F&O snapshot for the nearest expiry of `underlying` from the latest
    available F&O bhavcopy.

    Returns dict with:
        expiry, pcr, max_pain, iv_avg,
        top_ce_strikes (list of {strike, oi}),
        top_pe_strikes (list of {strike, oi}),
        total_ce_oi, total_pe_oi,
        highest_oi_ce, highest_oi_pe,   # single strike with max OI
    Returns None if the stock has no F&O data.
    """
    underlying = underlying.strip().upper()

    result = latest_fo_bhavcopy(upto=upto)
    if result is None:
        logger.info("No F&O bhavcopy available near %s", upto or "today")
        return None
    trade_date, fo_df = result

    rows = fo_df[fo_df["underlying"] == underlying]
    if rows.empty:
        logger.info("No F&O contracts found for %s in bhavcopy %s", underlying, trade_date)
        return None

    # ── Select nearest expiry (>= trade date) ───────────────────────────────
    expiries = sorted({e for e in rows["expiry"] if e and e >= trade_date})
    if not expiries:
        return None
    nearest_expiry = expiries[0]
    expiry_rows = rows[rows["expiry"] == nearest_expiry]

    # ── Build OI table by strike ────────────────────────────────────────────
    # oi_table[strike] = {"CE": oi, "PE": oi, "CE_ltp": ltp, "PE_ltp": ltp}
    oi_table: dict[float, dict] = defaultdict(lambda: {"CE": 0, "PE": 0, "CE_ltp": 0.0, "PE_ltp": 0.0})

    for row in expiry_rows.itertuples(index=False):
        strike   = float(row.strike)
        opt_type = row.option_type  # CE or PE
        oi       = int(row.oi or 0)
        ltp      = float(row.ltp or 0)

        if opt_type == "CE":
            oi_table[strike]["CE"] += oi
            oi_table[strike]["CE_ltp"] = ltp
        elif opt_type == "PE":
            oi_table[strike]["PE"] += oi
            oi_table[strike]["PE_ltp"] = ltp

    if not oi_table:
        return None

    # ── PCR ─────────────────────────────────────────────────────────────────
    total_ce_oi = sum(v["CE"] for v in oi_table.values())
    total_pe_oi = sum(v["PE"] for v in oi_table.values())
    pcr = round(total_pe_oi / total_ce_oi, 2) if total_ce_oi > 0 else 0.0

    # ── Max Pain ─────────────────────────────────────────────────────────────
    # Max pain = strike where total option buyer loss is maximized (= writer gain max)
    # For each potential expiry price (each strike), compute total loss for all option buyers
    strikes = sorted(oi_table.keys())
    max_pain_strike = _compute_max_pain(strikes, oi_table)

    # ── Top OI strikes ───────────────────────────────────────────────────────
    sorted_by_ce = sorted(oi_table.items(), key=lambda x: x[1]["CE"], reverse=True)
    sorted_by_pe = sorted(oi_table.items(), key=lambda x: x[1]["PE"], reverse=True)

    top_ce = [{"strike": s, "oi": v["CE"]} for s, v in sorted_by_ce[:5]]
    top_pe = [{"strike": s, "oi": v["PE"]} for s, v in sorted_by_pe[:5]]

    highest_oi_ce = top_ce[0]["strike"] if top_ce else None
    highest_oi_pe = top_pe[0]["strike"] if top_pe else None

    # ── Average IV ───────────────────────────────────────────────────────────
    # The bhavcopy does not carry IV; report skips this field when None.
    iv_avg = None

    # ── OI heatmap — all strikes with CE+PE OI (for deep report) ───────────
    oi_heatmap = [
        {
            "strike":  s,
            "ce_oi":   oi_table[s]["CE"],
            "pe_oi":   oi_table[s]["PE"],
        }
        for s in strikes
    ]

    return {
        "underlying":     underlying.upper(),
        "expiry":         nearest_expiry.strftime("%d %b %Y"),
        "pcr":            pcr,
        "pcr_signal":     _pcr_label(pcr),
        "max_pain":       max_pain_strike,
        "total_ce_oi":    total_ce_oi,
        "total_pe_oi":    total_pe_oi,
        "highest_oi_ce":  highest_oi_ce,
        "highest_oi_pe":  highest_oi_pe,
        "top_ce_strikes": top_ce,
        "top_pe_strikes": top_pe,
        "iv_avg":         iv_avg,
        "oi_heatmap":     oi_heatmap,
    }


def _compute_max_pain(strikes: list[float], oi_table: dict) -> float:
    """
    Compute the max pain strike price.
    At each potential expiry price, sum up (loss for all CE buyers + loss for all PE buyers).
    Max pain = price where this total loss is maximum.
    """
    min_loss = float("inf")
    max_pain = strikes[0]

    for expiry_price in strikes:
        total_loss = 0.0
        for strike, oi in oi_table.items():
            # CE buyer loses if expiry < strike (CE expires worthless at expiry_price < strike)
            # Their loss = (premium paid — but we approximate with OI × max(0, strike - expiry_price))
            ce_buyer_loss = oi["CE"] * max(0, strike - expiry_price)
            pe_buyer_loss = oi["PE"] * max(0, expiry_price - strike)
            total_loss += ce_buyer_loss + pe_buyer_loss

        if total_loss < min_loss:
            min_loss = total_loss
            max_pain = expiry_price

    return max_pain


def _pcr_label(pcr: float) -> str:
    if pcr >= 1.5:
        return "Strongly Bullish"
    if pcr >= 1.2:
        return "Bullish"
    if pcr >= 0.8:
        return "Neutral"
    if pcr >= 0.5:
        return "Bearish"
    return "Strongly Bearish"
