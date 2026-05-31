"""
LLM factory — maps model alias env-var values to LangChain chat models.

Usage:
    from app.llm import get_llm
    llm = get_llm(settings.translation_model)   # returns a ChatModel
    response = llm.invoke([HumanMessage(content=prompt)])

To add a new provider tomorrow:
    1. Add an entry to _REGISTRY
    2. Add the import + branch in get_llm()
    3. Set the env var  e.g. TRANSLATION_MODEL=DEEPSEEK
"""

from __future__ import annotations
import logging
from langchain_core.language_models.chat_models import BaseChatModel

logger = logging.getLogger(__name__)

# Alias → (provider, model_id, extra_kwargs)
_REGISTRY: dict[str, tuple[str, str, dict]] = {
    # Anthropic
    "CLAUDE_HAIKU_4_5":  ("anthropic", "claude-haiku-4-5-20251001", {}),
    "CLAUDE_SONNET_4_6": ("anthropic", "claude-sonnet-4-6",          {}),
    "CLAUDE_OPUS_4_8":   ("anthropic", "claude-opus-4-8",            {}),
    # Google
    "GEMINI2_5":         ("google",    "gemini-2.5-flash",           {}),
    "GEMINI2_0":         ("google",    "gemini-2.0-flash",           {}),
    # OpenAI
    "GPT4O_MINI":        ("openai",    "gpt-4o-mini",                {}),
    "GPT4O":             ("openai",    "gpt-4o",                     {}),
    # DeepSeek (add key to .env when needed)
    # "DEEPSEEK":        ("deepseek",  "deepseek-chat",              {}),
}


def get_llm(alias: str) -> BaseChatModel:
    """Return a LangChain chat model for the given alias string."""
    if alias not in _REGISTRY:
        raise ValueError(
            f"Unknown model alias '{alias}'. "
            f"Valid options: {sorted(_REGISTRY)}"
        )

    provider, model_id, extra = _REGISTRY[alias]

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        from app.config import settings
        return ChatAnthropic(
            model=model_id,
            api_key=settings.anthropic_api_key,
            **extra,
        )

    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        from app.config import settings
        # Pass key explicitly; fall back to env var GEMINI_API_KEY/GOOGLE_API_KEY if empty
        api_key = settings.gemini_api_key or None
        return ChatGoogleGenerativeAI(
            model=model_id,
            google_api_key=api_key,
            **extra,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        from app.config import settings
        return ChatOpenAI(
            model=model_id,
            api_key=settings.openai_api_key,
            **extra,
        )

    raise ValueError(f"Unsupported provider '{provider}'")


def list_models() -> list[str]:
    return sorted(_REGISTRY.keys())
