"""The whole flow, from a typed-in case to a closed case, with every agent running its real code and a
scripted fake standing in for the model and the search index. No API calls.

case input -> team (research, debate, judge, verifier) -> lifecycle open -> insurer complaint drafted ->
approved -> complaint sent -> insurer's reply read -> Ombudsman complaint drafted -> approved -> filed
-> award -> insurer complies -> closed.
"""
import json
from functools import partial

import pytest

pytest.importorskip("langgraph")

from langgraph.checkpoint.memory import InMemorySaver

from backend.agents import advisor, drafter
from backend.agents.fake import fake_chat
from backend.agents.reply_reader import read_reply
from backend.core.clock import set_today
from backend.graph import lifecycle, team
from tests.fakes import submit

CASE = {"id": "E2E-1", "insurer": "Example General Insurance",
        "rejection_reason_as_written": "Hospitalisation not justified; treatment could be done as OPD",
        "facts": {"admission": "2025-01-02", "discharge": "2025-01-04", "hours_in_hospital": None,
                  "diagnosis": "Acute gastroenteritis with dehydration", "treatment_given": "IV fluids, IV antibiotics",
                  "doctor_advised_admission": True, "amount_claimed_inr": 48500},
        "insurer_argument": "Oral rehydration at home was enough",
        "complainant_argument": "I could not keep fluids down"}
CHUNK = {"chunk_id": "pol:p4:c8", "doc_id": "star-comp-v24", "doc_title": "Example policy", "kind": "policy",
         "page": 4, "text": "Hospitalization means admission in a Hospital for a minimum period of 24 consecutive "
                            "In-patient Care hours except for specified procedures."}
POLICY_QUOTE = "minimum period of 24 consecutive"
REPLY = ("Date: 30/01/2025\nDear Sir, we have reviewed your grievance. The treatment could have been taken on "
         "an OPD basis, so we are unable to change our decision.\nClaims Department")
model_calls = []


def fake_search(query, k=5, kinds=None, **kw):
    return [CHUNK]


def fake_model(messages, tools=None, tier="fast", tracker=None):
    """Answers as each agent would, judged by the tools it is offered."""
    names = [t["function"]["name"] for t in tools or []]
    system = messages[0]["content"]
    model_calls.append(names[-1])
    if "submit_assessment" in names:                                        # the judge (single agent loop)
        return submit("submit_assessment", {
            "decision": "contest", "summary": "IV treatment that needs a hospital; the insurer gave no medical opinion.",
            "confidence": "high",
            "grounds": [{"ground": "active_treatment_given", "explanation": "IV drugs were given.",
                         "citation": {"source": "case", "quote": "Treatment given: IV fluids, IV antibiotics"}}],
            "rules": [{"rule": "policy_24_hour_condition", "citation": {"chunk_id": "pol:p4:c8", "quote": POLICY_QUOTE}}]})
    if names == ["search_policy_and_rules", "submit_findings"]:             # policy researcher
        if not any(m.get("role") == "tool" for m in messages):
            return submit("search_policy_and_rules", {"query": "minimum 24 hours hospitalisation"})
        return submit("submit_findings", {"passages": [
            {"rule": "policy_24_hour_condition", "helps": "patient", "chunk_id": "pol:p4:c8", "quote": POLICY_QUOTE}]})
    if names == ["submit_findings"]:                                         # medical evidence
        return submit("submit_findings", {"findings": [
            {"point": "active_treatment", "finding": "IV drugs given", "quote": "Treatment given: IV fluids, IV antibiotics"}]})
    if names == ["submit_argument"]:
        if "policyholder's advocate" in system:
            return submit("submit_argument", {"weakness": "no certificate", "points": [
                {"ground": "active_treatment_given", "claim": "IV drugs need a ward.",
                 "citation": {"source": "case", "quote": "Treatment given: IV fluids, IV antibiotics"}}]})
        return submit("submit_argument", {"weakness": "no medical opinion", "points": [
            {"ground": "treatment_possible_as_opd", "claim": "Home care was enough.",
             "citation": {"source": "case", "quote": "Insurer's argument: Oral rehydration at home was enough"}}]})
    if names == ["submit_rebuttal"]:
        return submit("submit_rebuttal", {"answers": [], "concede": []})
    if names == ["submit_checks"]:                                           # verifier
        return submit("submit_checks", {"checks": [{"item": "G1", "verdict": "supports"},
                                                   {"item": "R1", "verdict": "supports"}]})
    if names == ["submit_reading"]:                                          # reply reader
        return submit("submit_reading", {"outcome": "rejected", "ombudsman_details_given": False,
                                         "reply_date_text": "30/01/2025", "reasons": [
                                             {"reason": "OPD possible", "quote": "could have been taken on an OPD basis"}]})
    return fake_chat(messages, tools=tools)                                  # drafter and advisor


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setenv("TRACING", "off")

    def refuse(*a, **k):
        raise AssertionError("the end-to-end test tried to call a real model")
    monkeypatch.setattr("backend.core.llm.completion", refuse)
    model_calls.clear()
    lifecycle.use(lifecycle.build(
        assess_fn=partial(team.run, chat_fn=fake_model, search_fn=fake_search),
        draft_fn=partial(drafter.draft, chat_fn=fake_model),
        advise_fn=partial(advisor.advise, chat_fn=fake_model),
        checkpointer=InMemorySaver()))
    yield
    set_today(None)
    lifecycle.use(None)


def _stage(st):
    return st["status"]["stage"]


def _actions(st):
    return [a["action"] for a in st["status"]["actions"]]


def test_a_case_from_intake_to_closed():
    set_today("2025-01-12")
    st = lifecycle.open_case("E2E-1", CASE, claim_amount_inr=48500,
                             events=[{"kind": "rejection_received", "on": "2025-01-10"}])
    assert _stage(st) == "rejected" and st["assessment"]["decision"] == "contest"
    assert st["assessment"]["unresolved_problems"] == []                    # judge passed the verifier first time
    assert model_calls.count("submit_assessment") == 1
    assert _actions(st)[:2] == ["approve_draft", "send_complaint_to_insurer"]
    letter = st["drafts"]["insurer_complaint"]
    assert letter["removed"] == [] and letter["problems"] == [] and all(
        p["citations"] for p in letter["paragraphs"] if p["purpose"] != "relief")
    assert "dated 10 January 2025" in letter["text"] and "Rs 48,500" in letter["text"]
    assert st["advice"]["stage"] == "rejected"

    st = lifecycle.approve_draft("E2E-1", "insurer_complaint")
    assert "approve_draft" not in _actions(st) and st["drafts"]["insurer_complaint"]["status"] == "approved"

    set_today("2025-01-15")
    st = lifecycle.record_event("E2E-1", {"kind": "complaint_sent", "on": "2025-01-15"})
    assert _stage(st) == "complaint_with_insurer"
    assert not any("without an approved draft" in w["warning"] for w in st["status"]["warnings"])

    set_today("2025-02-01")
    reading = lifecycle.propose_reply("E2E-1", REPLY, read_fn=partial(read_reply, chat_fn=fake_model))
    assert reading["needs_confirmation"] == [] and len(reading["reasons"]) == 1
    assert lifecycle.status("E2E-1")["events"][-1]["kind"] == "complaint_sent"   # proposed, not recorded
    st = lifecycle.record_event("E2E-1", reading["proposed_event"])
    assert _stage(st) == "insurer_replied" and st["events"][-1]["on"] == "2025-01-30"
    assert any("Ombudsman's contact details" in w["warning"] for w in st["status"]["warnings"])
    complaint = st["drafts"]["ombudsman_complaint"]
    assert complaint["problems"] == [] and complaint["version"] == 1
    assert "on 15 January 2025" in complaint["text"] and "court, consumer forum or arbitrator" in complaint["text"]
    assert _actions(st)[:2] == ["approve_draft", "file_with_ombudsman"]

    st = lifecycle.approve_draft("E2E-1", "ombudsman_complaint")
    set_today("2025-02-03")
    st = lifecycle.record_event("E2E-1", {"kind": "ombudsman_filed", "on": "2025-02-03"})
    assert _stage(st) == "at_ombudsman"

    set_today("2025-04-22")
    st = lifecycle.record_event("E2E-1", {"kind": "award_received", "on": "2025-04-20", "outcome": "allowed"})
    assert _stage(st) == "award_passed"
    assert next(d for d in st["status"]["deadlines"] if d["id"] == "award_compliance")["due"] == "2025-05-20"

    set_today("2025-05-05")
    st = lifecycle.record_event("E2E-1", {"kind": "award_complied", "on": "2025-05-05"})
    assert _stage(st) == "closed_paid" and not st["waiting"] and st["status"]["penalty_due_inr"] == 0
    with pytest.raises(ValueError):
        lifecycle.record_event("E2E-1", {"kind": "closed_by_user", "on": "2025-05-05"})
