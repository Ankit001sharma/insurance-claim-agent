"""Document reader: finds the facts for a new case in the papers the user uploads. It only proposes: the
user accepts each fact into the form, one by one.

The model points at words; code decides everything exact:
- the quote must be in the document it names (backend.core.citations) and the value inside the quote, or
  the fact is dropped; code, not the model, works out the page;
- dates, amounts, times and hours are read by code from the copied words (backend/rules/parse.py);
- which document may prove what: treatment and medical advice never come from the insurer's letter (they
  would reach the agents as hospital records), and the insurer's reasons come only from it.

    found = read_documents([{"name": "letter.pdf", "kind": "rejection_letter", "pages": [{"page": 1, "text": ...}]}])
    found["facts"] -> [{"field": "admission", "value": "2025-01-03", "citations": [{"source": "upload:1",
                        "document": "discharge.pdf", "page": 1, "quote": "Date of Admission: 03/01/2025", ...}]}]
"""
import json
import re
from datetime import datetime
from pathlib import Path

from backend.core.citations import verify
from backend.core.llm import CostTracker, chat
from backend.rules.parse import parse_amount, parse_date, parse_hours, parse_time
from backend.rules.stay import stay_facts

PROMPT_FILE = Path(__file__).parent / "prompts" / "document_reader.md"
KINDS = {"rejection_letter": "insurer's rejection letter", "discharge_summary": "discharge summary",
         "hospital_bill": "hospital bill", "doctor_note": "doctor's note, prescription or certificate",
         "other": "other hospital paper"}
MAX_TEXT = 60_000            # characters in all the documents together (one model call)
MAX_CHOICES = 3              # different values shown for one field
MAX_QUOTE_LINES = 8

INSURER, HOSPITAL = ("rejection_letter",), tuple(k for k in KINDS if k != "rejection_letter")
# field -> (which kinds of document may state it, what to look for)
FIELDS = {
    "patient_name": (HOSPITAL, "the patient's name (the person who was in hospital), as printed"),
    "insurer": (tuple(KINDS), "the insurance company's name"),
    "rejection_date": (INSURER, "the date of the rejection letter"),
    "rejection_reason_as_written": (INSURER, "the insurer's reason for rejecting the claim, in its own words"),
    "insurer_argument": (INSURER, "anything more the insurer says to support the rejection"),
    "admission": (tuple(KINDS), "the date of admission"),
    "discharge": (tuple(KINDS), "the date of discharge"),
    "admission_time": (HOSPITAL, "the date AND time of admission, in one copied piece; only if a time is printed"),
    "discharge_time": (HOSPITAL, "the date AND time of discharge, in one copied piece; only if a time is printed"),
    "hours_in_hospital": (HOSPITAL, "the length of stay in hours, only if printed as hours"),
    "diagnosis": (tuple(KINDS), "the diagnosis (the final one, if marked)"),
    "treatment_given": (HOSPITAL, "a treatment given during the stay"),
    "doctor_advised_admission": (HOSPITAL, "words in which a doctor advised or ordered the admission"),
    "amount_claimed_inr": (tuple(KINDS), "the amount claimed, or the total of the final bill"),
}
FORM_FIELDS = tuple(f for f in FIELDS if f not in ("admission_time", "discharge_time"))

TOOLS = [{"type": "function", "function": {
    "name": "submit_facts",
    "description": "Submit every fact found, each copied exactly from a document. Call once.",
    "parameters": {"type": "object", "properties": {
        "facts": {"type": "array", "items": {"type": "object", "properties": {
            "field": {"type": "string", "enum": list(FIELDS)},
            "document": {"type": "integer", "description": "the document's number"},
            "value": {"type": "string", "description": "the words that are the fact, copied exactly"},
            "quote": {"type": "string", "description": "the line or sentence containing them, copied exactly"}},
            "required": ["field", "document", "value", "quote"]}}},
        "required": ["facts"]}}}]


def text_length(documents: list[dict]) -> int:
    return sum(len(p["text"]) for d in documents for p in d["pages"])


def _prompt() -> str:
    lines = []
    for name, (kinds, what) in FIELDS.items():
        where = {INSURER: " (only from the rejection letter)", HOSPITAL: " (never from the rejection letter)"}
        lines.append(f"- {name}: {what}{where.get(kinds, '')}")
    return PROMPT_FILE.read_text(encoding="utf-8").replace("{fields}", "\n".join(lines))


def _ask(documents: list[dict], chat_fn, tracker) -> list:
    shown = "\n\n".join(f"<<< DOCUMENT {n} ({KINDS[d['kind']]}), page {p['page']}\n{p['text']}\n>>>"
                        for n, d in enumerate(documents, start=1) for p in d["pages"])
    messages = [{"role": "system", "content": _prompt()}, {"role": "user", "content": "The papers:\n\n" + shown}]
    for _ in range(2):   # one retry if the model answers in text instead of calling the tool
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        call = next((tc for tc in getattr(msg, "tool_calls", None) or [] if tc.function.name == "submit_facts"), None)
        if call:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                return []
            facts = args.get("facts") if isinstance(args, dict) else None
            return facts if isinstance(facts, list) else []
        messages += [{"role": "assistant", "content": msg.content or ""},
                     {"role": "user", "content": "Call submit_facts now."}]
    return []


def _words_in(value: str, quote: str) -> str | None:
    """The value as the quote prints it. Whole words and numbers only: "8,500" is not in "48,500"."""
    if not value.split():
        return None
    words = r"\s+".join(re.escape(w) for w in value.split())
    m = re.search(rf"(?<!\w)(?<!\d[,./:-]){words}(?!\w)(?![,./:-]\d)", quote, re.IGNORECASE)
    return " ".join(m.group(0).split()) if m else None


def _whole_lines(quote: str, text: str) -> str | None:
    """The full lines of the page that hold the quote, so the user sees what stands around the words (a
    "not" the model left out, the label of a number). None if that takes more than MAX_QUOTE_LINES."""
    lines = text.splitlines()
    for size in range(1, MAX_QUOTE_LINES + 1):
        for i in range(len(lines) - size + 1):
            block = " ".join(lines[i:i + size])
            if verify({"source": "page", "quote": quote}, "", {}, {"page": block}):
                return block
    return None


def _cite(documents: list[dict], number, value, quote) -> dict | None:
    """The citation, if the document has the quote and the quote has the value."""
    if not isinstance(number, int) or not 1 <= number <= len(documents):
        return None
    quote, doc = str(quote or "").replace("|", " "), documents[number - 1]     # "|" joins quotes elsewhere
    for page in doc["pages"]:
        block = _whole_lines(quote, page["text"].replace("|", " ")) if quote.strip() else None
        words = _words_in(str(value or "").replace("|", " "), quote) and _words_in(str(value).replace("|", " "), block or "")
        if words:
            return {"source": f"upload:{number}", "document": doc["name"], "page": page["page"],
                    "quote": block, "value": words}
    return None


def _moment(text: str) -> str | None:
    """'03/01/2025 10:30 PM' -> '2025-01-03 22:30', the form stay_facts reads."""
    day, at = parse_date(text), parse_time(text)
    return datetime.combine(day, at).strftime("%Y-%m-%d %H:%M") if day and at else None


def value_of(field: str, words: list[str]) -> str | None:
    """What the form field would hold, read by code from the copied words. None if they are not clear.
    hours_in_hospital takes either the hours as printed, or the admission and discharge times."""
    if field in ("admission", "discharge", "rejection_date"):
        day = parse_date(words[0])
        return day.isoformat() if day else None
    if field == "amount_claimed_inr":
        amount = parse_amount(words[0])
        return f"{amount:.2f}".removesuffix(".00") if amount is not None else None
    if field == "hours_in_hospital":
        if len(words) == 2:
            start, end = (_moment(w) for w in words)
            hours = stay_facts(start, end)["hours"] if start and end else None
        else:
            hours = parse_hours(words[0])
        return f"{hours:g}" if hours is not None else None
    if field == "doctor_advised_admission":
        return "yes"         # the words are shown; papers that say nothing leave the field at "not stated"
    return "; ".join(dict.fromkeys(words))


def read_documents(documents: list[dict], chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """documents: [{name, kind, pages: [{page, text}]}]. Returns {facts: [{field, value, citations}], dropped,
    cost_usd}; a field can appear more than once when the papers disagree."""
    tracker = tracker or CostTracker()
    cited, dropped = {f: [] for f in FIELDS}, 0
    for raw in _ask(documents, chat_fn, tracker):
        field = raw.get("field") if isinstance(raw, dict) else None
        citation = _cite(documents, raw.get("document"), raw.get("value"), raw.get("quote")) if field in FIELDS else None
        if not citation or documents[int(citation["source"][7:]) - 1]["kind"] not in FIELDS[field][0]:
            dropped += 1
        elif citation not in cited[field]:
            cited[field].append(citation)

    groups = {f: [[c] for c in cited[f]] for f in FORM_FIELDS}
    if cited["treatment_given"]:                       # several treatments make one answer
        groups["treatment_given"] = [cited["treatment_given"]]
    if cited["admission_time"] and cited["discharge_time"]:
        groups["hours_in_hospital"].append([cited["admission_time"][0], cited["discharge_time"][0]])

    facts = []
    for field, choices in groups.items():
        by_value: dict[str, list[dict]] = {}
        for citations in choices:
            value = value_of(field, [c["value"] for c in citations])
            if value is None:
                dropped += 1
                continue
            value = next((v for v in by_value if v.lower() == value.lower()), value)   # STAR HEALTH, Star Health
            known = by_value.setdefault(value, [])
            known += [c for c in citations if c not in known]
        if field == "hours_in_hospital":               # its citations are a pair: never mix two readings
            by_value = {v: next(g for g in choices if value_of(field, [c["value"] for c in g]) == v) for v in by_value}
        facts += [{"field": field, "value": v, "citations": c} for v, c in list(by_value.items())[:MAX_CHOICES]]
    return {"facts": facts, "dropped": dropped, "cost_usd": round(tracker.spent_usd, 5)}


def _entered(case_input: dict, rejection_date: str | None, field: str) -> str | None:
    """The value in the submitted case, written the way value_of writes it."""
    if field == "rejection_date":
        return rejection_date
    facts = case_input.get("facts") or {}
    value = facts.get(field, case_input.get(field))
    if field == "doctor_advised_admission":
        return "yes" if value is True else None
    if field == "amount_claimed_inr" and value is not None:
        return f"{float(value):.2f}".removesuffix(".00")
    if field == "hours_in_hospital" and value is not None:
        return f"{float(value):g}"
    return " ".join(str(value).split()) if value not in (None, "") else None


def check_sources(case_input: dict, rejection_date: str | None, documents: list[dict], sources: dict) -> dict:
    """{field: citations} sent back with a new case, keeping only those that still hold: the words are in the
    document, that kind of document may state the field, and they give the value that was submitted."""
    kept = {}
    for field, citations in sources.items():
        if field not in FORM_FIELDS or not citations:
            continue
        checked = [_cite(documents, int(c["source"][7:]) if re.fullmatch(r"upload:\d{1,3}", c["source"]) else None,
                         c["value"], c["quote"]) for c in citations]
        if not all(checked) or any(documents[int(c["source"][7:]) - 1]["kind"] not in FIELDS[field][0] for c in checked):
            continue
        joined = field in ("treatment_given", "hours_in_hospital")
        readings = [value_of(field, [c["value"] for c in group]) for group in ([checked] if joined else [[c] for c in checked])]
        entered = _entered(case_input, rejection_date, field)
        if entered and all(r and r.lower() == entered.lower() for r in readings):
            kept[field] = checked
    return kept
