"""
Service health checks — evaluated before accepting payments.

Checks:
  1. Market data   — daily_bars freshness (latest stored session is recent),
                     cached 30 min. No token to expire; a stale table means the
                     ingest cron hasn't run.
  2. Analysis LLM  — quick invoke, cached 10 min
  3. Translation LLM — quick invoke, cached 10 min
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone, timedelta

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

_DATA_TTL = 1800   # 30 minutes
_LLM_TTL  = 600    # 10 minutes

# How many calendar days the latest bar may lag before we call data stale.
# Covers a normal weekend plus a holiday; a long festival break may briefly trip it.
_MAX_BAR_AGE_DAYS = 5


@dataclass
class HealthStatus:
    data_ok:             bool = False
    analysis_llm_ok:     bool = False
    translation_llm_ok:  bool = False
    checked_at:          datetime | None = None

    @property
    def ready(self) -> bool:
        return self.data_ok and self.analysis_llm_ok and self.translation_llm_ok

    @property
    def reason(self) -> str:
        if not self.data_ok:
            return "Market data unavailable — daily bhavcopy ingest may be stale."
        if not self.analysis_llm_ok:
            return "AI analysis service is unavailable."
        if not self.translation_llm_ok:
            return "AI translation service is unavailable."
        return "All systems operational."

    def to_dict(self) -> dict:
        return {
            "ready":               self.ready,
            "data_ok":             self.data_ok,
            "analysis_llm_ok":     self.analysis_llm_ok,
            "translation_llm_ok":  self.translation_llm_ok,
            "checked_at":          self.checked_at.isoformat() if self.checked_at else None,
            "reason":              self.reason,
        }


# ── Cache ─────────────────────────────────────────────────────────────────────

@dataclass
class _Cache:
    data_ok:             bool | None = None
    data_checked_at:     datetime | None = None
    analysis_llm_ok:     bool | None = None
    translation_llm_ok:  bool | None = None
    llm_checked_at:      datetime | None = None


_cache = _Cache()
_lock  = asyncio.Lock()


def _age(ts: datetime | None) -> float:
    return float("inf") if ts is None else (datetime.now(IST) - ts).total_seconds()


# ── Pings ─────────────────────────────────────────────────────────────────────

async def _check_data() -> bool:
    """True if daily_bars holds a session within the last _MAX_BAR_AGE_DAYS days."""
    try:
        from app.db import ensure_db, get_session, latest_bar_date
        await ensure_db()
        async with get_session() as session:
            latest = await latest_bar_date(session)
        if latest is None:
            logger.warning("Health: daily_bars is empty — run backfill_bhavcopy.py")
            return False
        age = (date.today() - latest).days
        if age > _MAX_BAR_AGE_DAYS:
            logger.warning("Health: latest bar %s is %d days old", latest, age)
            return False
        return True
    except Exception as exc:
        logger.warning("Data freshness check failed: %s", exc)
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

        if force or _age(_cache.data_checked_at) > _DATA_TTL:
            _cache.data_ok         = await _check_data()
            _cache.data_checked_at = now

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
        data_ok            = _cache.data_ok            or False,
        analysis_llm_ok    = _cache.analysis_llm_ok    or False,
        translation_llm_ok = _cache.translation_llm_ok or False,
        checked_at         = datetime.now(IST),
    )
