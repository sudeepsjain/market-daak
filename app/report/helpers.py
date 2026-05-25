"""
Shared utilities for the HTML report: brand colours, HTML escaping,
numeric coercion, image base64, and the reusable stat-card grid.
"""

import base64
from pathlib import Path

_IMAGES_DIR = Path(__file__).parent.parent.parent / "images"

# ── Brand palette (hex) ───────────────────────────────────────────────────────
NAVY   = "#0d2137"
TEAL   = "#0e7490"
ORANGE = "#f97316"
GOLD   = "#f59e0b"
GREEN  = "#16a34a"
RED    = "#dc2626"
AMBER  = "#d97706"
GREY   = "#64748b"
LIGHT  = "#f1f5f9"
BORDER = "#cbd5e1"
WHITE  = "#ffffff"
DARK   = "#0f172a"
MID    = "#334155"


def esc(text: str) -> str:
    """Escape a string for safe HTML embedding."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def tf(val) -> float | None:
    """Try to parse val as float; return None on failure."""
    try:
        return float(str(val).replace(",", "").replace("%", "").replace("₹", "").strip())
    except (ValueError, TypeError):
        return None


def image_base64(filename: str) -> str | None:
    """Return base64-encoded content of an image file, or None if missing."""
    path = _IMAGES_DIR / filename
    if not path.exists():
        return None
    try:
        return base64.b64encode(path.read_bytes()).decode("ascii")
    except Exception:
        return None


def stat_grid(specs: list[tuple[str, str, str, str]], n_cols: int) -> str:
    """
    Render a CSS grid of stat cards.

    Each spec is (label, value_html, tip, accent_color).
    tip may be an empty string to omit it.
    """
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


def no_data(msg: str) -> str:
    return f'<div class="no-data">{esc(msg)}</div>'
