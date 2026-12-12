"""
AI-powered translation for stock report summaries and AI data fields.

Model is selected via TRANSLATION_MODEL env var (see app/llm.py for aliases).
Only narrative text is translated — numbers, tickers, and financial terms
(RSI, MACD, PCR, MA50, P/E, etc.) are kept in English.
"""

import json
import logging
import time

from langchain_core.messages import HumanMessage

from app.llm import get_llm

_MAX_RETRIES = 3

logger = logging.getLogger(__name__)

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

_PRESERVE_TERMS = (
    "RSI, MACD, PCR, EMA, MA20, MA50, MA200, ADX, ATR, "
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

# Languages where JSON output is unreliable — use separator format instead
_NON_JSON_LANGUAGES = {"kannada", "punjabi", "odia", "malayalam"}

_SEP = "<<<>>>"

# ── Token usage tracking ───────────────────────────────────────────────────────

_usage: dict[str, int] = {"input_tokens": 0, "output_tokens": 0, "calls": 0, "retry_count": 0}


def reset_usage() -> None:
    for k in _usage:
        _usage[k] = 0


def get_usage_summary() -> dict:
    cost_input  = _usage["input_tokens"]  / 1_000_000 * 0.15
    cost_output = _usage["output_tokens"] / 1_000_000 * 0.60
    return {
        **_usage,
        "total_tokens": _usage["input_tokens"] + _usage["output_tokens"],
        "estimated_usd": round(cost_input + cost_output, 6),
    }


# ── Core LLM call ──────────────────────────────────────────────────────────────

def _llm_call(prompt: str) -> str:
    """Invoke the translation LLM and return the text response. Retries up to _MAX_RETRIES times on failure."""
    from app.config import settings
    llm = get_llm(settings.translation_model)

    last_exc: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = llm.invoke([HumanMessage(content=prompt)])
            text = response.content if hasattr(response, "content") else str(response)

            if hasattr(response, "usage_metadata") and response.usage_metadata:
                meta = response.usage_metadata
                _usage["input_tokens"]  += meta.get("input_tokens", 0)
                _usage["output_tokens"] += meta.get("output_tokens", 0)
                _usage["calls"] += 1

            return text.strip()

        except Exception as exc:
            last_exc = exc
            if attempt < _MAX_RETRIES:
                _usage["retry_count"] += 1
                logger.warning(
                    "Translation LLM call failed (attempt %d/%d): %s — retrying",
                    attempt + 1, _MAX_RETRIES + 1, exc,
                )
                time.sleep(2 ** attempt)  # 1s, 2s, 4s
            else:
                logger.error(
                    "Translation LLM call failed after %d retries: %s",
                    _MAX_RETRIES, exc,
                )

    raise last_exc


# ── JSON helpers ───────────────────────────────────────────────────────────────

def _extract_json(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    if "```" in text:
        for part in text.split("```"):
            candidate = part.strip().lstrip("json").strip()
            if candidate.startswith("{"):
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    raise json.JSONDecodeError("No valid JSON found", text, 0)


def _extract_json_list(text: str) -> list:
    text = text.strip()
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    if "```" in text:
        for part in text.split("```"):
            candidate = part.strip().lstrip("json").strip()
            if candidate.startswith("["):
                try:
                    result = json.loads(candidate)
                    if isinstance(result, list):
                        return result
                except json.JSONDecodeError:
                    pass
    start, end = text.find("["), text.rfind("]")
    if start != -1 and end > start:
        try:
            result = json.loads(text[start:end + 1])
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass
    raise json.JSONDecodeError("No valid JSON array found", text, 0)


# ── Public translation functions ───────────────────────────────────────────────

def translate_summary(text: str, language: str) -> str:
    """Translate a single English summary string. Falls back to English on error."""
    language_name = SUPPORTED_LANGUAGES.get(language.lower())
    if not language_name:
        logger.warning("Unsupported language '%s' — returning English", language)
        return text

    prompt = _PROMPT_TEMPLATE.format(
        language=language_name, preserve=_PRESERVE_TERMS, text=text
    )
    try:
        translated = _llm_call(prompt)
        logger.info("Translated summary to %s (%d → %d chars)", language_name, len(text), len(translated))
        return translated
    except Exception:
        logger.warning("Translation to %s failed — falling back to English", language_name, exc_info=True)
        return text


def translate_ai_data(ai_data: dict, language: str) -> dict:
    """
    Translate all AI-generated text fields in one call.
    Translates: summary, characterization, verdict_note, pros[], cons[]
    Preserves: verdict (BULLISH/BEARISH/NEUTRAL), numbers, technical terms.
    Falls back to English on error.
    """
    language_name = SUPPORTED_LANGUAGES.get(language.lower())
    if not language_name:
        logger.warning("Unsupported language '%s' — returning English", language)
        return ai_data

    if language.lower() in _NON_JSON_LANGUAGES:
        logger.info("%s: using individual field translation (non-JSON language)", language_name)
        return _translate_fields_individually(ai_data, language, language_name)

    to_translate = {
        "summary":          ai_data.get("summary", ""),
        "characterization": ai_data.get("characterization", ""),
        "verdict_note":     ai_data.get("verdict_note", ""),
        "pros":             ai_data.get("pros", []),
        "cons":             ai_data.get("cons", []),
    }

    prompt = _AI_DATA_PROMPT.format(
        language=language_name,
        preserve=_PRESERVE_TERMS,
        input_json=json.dumps(to_translate, ensure_ascii=False, indent=2),
    )

    try:
        raw = _llm_call(prompt)
        try:
            translated = _extract_json(raw)
        except json.JSONDecodeError:
            logger.warning("JSON translation to %s failed — retrying", language_name)
            _usage["retry_count"] += 1
            retry_prompt = (
                prompt
                + "\n\nYour previous response was not valid JSON. "
                "Return ONLY the JSON object — no markdown, no code fences, no explanation. "
                "Start your response with { and end with }."
            )
            raw2 = _llm_call(retry_prompt)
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
        logger.warning(
            "JSON translation to %s failed (%s) — translating fields individually",
            language_name, str(exc)[:80],
        )
        return _translate_fields_individually(ai_data, language, language_name)


def batch_translate_texts(texts: list[str], language: str) -> list[str]:
    """
    Translate a list of HTML strings in a single LLM call.
    Falls back to original texts on any error.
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

    try:
        raw = _llm_call(prompt)
        try:
            translated = _extract_json_list(raw)
        except json.JSONDecodeError:
            logger.warning("batch_translate_texts to %s failed — retrying", language_name)
            _usage["retry_count"] += 1
            retry_prompt = (
                prompt
                + "\n\nYour previous response was not a valid JSON array. "
                "Return ONLY the JSON array — no markdown, no code fences, no explanation. "
                "Start your response with [ and end with ]."
            )
            raw2 = _llm_call(retry_prompt)
            translated = _extract_json_list(raw2)

        if len(translated) != len(texts):
            logger.warning(
                "batch_translate_texts: count mismatch (%d vs %d) for %s — using originals",
                len(translated), len(texts), language_name,
            )
            return texts
        return [str(t) for t in translated]

    except Exception as exc:
        logger.warning("batch_translate_texts to %s failed: %s", language_name, exc)
        return texts


# ── Separator-based batch (for scripts that don't reliably produce JSON) ───────

def _batch_translate_sep(texts: list[str], language: str, language_name: str) -> list[str]:
    results = []
    chunk_size = 15

    for i in range(0, len(texts), chunk_size):
        chunk = texts[i:i + chunk_size]
        prompt = _BATCH_SEP_PROMPT.format(
            language=language_name,
            sep=_SEP,
            preserve=_PRESERVE_TERMS,
            items=f"\n{_SEP}\n".join(chunk),
        )
        try:
            raw = _llm_call(prompt)
            parts = [p.strip() for p in raw.split(_SEP)]
            if len(parts) == len(chunk):
                results.extend(parts)
            else:
                logger.warning(
                    "_batch_translate_sep: chunk size mismatch (%d vs %d) for %s",
                    len(parts), len(chunk), language_name,
                )
                results.extend(chunk)
        except Exception as exc:
            logger.warning("_batch_translate_sep chunk failed for %s: %s", language_name, exc)
            results.extend(chunk)

    return results


# ── Individual field fallback ─────────────────────────────────────────────────

def _translate_fields_individually(ai_data: dict, language: str, language_name: str) -> dict:
    result = dict(ai_data)

    def _call(text: str) -> str:
        prompt = _PROMPT_TEMPLATE.format(
            language=language_name, preserve=_PRESERVE_TERMS, text=text
        )
        try:
            return _llm_call(prompt)
        except Exception:
            return text

    def _call_list(items: list[str]) -> list[str]:
        if not items:
            return items
        combined = "\n".join(f"{i+1}. {s}" for i, s in enumerate(items))
        translated_block = _call(combined)
        lines = [l.strip() for l in translated_block.splitlines() if l.strip()]
        out = []
        for line in lines:
            if line and line[0].isdigit() and ". " in line[:4]:
                line = line.split(". ", 1)[1]
            out.append(line)
        return out if len(out) == len(items) else out[:len(items)] or items

    result["summary"]          = _call(ai_data.get("summary", ""))
    result["characterization"] = _call(ai_data.get("characterization", ""))
    result["verdict_note"]     = _call(ai_data.get("verdict_note", ""))
    result["pros"]             = _call_list(ai_data.get("pros", []))
    result["cons"]             = _call_list(ai_data.get("cons", []))
    logger.info("Individually translated ai_data fields to %s", language_name)
    return result
