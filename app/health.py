"""
Service health checks — evaluated before accepting payments.

Checks (in order):
  1. Kite token freshness  — date-based, instant, no network
  2. Kite live ping        — lightweight API call, cached 5 min
  3. Analysis LLM ping     — cached 10 min
  4. Translation LLM ping  — cached 10 min

The token-freshness check is always evaluated fresh because the date
rolls over at midnight IST even while the process is running.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

_KITE_LIVE_TTL = 300   # seconds
_LLM_TTL       = 600   # seconds


# ── Status object ─────────────────────────────────────────────────────────────

@dataclass
class HealthStatus:
    kite_token_fresh:    bool = False
    kite_live:           bool = False
    analysis_llm_ok:     bool = False
    translation_llm_ok:  bool = False
    kite_token_date:     str  = ""
    checked_at:          datetime | None = None

    @property
    def ready(self) -> bool:
        return (
            self.kite_token_fresh
            and self.kite_live
            and self.analysis_llm_ok
            and self.translation_llm_ok
        )

    @property
    def reason(self) -> str:
        if not self.kite_token_fresh:
            date_info = f"last refreshed {self.kite_token_date}" if self.kite_token_date else "never refreshed"
            return f"Market data token is stale ({date_info}) — needs daily refresh."
        if not self.kite_live:
            return "Market data API (Kite) is not responding."
        if not self.analysis_llm_ok:
            return "AI analysis service is unavailable."
        if not self.translation_llm_ok:
            return "AI translation service is unavailable."
        return "All systems operational."

    def to_dict(self) -> dict:
        return {
            "ready":               self.ready,
            "kite_token_fresh":    self.kite_token_fresh,
            "kite_live":           self.kite_live,
            "analysis_llm_ok":     self.analysis_llm_ok,
            "translation_llm_ok":  self.translation_llm_ok,
            "kite_token_date":     self.kite_token_date,
            "today_ist":           _today_ist(),
            "checked_at":          self.checked_at.isoformat() if self.checked_at else None,
            "reason":              self.reason,
        }


# ── Token date — in-memory override (set by /admin/kite-token) ────────────────

_kite_token_date_override: str | None = None


def set_kite_token_date(date_str: str) -> None:
    """Called when token is hot-reloaded via the admin endpoint or local refresh."""
    global _kite_token_date_override
    _kite_token_date_override = date_str
    _invalidate_kite_cache()
    logger.info("Kite token date set in memory: %s", date_str)


def _today_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


def _get_stored_token_date() -> str:
    if _kite_token_date_override:
        return _kite_token_date_override
    from app.config import settings
    return getattr(settings, "kite_token_date", "")


def is_kite_token_fresh() -> bool:
    """True when the stored token date matches today in IST. No network call."""
    stored = _get_stored_token_date()
    return bool(stored) and stored == _today_ist()


# ── Result cache ──────────────────────────────────────────────────────────────

@dataclass
class _Cache:
    kite_live:           bool | None = None
    kite_checked_at:     datetime | None = None
    analysis_llm_ok:     bool | None = None
    translation_llm_ok:  bool | None = None
    llm_checked_at:      datetime | None = None


_cache = _Cache()
_lock  = asyncio.Lock()


def _invalidate_kite_cache() -> None:
    _cache.kite_live       = None
    _cache.kite_checked_at = None


def _age(ts: datetime | None) -> float:
    return float("inf") if ts is None else (datetime.now(IST) - ts).total_seconds()


# ── Individual ping functions ─────────────────────────────────────────────────

async def _ping_kite() -> bool:
    try:
        from app.data.kite import get_kite
        kite = get_kite()
        await asyncio.to_thread(kite.profile)
        return True
    except Exception as exc:
        logger.warning("Kite ping failed: %s", exc)
        return False


async def _ping_llm(alias: str) -> bool:
    try:
        from app.llm import get_llm
        from langchain_core.messages import HumanMessage
        llm = get_llm(alias)
        await asyncio.to_thread(llm.invoke, [HumanMessage(content="1+1=")])
        return True
    except Exception as exc:
        logger.warning("LLM ping failed (%s): %s", alias, exc)
        return False


# ── Public API ────────────────────────────────────────────────────────────────

async def get_service_status(force: bool = False) -> HealthStatus:
    """
    Return current service health, using cached results where valid.
    Token freshness is always recomputed (instant, no network).
    """
    async with _lock:
        now           = datetime.now(IST)
        token_fresh   = is_kite_token_fresh()

        # Kite live — re-check if cache stale AND token is fresh
        if token_fresh and (force or _age(_cache.kite_checked_at) > _KITE_LIVE_TTL):
            _cache.kite_live       = await _ping_kite()
            _cache.kite_checked_at = now
        elif not token_fresh:
            # Token stale — skip live check, clear cached result
            _cache.kite_live       = False
            _cache.kite_checked_at = None

        # LLM checks — re-check if cache stale
        if force or _age(_cache.llm_checked_at) > _LLM_TTL:
            from app.config import settings
            analysis_ok, translation_ok = await asyncio.gather(
                _ping_llm(settings.analysis_model),
                _ping_llm(settings.translation_model),
            )
            _cache.analysis_llm_ok    = analysis_ok
            _cache.translation_llm_ok = translation_ok
            _cache.llm_checked_at     = now

    return HealthStatus(
        kite_token_fresh   = token_fresh,
        kite_live          = _cache.kite_live          or False,
        analysis_llm_ok    = _cache.analysis_llm_ok    or False,
        translation_llm_ok = _cache.translation_llm_ok or False,
        kite_token_date    = _get_stored_token_date(),
        checked_at         = datetime.now(IST),
    )
