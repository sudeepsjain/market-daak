"""
Candlestick price chart — returns a base64-encoded PNG string for embedding in HTML.
"""

import base64
import io
import logging
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)


def candlestick_chart_base64(
    ohlc: list[dict],
    ticker: str,
) -> str | None:
    """
    Render a dark-themed candlestick chart with MA20/MA50 overlays and a volume sub-panel.
    Returns a base64-encoded PNG string, or None on failure.
    """
    try:
        data = ohlc[-63:] if len(ohlc) > 63 else ohlc
        n = len(data)
        dates = [c["date"] for c in data]
        xs = np.arange(n)

        closes = np.array([c["close"]  for c in data], dtype=float)
        opens  = np.array([c["open"]   for c in data], dtype=float)
        highs  = np.array([c["high"]   for c in data], dtype=float)
        lows   = np.array([c["low"]    for c in data], dtype=float)
        vols   = np.array([c["volume"] for c in data], dtype=float)

        ma20 = np.full(n, np.nan)
        ma50 = np.full(n, np.nan)
        for i in range(19, n):
            ma20[i] = closes[max(0, i - 19): i + 1].mean()
        for i in range(49, n):
            ma50[i] = closes[max(0, i - 49): i + 1].mean()

        fig = plt.figure(figsize=(9, 3.6), dpi=130, facecolor="#0d2137")
        gs  = gridspec.GridSpec(2, 1, height_ratios=[3, 1], hspace=0.04)
        ax  = fig.add_subplot(gs[0])
        axv = fig.add_subplot(gs[1], sharex=ax)

        for a in (ax, axv):
            a.set_facecolor("#0d2137")
            a.tick_params(colors="#94a3b8", labelsize=6)
            for sp in a.spines.values():
                sp.set_edgecolor("#1e3a5f")

        for i in range(n):
            bullish = closes[i] >= opens[i]
            color   = "#16a34a" if bullish else "#dc2626"
            ax.vlines(i, lows[i], highs[i], color=color, linewidth=0.7, zorder=3)
            body_lo = min(opens[i], closes[i])
            body_hi = max(opens[i], closes[i])
            height  = max(body_hi - body_lo, (highs[i] - lows[i]) * 0.02)
            rect    = mpatches.Rectangle(
                (i - 0.35, body_lo), 0.7, height,
                color=color, alpha=0.85, zorder=4,
            )
            ax.add_patch(rect)

        valid20 = ~np.isnan(ma20)
        valid50 = ~np.isnan(ma50)
        if valid20.any():
            ax.plot(xs[valid20], ma20[valid20], color="#f97316", linewidth=0.9,
                    linestyle="--", zorder=5, label="MA20")
        if valid50.any():
            ax.plot(xs[valid50], ma50[valid50], color="#a855f7", linewidth=0.9,
                    linestyle=":", zorder=5, label="MA50")

        ax.yaxis.tick_right()
        ax.yaxis.set_tick_params(labelcolor="#94a3b8", labelsize=6)
        ax.xaxis.set_visible(False)
        ax.grid(axis="y", color="#1e3a5f", linewidth=0.4, linestyle="--")
        ax.legend(fontsize=6, facecolor="#0d2137", edgecolor="#1e3a5f",
                  labelcolor="#94a3b8", loc="upper left", ncol=2)
        ax.annotate(
            f"₹{closes[-1]:,.2f}", xy=(xs[-1], closes[-1]),
            xytext=(-4, 4), textcoords="offset points",
            fontsize=6.5, color="#f59e0b", fontweight="bold", ha="right",
        )
        ax.text(0.01, 0.95, ticker, transform=ax.transAxes,
                fontsize=8, color="#1e3a5f", fontweight="bold", va="top", alpha=0.7)

        bar_colors = [
            "#16a34a" if closes[i] >= opens[i] else "#dc2626"
            for i in range(n)
        ]
        axv.bar(xs, vols / 1e5, color=bar_colors, width=0.7, alpha=0.75)
        axv.yaxis.tick_right()
        axv.yaxis.set_tick_params(labelcolor="#94a3b8", labelsize=5)
        axv.set_ylabel("Vol (L)", color="#94a3b8", fontsize=5, labelpad=2)
        axv.yaxis.set_label_position("right")
        axv.grid(axis="y", color="#1e3a5f", linewidth=0.3, linestyle="--")

        tick_step = max(1, n // 7)
        tick_idx  = list(range(0, n, tick_step))
        axv.set_xticks(tick_idx)
        axv.set_xticklabels(
            [str(dates[i])[:10] if isinstance(dates[i], str) else dates[i].strftime("%d %b")
             for i in tick_idx],
            rotation=25, ha="right", fontsize=5.5, color="#94a3b8",
        )

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fig.tight_layout(pad=0.3)

        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode("ascii")

    except Exception:
        logger.warning("Candlestick chart failed", exc_info=True)
        return None
