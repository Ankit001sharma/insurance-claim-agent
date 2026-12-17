"""Escalation advisor with scripted fake models (no API calls)."""
import json
from datetime import date
from types import SimpleNamespace as NS

from backend.agents import advisor
from backend.rules.deadlines import assess

EVENTS = [{"kind": "rejection_received", "on": "2025-03-01"}, {"kind": "complaint_sent", "on": "2025-03-06"},
          {"kind": "insurer_reply", "on": "2025-03-18", "outcome": "partly", "ombudsman_details_given": True,
           "amount_offered_inr": 30000}]
STATUS = assess(EVENTS, date(2025, 3, 20), claim_amount_inr=48500)
ASSESSMENT = {"decision": "contest", "summary": "IV treatment on doctor's advice", "grounds": [
    {"ground": "active_treatment_given", "citation": {"source": "case", "quote": "Treatment given: IV antibiotics"}}]}
READING = {"outcome": "partly", "reasons": [{"reason": "OPD possible",
                                             "citation": {"source": "insurer_reply", "quote": "could have been taken on an OPD basis"}}]}


def scripted(*submissions):
    seen = []

    def fake(messages, tools=None, tier="fast", tracker=None):
        seen.append(messages)
        args = submissions[min(len(seen), len(submissions)) - 1]
        return NS(content=None, tool_calls=[NS(id=f"c{len(seen)}", function=NS(name="submit_advice",
                                                                               arguments=json.dumps(args)))])
    fake.seen = seen
    return fake


GOOD = {"explanation": "The insurer offered part of the claim.",
        "options": [{"action": "accept_offer", "what_it_involves": "Take {amount_offered} and close the case."},
                    {"action": "file_with_ombudsman", "what_it_involves": "Ask the Ombudsman for the rest ({shortfall}) "
                                                                          "by {due_ombudsman_filing}."}],
        "recommendation": {"action": "file_with_ombudsman", "reasons": [
            {"text": "The reply is not satisfactory, so the Ombudsman can hear it.", "rule": "ombudsman_if_not_satisfied"},
            {"text": "The insurer only says OPD was possible.", "quote": "could have been taken on an OPD basis"}]}}


def test_engine_works_out_the_partial_offer():
    assert STATUS["amounts"] == {"claimed_inr": 48500, "offered_inr": 30000, "shortfall_inr": 18500}
    assert {"accept_offer", "file_with_ombudsman"} <= {a["action"] for a in STATUS["actions"]}


def test_good_advice_is_filled_by_code():
    out = advisor.advise(STATUS, ASSESSMENT, READING, chat_fn=scripted(GOOD))
    texts = {o["action"]: o["what_it_involves"] for o in out["options"]}
    assert texts["accept_offer"] == "Take Rs 30,000 and close the case."
    assert "the rest (Rs 18,500) by 18 March 2026" in texts["file_with_ombudsman"]
    assert out["recommendation"]["action"] == "file_with_ombudsman" and len(out["recommendation"]["reasons"]) == 2
    assert out["dropped"] == [] and out["stage"] == "insurer_replied"
    # actions the model left out are still shown, with the engine's own words
    assert any(o["action"] == "escalate_on_bima_bharosa" and o["by"] == "deadline engine" for o in out["options"])


def test_advisor_cannot_add_an_action():
    bad = {**GOOD, "options": GOOD["options"] + [{"action": "file_consumer_court_case", "what_it_involves": "Sue."}],
           "recommendation": {"action": "file_consumer_court_case", "reasons": [{"text": "x", "rule": "ombudsman_cap_50_lakh"}]}}
    fake = scripted(bad)
    out = advisor.advise(STATUS, ASSESSMENT, READING, chat_fn=fake)
    assert len(fake.seen) == 2 and "not open now" in fake.seen[1][-1]["content"]      # sent back once
    assert "file_consumer_court_case" not in {o["action"] for o in out["options"]}
    assert out["recommendation"] is None and {"recommendation": "file_consumer_court_case"} in out["dropped"]


def test_typed_numbers_and_unsupported_reasons_are_dropped():
    bad = {"explanation": "You can claim Rs 18,500 until 18/03/2026.",
           "options": [{"action": "accept_offer", "what_it_involves": "Take 30,000 rupees."}],
           "recommendation": {"action": "accept_offer", "reasons": [
               {"text": "Most courts would agree.", "quote": "courts always side with insurers"},
               {"text": "It ends the matter now.", "rule": "not_a_rule"}]}}
    out = advisor.advise(STATUS, ASSESSMENT, READING, chat_fn=scripted(bad))
    assert "18,500" not in out["explanation"] and out["explanation"]
    assert all(o["by"] == "deadline engine" for o in out["options"])
    assert out["recommendation"] is None
