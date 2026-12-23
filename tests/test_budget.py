"""The spending cap is per case, not per agent (audit B2), and chat()'s edge cases (B15, B16).
No API calls: llm.completion is replaced by a fake that calls the agent's submit tool with nothing in it."""
import itertools
import threading
import time
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("langgraph")

from backend.agents.fake import tool_message
from backend.core import llm
from backend.graph import team

CASE = {"id": "T-1", "rejection_reason_as_written": "hospitalisation not required",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "diagnosis": "fever"},
        "insurer_argument": "x", "complainant_argument": "y"}
EMPTY = {"findings": [], "passages": [], "points": [], "answers": [], "concede": [], "checks": []}


def _settings(cap: float) -> NS:
    return NS(model_fast="test/a", model_strong="test/a", fallback_models=(), max_cost_per_case_usd=cap)


@pytest.fixture
def paid_model(monkeypatch):
    """Every call costs $0.20 and submits an empty answer. Returns the list of calls made."""
    calls = []

    def completion(model, messages, tools=None, **kw):
        calls.append(model)
        return NS(choices=[NS(message=tool_message(tools[-1]["function"]["name"], EMPTY))])
    monkeypatch.setattr(llm, "_pace", lambda: None)
    monkeypatch.setattr(llm, "completion", completion)
    monkeypatch.setattr(llm, "completion_cost", lambda **k: 0.20)
    return calls


def _decide(case_input):
    return {"decision": "contest", "grounds": [], "rules": [], "cost_usd": 0.0}


def test_cap_is_read_when_a_tracker_is_made(monkeypatch):
    monkeypatch.setattr(llm.config, "settings", _settings(0.10))
    assert llm.CostTracker().cap_usd == 0.10


def test_team_stops_when_the_case_total_passes_the_cap(monkeypatch, paid_model):
    """Each agent alone stays under $0.50; together the third call passes it and the case stops."""
    monkeypatch.setattr(llm.config, "settings", _settings(0.50))
    with pytest.raises(llm.BudgetExceeded):
        team.run(CASE, decide_fn=_decide, search_fn=lambda *a, **k: [])
    assert len(paid_model) == 3


def test_team_under_the_cap_finishes(monkeypatch, paid_model):
    monkeypatch.setattr(llm.config, "settings", _settings(100.0))
    out = team.run(CASE, decide_fn=_decide, search_fn=lambda *a, **k: [])
    assert out["decision"] == "contest"
    assert out["cost_usd"] == pytest.approx(0.20 * len(paid_model))


def test_case_budget_ends_with_the_case(monkeypatch, paid_model):
    """A later call outside any case is not charged to the finished case."""
    monkeypatch.setattr(llm.config, "settings", _settings(0.50))
    with llm.case_budget():
        llm.chat([{"role": "user", "content": "x"}], tools=[{"function": {"name": "submit"}}])
    for _ in range(3):      # $0.60 in all, but no case is open: each call has only its own tracker
        llm.chat([{"role": "user", "content": "x"}], tools=[{"function": {"name": "submit"}}])


# ---------- B15: chat() with nothing tried ----------
def test_chat_with_no_tries_says_so(monkeypatch):
    monkeypatch.setattr(llm.config, "settings", _settings(1.0))
    with pytest.raises(RuntimeError, match="no model was tried"):
        llm.chat([{"role": "user", "content": "x"}], max_waits=0)


# ---------- B16: pacing holds across threads ----------
def test_pacing_spaces_calls_from_several_threads(monkeypatch):
    monkeypatch.setattr(llm, "MIN_INTERVAL", 0.2)
    monkeypatch.setattr(llm, "_last_call", [0.0])
    starts = []

    def call():
        llm._pace()
        starts.append(time.monotonic())
    threads = [threading.Thread(target=call) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    starts.sort()
    gaps = [b - a for a, b in itertools.pairwise(starts)]
    assert min(gaps) >= 0.18, gaps
