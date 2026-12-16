"""The team graph: routing by the case manager, the case file log, and send-back limits. No API calls."""
import pytest

pytest.importorskip("langgraph")

from backend.graph import team
from backend.graph.state import new_case_file

CASE = {"id": "T-1", "rejection_reason_as_written": "hospitalisation not required",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "diagnosis": "fever"},
        "insurer_argument": "x", "complainant_argument": "y"}


def _answer(problems_free=True):
    def decide_fn(inp):
        return {"decision": "contest", "grounds": [], "rules": [], "cost_usd": 0.01}
    return decide_fn


def test_case_manager_routes_in_order():
    cf = new_case_file("T-1", CASE)
    order = []
    for fill in ("evidence", "arguments", "assessment", "problems"):
        step = team.case_manager(cf)["next_step"]
        order.append(step)
        cf[fill] = [] if fill == "problems" else {"x": 1}
    order.append(team.case_manager(cf)["next_step"])
    assert order == ["research", "debate", "decide", "verify", "done"]


def test_case_manager_sends_back_only_while_rounds_left(monkeypatch):
    cf = {**new_case_file("T-1", CASE), "evidence": {}, "arguments": {}, "assessment": {},
          "problems": ["bad quote"], "decide_rounds": 1}
    monkeypatch.setattr(team, "MAX_DECIDE_ROUNDS", 2)
    assert team.case_manager(cf)["next_step"] == "decide"
    cf["decide_rounds"] = 2
    assert team.case_manager(cf)["next_step"] == "done"


def test_team_runs_end_to_end_and_logs_every_step(monkeypatch):
    monkeypatch.setenv("TRACING", "off")
    out = team.run(CASE, decide_fn=_answer())
    agents = [e["agent"] for e in out["team_log"]]
    assert agents[0] == "intake" and "research" in agents and "debate" in agents
    assert agents.count("decide") == 1 and "verify" in agents
    assert out["decision"] == "contest"
    assert out["unresolved_problems"]          # empty grounds/rules are caught by verify
    assert out["cost_usd"] == 0.01


def test_send_back_reruns_decide_then_stops(monkeypatch):
    monkeypatch.setenv("TRACING", "off")
    monkeypatch.setattr(team, "MAX_DECIDE_ROUNDS", 2)
    calls = []

    def decide_fn(inp):
        calls.append(1)
        return {"decision": "contest", "grounds": [], "rules": [], "cost_usd": 0.0}
    team.run(CASE, decide_fn=decide_fn)
    assert len(calls) == 2
