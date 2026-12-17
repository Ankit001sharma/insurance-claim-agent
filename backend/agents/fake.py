"""Fake agents for replays, demos and UI work: instant, free, no model calls.

    canned_assessment(case_input, decision="contest")  -> a team-shaped answer citing the case text
    fake_chat(messages, tools=...)                     -> stands in for llm.chat for the drafter and advisor

The fakes only write what a model would; every check the real system makes (quotes found, no typed
dates or amounts, only open actions) still runs on their output.
"""
import json
import re
from types import SimpleNamespace as NS

from backend.agents.single_agent import render_case


def _fact_line(case_text: str, preferred=("Treatment given", "Doctor advised admission", "Diagnosis")) -> str | None:
    lines = [l[2:].strip() for l in case_text.splitlines() if l.startswith("- ")]
    for label in preferred:
        for l in lines:
            if l.startswith(label + ":"):
                return l
    return lines[0] if lines else None


def canned_assessment(case_input: dict, decision: str = "contest") -> dict:
    """A small but complete answer in the team's shape, citing lines of the case text."""
    text = render_case(case_input)
    reason = next(l for l in text.splitlines() if l.startswith("Rejection reason given by insurer:"))
    fact = _fact_line(text) or reason
    contest = decision == "contest"
    ground = "active_treatment_given" if contest else "evaluation_only_no_active_treatment"
    return {"decision": decision, "confidence": "medium", "cost_usd": 0.0, "unresolved_problems": [],
            "summary": ("The records show treatment that needed a hospital, and the insurer gave no medical "
                        "opinion against it." if contest else
                        "The records show evaluation only, so the rejection looks valid."),
            "grounds": [{"ground": ground, "explanation": "From the records.",
                         "citation": {"source": "case", "quote": fact}}],
            "rules": [], "evidence": {"medical": {"findings": [], "missing": []}, "policy": []},
            "debate": {}, "verification": {"checks": [], "problems": []}, "judge_rounds": 1,
            "team_log": [{"agent": "fake", "did": "canned assessment (AGENTS_FAKE)"}]}


def _call(name: str, args: dict):
    return NS(content=None, tool_calls=[NS(id="fake-1", function=NS(name=name, arguments=json.dumps(args)))])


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
    actions = [(m.group(1), m.group(2)) for m in re.finditer(r"^- (\w+) - .* - (\w+)$", block, re.M)]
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


def fake_chat(messages, tools=None, tier="fast", tracker=None):
    name = ((tools or [{}])[0].get("function") or {}).get("name")
    if name == "submit_draft":
        return _call(name, _draft(messages))
    if name == "submit_advice":
        return _call(name, _advice(messages))
    raise NotImplementedError(f"fake_chat has no answer for tool '{name}'")
