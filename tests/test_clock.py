"""Today is India's date, whatever time zone the server runs in (audit B3)."""
from datetime import UTC, date, datetime

import pytest

from backend.core import clock
from backend.rules.deadlines import validate_event

# 9 March 2026, 20:00 UTC = 10 March 2026, 01:30 IST: the server (UTC) still says the 9th.
NIGHT_IN_INDIA = datetime(2026, 3, 9, 20, 0, tzinfo=UTC)


@pytest.fixture
def at_night_in_india(monkeypatch):
    monkeypatch.setattr(clock, "_now", lambda: NIGHT_IN_INDIA)
    monkeypatch.delenv("SIMULATED_TODAY", raising=False)
    clock.set_today(None)


def test_today_is_the_date_in_india(at_night_in_india):
    assert clock.today() == date(2026, 3, 10)
    assert clock.real_today() == date(2026, 3, 10)


def test_an_event_dated_today_in_india_is_not_in_the_future(at_night_in_india):
    problems = validate_event({"kind": "rejection_received", "on": "2026-03-10"}, [], clock.today())
    assert problems == []


def test_a_simulated_date_still_wins(at_night_in_india):
    clock.set_today("2025-01-01")
    try:
        assert clock.today() == date(2025, 1, 1)
        assert clock.real_today() == date(2026, 3, 10)
    finally:
        clock.set_today(None)


def test_reminders_send_at_night_in_india(at_night_in_india, monkeypatch):
    """The reminder run refuses a simulated date; India's real date must not count as one."""
    from backend.notify import reminders
    monkeypatch.setattr(reminders, "problems", list)
    monkeypatch.setattr(reminders, "pending", lambda advisor_id: [])
    monkeypatch.delenv("ALLOW_SIMULATED_TODAY", raising=False)
    result = reminders.run()
    assert result["today"] == date(2026, 3, 10) and result["reminders"] == []


# ---------- audit D5: SIMULATED_TODAY in .env is visible, and never used by a deployed app ----------
def test_simulated_today_from_env_sets_the_date_locally(at_night_in_india, monkeypatch):
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.setenv("SIMULATED_TODAY", "2025-01-15")
    assert clock.today() == date(2025, 1, 15)
    assert clock.env_simulated_today() == date(2025, 1, 15)
    assert "SIMULATED_TODAY" in clock.startup_warning()


def test_simulated_today_from_env_is_ignored_on_cloud_run(at_night_in_india, monkeypatch):
    monkeypatch.setenv("K_SERVICE", "claim-fighter")
    monkeypatch.setenv("SIMULATED_TODAY", "2025-01-15")
    assert clock.today() == date(2026, 3, 10)
    assert clock.env_simulated_today() is None
    assert "ignored" in clock.startup_warning()


def test_no_warning_without_simulated_today(at_night_in_india):
    assert clock.startup_warning() is None


def test_health_shows_the_simulated_date_setting(monkeypatch, tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from backend import store
    from backend.api.main import app
    monkeypatch.setenv("ALLOW_NO_PASSWORD", "1")
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")
    monkeypatch.setenv("SIMULATED_TODAY", "2025-01-15")
    body = TestClient(app).get("/api/health").json()
    assert body["simulated_today_setting"] == "2025-01-15" and body["today"] == "2025-01-15"
    monkeypatch.delenv("SIMULATED_TODAY")
    assert TestClient(app).get("/api/health").json()["simulated_today_setting"] is None
