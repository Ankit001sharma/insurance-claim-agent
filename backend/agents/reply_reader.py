"""Reply reader: reads the insurer's reply to the complaint (pasted by the user) and proposes the event
to record. Nothing is recorded here: the user checks the proposal, edits it if needed, and confirms.

The model reads the letter; code decides everything exact:
- each reason must quote the letter word for word (backend.core.citations), or it is dropped;
- the amount offered is re-read by code from the words the model quotes for it;
- the reply date is parsed by code from the words the model copies (the model never gives a date);
- whether the letter names the Ombudsman is checked against the letter's words.
Anything code cannot confirm goes into `needs_confirmation`.

    reading = read_reply(reply_text, case_input)
    reading["proposed_event"]  -> {"kind": "insurer_reply", "on": "2025-03-18", "outcome": "rejected", ...}
"""
import json
from pathlib import Path

from backend.agents.single_agent import render_case
from backend.core.citations import verify
from backend.core.llm import CostTracker, chat
from backend.core.text import evidence_block, format_inr, norm
from backend.rules.parse import parse_amounts, parse_date

PROMPT_FILE = Path(__file__).parent / "prompts" / "reply_reader.md"
OUTCOMES = ("resolved", "partly", "rejected", "unclear")
SOURCE = "insurer_reply"

TOOLS = [{"type": "function", "function": {
    "name": "submit_reading",
    "description": "Submit what the letter says. Call once.",
    "parameters": {"type": "object", "properties": {
        "outcome": {"type": "string", "enum": list(OUTCOMES)},
        "amount_offered_inr": {"type": "number", "description": "leave out if the letter names no amount"},
        "amount_quote": {"type": "string", "description": "the words of the letter that state the amount"},
        "ombudsman_details_given": {"type": "boolean"},
        "reasons": {"type": "array", "items": {"type": "object", "properties": {
            "reason": {"type": "string"}, "quote": {"type": "string"},
            "new": {"type": "boolean", "description": "true if the insurer did not give this reason before"}},
            "required": ["reason", "quote"]}},
        "reply_date_text": {"type": "string", "description": "the letter's date, copied exactly as written"}},
        "required": ["outcome", "ombudsman_details_given", "reasons", "reply_date_text"]}}}]


def _ask(reply_text: str, case_text: str, chat_fn, tracker) -> dict:
    messages = [{"role": "system", "content": PROMPT_FILE.read_text(encoding="utf-8")},
                {"role": "user", "content": f"The case (before this reply):\n{case_text}\n\n"
                                            f"The insurer's reply letter:\n{evidence_block(reply_text)}"}]
    for _ in range(2):
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        call = next((tc for tc in getattr(msg, "tool_calls", None) or [] if tc.function.name == "submit_reading"), None)
        if call:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                return {}
            return args if isinstance(args, dict) else {}
        messages += [{"role": "assistant", "content": msg.content or ""},
                     {"role": "user", "content": "Call submit_reading now."}]
    return {}


def _in_letter(words, reply_text: str) -> bool:
    return bool(verify({"source": SOURCE, "quote": str(words or "")}, "", {}, {SOURCE: reply_text}))


def _amount(args: dict, reply_text: str, outcome: str | None, confirm: list[str]):
    """The amount offered as code reads it from the quoted words; disagreements are flagged."""
    said, quote = args.get("amount_offered_inr"), str(args.get("amount_quote") or "")
    said = said if isinstance(said, (int, float)) and not isinstance(said, bool) else None
    if said is None and not quote:
        if outcome == "partly":
            confirm.append("The letter offers part of the claim, but no amount was found: enter the amount offered.")
        return None
    if not _in_letter(quote, reply_text):
        confirm.append("The words given for the amount offered are not in the letter: check the amount.")
        return None
    read = parse_amounts(quote)
    if len(read) != 1:
        confirm.append(f"Could not read one amount from \"{quote}\": enter the amount offered.")
        return None
    if said is not None and abs(read[0] - said) > 0.5:
        confirm.append(f"The letter says {format_inr(read[0])} but the reader understood {format_inr(said)}; "
                       f"using {format_inr(read[0])} from the letter. Check it.")
    return read[0]


def read_reply(reply_text: str, case_input: dict, chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """Returns {outcome, amount_offered_inr, ombudsman_details_given, reasons, new_grounds, reply_date,
    reply_date_text, dropped, needs_confirmation, proposed_event, cost_usd}."""
    tracker = tracker or CostTracker()
    args = _ask(reply_text, render_case(case_input), chat_fn, tracker)
    confirm = []

    outcome = args.get("outcome") if args.get("outcome") in OUTCOMES else "unclear"
    if outcome == "unclear":
        confirm.append("The outcome is not clear from the letter: choose resolved, partly or rejected.")

    reasons, dropped = [], 0
    for r in args.get("reasons") if isinstance(args.get("reasons"), list) else []:
        if isinstance(r, dict) and _in_letter(r.get("quote"), reply_text):
            reasons.append({"reason": str(r.get("reason", ""))[:300], "new": r.get("new") is True,
                            "citation": {"source": SOURCE, "quote": str(r["quote"])}})
        else:
            dropped += 1                                 # a reason the letter does not say is not a reason

    date_text = str(args.get("reply_date_text") or "").strip()
    reply_date = parse_date(date_text) if _in_letter(date_text, reply_text) else None
    if not reply_date:
        written = f' from "{date_text}"' if date_text else ""
        confirm.append(f"Could not read the letter's date{written}: enter the date of the reply.")

    mentions = "ombudsman" in norm(reply_text)
    details = args.get("ombudsman_details_given") is True and mentions
    if args.get("ombudsman_details_given") is not True and mentions:
        confirm.append("The letter mentions the Ombudsman: check whether it gives the Ombudsman's contact details.")

    amount = _amount(args, reply_text, outcome, confirm)
    event = {"kind": "insurer_reply", "on": reply_date.isoformat() if reply_date else None,
             "outcome": None if outcome == "unclear" else outcome, "ombudsman_details_given": details,
             "amount_offered_inr": amount}
    return {"outcome": outcome, "amount_offered_inr": amount, "ombudsman_details_given": details,
            "reasons": reasons, "new_grounds": [r for r in reasons if r["new"]],
            "reply_date": event["on"], "reply_date_text": date_text, "dropped": dropped,
            "needs_confirmation": confirm, "proposed_event": event, "cost_usd": round(tracker.spent_usd, 5)}
