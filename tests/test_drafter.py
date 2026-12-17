"""Drafter with scripted fake models (no API calls)."""
import json
from types import SimpleNamespace as NS

import pytest

from backend.agents import drafter
from backend.agents.single_agent import render_case
from backend.core.clock import set_today
from backend.core.text import format_date, format_inr

CASE = {"id": "T-1", "insurer": "Star Health", "rejection_reason_as_written": "Hospitalisation not justified",
        "facts": {"admission": "2025-01-03", "discharge": "2025-01-05", "diagnosis": "Acute gastroenteritis",
                  "treatment_given": "IV fluids, IV antibiotics", "doctor_advised_admission": True,
                  "amount_claimed_inr": 148500},
        "insurer_argument": "Could be treated as OPD", "complainant_argument": "I was very ill"}
POLICY = {"chunk_id": "pol:p4:c8", "doc_title": "Star policy", "page": 4,
          "text": "Hospitalization means admission in a Hospital for a minimum period of 24 consecutive hours"}
RULE_14_5 = {"chunk_id": "ombudsman-rules-2017:p9:c4", "doc_title": "Ombudsman Rules 2017", "page": 9,
             "text": "(5) No complaint before the Insurance Ombudsman shall be maintainable on the same subject "
                     "matter on which proceedings are pending before or disposed of by any court or consumer "
                     "forum or arbitrator."}
CHUNKS = {"pol:p4:c8": POLICY, "ombudsman-rules-2017:p9:c4": RULE_14_5}
ASSESSMENT = {"decision": "contest", "summary": "IV treatment on a doctor's advice", "grounds": [
    {"ground": "active_treatment_given", "citation": {"source": "case", "quote": "Treatment given: IV fluids, IV antibiotics"}}],
    "rules": [{"rule": "policy_24_hour_condition", "citation": {"chunk_id": "pol:p4:c8", "quote": "minimum period of 24 consecutive hours"}}]}
EVENTS = [{"kind": "rejection_received", "on": "2025-01-10"}, {"kind": "complaint_sent", "on": "2025-01-15"}]

FACTS = {"purpose": "facts", "text": "My claim for the stay from {admission} to {discharge} was rejected by your "
                                     "letter dated {rejection_date}.",
         "citations": [{"source": "case", "quote": "Hospitalisation not justified"}]}
GROUND = {"purpose": "grounds", "text": "I was given IV fluids and IV antibiotics, which need a hospital.",
          "citations": [{"source": "case", "quote": "Treatment given: IV fluids, IV antibiotics"}]}
INVENTED = {"purpose": "grounds", "text": "I came by ambulance.", "citations": [{"source": "case", "quote": "came by ambulance"}]}
RELIEF = {"purpose": "relief", "text": "Please pay my claim of {amount_claimed}. My policy number is [POLICY NUMBER].",
          "citations": []}


@pytest.fixture(autouse=True)
def clock():
    set_today("2025-02-20")
    yield
    set_today(None)


def scripted(*submissions):
    """A fake model that submits each draft in turn (the last one repeats)."""
    seen = []

    def fake(messages, tools=None, tier="fast", tracker=None):
        seen.append(messages)
        args = submissions[min(len(seen), len(submissions)) - 1]
        return NS(content=None, tool_calls=[NS(id=f"c{len(seen)}", function=NS(
            name="submit_draft", arguments=json.dumps(args)))])
    fake.seen = seen
    return fake


def _draft(kind, fake, assessment=ASSESSMENT, events=EVENTS):
    return drafter.draft(kind, CASE, assessment, {"stage": "rejected"}, known_chunks=CHUNKS, events=events, chat_fn=fake)


def test_formats_by_code():
    assert format_inr(148500) == "Rs 1,48,500" and format_inr(48500) == "Rs 48,500"
    assert format_inr(500) == "Rs 500" and format_inr(5000000) == "Rs 50,00,000"
    assert format_inr(1234.5) == "Rs 1,234.50" and format_inr(12345678) == "Rs 1,23,45,678"
    assert format_date("2025-01-03") == "3 January 2025" and format_date("2025-01-03 10:30") == "3 January 2025"


def test_made_up_quote_is_sent_back_then_the_fixed_draft_is_accepted():
    fake = scripted({"subject": "Complaint", "paragraphs": [FACTS, INVENTED, RELIEF]},
                    {"subject": "Complaint", "paragraphs": [FACTS, GROUND, RELIEF]})
    out = _draft("insurer_complaint", fake)
    assert len(fake.seen) == 2 and out["resubmits"] == 1
    sent_back = fake.seen[1][-1]["content"]
    assert "came by ambulance" in sent_back and "not found word for word" in sent_back
    assert out["removed"] == [] and out["problems"] == []
    assert [p["purpose"] for p in out["paragraphs"]] == ["facts", "grounds", "relief"]
    assert out["paragraphs"][1]["citations"] == [{"source": "case", "quote": "Treatment given: IV fluids, IV antibiotics"}]


def test_paragraph_still_unverified_after_two_resubmits_is_dropped():
    fake = scripted({"subject": "Complaint", "paragraphs": [FACTS, GROUND, INVENTED, RELIEF]})
    out = _draft("insurer_complaint", fake)
    assert len(fake.seen) == 3 and out["resubmits"] == 2
    assert [r["text"] for r in out["removed"]] == ["I came by ambulance."]
    assert "ambulance" not in out["text"] and len(out["paragraphs"]) == 3


def test_placeholders_filled_by_code_and_blanks_listed():
    out = _draft("insurer_complaint", scripted({"subject": "Rejection of claim [CLAIM NUMBER]",
                                                "paragraphs": [FACTS, GROUND, RELIEF]}))
    text = out["text"]
    assert "from 3 January 2025 to 5 January 2025" in text and "dated 10 January 2025" in text
    assert "Please pay my claim of Rs 1,48,500." in text and "Date: 20 February 2025" in text
    assert "Star Health" in text and "{" not in text
    assert "Subject: Rejection of claim [CLAIM NUMBER]" in text
    assert {"[POLICYHOLDER NAME]", "[POLICY NUMBER]", "[CLAIM NUMBER]"} <= set(out["placeholders_left"])


def test_unknown_values_become_visible_blanks():
    values = drafter.fill_values({"facts": {}}, [])
    assert values["rejection_date"] == "[DATE OF REJECTION LETTER]" and values["amount_claimed"] == "[AMOUNT CLAIMED]"
    assert values["insurer"] == "[INSURER NAME]" and values["stay"] == "[LENGTH OF STAY]"
    assert drafter.fill_values(CASE, [])["stay"].startswith("2 calendar days apart")


@pytest.mark.parametrize("typed", ["on 10/01/2025", "in 2025", "on 3rd January", "on January 3",
                                   "Rs 48,500", "Rs. 48500", "₹48500", "48,500 rupees", "two lakh", "2025-01-10"])
def test_dates_and_amounts_typed_by_the_model_are_refused(typed):
    assert drafter.number_problems(f"The claim was rejected {typed}.")


def test_numbers_allowed_inside_quotes_and_law_names():
    assert drafter.number_problems('Rule 14 of the Insurance Ombudsman Rules, 2017 and "Rs. 5000/- per day".') == []
    assert drafter.number_problems("I stayed more than 24 hours under clause 4.1.") == []


def test_unknown_placeholders_and_blanks_refused():
    assert drafter.placeholder_problems("Policy {policy_number} at [HOSPITAL NAME]") and \
        len(drafter.placeholder_problems("Policy {policy_number} at [HOSPITAL NAME]")) == 2
    assert drafter.placeholder_problems("{amount_claimed} for [POLICY NUMBER], [DATE OF ADMISSION]") == []


def test_typed_amount_and_invented_quote_in_text_are_caught_by_check():
    typed = {**RELIEF, "text": "Please pay Rs 1,48,500 as the policy says \"all claims are payable in full\"."}
    problems = drafter.check_draft({"subject": "x", "paragraphs": [FACTS, GROUND, typed]}, "insurer_complaint",
                                   render_case(CASE), CHUNKS)
    assert any("looks like an amount" in p for p in problems)
    assert any("all claims are payable in full" in p and "not found" in p for p in problems)


def _ombudsman_paragraphs(with_declaration=True):
    paras = [FACTS,
             {"purpose": "facts", "text": "I complained in writing to the insurer on {complaint_date}.",
              "citations": [{"source": "case", "quote": "Hospitalisation not justified"}]},
             GROUND, RELIEF]
    if with_declaration:
        paras.append({"purpose": "other", "text": "The matter is not pending before, and has not been decided by, "
                                                  "any court, consumer forum or arbitrator.",
                      "citations": [{"chunk_id": "ombudsman-rules-2017:p9:c4", "quote": "court or consumer forum or arbitrator"}]})
    return {"subject": "Complaint against Star Health", "paragraphs": paras}


def test_ombudsman_draft_without_court_declaration_is_refused():
    case_text = render_case(CASE)
    problems = drafter.check_draft(_ombudsman_paragraphs(False), "ombudsman_complaint", case_text, CHUNKS)
    assert any("Rule 14(5)" in p for p in problems)
    assert drafter.check_draft(_ombudsman_paragraphs(True), "ombudsman_complaint", case_text, CHUNKS) == []
    no_amount = _ombudsman_paragraphs(True)
    no_amount["paragraphs"] = [p for p in no_amount["paragraphs"] if p is not RELIEF]
    problems = drafter.check_draft(no_amount, "ombudsman_complaint", case_text, CHUNKS)
    assert any("{amount_claimed}" in p for p in problems) and any("'relief'" in p for p in problems)


def test_ombudsman_letter_keeps_unresolved_problems_visible():
    out = _draft("ombudsman_complaint", scripted(_ombudsman_paragraphs(False)))
    assert out["resubmits"] == 2 and any("Rule 14(5)" in p for p in out["problems"])
    assert "The Insurance Ombudsman" in out["text"] and "Insurer complained against: Star Health" in out["text"]
    assert "I complained in writing to the insurer on 15 January 2025." in out["text"]


def test_accept_assessment_is_not_drafted_until_the_user_decides():
    fake = scripted({"subject": "Complaint", "paragraphs": [FACTS, GROUND, RELIEF]})
    accept = {**ASSESSMENT, "decision": "accept"}
    out = _draft("insurer_complaint", fake, assessment=accept)
    assert out["refused"] and "decided_to_contest" in out["refused"] and fake.seen == []
    out = _draft("insurer_complaint", fake, assessment=accept,
                 events=EVENTS + [{"kind": "decided_to_contest", "on": "2025-02-01"}])
    assert "refused" not in out and len(fake.seen) == 1
    assert "likely VALID" in fake.seen[0][1]["content"]


def test_model_sees_team_findings_but_not_the_filled_values():
    fake = scripted({"subject": "Complaint", "paragraphs": [FACTS, GROUND, RELIEF]})
    full = {**ASSESSMENT,
            "verification": {"checks": [{"item": "R1", "name": "policy_24_hour_condition", "verdict": "partly",
                                         "reason": "definition only"}]},
            "debate": {"insurer": {"points": [{"ground": "treatment_possible_as_opd", "claim": "OPD was enough",
                                               "citation": {"source": "case", "quote": "Could be treated as OPD"}}]},
                       "rebuttals": {"patient": {"answers": [{"to": 1, "response": "IV drugs need a ward"}], "concedes": []}}}}
    _draft("insurer_complaint", fake, assessment=full)
    brief = fake.seen[0][1]["content"]
    assert "G1 active_treatment_given" in brief and "[pol:p4:c8]" in brief
    assert "R1 policy_24_hour_condition: partly" in brief and "answer: IV drugs need a ward" in brief
    assert "{rejection_date} - date of the insurer's rejection letter: known" in brief
    assert "10 January 2025" not in brief and "1,48,500" not in brief


def test_unknown_kind_raises():
    with pytest.raises(ValueError):
        drafter.draft("letter_to_editor", CASE, ASSESSMENT, chat_fn=scripted({}))
