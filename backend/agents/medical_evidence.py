"""Medical evidence agent: lists what the case says on each medical point, and code decides
whether each point is PROVEN by a record or only CLAIMED by a party.

The model only finds quotes. Where a quote sits in the case text (a Facts line, the insurer's
argument, the policyholder's argument) is checked by code, so the model cannot label a bare
claim as a proven fact.
"""
import json
from pathlib import Path

from backend.core.llm import CostTracker, chat
from backend.core.text import norm

PROMPT_FILE = Path(__file__).parent / "prompts" / "medical_evidence.md"

POINTS = {
    "doctor_advised_admission": "a doctor advised or ordered the admission",
    "active_treatment": "treatment that needs a hospital (IV drugs, surgery, procedure, monitoring of a serious condition)",
    "tests_or_evaluation_only": "only tests / investigations / evaluation, no treatment",
    "oral_medicine_or_opd_possible": "treatment was oral medicine, or could have been given as outpatient",
    "nursing_or_rest_only": "stay was only for nursing care, rest or physiotherapy",
    "emergency": "admission was an emergency",
    "seriousness_of_condition": "how serious the diagnosis or condition was",
    "medical_opinion_against_admission": "a doctor (e.g. insurer's panel doctor) said admission was not needed",
    "treating_doctor_certificate": "the treating doctor certified admission or treatment was needed",
    "inconsistency": "records that contradict each other or the claim",
}

SOURCES = ("record", "insurer_claim", "patient_claim")

TOOLS = [{"type": "function", "function": {
    "name": "submit_findings",
    "description": "Submit the medical findings, each with an exact quote from the case. Call once.",
    "parameters": {"type": "object", "properties": {
        "findings": {"type": "array", "items": {"type": "object", "properties": {
            "point": {"type": "string", "enum": list(POINTS)},
            "finding": {"type": "string"},
            "quote": {"type": "string"}},
            "required": ["point", "finding", "quote"]}}},
        "required": ["findings"]}}}]

# Facts that, when empty, mean the record is silent on something that usually decides these cases.
KEY_RECORDS = {"doctor_advised_admission": "whether a doctor advised admission",
               "treatment_given": "what treatment was given",
               "diagnosis": "the diagnosis"}


def case_sections(case_text: str) -> dict[str, list[str]]:
    """Split the rendered case into record lines and each side's claims (normalised)."""
    out = {s: [] for s in SOURCES}
    for line in case_text.splitlines():
        low = line.strip()
        if low.startswith("- "):
            out["record"].append(norm(low))
        elif low.startswith(("Insurer's argument:", "Rejection reason")):
            out["insurer_claim"].append(norm(low))
        elif low.startswith("Policyholder's argument:"):
            out["patient_claim"].append(norm(low))
    return out


def locate(quote: str, sections: dict[str, list[str]]) -> str:
    """Where a quote comes from: record, insurer_claim, patient_claim, or not_found."""
    q = norm(quote)
    if not q:
        return "not_found"
    for source in SOURCES:          # record first: a quote found in a record line is proven
        if any(q in line for line in sections[source]):
            return source
    return "not_found"


def missing_records(case_input: dict, stay: dict) -> list[str]:
    facts = case_input.get("facts", {})
    missing = [label for key, label in KEY_RECORDS.items() if facts.get(key) in (None, "")]
    if stay.get("met_24h") is None:
        missing.append("whether the stay reached 24 hours")
    return missing


def _prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").replace(
        "{points}", "\n".join(f"- {k}: {v}" for k, v in POINTS.items()))


def run(case_input: dict, case_text: str, stay: dict, chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """Returns {findings: [{point, finding, quote, source}], missing: [...], dropped: n}."""
    tracker = tracker or CostTracker()
    messages = [{"role": "system", "content": _prompt()}, {"role": "user", "content": "Case:\n" + case_text}]
    raw = []
    for _ in range(2):   # one retry if the model answers in text instead of calling the tool
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        calls = [tc for tc in (getattr(msg, "tool_calls", None) or []) if tc.function.name == "submit_findings"]
        if calls:
            try:
                args = json.loads(calls[0].function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            raw = args.get("findings") if isinstance(args, dict) else []
            break
        messages += [{"role": "assistant", "content": msg.content or ""},
                     {"role": "user", "content": "Call submit_findings now."}]

    sections = case_sections(case_text)
    findings, dropped = [], 0
    for f in raw if isinstance(raw, list) else []:
        if not isinstance(f, dict) or f.get("point") not in POINTS:
            dropped += 1
            continue
        source = locate(str(f.get("quote", "")), sections)
        if source == "not_found":
            dropped += 1          # an unverifiable quote is not evidence
            continue
        findings.append({"point": f["point"], "finding": str(f.get("finding", ""))[:300],
                         "quote": str(f["quote"]), "source": source})
    return {"findings": findings, "missing": missing_records(case_input, stay), "dropped": dropped,
            "cost_usd": round(tracker.spent_usd, 5)}
