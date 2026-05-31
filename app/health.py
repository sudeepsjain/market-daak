"""
Service health checks — evaluated before accepting payments.

Checks:
  1. Kite live ping  — kite.profile(), cached 5 min (fails naturally if token expired)
  2. Analysis LLM    — quick invoke, cached 10 min
  3. Translation LLM — quick invoke, cached 10 min

No date tracking needed — a stale Kite token causes kite.profile() to throw
an auth error, which is caught here and surfaced as kite_ok=False.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

_KITE_TTL = 300   # 5 minutes
_LLM_TTL  = 600   # 10 minutes


@dataclass
class HealthStatus:
    kite_ok:             bool = False
    analysis_llm_ok:     bool = False
    translation_llm_ok:  bool = False
    checked_at:          datetime | None = None

    @property
    def ready(self) -> bool:
        return self.kite_ok and self.analysis_llm_ok and self.translation_llm_ok

    @property
    def reason(self) -> str:
        if not self.kite_ok:
            return "Market data unavailable — Kite token may need refreshing."
        if not self.analysis_llm_ok:
            return "AI analysis service is unavailable."
        if not self.translation_llm_ok:
            return "AI translation service is unavailable."
        return "All systems operational."

    def to_dict(self) -> dict:
        return {
            "ready":               self.ready,
            "kite_ok":             self.kite_ok,
            "analysis_llm_ok":     self.analysis_llm_ok,
            "translation_llm_ok":  self.translation_llm_ok,
            "checked_at":          self.checked_at.isoformat() if self.checked_at else None,
            "reason":              self.reason,
        }


# ── Cache ─────────────────────────────────────────────────────────────────────

@dataclass
class _Cache:
    kite_ok:             bool | None = None
    kite_checked_at:     datetime | None = None
    analysis_llm_ok:     bool | None = None
    translation_llm_ok:  bool | None = None
    llm_checked_at:      datetime | None = None


_cache = _Cache()
_lock  = asyncio.Lock()


def invalidate_kite_cache() -> None:
    """Call after a token hot-reload so the next request re-pings immediately."""
    _cache.kite_ok         = None
    _cache.kite_checked_at = None


def _age(ts: datetime | None) -> float:
    return float("inf") if ts is None else (datetime.now(IST) - ts).total_seconds()


# ── Pings ─────────────────────────────────────────────────────────────────────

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
    """Return cached health status, refreshing stale checks as needed."""
    async with _lock:
        now = datetime.now(IST)

        if force or _age(_cache.kite_checked_at) > _KITE_TTL:
            _cache.kite_ok         = await _ping_kite()
            _cache.kite_checked_at = now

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
        kite_ok            = _cache.kite_ok            or False,
        analysis_llm_ok    = _cache.analysis_llm_ok    or False,
        translation_llm_ok = _cache.translation_llm_ok or False,
        checked_at         = datetime.now(IST),
    )
