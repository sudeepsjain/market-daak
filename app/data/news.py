"""
News fetcher — Google News RSS (free, no API key needed).

Pulls the last N articles for a ticker/company name and returns
a sentiment count + top headlines.
"""

import logging
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

import feedparser
import httpx

logger = logging.getLogger(__name__)

# Simple keyword-based sentiment (good enough for a ₹29 product)
POSITIVE_WORDS = {
    "profit", "surge", "gain", "rally", "beat", "record", "high", "upgrade",
    "growth", "strong", "buy", "bullish", "positive", "rise", "jump", "boost",
    "outperform", "expansion", "award", "deal", "wins", "revenue",
}
NEGATIVE_WORDS = {
    "loss", "fall", "drop", "crash", "decline", "weak", "downgrade", "bearish",
    "sell", "negative", "cut", "miss", "concern", "risk", "lawsuit", "fraud",
    "penalty", "probe", "investigation", "layoff", "default", "debt",
}


def fetch_news(company_name: str, ticker: str, max_articles: int = 10) -> dict:
    """
    Fetch recent news for a stock from Google News RSS.

    Args:
        company_name: Full company name for search (e.g. 'Reliance Industries')
        ticker: NSE ticker for secondary search (e.g. 'RELIANCE')
        max_articles: Max articles to process

    Returns:
        dict with:
            positive_count, negative_count, neutral_count,
            sentiment_label,
            headlines: list of {title, source, published, sentiment}
    """
    query = f"{company_name} NSE stock"
    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"

    headlines = []
    try:
        # feedparser can handle the request, but use httpx for timeout control
        response = httpx.get(url, timeout=10, follow_redirects=True)
        feed = feedparser.parse(response.text)

        cutoff = datetime.now(tz=timezone.utc) - timedelta(days=5)

        for entry in feed.entries[:max_articles]:
            pub_date = _parse_date(entry.get("published", ""))
            if pub_date and pub_date < cutoff:
                continue  # skip stale news

            title = entry.get("title", "").strip()
            source = entry.get("source", {}).get("title", "Unknown")
            sentiment = _classify(title)

            headlines.append({
                "title": _clean_title(title),
                "source": source,
                "published": pub_date.strftime("%d %b") if pub_date else "—",
                "sentiment": sentiment,
            })

    except Exception as exc:
        logger.warning("News fetch failed for %s: %s", ticker, exc)

    positive = sum(1 for h in headlines if h["sentiment"] == "positive")
    negative = sum(1 for h in headlines if h["sentiment"] == "negative")
    neutral = len(headlines) - positive - negative

    if positive > negative + neutral:
        label = "Positive"
    elif negative > positive + neutral:
        label = "Negative"
    else:
        label = "Mixed / Neutral"

    return {
        "positive_count": positive,
        "negative_count": negative,
        "neutral_count": neutral,
        "sentiment_label": label,
        "headlines": headlines[:5],  # top 5 in report
        "total_articles": len(headlines),
    }


def _classify(text: str) -> str:
    lower = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in lower)
    neg = sum(1 for w in NEGATIVE_WORDS if w in lower)
    if pos > neg:
        return "positive"
    if neg > pos:
        return "negative"
    return "neutral"


def _parse_date(date_str: str) -> datetime | None:
    formats = [
        "%a, %d %b %Y %H:%M:%S %Z",
        "%a, %d %b %Y %H:%M:%S %z",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None


def _clean_title(title: str) -> str:
    # Google News appends " - Source Name" at the end
    return re.sub(r"\s*-\s*[^-]+$", "", title).strip()
