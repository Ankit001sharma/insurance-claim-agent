"""Researcher agents with scripted fake models (no API calls)."""
import json
from types import SimpleNamespace as NS

from backend.agents import medical_evidence, policy_researcher
from backend.agents.single_agent import render_case
from backend.agents.single_agent import run as run_single
from backend.graph.briefing import render as render_briefing
from backend.rules.stay import stay_facts

CASE = {"id": "T-1", "insurer": "X", "rejection_reason_as_written": "Admission for evaluation only",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "diagnosis": "Chest pain",
                  "treatment_given": "IV antibiotics", "doctor_advised_admission": None},
        "insurer_argument": "Panel doctor says only tests were done",
        "complainant_argument": "My doctor told me to get admitted"}
TEXT = render_case(CASE)
STAY = stay_facts("2024-01-01", "2024-01-03", None)
HIT = {"chunk_id": "pol:p4:c8", "doc_id": "star-comp-v24", "doc_title": "Star policy", "kind": "policy",
       "page": 4, "text": "Expenses for diagnostics and evaluation purposes only are excluded"}


def _calls(*pairs):
    return NS(content=None, tool_calls=[NS(id=f"c{i}", function=NS(name=n, arguments=json.dumps(a)))
                                        for i, (n, a) in enumerate(pairs)])


def _script(*replies):
    replies = list(replies)
    return lambda messages, tools=None, tier="fast", tracker=None: replies.pop(0)


def test_medical_agent_cannot_label_a_claim_as_proven():
    fake = _script(_calls(("submit_findings", {"findings": [
        {"point": "active_treatment", "finding": "IV given", "quote": "Treatment given: IV antibiotics"},
        {"point": "medical_opinion_against_admission", "finding": "panel doctor", "quote": "Panel doctor says only tests were done"},
        {"point": "doctor_advised_admission", "finding": "patient says so", "quote": "My doctor told me to get admitted"},
        {"point": "emergency", "finding": "invented", "quote": "rushed in by ambulance"},
        {"point": "not_a_point", "finding": "x", "quote": "Chest pain"}]})))
    out = medical_evidence.run(CASE, TEXT, STAY, chat_fn=fake)
    by_point = {f["point"]: f["source"] for f in out["findings"]}
    assert by_point == {"active_treatment": "record", "medical_opinion_against_admission": "insurer_claim",
                        "doctor_advised_admission": "patient_claim"}
    assert out["dropped"] == 2                                   # invented quote, unknown point
    assert "whether a doctor advised admission" in out["missing"]


def test_policy_researcher_keeps_only_quotes_from_its_own_searches():
    fake = _script(_calls(("search_policy_and_rules", {"query": "evaluation excluded"})),
                   _calls(("submit_findings", {"passages": [
                       {"rule": "policy_diagnostic_exclusion", "helps": "insurer", "chunk_id": "pol:p4:c8",
                        "quote": "evaluation purposes only are excluded"},
                       {"rule": "policy_opd_exclusion", "helps": "insurer", "chunk_id": "never:seen",
                        "quote": "OPD not covered"},
                       {"rule": "policy_diagnostic_exclusion", "helps": "insurer", "chunk_id": "pol:p4:c8",
                        "quote": "words that are not in the chunk"}]})))
    out = policy_researcher.run(TEXT, chat_fn=fake, search_fn=lambda q, k=5, kinds=None: [HIT])
    assert [p["chunk_id"] for p in out["passages"]] == ["pol:p4:c8"] and out["dropped"] == 2
    assert out["searches"] == ["evaluation excluded"]


def test_briefing_groups_proven_and_claimed():
    medical = {"findings": [{"point": "active_treatment", "finding": "IV", "quote": "q1", "source": "record"},
                            {"point": "medical_opinion_against_admission", "finding": "p", "quote": "q2",
                             "source": "insurer_claim"}], "missing": ["whether a doctor advised admission"]}
    text = render_briefing(medical, {"passages": [{"rule": "policy_diagnostic_exclusion", "helps": "insurer",
                                                   "quote": "q3", "chunk_id": "pol:p4:c8", "page": 4}]})
    assert text.index("Proven by the records") < text.index("q1") < text.index("Only claimed by the insurer")
    assert "Not in the records at all" in text and "pol:p4:c8" in text


def test_decider_can_cite_a_passage_found_by_the_researcher():
    rule = {"rule": "policy_diagnostic_exclusion",
            "citation": {"chunk_id": "pol:p4:c8", "quote": "evaluation purposes only are excluded"}}
    ground = {"ground": "active_treatment_given",
              "citation": {"source": "case", "quote": "Treatment given: IV antibiotics"}}
    seen_messages = []

    def fake(messages, tools=None, tier="fast", tracker=None):
        seen_messages.append(messages)
        return _calls(("submit_assessment", {"decision": "contest", "summary": "s", "grounds": [ground],
                                             "rules": [rule]}))
    out = run_single(CASE, chat_fn=fake, briefing="RESEARCH BRIEFING x", known_chunks={"pol:p4:c8": HIT})
    assert not out["unresolved_problems"] and out["rules"][0]["citation"]["verified"]
    assert "RESEARCH BRIEFING" in seen_messages[0][1]["content"]
