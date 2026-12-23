"""The one place that says what day it is, so a case can be replayed on a simulated calendar.

    from backend.core.clock import today
    set_today("2025-03-01")   # simulated clock for the whole process (tests, demos, replaying a case)
    set_today(None)           # back to the real date
    with use_today("2025-03-01"): ...   # only for this request / job (the API's X-Simulated-Today)

SIMULATED_TODAY=YYYY-MM-DD in .env also sets it (local runs only: ignored on Cloud Run, where K_SERVICE is set).
Order: this request's date, then set_today, then .env.

The real date is India's (UTC+05:30), not the server's: Cloud Run runs in UTC, which is still yesterday
from midnight to 05:30 in India. India has no daylight saving, so a fixed offset is exact.
"""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, date, datetime, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30), "IST")

_override: list[date | None] = [None]
_this_request: ContextVar[date | None] = ContextVar("simulated_today", default=None)


def _as_date(value: str | date | None) -> date | None:
    return date.fromisoformat(value) if isinstance(value, str) else value


def set_today(value: str | date | None) -> None:
    _override[0] = _as_date(value)


@contextmanager
def use_today(value: str | date | None):
    """Simulated date for the code run inside (and for work it hands to a thread with copy_context)."""
    token = _this_request.set(_as_date(value))
    try:
        yield
    finally:
        _this_request.reset(token)


def _now() -> datetime:
    return datetime.now(UTC)


def real_today() -> date:
    """Today's date in India, ignoring any simulated date."""
    return _now().astimezone(INDIA).date()


def env_simulated_today() -> date | None:
    """SIMULATED_TODAY from .env, or None. A deployed app (Cloud Run sets K_SERVICE) always uses the real
    date: a leftover setting would make every deadline wrong."""
    env = os.getenv("SIMULATED_TODAY")
    if not env or os.getenv("K_SERVICE"):
        return None
    return date.fromisoformat(env)


def startup_warning() -> str | None:
    """What to print when the API starts, if SIMULATED_TODAY is set."""
    env = os.getenv("SIMULATED_TODAY")
    if not env:
        return None
    if os.getenv("K_SERVICE"):
        return f"SIMULATED_TODAY={env} is ignored on Cloud Run: the app uses the real date. Remove the setting."
    return f"WARNING: SIMULATED_TODAY={env}: every date in the app is {env}, not today. Remove it from .env when done."


def today() -> date:
    if _this_request.get():
        return _this_request.get()
    if _override[0]:
        return _override[0]
    return env_simulated_today() or real_today()
