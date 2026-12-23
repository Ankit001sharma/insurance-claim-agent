"""Drafter: writes the complaint to the insurer, or to the Insurance Ombudsman, from the case file.

The model writes the paragraphs. Code does everything that must be exact:
- every facts/grounds/rules paragraph must cite, and every citation is checked (backend.core.citations);
- dates and amounts are placeholders the model writes in braces ({rejection_date}); code fills them;
- personal details the system does not know stay as visible blanks ([POLICY NUMBER]) for the user;
- the Ombudsman complaint must contain what Rule 14 asks for.
Problems go back to the model (at most 2 resubmits). Paragraphs still failing are dropped and listed
in `removed`: nothing unverified is kept. A human approves the letter; the system never sends it.

    out = draft("insurer_complaint", case_input, assessment, deadline_status, events=events)
    print(out["text"], out["placeholders_left"])
"""
import json
import re
from pathlib import Path

from backend.agents.single_agent import render_case
from backend.core.citations import load_chunks, verify
from backend.core.clock import today
from backend.core.llm import CostTracker, chat
from backend.core.text import evidence_block, format_date, format_inr, norm
from backend.core.vocab import ALL_GROUNDS, PATIENT_GROUNDS, RULES
from backend.rules.deadlines import DRAFT_KINDS
from backend.rules.stay import stay_facts

PROMPTS = Path(__file__).parent / "prompts"
MAX_RESUBMITS = 2
MAX_CALLS = MAX_RESUBMITS + 3          # submissions plus a couple of "call the tool" nudges
PURPOSES = ("facts", "grounds", "rules", "relief", "other")
MUST_CITE = ("facts", "grounds", "rules")

# name -> (what it is, blank shown when the system does not know it)
PLACEHOLDERS = {
    "insurer": ("the insurer's name", "[INSURER NAME]"),
    "rejection_date": ("date of the insurer's rejection letter", "[DATE OF REJECTION LETTER]"),
    "complaint_date": ("date the written complaint was sent to the insurer", "[DATE OF COMPLAINT TO INSURER]"),
    "admission": ("date of admission to hospital", "[DATE OF ADMISSION]"),
    "discharge": ("date of discharge", "[DATE OF DISCHARGE]"),
    "stay": ("length of stay, as worked out by the system", "[LENGTH OF STAY]"),
    "amount_claimed": ("amount claimed, in rupees", "[AMOUNT CLAIMED]"),
    "diagnosis": ("diagnosis as recorded", "[DIAGNOSIS]"),
}
BLANKS = ("[POLICYHOLDER NAME]", "[POLICY NUMBER]", "[CLAIM NUMBER]", "[ADDRESS]", "[PHONE]", "[EMAIL]",
          "[INSURER BRANCH ADDRESS]", "[OMBUDSMAN OFFICE]")
ALLOWED_BLANKS = set(BLANKS) | {blank for _, blank in PLACEHOLDERS.values()}

# Passages every draft of a kind may cite, besides those the team found. Ombudsman Rules 2017:
# r14(2) contents (p9:c1), r14(3) prior complaint and one year (p9:c2-c4), r14(5) no parallel
# proceedings (p9:c4), r17(7) interest (p11:c1). IRDAI Master Circular on Health 2024 para 19:
# the insurer's reply must name the Ombudsman (p24:c3).
STANDARD_CHUNKS = {
    "insurer_complaint": ["irdai-mc-health-2024:p24:c3"],
    "ombudsman_complaint": ["ombudsman-rules-2017:p9:c1", "ombudsman-rules-2017:p9:c2",
                            "ombudsman-rules-2017:p9:c3", "ombudsman-rules-2017:p9:c4",
                            "ombudsman-rules-2017:p11:c1"],
}

_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
NUMBER_PATTERNS = [
    (r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b", "a date"),
    (r"\b\d{4}-\d{1,2}-\d{1,2}\b", "a date"),
    (rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTHS}\b", "a date"),
    (rf"\b{_MONTHS}\s+\d{{1,2}}\b", "a date"),
    (r"\b(?:19|20)\d{2}\b", "a year"),
    (r"(?:\brs\b\.?|\binr\b|₹)\s*\d", "an amount"),
    (r"\b\d{1,3}(?:,\d{2,3})+\b", "an amount"),
    (r"\b(?:lakhs?|crores?)\b", "an amount"),
]
# A year that is part of a law's name ("Insurance Ombudsman Rules, 2017") is not a date.
_LAW_YEAR = re.compile(r"\b(?:rules|regulations|act|circular)\s*,?\s*(?:19|20)\d{2}\b", re.IGNORECASE)
_QUOTED = re.compile(r"\"([^\"]*)\"|“([^”]*)”")

TOOLS = [{"type": "function", "function": {
    "name": "submit_draft",
    "description": "Submit the letter. Call once; if it comes back with problems, fix them and call again.",
    "parameters": {"type": "object", "properties": {
        "subject": {"type": "string"},
        "paragraphs": {"type": "array", "items": {"type": "object", "properties": {
            "purpose": {"type": "string", "enum": list(PURPOSES)},
            "text": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "object", "properties": {
                "source": {"type": "string"}, "chunk_id": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["quote"]}}},
            "required": ["purpose", "text"]}}},
        "required": ["subject", "paragraphs"]}}}]


# ---------- values code fills in ----------
def fill_values(case_input: dict, events: list[dict]) -> dict:
    """Placeholder -> text, from the case facts and the recorded events. Unknown -> visible blank."""
    f = case_input.get("facts") or {}
    on = {}
    for e in sorted(events, key=lambda e: e["on"]):
        on.setdefault(e["kind"], e["on"])
    stay = stay_facts(f.get("admission"), f.get("discharge"), f.get("hours_in_hospital"))
    known_stay = f.get("admission") or f.get("discharge") or f.get("hours_in_hospital") is not None
    raw = {"insurer": case_input.get("insurer") or None,
           "rejection_date": on.get("rejection_received") and format_date(on["rejection_received"]),
           "complaint_date": on.get("complaint_sent") and format_date(on["complaint_sent"]),
           "admission": _date_or_none(f.get("admission")), "discharge": _date_or_none(f.get("discharge")),
           "stay": stay["text"] if known_stay else None,
           "amount_claimed": format_inr(f["amount_claimed_inr"]) if f.get("amount_claimed_inr") is not None else None,
           "diagnosis": f.get("diagnosis") or None}
    return {k: (v if v else PLACEHOLDERS[k][1]) for k, v in raw.items()}


def _date_or_none(value) -> str | None:
    try:
        return format_date(value) if value else None
    except ValueError:
        return None


def fill(text: str, values: dict) -> str:
    return re.sub(r"\{([a-z_]+)\}", lambda m: values.get(m.group(1), m.group(0)), text)


# ---------- checks by code ----------
def _outside_quotes(text: str) -> str:
    return _LAW_YEAR.sub(" ", _QUOTED.sub(" ", text))


def number_problems(text: str) -> list[str]:
    """Dates or amounts typed by the model (outside quotes). They must come from placeholders."""
    plain, found = _outside_quotes(text), []
    for pattern, what in NUMBER_PATTERNS:
        for m in re.finditer(pattern, plain, re.IGNORECASE):
            found.append(f"'{m.group(0).strip()}' looks like {what}: use a placeholder such as "
                         + ("{rejection_date}" if what != "an amount" else "{amount_claimed}")
                         + " instead of typing it")
    return found


def placeholder_problems(text: str) -> list[str]:
    out = [f"unknown placeholder {{{n}}}; use only {', '.join('{' + k + '}' for k in PLACEHOLDERS)}"
           for n in re.findall(r"\{([^{}]*)\}", text) if n not in PLACEHOLDERS]
    out += [f"unknown blank {b}; use only {', '.join(BLANKS)}"
            for b in re.findall(r"\[[A-Z][A-Z ]+\]", text) if b not in ALLOWED_BLANKS]
    return out


def _quote_problems(text: str, sources: list[str]) -> list[str]:
    """Words the paragraph puts in double quotes must exist in a source (case, passage or letter)."""
    out = []
    for m in _QUOTED.finditer(text):
        quoted = m.group(1) if m.group(1) is not None else m.group(2)
        # scare quotes around one word are let through, unless the word has a digit in it
        parts = [norm(p) for p in re.split(r"\.\.\.|…", quoted)
                 if len(norm(p).split()) >= 2 or re.search(r"\d", p)]
        if parts and not all(any(p in s for s in sources) for p in parts):
            out.append(f"the words in quotes \"{quoted[:80]}\" are not found in the case or any passage; "
                       "quote exactly or do not use quote marks")
    return out


def _paragraph_review(p: dict, case_text: str, chunks: dict, extra: dict) -> tuple[list[str], list[dict]]:
    """(problems, verified citations) for one paragraph."""
    problems, cited = [], []
    if p["purpose"] not in PURPOSES:
        problems.append(f"purpose must be one of {', '.join(PURPOSES)}")
    for i, c in enumerate(p["citations"], 1):
        v = verify(c, case_text, chunks, extra)
        if v:
            cited.append(v)
        else:
            where = f"passage {c.get('chunk_id')}" if isinstance(c, dict) and c.get("chunk_id") else "the case text"
            quote = str(c.get("quote", ""))[:80] if isinstance(c, dict) else ""
            problems.append(f"citation {i} (\"{quote}\") was not found word for word in {where}")
    if p["purpose"] in MUST_CITE and not cited:
        problems.append(f"a '{p['purpose']}' paragraph needs at least one citation that checks out")
    sources = [norm(case_text)] + [norm(c["text"]) for c in chunks.values()] + [norm(t) for t in extra.values()]
    problems += number_problems(p["text"]) + placeholder_problems(p["text"]) + _quote_problems(p["text"], sources)
    return problems, cited


def _letter_problems(kind: str, paragraphs: list[dict]) -> list[str]:
    """What the whole letter must contain."""
    if not paragraphs:
        return ["The letter has no paragraphs that check out. Write it again, one point per paragraph."]
    texts = [p["text"] for p in paragraphs]
    joined = norm(" ".join(texts))
    purposes = {p["purpose"] for p in paragraphs}
    out = []
    if "grounds" not in purposes:
        out.append("Add at least one 'grounds' paragraph: why the rejection is wrong, with a citation.")
    if "relief" not in purposes:
        out.append("Add a 'relief' paragraph: exactly what you ask for (pay the claim, or the payable part).")
    if kind == "ombudsman_complaint":
        if "{amount_claimed}" not in joined:
            out.append("State the amount claimed with {amount_claimed} (Rule 14(2): extent of the loss).")
        if "{complaint_date}" not in joined:
            out.append("Say that a written complaint was first made to the insurer on {complaint_date} "
                       "(Rule 14(3)(a)).")
        if not any(all(w in norm(t) for w in ("court", "consumer", "arbitrat")) for t in texts):
            out.append("Add the declaration that the same matter is not pending before, or decided by, any "
                       "court, consumer forum or arbitrator (Rule 14(5), ombudsman-rules-2017:p9:c4).")
    return out


def _paragraphs(args: dict) -> list[dict]:
    """Model output is untrusted: keep paragraphs as {purpose, text, citations[list of dicts]}."""
    out = []
    for p in args.get("paragraphs") if isinstance(args.get("paragraphs"), list) else []:
        if not isinstance(p, dict) or not str(p.get("text") or "").strip():
            continue
        cits = p.get("citations") if isinstance(p.get("citations"), list) else []
        out.append({"purpose": str(p.get("purpose") or ""), "text": str(p["text"]).strip(),
                    "citations": [c for c in cits if isinstance(c, dict)]})
    return out


def check_draft(draft: dict, kind: str, case_text: str, chunks: dict, extra_texts: dict | None = None) -> list[str]:
    """Every problem code finds in a submitted draft ({subject, paragraphs}); empty = acceptable."""
    problems = [f"Subject: {x}" for x in number_problems(draft.get("subject", ""))
                + placeholder_problems(draft.get("subject", ""))]
    paragraphs = _paragraphs(draft)
    for n, p in enumerate(paragraphs, 1):
        problems += [f"Paragraph {n} ({p['purpose']}): {x}"
                     for x in _paragraph_review(p, case_text, chunks, extra_texts or {})[0]]
    return problems + _letter_problems(kind, paragraphs)


# ---------- what the model is shown ----------
def cited_chunk_ids(assessment: dict) -> list[str]:
    """Every chunk the team cited or retrieved: grounds, rules, policy passages, debate points."""
    cits = [x.get("citation") for key in ("grounds", "rules") for x in assessment.get(key) or []]
    cits += (assessment.get("evidence") or {}).get("policy") or []
    for side in ("patient", "insurer"):
        cits += [p.get("citation") for p in ((assessment.get("debate") or {}).get(side) or {}).get("points", [])]
    return list(dict.fromkeys(c["chunk_id"] for c in cits if isinstance(c, dict) and c.get("chunk_id")))


def _brief(kind, case_text, assessment, chunks, deadline_status, events, values, note, extra=None) -> str:
    def cite(c):
        v = verify(c, case_text, chunks)
        return None if not v else (f"(case) \"{v['quote']}\"" if v.get("source") == "case"
                                   else f"({v['chunk_id']}) \"{v['quote']}\"")
    parts = [f"Case:\n{case_text}",
             (f"Team's assessment: {assessment.get('decision')} (confidence {assessment.get('confidence') or '?'})\n"
              f"Summary: {assessment.get('summary') or ''}")]
    lines = []
    for i, g in enumerate(assessment.get("grounds") or [], 1):
        c = cite(g.get("citation"))
        if c:
            side = "for the policyholder" if g.get("ground") in PATIENT_GROUNDS else "for the insurer"
            lines.append(f"G{i} {g.get('ground')} ({side}: {ALL_GROUNDS.get(g.get('ground'), '')}). "
                         f"{g.get('explanation') or ''} Quote {c}")
    for i, r in enumerate(assessment.get("rules") or [], 1):
        c = cite(r.get("citation"))
        if c:
            lines.append(f"R{i} {r.get('rule')} ({RULES.get(r.get('rule'), '')}). Quote {c}")
    parts.append("Grounds and rules found (quotes already checked):\n" + ("\n".join(lines) or "(none)"))
    weak = [f"{c['item']} {c['name']}: {c['verdict']} - {c.get('reason', '')}"
            for c in (assessment.get("verification") or {}).get("checks", []) if c.get("verdict") != "supports"]
    if weak:
        parts.append("The verifier found these quotes do not fully prove their point (do not lean on them):\n"
                     + "\n".join(weak))
    medical = (assessment.get("evidence") or {}).get("medical") or {}
    if medical.get("findings"):
        labels = {"record": "proven by the records", "insurer_claim": "only claimed by the insurer",
                  "patient_claim": "only claimed by the policyholder"}
        parts.append("Medical evidence:\n" + "\n".join(
            f"- {f['point']}: {f['finding']} [{labels.get(f['source'], f['source'])}] \"{f['quote']}\""
            for f in medical["findings"]))
    if medical.get("missing"):
        parts.append("Not in the records at all: " + "; ".join(medical["missing"]))
    debate = assessment.get("debate") or {}
    insurer_points = (debate.get("insurer") or {}).get("points") or []
    if insurer_points:
        replies = ((debate.get("rebuttals") or {}).get("patient") or {})
        answered = {a["to"]: a["response"] for a in replies.get("answers", [])}
        conceded = set(replies.get("concedes", []))
        parts.append("The insurer's arguments and the answers to them:\n" + "\n".join(
            f"I{n} [{p['ground']}] {p['claim']} -> "
            + ("conceded: do not dispute it" if n in conceded else f"answer: {answered.get(n, 'none given')}")
            for n, p in enumerate(insurer_points, 1)))
    patient_side = debate.get("patient") or {}
    insurer_side = debate.get("insurer") or {}
    if insurer_side.get("weakness"):
        parts.append(f"Weakness the insurer's counsel admitted: {insurer_side['weakness']}")
    if patient_side.get("weakness"):
        parts.append(f"Best argument against the policyholder (deal with it honestly): {patient_side['weakness']}")
    parts.append("Passages you may cite (chunk_id | document | page):\n" + "\n".join(
        f"[{cid}] {c.get('doc_title')} p.{c.get('page')}: {c['text']}" for cid, c in chunks.items()))
    for name, text in (extra or {}).items():
        parts.append(f"The {name.replace('_', ' ')} letter (cite as {{\"source\": \"{name}\", \"quote\": \"...\"}}):"
                     f"\n{evidence_block(text[:4000])}")
    happened = ", ".join(e["kind"] for e in events) or "nothing recorded yet"
    stage = (deadline_status or {}).get("stage") or "?"
    parts.append(f"Where the case stands: stage {stage}; recorded so far: {happened}.")
    parts.append("Placeholders (code fills them in; 'known' means a value exists):\n" + "\n".join(
        f"{{{k}}} - {desc}: {'known' if values[k] != blank else 'NOT known, will show as ' + blank}"
        for k, (desc, blank) in PLACEHOLDERS.items()))
    if assessment.get("decision") == "accept":
        parts.append("IMPORTANT: the assessment found the rejection likely VALID. The policyholder has decided "
                     "to contest anyway. State the facts honestly, use only points the records support, and do "
                     "not invent or overstate grounds.")
    if note:
        parts.append(f"The policyholder asked for these changes to the previous draft: {note}")
    return "\n\n".join(parts)


PROMPT_FILES = {"insurer_complaint": "drafter_insurer_complaint.md", "ombudsman_complaint": "drafter_ombudsman.md"}


def _prompt(kind: str) -> str:
    return (PROMPTS / PROMPT_FILES[kind]).read_text(encoding="utf-8").replace(
        "{placeholder_list}", "\n".join(f"- {{{k}}}: {d}" for k, (d, _) in PLACEHOLDERS.items())).replace(
        "{blank_list}", ", ".join(BLANKS))


# ---------- the letter ----------
def render_letter(kind: str, subject: str, paragraphs: list[dict], values: dict) -> str:
    """The whole letter as plain text. Everything outside the paragraphs is fixed text written by code."""
    lines = [f"Date: {format_date(today())}", "", "To,"]
    if kind == "insurer_complaint":
        lines += ["The Grievance Redressal Officer", values["insurer"], "[INSURER BRANCH ADDRESS]"]
    else:
        lines += ["The Insurance Ombudsman", "[OMBUDSMAN OFFICE]"]
    lines += ["", "From,", "[POLICYHOLDER NAME]", "[ADDRESS]", "Phone: [PHONE]   Email: [EMAIL]", ""]
    if kind == "ombudsman_complaint":
        lines.append(f"Insurer complained against: {values['insurer']}, [INSURER BRANCH ADDRESS]")
    lines += ["Policy number: [POLICY NUMBER]   Claim number: [CLAIM NUMBER]", "",
              f"Subject: {subject}", "", "Dear Sir or Madam,", ""]
    for p in paragraphs:
        lines += [p["text"], ""]
    lines += ["Yours faithfully,", "", "[POLICYHOLDER NAME]", ""]
    enclosed = ("the policy, the rejection letter, my complaint to the insurer and any reply, the discharge "
                "summary and the hospital bills" if kind == "ombudsman_complaint"
                else "the rejection letter, the discharge summary and the hospital bills")
    lines.append(f"Enclosures: copies of {enclosed}.")
    return "\n".join(lines)


DEFAULT_SUBJECT = {"insurer_complaint": "Complaint against the rejection of my health insurance claim",
                   "ombudsman_complaint": "Complaint under Rule 14 of the Insurance Ombudsman Rules, 2017"}


def _refusal(assessment: dict | None, events: list[dict]) -> str | None:
    decision = (assessment or {}).get("decision")
    if decision not in ("contest", "accept"):
        return "There is no assessment of the case yet, so there is nothing to draft from."
    if decision == "accept" and not any(e["kind"] == "decided_to_contest" for e in events):
        return ("The assessment found the rejection likely valid. Record 'decided_to_contest' first if you "
                "want to contest it anyway.")
    return None


def draft(kind: str, case_input: dict, assessment: dict, deadline_status: dict | None = None,
          known_chunks: dict | None = None, events: list[dict] | None = None, note: str | None = None,
          extra_texts: dict | None = None, chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """Draft one letter. Returns {kind, subject, paragraphs, removed, placeholders_left, problems, text,
    cost_usd, resubmits}, or the same with `refused` set (no model call) when drafting is not allowed."""
    if kind not in DRAFT_KINDS:
        raise ValueError(f"Unknown draft kind '{kind}'. Use one of: {', '.join(DRAFT_KINDS)}.")
    events, extra = events or [], extra_texts or {}
    empty = {"kind": kind, "subject": "", "paragraphs": [], "removed": [], "placeholders_left": [],
             "problems": [], "text": "", "cost_usd": 0.0, "resubmits": 0}
    refusal = _refusal(assessment, events)
    if refusal:
        return {**empty, "refused": refusal}

    tracker = tracker or CostTracker()
    case_text = render_case(case_input)
    chunks = {**load_chunks(cited_chunk_ids(assessment) + STANDARD_CHUNKS[kind]), **(known_chunks or {})}
    values = fill_values(case_input, events)
    messages = [{"role": "system", "content": _prompt(kind)},
                {"role": "user", "content": _brief(kind, case_text, assessment, chunks, deadline_status,
                                                   events, values, note, extra)}]
    args, resubmits, submitted = {}, 0, False
    for _ in range(MAX_CALLS):
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        call = next((tc for tc in getattr(msg, "tool_calls", None) or [] if tc.function.name == "submit_draft"), None)
        if not call:
            messages += [{"role": "assistant", "content": msg.content or ""},
                         {"role": "user", "content": "Call submit_draft now."}]
            continue
        try:
            args = json.loads(call.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        args, submitted = (args if isinstance(args, dict) else {}), True
        problems = check_draft(args, kind, case_text, chunks, extra)
        if not problems or resubmits >= MAX_RESUBMITS:
            break
        resubmits += 1
        messages += [{"role": "assistant", "content": msg.content or "", "tool_calls": [
                         {"id": call.id, "type": "function",
                          "function": {"name": "submit_draft", "arguments": call.function.arguments}}]},
                     {"role": "tool", "tool_call_id": call.id, "name": "submit_draft", "content": json.dumps(
                         {"status": "rejected", "fix_these_and_submit_again": problems}, ensure_ascii=False)}]

    passed, kept, removed = [], [], []     # passed: as the model wrote them; kept: placeholders filled
    for p in _paragraphs(args):
        problems, cited = _paragraph_review(p, case_text, chunks, extra)
        if problems:
            removed.append({"purpose": p["purpose"], "text": p["text"], "why": problems})
            continue
        passed.append(p)
        kept.append({"purpose": p["purpose"], "text": fill(p["text"], values), "citations": cited})
    subject = str(args.get("subject") or "").strip()
    if not subject or number_problems(subject) or placeholder_problems(subject):
        subject = DEFAULT_SUBJECT[kind]
    subject = fill(subject, values)
    text = render_letter(kind, subject, kept, values)
    return {**empty, "subject": subject, "paragraphs": kept, "removed": removed,
            "placeholders_left": list(dict.fromkeys(re.findall(r"\[[A-Z][A-Z ]+\]", text))),
            "problems": _letter_problems(kind, passed) if submitted else ["The model did not submit a draft."],
            "text": text, "cost_usd": round(tracker.spent_usd, 5), "resubmits": resubmits}
