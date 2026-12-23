"""Run with: python -m pytest evals -q"""
from backend.core.vocab import ALL_GROUNDS, RULES
from evals.cases import load_cases, system_input
from evals.run_eval import run
from evals.scorer import check_citation, score_case


def test_expected_answers_use_known_terms():
    for c in load_cases() + load_cases(which="heldout"):
        assert set(c["expected"]["key_grounds"]) <= set(ALL_GROUNDS), c["id"]
        assert set(c["expected"]["key_rules"]) <= set(RULES), c["id"]


def test_system_input_hides_answers():
    for c in load_cases() + load_cases(which="heldout"):
        view = str(system_input(c)).lower()
        for hidden in ("outcome", "deciding_factor", "amount_awarded", "expected", "notes"):
            assert hidden not in system_input(c), (c["id"], hidden)
        assert c["deciding_factor"].lower() not in view or not c["deciding_factor"], c["id"]


def test_oracle_scores_perfectly():
    s = run("oracle")["summary"]
    assert s["decision_accuracy"] == 1.0 and s["grounds_recall"] == 1.0 and s["rules_recall"] == 1.0


def test_wrong_answer_scores_zero():
    case = next(c for c in load_cases(scored_only=True) if c["expected"]["decision"] == "accept")
    s = score_case(case, {"decision": "contest", "grounds": [{"ground": "made_up"}], "rules": []})
    assert not s.decision_correct and s.grounds_recall == 0 and s.unknown_terms == ["made_up"]


def test_citation_checks():
    assert check_citation(None) == "missing"
    assert check_citation({"quote": "x"}) == "no_file"
    assert check_citation({"file": "data/raw/nope.pdf", "quote": "x"}) == "file_missing"
    pol = "data/cases/REVIEW.md"
    assert check_citation({"file": pol, "quote": "Test cases for owner review"}) == "verified"
    assert check_citation({"file": pol, "quote": "this sentence is not there"}) == "quote_not_found"
