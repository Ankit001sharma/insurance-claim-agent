"""The one place that says what day it is, so a case can be replayed on a simulated calendar.

    from backend.core.clock import today
    set_today("2025-03-01")   # simulated clock for the whole process (tests, demos, replaying a case)
    set_today(None)           # back to the real date
    with use_today("2025-03-01"): ...   # only for this request / job (the API's X-Simulated-Today)

SIMULATED_TODAY=YYYY-MM-DD in .env also sets it. Order: this request's date, then set_today, then .env.
"""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date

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


def today() -> date:
    if _this_request.get():
        return _this_request.get()
    if _override[0]:
        return _override[0]
    env = os.getenv("SIMULATED_TODAY")
    return date.fromisoformat(env) if env else date.today()
