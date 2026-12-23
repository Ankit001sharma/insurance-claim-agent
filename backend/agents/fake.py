"""Fake agents for replays, demos and UI work: instant, free, no model calls.

    canned_assessment(case_input, decision="contest")  -> a team-shaped answer citing the case text
    fake_chat(messages, tools=...)                     -> stands in for llm.chat (drafter, advisor, reply and document readers)
    fake_agents()                                      -> assess_fn, draft_fn, advise_fn, read_fn, all fake

The API uses these when AGENTS_FAKE=1, so UI work never spends the model quota.

The fakes only write what a model would; every check the real system makes (quotes found, no typed
dates or amounts, only open actions) still runs on their output.
"""
import json
import re
from functools import partial
from types import SimpleNamespace as NS

from backend.agents.single_agent import render_case
from backend.rules.parse import date_text


def _fact_line(case_text: str, preferred=("Treatment given", "Doctor advised admission", "Diagnosis")) -> str | None:
    lines = [l[2:].strip() for l in case_text.splitlines() if l.startswith("- ")]
    for label in preferred:
        for l in lines:
            if l.startswith(label + ":"):
                return l
    return lines[0] if lines else None


POLICY_24H = ("star-comp-v24:p4:c8", "minimum period of 24 consecutive")    # a real passage, if indexed


def _policy_rule() -> list[dict]:
    from backend.core.citations import load_chunks
    chunk = load_chunks([POLICY_24H[0]]).get(POLICY_24H[0])
    if not chunk or POLICY_24H[1] not in chunk["text"]:
        return []
    return [{"rule": "policy_24_hour_condition", "citation": {
        "chunk_id": chunk["chunk_id"], "quote": POLICY_24H[1], "page": chunk["page"], "document": chunk["doc_title"]}}]


def canned_assessment(case_input: dict, decision: str = "contest") -> dict:
    """A complete answer in the team's shape (evidence, debate, verifier), every quote taken from the case
    text, so every panel of the case page has something real to show. No model calls."""
    text = render_case(case_input)
    lines = text.splitlines()
    pick = lambda prefix, default: next((l for l in lines if l.startswith(prefix)), default)
    reason = pick("Rejection reason given by insurer:", lines[1])
    fact = _fact_line(text) or reason
    insurer_says, patient_says = pick("Insurer's argument:", reason), pick("Policyholder's argument:", reason)
    case_cite = lambda q: {"source": "case", "quote": q}
    contest = decision == "contest"
    ground = "active_treatment_given" if contest else "evaluation_only_no_active_treatment"
    rules = _policy_rule()
    steps = ["intake", "policy_research", "medical_evidence", "patient_advocate", "insurer_counsel",
             "rebuttal", "judge", "verify"]
    return {
        "decision": decision, "confidence": "medium", "cost_usd": 0.0, "unresolved_problems": [],
        "summary": ("The records show treatment that needed a hospital, and the insurer gave no medical opinion "
                    "against it." if contest else "The records show evaluation only, so the rejection looks valid."),
        "grounds": [{"ground": ground, "explanation": "Shown by the hospital records.", "citation": case_cite(fact)}],
        "rules": rules,
        "evidence": {"medical": {"findings": [
                         {"point": "active_treatment", "finding": "What the records show was done.", "quote": fact,
                          "source": "record"},
                         {"point": "oral_medicine_or_opd_possible", "finding": "The insurer's view.",
                          "quote": insurer_says, "source": "insurer_claim"},
                         {"point": "seriousness_of_condition", "finding": "The policyholder's account.",
                          "quote": patient_says, "source": "patient_claim"}],
                         "missing": ["treating doctor's certificate"]},
                     "policy": [{**r["citation"], "rule": r["rule"], "helps": "insurer",
                                 "applies_because": "the policy's definition of hospitalisation"} for r in rules]},
        "debate": {"patient": {"side": "patient", "weakness": "No doctor's certificate is on record.", "points": [
                       {"ground": "active_treatment_given", "claim": "The records show hospital treatment.",
                        "citation": case_cite(fact)}]},
                   "insurer": {"side": "insurer", "weakness": "No medical opinion backs the rejection.", "points": [
                       {"ground": "treatment_possible_as_opd", "claim": "The care could have been given as OPD.",
                        "citation": case_cite(insurer_says)}]},
                   "rebuttals": {"patient": {"answers": [{"to": 1, "response": "That is the insurer's claim, not a record.",
                                                          "citation": case_cite(fact), "unsupported_quote": False}],
                                             "concedes": []},
                                 "insurer": {"answers": [], "concedes": []}}},
        "verification": {"checks": [{"item": "G1", "name": ground, "verdict": "supports",
                                     "reason": "The record line states it."}], "ignored_records": [], "problems": []},
        "judge_rounds": 1,
        "team_log": [{"agent": s, "did": "canned step (fake agents)"} for s in steps]}


def tool_message(name: str, args: dict, call_id: str = "fake-1"):
    """A model reply that calls one tool, shaped like what llm.chat returns."""
    return NS(content=None, tool_calls=[NS(id=call_id, function=NS(name=name, arguments=json.dumps(args)))])


def always(name: str, args: dict):
    """A fake model that answers every call by calling `name` with `args`."""
    return lambda messages, tools=None, tier="fast", tracker=None: tool_message(name, args)


def _draft(messages) -> dict:
    system, user = messages[0]["content"], messages[1]["content"]
    case_text = user.split("Case:\n", 1)[-1].split("\n\nTeam's assessment", 1)[0]
    reason = next((l for l in case_text.splitlines() if l.startswith("Rejection reason given by insurer:")), "")
    cite_reason = [{"source": "case", "quote": reason}]
    fact = _fact_line(case_text) or reason
    paras = [{"purpose": "facts", "text": "My claim was rejected by your letter dated {rejection_date}.",
              "citations": cite_reason},
             {"purpose": "grounds", "text": "The records show the care I needed in hospital.",
              "citations": [{"source": "case", "quote": fact}]},
             {"purpose": "relief", "text": "Please pay my claim of {amount_claimed}.", "citations": []}]
    if "Rule 14(5)" in system:                       # the Ombudsman complaint
        paras.insert(1, {"purpose": "facts", "text": "I first complained in writing to the insurer on {complaint_date}.",
                         "citations": cite_reason})
        paras.append({"purpose": "other", "text": "The same matter is not pending before, and has not been decided "
                                                  "by, any court, consumer forum or arbitrator.", "citations": []})
    return {"subject": "Complaint about the rejection of my claim", "paragraphs": paras}


WHAT = {"send_complaint_to_insurer": "Send the approved complaint to the insurer's grievance officer and keep proof.",
        "file_with_ombudsman": "File the approved complaint with the Insurance Ombudsman, online or by post.",
        "wait_for_insurer": "Wait for the insurer's reply; the Ombudsman route opens if it does not answer.",
        "escalate_on_bima_bharosa": "Optionally raise the complaint on IRDAI's Bima Bharosa portal as well.",
        "accept_offer": "Accept {amount_offered} and close the case.",
        "review_assessment": "Read why the rejection looks valid before deciding whether to contest."}


def _advice(messages) -> dict:
    user = messages[1]["content"]
    block = user.split("Options open now (action - why - rule):\n", 1)[-1].split("\n\n", 1)[0]
    actions = [(m.group(1), m.group(2)) for m in re.finditer(r"^- (\w+) - .* - (\w+)$", block, re.MULTILINE)]
    has_shortfall = "{shortfall}" in user.rsplit("Placeholders you may use", 1)[-1]
    options = []
    for action, _ in actions:
        text = WHAT.get(action, "This is open now.")
        if action == "file_with_ombudsman" and has_shortfall:
            text += " Ask for the rest of the claim ({shortfall})."
        options.append({"action": action, "what_it_involves": text})
    with_rule = [(a, r) for a, r in actions if r != "none" and a != "approve_draft"]
    pick, rule = with_rule[0] if with_rule else (actions[0] if actions else ("", "none"))
    return {"explanation": "Here is where your case stands and what you can do now.", "options": options,
            "recommendation": {"action": pick, "reasons": [{"text": "The rules allow it now.", "rule": rule}]}}


_AMOUNT = re.compile(r"(?:\bRs\b\.?|\bINR\b|₹)\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*/-)?", re.IGNORECASE)


def _reading(messages) -> dict:
    """Reads the pasted letter with keywords, as a stand-in for the model. Code still checks every quote."""
    letter = messages[1]["content"].split("<<<\n", 1)[-1].rsplit("\n>>>", 1)[0]
    low = letter.lower()
    amount = _AMOUNT.search(letter)
    if any(w in low for w in ("partial", "part of", "partly", "deduct")) and amount:
        outcome = "partly"
    elif any(w in low for w in ("regret", "unable to", "repudiat", "reject", "not admissible", "denied")):
        outcome = "rejected"
    elif any(w in low for w in ("settled", "approved", "will be paid", "has been paid")):
        outcome = "resolved"
    else:
        outcome = "unclear"
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", letter) if len(s.strip()) > 20]
    why = next((s for s in sentences if any(w in s.lower() for w in ("because", "not required", "opd", "reason",
                                                                       "not justified", "as per"))), None)
    out = {"outcome": outcome, "ombudsman_details_given": "ombudsman" in low,
           "reasons": [{"reason": "The insurer's reason, as the letter puts it.", "quote": why}] if why else [],
           "reply_date_text": date_text(letter) or ""}
    if amount:
        out["amount_quote"] = amount.group(0)
    return out


_PAPER = re.compile(r"<<< DOCUMENT (\d+) \((.*?)\), page \d+\n(.*?)\n>>>", re.DOTALL)
_LABELS = [   # field, the label printed before it, the words taken as its value
    ("admission_time", r"date (?:and|&) time of admission\s*:?", r"\S.*"),
    ("discharge_time", r"date (?:and|&) time of discharge\s*:?", r"\S.*"),
    ("admission", r"(?:date (?:(?:and|&) time )?of admission|admitted on)\s*:?", r"[\d/.-]{8,10}|\d{1,2} \w+ \d{4}"),
    ("discharge", r"(?:date (?:(?:and|&) time )?of discharge|discharged on)\s*:?", r"[\d/.-]{8,10}|\d{1,2} \w+ \d{4}"),
    ("diagnosis", r"(?:final )?diagnosis\s*:?", r"\S.*"),
    ("treatment_given", r"treatment given\s*:?", r"\S.*"),
    ("doctor_advised_admission", r"", r"advised (?:admission|hospitalisation)"),
    ("amount_claimed_inr", r"(?:amount claimed|claimed amount|grand total)\s*:?", r"(?:Rs\.? ?)?[\d,]+(?:\.\d\d)?"),
    ("rejection_date", r"date(?:d)?\s*:", r"\S.*"),
    ("rejection_reason_as_written", r"reason(?: for (?:rejection|repudiation))?\s*:", r"\S.*"),
]


def _facts(messages) -> dict:
    """Finds printed labels in the papers with patterns, as a stand-in for the model."""
    out = []
    for number, kind, text in _PAPER.findall(messages[1]["content"]):
        letter = "rejection" in kind
        for field, label, value in _LABELS:
            if letter != field.startswith("rejection") and field != "amount_claimed_inr":
                continue
            for line in text.splitlines():
                m = re.search(rf"(?:^|\b){label}\s*({value})", line, re.IGNORECASE)
                if m:
                    out.append({"field": field, "document": int(number), "value": m.group(1), "quote": line})
                    if field != "diagnosis":         # provisional and final: show both, as papers often do
                        break
        if letter:
            name = next((l for l in text.splitlines() if "insurance" in l.lower()), None)
            out += [{"field": "insurer", "document": int(number), "value": name, "quote": name}] if name else []
    return {"facts": out}


def fake_chat(messages, tools=None, tier="fast", tracker=None):
    name = ((tools or [{}])[0].get("function") or {}).get("name")
    if name == "submit_draft":
        return tool_message(name, _draft(messages))
    if name == "submit_advice":
        return tool_message(name, _advice(messages))
    if name == "submit_reading":
        return tool_message(name, _reading(messages))
    if name == "submit_facts":
        return tool_message(name, _facts(messages))
    raise NotImplementedError(f"fake_chat has no answer for tool '{name}'")


def fake_agents() -> dict:
    """Every agent the case lifecycle uses, faked (for lifecycle.build(**...) and propose_reply)."""
    from backend.agents import advisor, drafter, reply_reader
    return {"assess_fn": canned_assessment, "draft_fn": partial(drafter.draft, chat_fn=fake_chat),
            "advise_fn": partial(advisor.advise, chat_fn=fake_chat),
            "read_fn": partial(reply_reader.read_reply, chat_fn=fake_chat)}
