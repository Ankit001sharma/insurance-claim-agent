"""Verifier agent and the new scores, with scripted fake models (no API calls)."""
import json
from types import SimpleNamespace as NS

from backend.agents import verifier
from backend.agents.single_agent import render_case
from evals.scorer import score_case, summarise

CASE = {"id": "T-1", "insurer": "X", "rejection_reason_as_written": "evaluation only",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "treatment_given": "IV antibiotics",
                  "doctor_advised_admission": True},
        "insurer_argument": "tests only", "complainant_argument": "I was ill"}
TEXT = render_case(CASE)
ANSWER = {"decision": "accept", "summary": "tests only",
          "grounds": [{"ground": "evaluation_only_no_active_treatment",
                       "citation": {"source": "case", "quote": "Insurer's argument: tests only"}}],
          "rules": [{"rule": "policy_diagnostic_exclusion", "citation": {"chunk_id": "c1", "quote": "evaluation"}}]}


def _reply(args):
    return lambda messages, tools=None, tier="fast", tracker=None: NS(
        content=None, tool_calls=[NS(id="c1", function=NS(name="submit_checks", arguments=json.dumps(args)))])


def test_unsupported_quote_and_ignored_record_become_notes_for_the_judge():
    fake = _reply({"checks": [{"item": "G1", "verdict": "does_not_support", "reason": "an argument, not a record"},
                              {"item": "R1", "verdict": "supports"}, {"item": "G9", "verdict": "does_not_support"}],
                   "ignored_records": ["Treatment given: IV antibiotics", "an invented record line"]})
    out = verifier.run(ANSWER, TEXT, {}, chat_fn=fake)
    assert len(out["checks"]) == 2                              # G9 does not exist
    assert out["ignored_records"] == ["Treatment given: IV antibiotics"]   # only real record lines
    assert len(out["problems"]) == 2 and "evaluation_only_no_active_treatment" in out["problems"][0]


def test_all_supported_means_no_problems():
    out = verifier.run(ANSWER, TEXT, {}, chat_fn=_reply({"checks": [{"item": "G1", "verdict": "partly"}]}))
    assert out["problems"] == []


def test_bias_and_partial_scores():
    contest_partial = {"id": "A", "expected": {"decision": "contest", "partial": True, "key_grounds": [], "key_rules": []}}
    accept_case = {"id": "B", "expected": {"decision": "accept", "key_grounds": [], "key_rules": []}}
    s1 = score_case(contest_partial, {"decision": "contest", "grounds": [{"ground": "partly_admissible_expenses"}], "rules": []})
    s2 = score_case(accept_case, {"decision": "contest", "grounds": [], "rules": []})
    summary = summarise([s1, s2])
    assert summary["contest_cases_right"] == "1/1" and summary["accept_cases_right"] == "0/1"
    assert summary["partial_cases_recognised"] == "1/1"
