"""
AI-powered translation for stock report summaries.

Only narrative text is translated — numbers, tickers, and financial terms
(RSI, MACD, PCR, MA50, P/E, etc.) are kept in English.
"""

import logging

import anthropic

from app.config import settings

logger = logging.getLogger(__name__)

# Canonical language names used in the translation prompt
SUPPORTED_LANGUAGES: dict[str, str] = {
    "hindi":     "Hindi",
    "tamil":     "Tamil",
    "telugu":    "Telugu",
    "kannada":   "Kannada",
    "malayalam": "Malayalam",
    "marathi":   "Marathi",
    "gujarati":  "Gujarati",
    "bengali":   "Bengali",
    "punjabi":   "Punjabi",
    "odia":      "Odia",
}

# Terms that must never be translated or transliterated differently
_PRESERVE_TERMS = (
    "RSI, MACD, PCR, EMA, MA20, MA50, MA200, MA200, ADX, ATR, "
    "Bollinger Bands, Max Pain, Stochastic RSI, StochRSI, "
    "P/E, D/E, ROE, ROCE, EPS, FII, DII, NSE, BSE, SEBI, "
    "Nifty, Sensex, F&O, CE, PE"
)

_PROMPT_TEMPLATE = """\
Translate the following Indian stock market analysis to {language}.

Strict rules — follow exactly:
1. Keep ALL numbers as-is (e.g., 58, ₹2,450, 15.3%, +2.1)
2. Keep ALL ticker symbols in English (e.g., HAL, RELIANCE, INFY)
3. Keep these technical/financial terms in English (do NOT translate or change spelling):
   {preserve}
4. Keep the ₹ currency symbol
5. Translate ONLY the descriptive and narrative text
6. Write naturally in {language} — not word-for-word robotic translation
7. Preserve the same paragraph structure and line breaks

Text to translate:
{text}

Translated text ({language} script only, no English header or label):"""


def translate_summary(text: str, language: str) -> str:
    """
    Translate an English AI summary to the target Indian language.

    Args:
        text:     English AI summary string
        language: lowercase language key from SUPPORTED_LANGUAGES

    Returns:
        Translated text. Falls back to the original English on any error.
    """
    language_name = SUPPORTED_LANGUAGES.get(language.lower())
    if not language_name:
        logger.warning("Unsupported language '%s' — returning English", language)
        return text

    prompt = _PROMPT_TEMPLATE.format(
        language=language_name,
        preserve=_PRESERVE_TERMS,
        text=text,
    )

    try:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        message = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        translated = message.content[0].text.strip()
        logger.info("Translated summary to %s (%d → %d chars)", language_name, len(text), len(translated))
        return translated
    except Exception:
        logger.warning("Translation to %s failed — falling back to English", language_name, exc_info=True)
        return text
