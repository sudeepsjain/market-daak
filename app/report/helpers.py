"""
Shared utilities for the HTML report: brand colours, HTML escaping,
numeric coercion, image base64, and reusable components.
"""

import base64
import math
import re
from pathlib import Path

_IMAGES_DIR = Path(__file__).parent.parent.parent / "images"

# ── Brand palette ─────────────────────────────────────────────────────────────
NAVY   = "#0a2463"
TEAL   = "#0e7490"
ORANGE = "#e67e22"
GOLD   = "#f4a623"
GREEN  = "#27ae60"
RED    = "#e74c3c"
AMBER  = "#d97706"
GREY   = "#6b7280"
LIGHT  = "#f4f6fb"
BORDER = "#e2e8f0"
WHITE  = "#ffffff"
DARK   = "#1e1e2e"
MID    = "#374151"
SHADOW = "0 4px 20px rgba(10,36,99,.08)"
RADIUS = "14px"


def esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def tf(val) -> float | None:
    try:
        return float(str(val).replace(",", "").replace("%", "").replace("₹", "").strip())
    except (ValueError, TypeError):
        return None


def image_base64(filename: str) -> str | None:
    path = _IMAGES_DIR / filename
    if not path.exists():
        return None
    try:
        return base64.b64encode(path.read_bytes()).decode("ascii")
    except Exception:
        return None


def stat_grid(specs: list[tuple[str, str, str, str]], n_cols: int) -> str:
    col_class = {2: "cols-2", 3: "cols-3", 4: "cols-4", 6: "cols-6"}.get(n_cols, "cols-3")
    cards = "".join(
        f'<div class="stat-card" style="border-top-color:{accent}">'
        f'<div class="stat-label">{esc(label)}</div>'
        f'<div class="stat-value">{value_html}</div>'
        f'{"<div class=stat-tip>" + esc(tip) + "</div>" if tip else ""}'
        f'</div>'
        for label, value_html, tip, accent in specs
    )
    return f'<div class="stat-grid {col_class}">{cards}</div>'


def price_date(quote: dict) -> str:
    """Session date of the quote's closing price, e.g. "11 Dec 2026" ("" if unknown)."""
    as_of = quote.get("as_of")
    return f"{as_of:%d %b %Y}" if as_of else ""


def no_data(msg: str) -> str:
    return f'<div class="no-data">{esc(msg)}</div>'


_LOCK_SVG = (
    '<svg width="32" height="32" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.5" style="opacity:.5">'
    '<rect x="3" y="11" width="18" height="11" rx="2"></rect>'
    '<path d="M7 11V7a5 5 0 0 1 10 0v4"></path>'
    '</svg>'
)


def locked_section(content_html: str, tier_needed: str, price: str) -> str:
    """Wrap content in a blur overlay with a padlock upgrade CTA."""
    return (
        f'<div class="locked-wrap">'
        f'<div class="locked-content">{content_html}</div>'
        f'<div class="locked-overlay">'
        f'<div class="locked-cta">'
        f'{_LOCK_SVG}'
        f'<div class="lock-title">Unlock {esc(tier_needed)} Report</div>'
        f'<div class="lock-price">Upgrade to <strong>{esc(tier_needed)}</strong> — {esc(price)}</div>'
        f'<div class="lock-note">Get full analysis with all sections unlocked</div>'
        f'</div>'
        f'</div>'
        f'</div>'
    )


def verdict_pill(verdict: str) -> str:
    styles = {
        "BULLISH": ("background:#dcfce7;color:#15803d", "▲ BULLISH"),
        "BEARISH": ("background:#fee2e2;color:#b91c1c", "▼ BEARISH"),
        "NEUTRAL": ("background:#fef9c3;color:#a16207", "● NEUTRAL"),
    }
    style, label = styles.get(verdict.upper(), ("background:#f3f4f6;color:#6b7280", verdict.upper()))
    return f'<span class="verdict-pill" style="{style}">{label}</span>'


def progress_bar(pct: float, color: str, label: str = "") -> str:
    safe_pct = max(0, min(100, pct))
    label_html = f'<div class="fin-bar-label">{esc(label)}</div>' if label else ""
    return (
        f'<div class="fin-bar-wrap">'
        f'{label_html}'
        f'<div class="fin-bar-track">'
        f'<div class="fin-bar-fill" style="width:{safe_pct:.1f}%;background:{color}"></div>'
        f'</div>'
        f'</div>'
    )


def parse_mcap_cr(mcap_str: str) -> float | None:
    if not mcap_str:
        return None
    cleaned = re.sub(r"[₹,\s]", "", str(mcap_str)).replace("Cr", "").replace("cr", "").strip()
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def risk_gauge_svg(score: int) -> str:
    """Inline SVG semicircle risk gauge with needle."""
    cx, cy, r = 100, 110, 80

    def arc_pt(s: int):
        a = math.radians((s / 100 * 180) - 90)
        return cx + r * math.sin(a), cy - r * math.cos(a)

    def arc_seg(s0: int, s1: int, color: str) -> str:
        x1, y1 = arc_pt(s0)
        x2, y2 = arc_pt(s1)
        large = 1 if (s1 - s0) > 50 else 0
        return (
            f'<path d="M {x1:.1f} {y1:.1f} A {r} {r} 0 {large} 1 {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="14" stroke-linecap="butt"/>'
        )

    a_needle = math.radians((score / 100 * 180) - 90)
    nx = cx + 68 * math.sin(a_needle)
    ny = cy - 68 * math.cos(a_needle)

    gauge_color = GREEN if score < 40 else (AMBER if score < 65 else RED)
    level = "LOW RISK" if score < 40 else ("MODERATE RISK" if score < 65 else "HIGH RISK")

    return (
        f'<svg viewBox="0 0 200 130" style="width:100%;max-width:260px;display:block;margin:0 auto">'
        f'{arc_seg(0, 100, "#e8edf5")}'
        f'{arc_seg(0, 33, GREEN)}'
        f'{arc_seg(33, 66, AMBER)}'
        f'{arc_seg(66, 100, RED)}'
        f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" '
        f'stroke="{DARK}" stroke-width="3" stroke-linecap="round"/>'
        f'<circle cx="{cx}" cy="{cy}" r="5" fill="{DARK}"/>'
        f'<text x="{cx}" y="{cy + 20}" text-anchor="middle" font-size="13" '
        f'font-weight="800" fill="{gauge_color}" font-family="Segoe UI,sans-serif">{score}</text>'
        f'</svg>'
        f'<div class="risk-gauge-label" style="color:{gauge_color}">{level}</div>'
        f'<div class="risk-gauge-note">Score {score}/100 — based on RSI, trend, debt &amp; price position</div>'
    )
