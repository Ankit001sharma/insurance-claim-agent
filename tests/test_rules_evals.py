"""Audit batch 6: two-digit years (B13), event order (B14), empty searches (B17), hours that contradict
the dates (B18), eval --resume after a change (B19), and comparing reports fairly (B20). No API calls."""
import copy
import json
from datetime import date
from types import SimpleNamespace as NS

import pytest

from backend.core.clock import set_today
from backend.knowledge import search as search_mod
from backend.rules.deadlines import validate_event
from backend.rules.parse import parse_date
from backend.rules.stay import stay_facts


@pytest.fixture
def mid_2025():
    set_today("2025-06-01")
    yield
    set_today(None)


# ---------- B13 ----------
@pytest.mark.parametrize("text, expected", [
    ("Dated 05/02/99", date(1999, 2, 5)),
    ("Dated 05/02/25", date(2025, 2, 5)),
    ("Dated 05/02/26", date(2026, 2, 5)),     # within a year ahead: still this century
    ("Dated 05/02/2099", date(2099, 2, 5)),   # four digits are taken as written
])
def test_two_digit_years(mid_2025, text, expected):
    assert parse_date(text) == expected


# ---------- B14 ----------
def test_a_rejection_cannot_be_dated_after_events_already_recorded():
    events = [{"kind": "complaint_sent", "on": "2025-01-15"}]
    problems = validate_event({"kind": "rejection_received", "on": "2025-01-20"}, events, date(2025, 3, 1))
    assert problems and "after" in problems[0]
    assert validate_event({"kind": "rejection_received", "on": "2025-01-10"}, events, date(2025, 3, 1)) == []


# ---------- B17 ----------
@pytest.mark.parametrize("query", ["", "   ", "\n"])
def test_an_empty_search_finds_nothing_and_calls_nothing(monkeypatch, query):
    monkeypatch.setattr(search_mod, "_query_vector", lambda q: pytest.fail("embedding asked for an empty query"))
    assert search_mod.search(query) == []


# ---------- B18 ----------
def test_hours_that_cannot_fit_the_dates_are_flagged():
    s = stay_facts("2025-01-03", "2025-01-04", hours_given=200)
    assert s["hours"] == 200 and "check the records" in s["text"]          # value kept, warning added
    s = stay_facts("2025-01-01", "2025-01-10", hours_given=5)               # 9 days apart, 5 hours
    assert s["hours"] == 5 and "check the records" in s["text"]


def test_hours_that_fit_the_dates_are_unchanged():
    assert stay_facts("2006-04-16 13:42", "2006-04-17 10:41", 21)["text"] == "21 hours in hospital (recorded)"
    assert stay_facts(None, None, 30)["text"] == "30 hours in hospital (recorded)"


# ---------- B19 ----------
@pytest.fixture
def eval_runs(monkeypatch, tmp_path):
    from evals import run_eval
    calls = []

    def system(inp):
        calls.append(inp["id"])
        return {"decision": "contest", "grounds": [], "rules": []}
    monkeypatch.setattr(run_eval, "RUNS_DIR", tmp_path)
    monkeypatch.setitem(run_eval.SYSTEMS, "counting", system)
    monkeypatch.setattr(run_eval.config, "settings", NS(model_fast="m/a", model_strong="m/a", fallback_models=()))
    return run_eval, calls


def test_resume_runs_a_case_again_if_it_changed(eval_runs, monkeypatch):
    run_eval, calls = eval_runs
    run_eval.run("counting", limit=2)
    original = run_eval.load_cases

    def edited(*a, **k):
        cases = copy.deepcopy(original(*a, **k))
        cases[0]["complainant_argument"] = "edited since the run"
        return cases
    monkeypatch.setattr(run_eval, "load_cases", edited)
    run_eval.run("counting", limit=2, resume=True)
    first, second = calls[:2], calls[2:]
    assert second == [first[0]]                    # only the edited case ran again


def test_resume_refuses_when_the_models_changed(eval_runs, monkeypatch):
    run_eval, _ = eval_runs
    run_eval.run("counting", limit=1)
    monkeypatch.setattr(run_eval.config, "settings", NS(model_fast="m/b", model_strong="m/b", fallback_models=()))
    with pytest.raises(SystemExit, match="models"):
        run_eval.run("counting", limit=1, resume=True)


# ---------- B20 ----------
def _report(path, which, results):
    path.write_text(json.dumps({"system": path.stem, "set": which, "results": results}), encoding="utf-8")
    return path


def _row(case, decision, stored_correct):
    return {"case": case, "expected": "?", "answer": {"decision": decision, "grounds": [], "rules": []},
            "score": {"decision_correct": stored_correct}}


def test_compare_refuses_reports_from_different_sets(tmp_path):
    from evals.compare import compare
    a = _report(tmp_path / "a.json", "dev", [_row("HNR-001", "contest", True)])
    b = _report(tmp_path / "b.json", "heldout", [_row("HNR-001", "contest", True)])
    with pytest.raises(SystemExit, match="set"):
        compare(a, b)


def test_compare_labels_use_the_current_scorer_and_list_unmatched_cases(tmp_path):
    from evals.cases import load_cases
    from evals.compare import compare
    case = next(c for c in load_cases(scored_only=True) if c["expected"]["decision"] == "contest")
    wrong = "accept"
    # Report A's stored score claims it was right; re-scored it is wrong. B is right.
    a = _report(tmp_path / "a.json", "dev", [_row(case["id"], wrong, True), _row("HNR-NOT-SCORED", "contest", True)])
    b = _report(tmp_path / "b.json", "dev", [_row(case["id"], "contest", False), _row("ONLY-IN-B", "contest", True)])
    result = compare(a, b)
    row = next(r for r in result["rows"] if r["case"] == case["id"])
    assert row["change"] == "fixed" and row["ok_a"] is False and row["ok_b"] is True
    assert result["only_in_b"] == ["ONLY-IN-B"] and "HNR-NOT-SCORED" in result["only_in_a"]
