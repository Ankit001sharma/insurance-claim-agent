"""Debate agents with scripted fake models (no API calls)."""
import json
from types import SimpleNamespace as NS

from backend.agents import debate
from backend.agents.single_agent import render_case
from backend.graph.briefing import render_debate

CASE = {"id": "T-1", "insurer": "X", "rejection_reason_as_written": "Admission for evaluation only",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "treatment_given": "IV antibiotics",
                  "doctor_advised_admission": True},
        "insurer_argument": "Panel doctor says only tests were done", "complainant_argument": "I was very ill"}
TEXT = render_case(CASE)
CHUNK = {"chunk_id": "pol:p4:c8", "doc_title": "Star policy", "page": 4,
         "text": "Expenses for diagnostics and evaluation purposes only are excluded"}


def _reply(name, args):
    return lambda messages, tools=None, tier="fast", tracker=None: NS(
        content=None, tool_calls=[NS(id="c1", function=NS(name=name, arguments=json.dumps(args)))])


def test_points_without_a_findable_quote_are_removed():
    fake = _reply("submit_argument", {"weakness": "panel doctor", "points": [
        {"ground": "active_treatment_given", "claim": "IV given", "citation": {"source": "case", "quote": "Treatment given: IV antibiotics"}},
        {"ground": "doctor_advised_admission", "claim": "advised", "citation": {"source": "case", "quote": "Doctor advised admission: yes"}},
        {"ground": "emergency_admission", "claim": "invented", "citation": {"source": "case", "quote": "came by ambulance"}},
        {"ground": "nursing_care_only", "claim": "wrong side", "citation": {"source": "case", "quote": "I was very ill"}}]})
    out = debate.argue("patient", TEXT, "", {}, chat_fn=fake)
    assert [p["ground"] for p in out["points"]] == ["active_treatment_given", "doctor_advised_admission"]
    assert out["dropped"] == 2 and out["weakness"] == "panel doctor"


def test_insurer_can_cite_a_researched_passage_but_not_an_unknown_one():
    fake = _reply("submit_argument", {"points": [
        {"ground": "evaluation_only_no_active_treatment", "claim": "tests only",
         "citation": {"chunk_id": "pol:p4:c8", "quote": "evaluation purposes only are excluded"}},
        {"ground": "treatment_possible_as_opd", "claim": "opd", "citation": {"chunk_id": "x:p1", "quote": "OPD"}}]})
    out = debate.argue("insurer", TEXT, "", {"pol:p4:c8": CHUNK}, chat_fn=fake)
    assert len(out["points"]) == 1 and out["points"][0]["citation"]["page"] == 4


def test_rebuttal_concessions_and_unsupported_quotes():
    points = [{"ground": "active_treatment_given", "claim": "IV", "citation": {"source": "case", "quote": "IV antibiotics"}},
              {"ground": "doctor_advised_admission", "claim": "adv", "citation": {"source": "case", "quote": "yes"}}]
    fake = _reply("submit_rebuttal", {"concede": [2, 7], "answers": [
        {"to": 1, "response": "IV was for one dose only", "citation": {"source": "case", "quote": "one dose"}},
        {"to": 2, "response": "ignored: conceded"}, {"to": 9, "response": "no such point"}]})
    out = debate.rebut("insurer", TEXT, points, {}, chat_fn=fake)
    assert out["concedes"] == [2]
    assert len(out["answers"]) == 1 and out["answers"][0]["unsupported_quote"] is True


def test_judge_sees_both_sides_labelled_and_concessions():
    p = {"points": [{"ground": "active_treatment_given", "claim": "IV", "citation": {"source": "case", "quote": "q"}}], "weakness": ""}
    i = {"points": [{"ground": "evaluation_only_no_active_treatment", "claim": "tests",
                     "citation": {"chunk_id": "pol:p4:c8", "quote": "q2"}}], "weakness": ""}
    text = render_debate(p, i, {"answers": [], "concedes": [1]}, {"answers": [], "concedes": []})
    assert "P1 [active_treatment_given]" in text and "I1 [evaluation_only" in text
    assert "Concedes I1" in text and "YOUR ROLE: you are the judge" in text
