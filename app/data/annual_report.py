"""
Annual report pipeline — download from NSE, parse key data, cache as JSON.

Flow:
  1. Check local cache ({ANNUAL_REPORTS_DIR}/{ticker}/{ticker}_parsed.json)
  2. If stale/missing, look for existing PDF in same folder
  3. If no PDF, download latest from NSE via nse package
  4. Parse PDF for: revenue segments, geography, financial highlights, MD&A snippet
  5. Save parsed JSON cache

ANNUAL_REPORTS_DIR defaults to D:/Work/reports/annual_reports
(the pre-downloaded Nifty50 PDFs live there).
Can be overridden by env var ANNUAL_REPORTS_DIR.
"""

import json
import logging
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# Where PDFs and parsed JSON live — use the pre-downloaded Nifty50 folder if present
_DEFAULT_DIR = Path("D:/Work/reports/annual_reports")
_FALLBACK_DIR = Path(__file__).parent.parent.parent / "annual_reports"

ANNUAL_REPORTS_DIR = Path(os.environ.get("ANNUAL_REPORTS_DIR", str(_DEFAULT_DIR)))
if not ANNUAL_REPORTS_DIR.exists():
    ANNUAL_REPORTS_DIR = _FALLBACK_DIR
    ANNUAL_REPORTS_DIR.mkdir(parents=True, exist_ok=True)

CACHE_TTL_DAYS = 180  # re-parse only if older than 6 months


# ── Public API ────────────────────────────────────────────────────────────────

def get_annual_report_data(ticker: str) -> dict:
    """
    Return parsed annual report data for ticker.
    Downloads and parses if not cached. Returns empty dict on failure.
    """
    ticker = ticker.strip().upper()
    cache_path = ANNUAL_REPORTS_DIR / ticker / f"{ticker}_parsed.json"

    # Return cache if fresh
    if cache_path.exists():
        age = datetime.now() - datetime.fromtimestamp(cache_path.stat().st_mtime)
        if age < timedelta(days=CACHE_TTL_DAYS):
            try:
                data = json.loads(cache_path.read_text(encoding="utf-8"))
                logger.info("Annual report cache hit for %s (%d days old)", ticker, age.days)
                return data
            except Exception:
                pass

    # Find or download PDF
    pdf_path = _find_pdf(ticker)
    if pdf_path is None:
        pdf_path = _download_pdf(ticker)
    if pdf_path is None:
        logger.warning("No annual report available for %s", ticker)
        return {}

    # Parse
    data = _parse_pdf(pdf_path, ticker)
    if data:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Annual report parsed and cached for %s", ticker)

    return data


# ── PDF finder ────────────────────────────────────────────────────────────────

def _find_pdf(ticker: str) -> Path | None:
    """Look for an existing PDF in the ticker's folder."""
    folder = ANNUAL_REPORTS_DIR / ticker
    if not folder.exists():
        return None
    pdfs = sorted(folder.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    return pdfs[0] if pdfs else None


# ── Downloader ────────────────────────────────────────────────────────────────

def _download_pdf(ticker: str) -> Path | None:
    """Download latest annual report PDF from NSE."""
    try:
        from nse import NSE  # type: ignore
    except ImportError:
        logger.warning("nse package not installed — cannot download annual reports. Run: pip install nse")
        return None

    dest_dir = ANNUAL_REPORTS_DIR / ticker
    dest_dir.mkdir(parents=True, exist_ok=True)

    try:
        with NSE(download_folder=str(ANNUAL_REPORTS_DIR)) as nse:
            data = nse.annual_reports(symbol=ticker)
            reports = data.get("data", [])
            if not reports:
                logger.warning("NSE: no annual reports found for %s", ticker)
                return None

            latest = reports[0]
            url = latest.get("fileName", "")
            year = latest.get("year", "unknown")
            if not url:
                return None

            def _safe(s: str) -> str:
                return "".join(c if c.isalnum() or c in "._-" else "_" for c in s)[:100]

            dest_file = dest_dir / f"{ticker}_{year}_{_safe(url.split('/')[-1])}"
            if dest_file.exists():
                return dest_file

            saved = nse.download_document(url, folder=str(dest_dir))
            saved_path = Path(saved)
            if saved_path.exists() and saved_path != dest_file:
                saved_path.rename(dest_file)
                saved_path = dest_file

            size_kb = saved_path.stat().st_size // 1024
            logger.info("Downloaded annual report for %s (%d KB)", ticker, size_kb)
            time.sleep(1)
            return saved_path

    except Exception as exc:
        logger.warning("Failed to download annual report for %s: %s", ticker, exc)
        return None


# ── PDF parser ────────────────────────────────────────────────────────────────

def _parse_pdf(pdf_path: Path, ticker: str) -> dict:
    """Extract key data from annual report PDF."""
    try:
        import pdfplumber  # type: ignore
    except ImportError:
        logger.warning("pdfplumber not installed — cannot parse annual reports. Run: pip install pdfplumber")
        return {}

    result = {
        "ticker":           ticker,
        "pdf_file":         pdf_path.name,
        "parsed_at":        datetime.now().isoformat(),
        "geo_segments":     [],
        "biz_segments":     [],
        "highlights":       [],
        "mda_snippet":      "",
        "total_pages":      0,
    }

    try:
        with pdfplumber.open(pdf_path) as pdf:
            result["total_pages"] = len(pdf.pages)
            scan_limit = min(len(pdf.pages), 80)

            for i in range(scan_limit):
                try:
                    page = pdf.pages[i]
                    text = page.extract_text() or ""
                    tl = text.lower()
                except Exception:
                    continue

                needs_seg = _is_segment_page(tl)
                needs_seg = needs_seg and not (result["geo_segments"] and result["biz_segments"])

                if needs_seg:
                    _extract_segments_spatial(page, result)

                if _is_highlights_page(tl) and not result["highlights"]:
                    _extract_highlights(text, result)

                if _is_mda_page(tl) and not result["mda_snippet"]:
                    _extract_mda(text, result)

    except Exception as exc:
        logger.warning("PDF parse error for %s: %s", ticker, exc)

    return result


def _is_segment_page(text_lower: str) -> bool:
    # Only trigger on pages with explicit revenue-distribution/segment headers
    # Avoid false-positive on award pages that mention geographies in prose
    return any(kw in text_lower for kw in [
        "revenue distribution by geographical",
        "revenue distribution by business",
        "revenue by geography",
        "revenue by geograph",
        "geographic revenue",
        "segment revenue",
        "geographic breakdown",
        "geography-wise revenue",
    ])


def _is_highlights_page(text_lower: str) -> bool:
    return any(kw in text_lower for kw in [
        "financial highlight", "key highlight", "at a glance",
        "performance highlight", "financial summary",
    ])


def _is_mda_page(text_lower: str) -> bool:
    return any(kw in text_lower for kw in [
        "management discussion", "management's discussion",
        "md&a", "business overview", "industry overview",
    ])


_PCT_RE = re.compile(r"^\d{1,3}\.\d{1,2}$")

# ── Known geo label keywords (longest match first) ────────────────────────────
_GEO_NAMES = [
    ("north america", "North America"),
    ("rest of the world", "Rest of the World"),
    ("rest of world", "Rest of the World"),
    ("asia pacific", "Asia Pacific"),
    ("middle east", "Middle East"),
    ("latin america", "Latin America"),
    ("europe", "Europe"),
    ("india", "India"),
    ("africa", "Africa"),
    ("americas", "Americas"),
    ("apac", "Asia Pacific"),
    ("emea", "EMEA"),
]

# ── Known biz segment abbreviations → display name ────────────────────────────
_BIZ_ABBR = {
    "fs": "Financial Services",
    "retail": "Retail",
    "com": "Communications",
    "eurs": "Energy & Utilities",
    "mfg": "Manufacturing",
    "hi-tech": "Hi-Tech",
    "hitech": "Hi-Tech",
    "ls": "Life Sciences",
    "others": "Others",
    "bfsi": "BFSI",
    "banking": "Banking",
    "insurance": "Insurance",
    "healthcare": "Healthcare",
    "telecom": "Telecom",
    "pharma": "Pharma",
    "auto": "Auto",
    "utilities": "Utilities",
}


def _extract_segments_spatial(page, result: dict):
    """
    Use pdfplumber word-level positions to extract segment percentages.

    Bar charts in annual reports print number labels above each bar.
    By finding the x-axis label line and reading numbers in the same column
    above each label, we get accurate per-segment data without being fooled
    by nearby text that happens to contain numbers.
    """
    from collections import defaultdict

    try:
        words = page.extract_words()
    except Exception:
        return
    if not words:
        return

    # ── Build line groups (words on same horizontal line) ─────────────────────
    line_map = defaultdict(list)
    for w in words:
        line_map[round(w["top"] / 4) * 4].append(w)
    sorted_lines = sorted(line_map.items())  # (y_key, [words])

    # ── Find label lines ───────────────────────────────────────────────────────
    geo_label_y = None
    geo_label_words = []
    biz_label_y = None
    biz_label_words = []

    for y, lw in sorted_lines:
        texts_lower = {w["text"].lower() for w in lw}

        # Geo label line: contains "North" + "America" or "Europe" + "India" together
        if (("north" in texts_lower and "america" in texts_lower) or
                ("europe" in texts_lower and "india" in texts_lower)):
            geo_label_y = y
            geo_label_words = sorted(lw, key=lambda w: w["x0"])

        # Biz label line: abbreviated codes like FS, COM, EURS, MFG on a single axis line
        cleaned = {re.sub(r"\(\d+\)", "", w["text"]).strip().lower() for w in lw}
        if ("retail" in cleaned and
                ("fs" in cleaned or "com" in cleaned or "mfg" in cleaned)):
            biz_label_y = y
            biz_label_words = sorted(lw, key=lambda w: w["x0"])

    # ── Parse label names + x-centers ─────────────────────────────────────────
    if geo_label_y and not result["geo_segments"]:
        labels = _parse_geo_label_positions(geo_label_words)
        if labels:
            min_y = 0
            segs = _extract_column_values(words, labels, geo_label_y, min_y)
            if segs:
                result["geo_segments"] = segs

    if biz_label_y and not result["biz_segments"]:
        labels = _parse_biz_label_positions(biz_label_words)
        if labels:
            min_y = geo_label_y or 0
            segs = _extract_column_values(words, labels, biz_label_y, min_y)
            if segs:
                result["biz_segments"] = segs


def _parse_geo_label_positions(label_words):
    """
    Given words on the geographic label axis line, return [(display_name, x_center)].
    Handles multi-word labels (North America, Rest of the World).
    """
    labels = []
    wlist = label_words[:]
    i = 0
    while i < len(wlist):
        # Try longest match first (up to 5 words)
        matched = False
        for n in range(min(5, len(wlist) - i), 0, -1):
            phrase = " ".join(w["text"].lower() for w in wlist[i:i+n])
            for kw, display in _GEO_NAMES:
                if phrase == kw:
                    x0 = wlist[i]["x0"]
                    x1 = wlist[i + n - 1]["x1"]
                    labels.append((display, (x0 + x1) / 2))
                    i += n
                    matched = True
                    break
            if matched:
                break
        if not matched:
            i += 1
    return labels


def _parse_biz_label_positions(label_words):
    """
    Given words on the business segment axis line, return [(display_name, x_center)].
    Handles "(N)" annotation suffixes.
    """
    labels = []
    for w in label_words:
        clean = re.sub(r"\s*\(\d+\)\s*", "", w["text"]).strip().lower()
        if clean in _BIZ_ABBR:
            labels.append((_BIZ_ABBR[clean], (w["x0"] + w["x1"]) / 2))
    return labels


def _extract_column_values(words, labels, label_y, min_y, tolerance=38):
    """
    For each (name, x_center) label, collect percentage numbers in the same
    x-column above the label line.  Returns list of segment dicts.
    """
    segments = []
    for seg_name, lx in labels:
        col = []
        for w in words:
            if w["top"] >= label_y - 2:
                continue
            if min_y and w["top"] <= min_y:
                continue
            if not _PCT_RE.match(w["text"]):
                continue
            if abs((w["x0"] + w["x1"]) / 2 - lx) <= tolerance:
                col.append((w["top"], float(w["text"])))

        if not col:
            continue
        col.sort()  # ascending y = highest on page first (taller bar)
        entry = {"name": seg_name, "pct_curr": col[0][1]}
        if len(col) >= 2:
            entry["pct_prev"] = col[1][1]
        segments.append(entry)

    return segments


def _extract_highlights(text: str, result: dict):
    """Extract key financial highlights — lines with numbers and % signs."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in lines:
        if (re.search(r"\d", line) and
                any(kw in line.lower() for kw in [
                    "revenue", "profit", "growth", "return", "eps", "dividend",
                    "cash", "ebitda", "margin", "income", "order"
                ]) and
                len(line) > 20 and len(line) < 200):
            result["highlights"].append(line)
            if len(result["highlights"]) >= 8:
                break


def _extract_mda(text: str, result: dict):
    """Extract 2-3 sentences from MD&A overview."""
    # Find first paragraph with meaningful content
    paras = re.split(r"\n\s*\n", text)
    for para in paras:
        para = para.strip()
        sentences = re.split(r"(?<=[.!?])\s+", para)
        good = [s for s in sentences if len(s) > 60 and not s.isupper()]
        if len(good) >= 2:
            result["mda_snippet"] = " ".join(good[:3])
            break
