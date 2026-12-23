"""The judge's own model (MODEL_STRONG), switching models for an eval, and re-running only the judge on a
saved team answer so two judges are compared on the same research and debate. No API calls."""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("langgraph")

from backend.core import config, llm
from backend.graph import team
from evals import compare, run_eval
from tests.fakes import empty_findings, tool_message

CASE = {"id": "T-1", "rejection_reason_as_written": "hospitalisation not required",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "diagnosis": "fever"},
        "insurer_argument": "x", "complainant_argument": "y"}
JUDGE_TOOLS = {"submit_assessment", "search_policy_and_rules"}
RESEARCH_AND_DEBATE = {"policy_research", "medical_evidence", "patient_advocate", "insurer_counsel", "rebuttal"}


def recording_model():
    """Every agent submits nothing; the judge submits a bare decision. .calls = [(tool, tier), ...]."""
    calls = []

    def fake(messages, tools=None, tier="fast", tracker=None):
        name = tools[-1]["function"]["name"]
        calls.append((name, tier))
        if name in JUDGE_TOOLS:
            return tool_message("submit_assessment", {"decision": "contest", "summary": "s", "confidence": "low",
                                                      "grounds": [], "rules": []})
        return empty_findings(messages, tools, tier, tracker)
    fake.calls = calls
    return fake


@pytest.fixture(autouse=True)
def no_tracing(monkeypatch):
    monkeypatch.setenv("TRACING", "off")


def test_only_the_judge_uses_the_strong_model():
    model = recording_model()
    team.run(CASE, chat_fn=model)
    judge = {tier for name, tier in model.calls if name in JUDGE_TOOLS}
    others = {tier for name, tier in model.calls if name not in JUDGE_TOOLS}
    assert judge == {"strong"} and others == {"fast"}


def test_use_models_changes_the_model_the_next_call_uses(monkeypatch):
    monkeypatch.setattr(config, "settings", config.settings)       # restored after the test
    monkeypatch.setattr(llm, "_pace", lambda: None)
    monkeypatch.setattr(llm, "completion_cost", lambda **k: 0.0)
    asked = []

    def completion(model, messages, **kwargs):
        asked.append(model)
        return NS(choices=[NS(message=NS(content="ok", tool_calls=None))], usage=None)
    monkeypatch.setattr(llm, "completion", completion)
    config.use_models(model_strong="anthropic/judge-model", model_fast="gemini/fast-model", fallback_models=())
    llm.chat([{"role": "user", "content": "hi"}], tier="strong")
    llm.chat([{"role": "user", "content": "hi"}], tier="fast")
    assert asked == ["anthropic/judge-model", "gemini/fast-model"]


def test_no_fallbacks_means_a_failing_model_is_an_error(monkeypatch):
    monkeypatch.setattr(config, "settings", config.settings)
    monkeypatch.setattr(llm, "_pace", lambda: None)
    asked = []

    def completion(model, messages, **kwargs):
        asked.append(model)
        raise ValueError("no subscription for this model")
    monkeypatch.setattr(llm, "completion", completion)
    config.use_models(model_strong="gemini/paid-model", fallback_models=())
    with pytest.raises(ValueError):
        llm.chat([{"role": "user", "content": "hi"}], tier="strong")
    assert asked == ["gemini/paid-model"]


def test_rejudge_reruns_only_the_judge_and_verifier_on_the_saved_inputs(monkeypatch):
    first = team.run(CASE, chat_fn=recording_model())
    first["evidence"]["policy"] = [{"rule": "policy_day_care_exceptions", "helps": "patient",
                                    "chunk_id": "doc:p3:c11", "quote": "q"}]
    first["debate"]["patient"]["points"] = [{"ground": "g", "claim": "c", "citation": {"chunk_id": "doc:p9:c2", "quote": "q"}}]
    asked_for = []
    monkeypatch.setattr(team, "load_chunks", lambda ids: asked_for.extend(ids) or {})
    model = recording_model()
    again = team.rejudge(CASE, json.loads(json.dumps(first)), chat_fn=model)   # as read back from a report
    agents = {e["agent"] for e in again["team_log"]}
    assert not agents & RESEARCH_AND_DEBATE and {"judge", "verify"} <= agents
    assert {name for name, _ in model.calls} <= JUDGE_TOOLS | {"submit_checks"}
    assert sorted(asked_for) == ["doc:p3:c11", "doc:p9:c2"]             # cited passages reloaded
    assert again["debate"]["patient"]["points"] == first["debate"]["patient"]["points"]


def test_rejudge_refuses_an_answer_without_research_and_debate():
    with pytest.raises(ValueError, match="no saved research"):
        team.rejudge(CASE, {"decision": "contest", "grounds": [], "rules": []})


def test_eval_judge_system_reads_the_team_run_and_names_the_report(monkeypatch, tmp_path):
    team_dir = tmp_path / "20260101-000000-dev-team.d"
    team_dir.mkdir()
    (team_dir / "HNR-001.json").write_text(json.dumps({"answer": {"saved": True}, "error": None}), encoding="utf-8")
    (team_dir / "HNR-002.json").write_text(json.dumps({"answer": {}, "error": "RateLimitError: x"}), encoding="utf-8")
    seen = []
    monkeypatch.setattr(team, "rejudge", lambda inp, saved: seen.append((inp["id"], saved)) or
                        {"decision": "contest", "grounds": [], "rules": [], "cost_usd": 0.01, "models": ["m"]})
    monkeypatch.setattr(run_eval, "RUNS_DIR", tmp_path / "runs")
    result = run_eval.run("judge-test-model", only=["HNR-001", "HNR-002", "HNR-003"],
                          system_fn=run_eval.judge_from(team_dir.with_suffix(".json")),
                          extra={"judge_inputs_from": "x.json"})
    report = json.loads(Path(result["report"]).read_text(encoding="utf-8"))
    assert result["report"].endswith("-dev-judge-test-model.json") and report["judge_inputs_from"] == "x.json"
    assert seen == [("HNR-001", {"saved": True})]
    errors = {r["case"]: r["error"] for r in report["results"]}
    assert errors["HNR-001"] is None and "team run failed" in errors["HNR-002"] and "no answer" in errors["HNR-003"]
    assert set(report["summary"]["models_configured"]) == {"fast", "strong", "fallbacks"}


def test_resume_refuses_to_mix_two_team_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(run_eval, "RUNS_DIR", tmp_path)
    calls = []

    def judge(inp):
        calls.append(inp["id"])
        return {"decision": "contest", "grounds": [], "rules": []}
    kw = {"only": ["HNR-001"], "system_fn": judge}
    run_eval.run("judge-m", extra={"judge_inputs_from": "A.json"}, **kw)
    run_eval.run("judge-m", resume=True, extra={"judge_inputs_from": "A.json"}, **kw)
    assert calls == ["HNR-001"]                                    # the saved answer was reused
    with pytest.raises(SystemExit, match="A.json"):
        run_eval.run("judge-m", resume=True, extra={"judge_inputs_from": "B.json"}, **kw)


def test_compare_warns_when_judges_read_different_inputs(tmp_path, capsys):
    paths = []
    for name in ("A", "B"):
        paths.append(tmp_path / f"{name}.json")
        paths[-1].write_text(json.dumps({"system": "judge-m", "set": "dev", "judge_inputs_from": name,
                                         "results": []}), encoding="utf-8")
    compare.print_comparison(compare.compare(paths[0], paths[0]))
    assert "WARNING" not in capsys.readouterr().out
    compare.print_comparison(compare.compare(*paths))
    assert "WARNING" in capsys.readouterr().out
    team_run = tmp_path / "team.json"            # the team run a judge's inputs came from: the same inputs
    team_run.write_text(json.dumps({"system": "team", "set": "dev", "results": []}), encoding="utf-8")
    paths[0].write_text(json.dumps({"system": "judge-m", "set": "dev", "judge_inputs_from": "team.json",
                                    "results": []}), encoding="utf-8")
    assert compare.compare(team_run, paths[0])["same_inputs"]
