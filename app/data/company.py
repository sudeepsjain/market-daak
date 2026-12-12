"""
Company profile data — Wikipedia intro + management/promoter names from Screener.
Used by the Know Your Company (kyc) report.
"""

import logging
import re

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def get_company_profile(ticker: str, company_name: str) -> dict:
    """
    Fetch qualitative company profile data for the KYC report.
    Returns dict with: wiki_intro, management, business_segments.
    """
    result = {
        "wiki_intro":        "",
        "management":        [],
        "business_segments": [],
    }

    _fetch_wikipedia(company_name, ticker, result)
    _fetch_management(ticker, result)
    return result


def _fetch_wikipedia(company_name: str, ticker: str, result: dict):
    """Fetch first 2 paragraphs of Wikipedia article for the company."""
    search_names = [
        company_name,
        company_name.replace(" Limited", "").replace(" Ltd", ""),
        ticker,
    ]

    for name in search_names:
        try:
            slug = name.strip().replace(" ", "_")
            url = f"https://en.wikipedia.org/wiki/{slug}"
            resp = httpx.get(url, headers=_HEADERS, timeout=10, follow_redirects=True)
            if resp.status_code != 200:
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            content = soup.select_one("#mw-content-text .mw-parser-output")
            if not content:
                continue

            # Collect first 2 non-empty paragraphs that aren't disambiguation notices
            paras = []
            for p in content.find_all("p", recursive=False):
                text = p.get_text(" ", strip=True)
                if len(text) < 50:
                    continue
                if "may refer to" in text or "disambiguation" in text.lower():
                    break
                paras.append(text)
                if len(paras) >= 2:
                    break

            if paras:
                result["wiki_intro"] = " ".join(paras)
                logger.info("Wikipedia intro fetched for %s (%d chars)", name, len(result["wiki_intro"]))
                return
        except Exception as exc:
            logger.warning("Wikipedia fetch failed for %s: %s", name, exc)


def _fetch_management(ticker: str, result: dict):
    """Fetch key management/promoter names from Screener.in about section."""
    for url in [
        f"https://www.screener.in/company/{ticker}/consolidated/",
        f"https://www.screener.in/company/{ticker}/",
    ]:
        try:
            resp = httpx.get(url, headers=_HEADERS, timeout=12, follow_redirects=True)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")

            # Look for management section
            mgmt = soup.find(id=re.compile(r"management|directors|board", re.I))
            if mgmt:
                for row in mgmt.select("tr")[:8]:
                    cells = row.select("td")
                    if len(cells) >= 2:
                        name = cells[0].get_text(strip=True)
                        role = cells[1].get_text(strip=True)
                        if name and role:
                            result["management"].append({"name": name, "role": role})

            # Fallback: look for about/description text for key people
            about = soup.find(id=re.compile(r"about|overview|company-info", re.I))
            if about and not result["management"]:
                text = about.get_text(" ", strip=True)
                # Extract names with titles
                pattern = re.compile(
                    r"(Mr\.|Mrs\.|Ms\.|Dr\.)\s+([A-Z][a-z]+ [A-Z][a-z]+)",
                    re.MULTILINE
                )
                seen = set()
                for m in pattern.finditer(text):
                    full = f"{m.group(1)} {m.group(2)}"
                    if full not in seen:
                        seen.add(full)
                        result["management"].append({"name": full, "role": ""})

            if result["management"]:
                return
        except Exception as exc:
            logger.warning("Management fetch failed for %s: %s", ticker, exc)
