"""
AI-powered translation for stock report summaries and AI data fields.

Only narrative text is translated — numbers, tickers, and financial terms
(RSI, MACD, PCR, MA50, P/E, etc.) are kept in English.
"""

import json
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


_AI_DATA_PROMPT = """\
Translate the following Indian stock market analysis fields to {language}.

Return a valid JSON object with exactly these keys: "summary", "characterization", "verdict_note", "pros", "cons".

Strict rules — follow exactly:
1. Keep ALL numbers as-is (e.g., 58, ₹2,450, 15.3%, +2.1)
2. Keep ALL ticker symbols in English (e.g., HAL, RELIANCE, INFY)
3. Keep these technical/financial terms in English (do NOT translate or change spelling):
   {preserve}
4. Keep the ₹ currency symbol
5. The "verdict" field is NOT in the input — do not add it
6. "pros" and "cons" are arrays of strings — translate each string
7. "verdict_note" is a short sentence — translate it
8. Write naturally in {language} — not word-for-word robotic translation
9. Return ONLY valid JSON — no markdown, no explanation, no code fences

Input JSON:
{input_json}

Output (valid JSON only):"""


_BATCH_PROMPT = """\
Translate the following Indian stock market analysis texts to {language}.

Return a JSON array of exactly {count} strings — one translation per item, same order.

Strict rules — follow exactly:
1. Keep ALL numbers as-is (e.g., 58, ₹2,450, 15.3%, +2.1)
2. Keep ALL ticker symbols in English (e.g., HAL, RELIANCE, INFY)
3. Keep these technical/financial terms in English:
   {preserve}
4. Keep the ₹ currency symbol
5. Preserve ALL HTML tags exactly as-is (<b>, </b>, <span style="...">, etc.)
6. Write naturally in {language} — not word-for-word robotic translation
7. Return ONLY valid JSON — a single array, no markdown, no code fences, no explanation

Input JSON array ({count} items):
{input_json}

Output (valid JSON array only):"""


def _extract_json(text: str) -> dict:
    """Extract JSON object from model output, handling code fences and extra text."""
    text = text.strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Strip code fences (```json ... ```)
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            candidate = part.strip()
            if candidate.startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith("{"):
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    pass
    # Find first { ... } block spanning the full object
    start = text.find("{")
    if start != -1:
        end = text.rfind("}")
        if end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass
    raise json.JSONDecodeError("No valid JSON found", text, 0)


def _extract_json_list(text: str) -> list:
    """Extract JSON array from model output, handling code fences and extra text."""
    text = text.strip()
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            candidate = part.strip()
            if candidate.startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith("["):
                try:
                    result = json.loads(candidate)
                    if isinstance(result, list):
                        return result
                except json.JSONDecodeError:
                    pass
    start = text.find("[")
    if start != -1:
        end = text.rfind("]")
        if end > start:
            try:
                result = json.loads(text[start:end + 1])
                if isinstance(result, list):
                    return result
            except json.JSONDecodeError:
                pass
    raise json.JSONDecodeError("No valid JSON array found", text, 0)


def batch_translate_texts(texts: list[str], language: str) -> list[str]:
    """
    Translate a list of HTML strings (may contain <b> tags) to the target language
    in a single API call. Falls back to original texts on any error.
    """
    if not texts:
        return texts
    language_name = SUPPORTED_LANGUAGES.get(language.lower())
    if not language_name:
        return texts

    if language.lower() in _NON_JSON_LANGUAGES:
        return _batch_translate_sep(texts, language, language_name)

    prompt = _BATCH_PROMPT.format(
        language=language_name,
        count=len(texts),
        preserve=_PRESERVE_TERMS,
        input_json=json.dumps(texts, ensure_ascii=False, indent=2),
    )

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def _call(messages: list) -> str:
        return client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=8000,
            messages=messages,
        ).content[0].text.strip()

    try:
        first_msgs = [{"role": "user", "content": prompt}]
        raw = _call(first_msgs)
        try:
            translated = _extract_json_list(raw)
        except json.JSONDecodeError:
            logger.warning(
                "batch_translate_texts to %s failed on first attempt — retrying", language_name
            )
            retry_msgs = first_msgs + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": (
                    "Your response was not a valid JSON array. "
                    "Return ONLY the JSON array — no markdown, no code fences, no explanation. "
                    "Start your response with [ and end with ]."
                )},
            ]
            raw2 = _call(retry_msgs)
            translated = _extract_json_list(raw2)

        if len(translated) != len(texts):
            logger.warning(
                "batch_translate_texts: count mismatch (%d vs %d) for %s — using originals",
                len(translated), len(texts), language_name,
            )
            return texts
        return [str(t) for t in translated]
    except Exception as exc:
        if "credit balance" in str(exc).lower() or "402" in str(exc):
            logger.warning("batch_translate_texts to %s skipped — insufficient API credits", language_name)
        else:
            logger.warning("batch_translate_texts to %s failed after retry: %s", language_name, exc)
        return texts


_SEP = "<<<>>>"

_BATCH_SEP_PROMPT = """\
Translate the following Indian stock market analysis texts to {language}.

Items are separated by "{sep}". Return the same number of translations, also separated by "{sep}".

Strict rules — follow exactly:
1. Keep ALL numbers as-is (e.g., 58, ₹2,450, 15.3%, +2.1)
2. Keep ALL ticker symbols in English (e.g., HAL, RELIANCE, INFY)
3. Keep these technical/financial terms in English:
   {preserve}
4. Keep the ₹ currency symbol
5. Preserve ALL HTML tags exactly as-is (<b>, </b>, <span style="...">, etc.)
6. Write naturally in {language} — not word-for-word robotic translation
7. Return ONLY the translated items separated by "{sep}" — no preamble, no explanation

Texts to translate:
{items}

Translated texts ({language} script):"""


def _batch_translate_sep(texts: list[str], language: str, language_name: str) -> list[str]:
    """
    Translate a list of strings using a separator format instead of JSON.
    Used for scripts (Kannada, Punjabi, Odia) that don't reliably produce JSON.
    Splits into chunks of 15 to keep each call manageable.
    """
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    results = []
    chunk_size = 15

    for i in range(0, len(texts), chunk_size):
        chunk = texts[i:i + chunk_size]
        combined = f"\n{_SEP}\n".join(chunk)
        prompt = _BATCH_SEP_PROMPT.format(
            language=language_name,
            sep=_SEP,
            preserve=_PRESERVE_TERMS,
            items=combined,
        )
        try:
            msg = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=4000,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = msg.content[0].text.strip()
            parts = [p.strip() for p in raw.split(_SEP)]
            if len(parts) == len(chunk):
                results.extend(parts)
            else:
                logger.warning(
                    "_batch_translate_sep: chunk size mismatch (%d vs %d) for %s",
                    len(parts), len(chunk), language_name,
                )
                results.extend(chunk)  # keep originals for this chunk
        except Exception as exc:
            logger.warning("_batch_translate_sep chunk failed for %s: %s", language_name, exc)
            results.extend(chunk)

    return results


# Languages where Haiku reliably refuses to output JSON — skip batch attempt entirely
_NON_JSON_LANGUAGES = {"kannada", "punjabi", "odia", "malayalam"}


def translate_ai_data(ai_data: dict, language: str) -> dict:
    """
    Translate all AI-generated text fields to the target language in a single API call.
    Translates: summary, characterization, verdict_note, pros[], cons[]
    Preserves: verdict (BULLISH/BEARISH/NEUTRAL), numbers, technical terms.
    Falls back to English on any error.
    """
    language_name = SUPPORTED_LANGUAGES.get(language.lower())
    if not language_name:
        logger.warning("Unsupported language '%s' — returning English", language)
        return ai_data

    if language.lower() in _NON_JSON_LANGUAGES:
        logger.info("%s: skipping JSON batch — going direct to individual field translation", language_name)
        return _translate_fields_individually(ai_data, language, language_name)

    to_translate = {
        "summary":         ai_data.get("summary", ""),
        "characterization": ai_data.get("characterization", ""),
        "verdict_note":    ai_data.get("verdict_note", ""),
        "pros":            ai_data.get("pros", []),
        "cons":            ai_data.get("cons", []),
    }

    prompt = _AI_DATA_PROMPT.format(
        language=language_name,
        preserve=_PRESERVE_TERMS,
        input_json=json.dumps(to_translate, ensure_ascii=False, indent=2),
    )

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def _call(messages: list) -> str:
        return client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4000,
            messages=messages,
        ).content[0].text.strip()

    def _is_billing_error(exc: Exception) -> bool:
        return "credit balance" in str(exc).lower() or "402" in str(exc)

    try:
        first_msgs = [{"role": "user", "content": prompt}]
        raw = _call(first_msgs)
        try:
            translated = _extract_json(raw)
        except json.JSONDecodeError:
            logger.warning(
                "JSON translation to %s failed on first attempt — retrying with correction prompt",
                language_name,
            )
            retry_msgs = first_msgs + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": (
                    "Your response was not valid JSON. "
                    "Return ONLY the JSON object — no markdown, no code fences, no explanation. "
                    "Start your response with { and end with }."
                )},
            ]
            raw2 = _call(retry_msgs)
            translated = _extract_json(raw2)

        result = dict(ai_data)
        result["summary"]          = translated.get("summary",          ai_data.get("summary", ""))
        result["characterization"] = translated.get("characterization", ai_data.get("characterization", ""))
        result["verdict_note"]     = translated.get("verdict_note",     ai_data.get("verdict_note", ""))
        result["pros"]             = translated.get("pros",             ai_data.get("pros", []))
        result["cons"]             = translated.get("cons",             ai_data.get("cons", []))
        logger.info("Translated ai_data to %s", language_name)
        return result
    except Exception as exc:
        if _is_billing_error(exc):
            logger.warning("Translation to %s skipped — insufficient API credits", language_name)
            return ai_data
        logger.warning(
            "JSON translation to %s failed after retry (%s) — translating fields individually",
            language_name, str(exc)[:80],
        )
        return _translate_fields_individually(ai_data, language, language_name)


def _translate_fields_individually(ai_data: dict, language: str, language_name: str) -> dict:
    """Fallback: translate each AI field with a separate simple API call."""
    result = dict(ai_data)
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def _call(text: str, max_tok: int = 600) -> str:
        prompt = _PROMPT_TEMPLATE.format(
            language=language_name,
            preserve=_PRESERVE_TERMS,
            text=text,
        )
        try:
            msg = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=max_tok,
                messages=[{"role": "user", "content": prompt}],
            )
            return msg.content[0].text.strip()
        except Exception:
            return text  # keep English on error

    def _call_list(items: list[str]) -> list[str]:
        if not items:
            return items
        combined = "\n".join(f"{i+1}. {s}" for i, s in enumerate(items))
        translated_block = _call(combined, max_tok=800)
        lines = [l.strip() for l in translated_block.splitlines() if l.strip()]
        # Strip leading "1. ", "2. " numbering if present
        out = []
        for line in lines:
            if line and line[0].isdigit() and ". " in line[:4]:
                line = line.split(". ", 1)[1]
            out.append(line)
        return out if len(out) == len(items) else out[:len(items)] or items

    result["summary"]          = _call(ai_data.get("summary", ""),          max_tok=1500)
    result["characterization"] = _call(ai_data.get("characterization", ""), max_tok=400)
    result["verdict_note"]     = _call(ai_data.get("verdict_note", ""),     max_tok=150)
    result["pros"]             = _call_list(ai_data.get("pros", []))
    result["cons"]             = _call_list(ai_data.get("cons", []))
    logger.info("Individually translated ai_data fields to %s", language_name)
    return result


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
