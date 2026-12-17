"""The one place that says what day it is, so a case can be replayed on a simulated calendar.

    from backend.core.clock import today
    set_today("2025-03-01")   # simulated clock (tests, demos, replaying a case)
    set_today(None)           # back to the real date

SIMULATED_TODAY=YYYY-MM-DD in .env also sets it.
"""
import os
from datetime import date

_override: list[date | None] = [None]


def set_today(value: str | date | None) -> None:
    _override[0] = date.fromisoformat(value) if isinstance(value, str) else value


def today() -> date:
    if _override[0]:
        return _override[0]
    env = os.getenv("SIMULATED_TODAY")
    return date.fromisoformat(env) if env else date.today()
