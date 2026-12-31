"""A failed assessment is explained in plain words (audit B11): no provider URLs or error dumps on screen.
No API calls: the team is replaced by a function that raises."""
import pytest

pytest.importorskip("langgraph")

from backend import store
from backend.api import jobs
from backend.core import llm
from tests.clients import store_case

CASE = {"insurer": "Star Health", "rejection_reason_as_written": "not required",
        "facts": {"admission": "2025-01-03", "discharge": "2025-01-05", "diagnosis": "fever"},
        "insurer_argument": "", "complainant_argument": "admitted by doctor"}


@pytest.fixture
def failing_team(monkeypatch, tmp_path):
    monkeypatch.delenv("AGENTS_FAKE", raising=False)
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")

    def use(error: Exception) -> str:
        def run_streaming(case_input, on_step):
            raise error
        monkeypatch.setattr("backend.graph.team.run_streaming", run_streaming)
        case_id = store_case("local", "t", CASE)
        jobs.run_assessment(case_id)
        case = store.get_case("local", case_id)
        assert case["job_status"] == "failed"
        return case["job_error"]
    return use


def test_an_unexpected_error_is_not_shown_raw(failing_team, capsys):
    shown = failing_team(RuntimeError("litellm.APIError https://generativelanguage.googleapis.com key=AIza123"))
    assert "googleapis" not in shown and "AIza" not in shown
    assert "RuntimeError" in shown and "Retry" in shown
    assert "googleapis" in capsys.readouterr().err          # the details go to the server log


def test_the_spending_cap_is_explained(failing_team):
    shown = failing_team(llm.BudgetExceeded("Spent $0.5100, cap is $0.50"))
    assert "spending cap" in shown and "MAX_COST_PER_CASE_USD" in shown
