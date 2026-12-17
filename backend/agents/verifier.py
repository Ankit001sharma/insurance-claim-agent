"""Verifier: checks that each quote in the judge's answer actually proves what it is used for, and
that the decision does not ignore a record pointing the other way. The code checks (vocabulary,
quotes found word for word, decision matches grounds) live in single_agent.validate; this adds a
model check on top. Its findings go back to the judge as notes; it never changes the decision itself.
"""
import json
from pathlib import Path

from backend.agents.medical_evidence import case_sections, locate
from backend.core.llm import CostTracker, chat
from backend.core.vocab import ALL_GROUNDS, RULES

PROMPT_FILE = Path(__file__).parent / "prompts" / "verifier.md"
VERDICTS = ("supports", "partly", "does_not_support")

TOOLS = [{"type": "function", "function": {
    "name": "submit_checks",
    "description": "Submit one check per numbered item, and any ignored records. Call once.",
    "parameters": {"type": "object", "properties": {
        "checks": {"type": "array", "items": {"type": "object", "properties": {
            "item": {"type": "string", "description": "e.g. G1 or R2"},
            "verdict": {"type": "string", "enum": list(VERDICTS)},
            "reason": {"type": "string"}}, "required": ["item", "verdict"]}},
        "ignored_records": {"type": "array", "items": {"type": "string"},
                            "description": "record lines copied exactly from the case Facts"}},
        "required": ["checks"]}}}]


def _items(assessment: dict, known_chunks: dict) -> list[tuple[str, str, str]]:
    """(label, kind, text shown to the verifier) for every ground and rule in the answer."""
    out = []
    for i, g in enumerate(assessment.get("grounds", []), 1):
        c = g.get("citation") or {}
        out.append((f"G{i}", "ground", f"G{i} ground '{g.get('ground')}' ({ALL_GROUNDS.get(g.get('ground'), '?')})\n"
                    f"    quote: \"{c.get('quote', '')}\"" + _passage(c, known_chunks)))
    for i, r in enumerate(assessment.get("rules", []), 1):
        c = r.get("citation") or {}
        out.append((f"R{i}", "rule", f"R{i} rule '{r.get('rule')}' ({RULES.get(r.get('rule'), '?')})\n"
                    f"    quote: \"{c.get('quote', '')}\"" + _passage(c, known_chunks)))
    return out


def _passage(citation: dict, known_chunks: dict) -> str:
    chunk = known_chunks.get(citation.get("chunk_id") or "")
    return f"\n    from passage: {chunk['text'][:700]}" if chunk else ("\n    from: the case" if citation.get("source") == "case" else "")


def run(assessment: dict, case_text: str, known_chunks: dict | None = None, chat_fn=chat,
        tracker: CostTracker | None = None) -> dict:
    """Returns {problems: [notes for the judge], checks: [...], ignored_records: [...], cost_usd}."""
    tracker, known = tracker or CostTracker(), known_chunks or {}
    items = _items(assessment, known)
    if not assessment.get("decision") or not items:
        return {"problems": [], "checks": [], "ignored_records": [], "cost_usd": 0.0}
    user = (f"Case:\n{case_text}\n\nJudge's decision: {assessment.get('decision')}\n"
            f"Judge's summary: {assessment.get('summary', '')}\n\nItems to check:\n"
            + "\n".join(text for _, _, text in items))
    messages = [{"role": "system", "content": PROMPT_FILE.read_text(encoding="utf-8")},
                {"role": "user", "content": user}]
    args = {}
    for _ in range(2):
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        calls = [tc for tc in (getattr(msg, "tool_calls", None) or []) if tc.function.name == "submit_checks"]
        if calls:
            try:
                args = json.loads(calls[0].function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            break
        messages += [{"role": "assistant", "content": msg.content or ""},
                     {"role": "user", "content": "Call submit_checks now."}]
    args = args if isinstance(args, dict) else {}

    labels = {label: kind for label, kind, _ in items}
    names = {f"G{i}": g.get("ground") for i, g in enumerate(assessment.get("grounds", []), 1)}
    names |= {f"R{i}": r.get("rule") for i, r in enumerate(assessment.get("rules", []), 1)}
    checks, problems = [], []
    for c in args.get("checks") if isinstance(args.get("checks"), list) else []:
        if not isinstance(c, dict) or c.get("item") not in labels or c.get("verdict") not in VERDICTS:
            continue
        reason = str(c.get("reason", ""))[:300]
        checks.append({"item": c["item"], "name": names[c["item"]], "verdict": c["verdict"], "reason": reason})
        if c["verdict"] == "does_not_support":
            problems.append(f"The quote for {labels[c['item']]} '{names[c['item']]}' does not prove it"
                            + (f" ({reason})" if reason else "")
                            + ". Cite a quote that does, or drop it.")

    sections = case_sections(case_text)
    ignored = [r for r in (args.get("ignored_records") or []) if isinstance(r, str)
               and locate(r, sections) == "record"][:3]       # only real record lines count
    for r in ignored:
        problems.append(f"The decision does not deal with this record: \"{r}\". "
                        "Deal with it in your summary and grounds, or change the decision if it changes the outcome.")
    return {"problems": problems, "checks": checks, "ignored_records": ignored,
            "cost_usd": round(tracker.spent_usd, 5)}
