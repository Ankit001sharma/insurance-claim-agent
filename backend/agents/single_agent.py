"""Single agent v1: reads a case, searches the policy and rules, decides, cites.

It chooses its own searches (tool calls) and stops when it submits. Every ground must carry a
citation that is checked against the source before the answer is returned.
"""
import json
import re
from pathlib import Path

from backend.core.llm import CostTracker, chat
from backend.core.text import norm, one_line
from backend.core.vocab import INSURER_GROUNDS, PATIENT_GROUNDS, RULES
from backend.knowledge.search import search
from backend.rules.stay import stay_facts

PROMPT_FILE = Path(__file__).parent / "prompts" / "single_agent.md"
MAX_STEPS = 10
MAX_RESUBMITS = 2   # times the agent may fix an answer that fails validation

TOOLS = [
    {"type": "function", "function": {
        "name": "search_policy_and_rules",
        "description": "Search the policy wording, IRDAI regulations and Ombudsman rules. "
                       "Returns passages with chunk_id, document, page and exact text.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "What to look for, in policy/regulation wording"},
            "source": {"type": "string", "enum": ["any", "policy", "regulation"],
                       "description": "Limit to the policy wording or to regulations"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "submit_assessment",
        "description": "Submit the final assessment. Call exactly once, at the end.",
        "parameters": {"type": "object", "properties": {
            "decision": {"type": "string", "enum": ["contest", "accept"]},
            "summary": {"type": "string", "description": "2-3 sentences explaining the decision"},
            "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
            "grounds": {"type": "array", "items": {"type": "object", "properties": {
                "ground": {"type": "string", "enum": [*PATIENT_GROUNDS, *INSURER_GROUNDS]},
                "explanation": {"type": "string"},
                "citation": {"type": "object", "properties": {
                    "chunk_id": {"type": "string"}, "source": {"type": "string"},
                    "quote": {"type": "string"}}, "required": ["quote"]}},
                "required": ["ground", "citation"]}},
            "rules": {"type": "array", "description": "Each rule relied on, with a quote from a search result",
                      "items": {"type": "object", "properties": {
                          "rule": {"type": "string", "enum": list(RULES)},
                          "citation": {"type": "object", "properties": {
                              "chunk_id": {"type": "string"}, "quote": {"type": "string"}},
                              "required": ["chunk_id", "quote"]}},
                          "required": ["rule", "citation"]}}},
            "required": ["decision", "summary", "grounds", "rules"]}}},
]


def _system_prompt() -> str:
    fmt = lambda d: "\n".join(f"- {k}: {v}" for k, v in d.items())
    return (PROMPT_FILE.read_text(encoding="utf-8")
            .replace("{patient_grounds}", fmt(PATIENT_GROUNDS))
            .replace("{insurer_grounds}", fmt(INSURER_GROUNDS))
            .replace("{rules}", fmt(RULES)))


def _resolve_citation(cit: dict, seen_chunks: dict, case_text: str) -> dict:
    """Attach file/page to a chunk citation and check the quote really is in its source."""
    cit = dict(cit or {})
    quote = norm(cit.get("quote", ""))
    if cit.get("source") == "case" or not cit.get("chunk_id"):
        parts = [p.strip() for p in quote.split("|") if p.strip()]
        cit.update(source="case", verified=bool(parts) and all(p in norm(case_text) for p in parts))
        return cit
    chunk = seen_chunks.get(cit["chunk_id"])
    if not chunk:
        cit.update(verified=False, problem="chunk_id was not in any search result")
        return cit
    cit.update(file=chunk["path"], page=chunk["page"], doc_id=chunk["doc_id"],
               verified=bool(quote) and quote in norm(chunk["text"]))
    return cit


LABELS = {"admission": "Admission", "discharge": "Discharge", "hours_in_hospital": "Hours in hospital",
          "diagnosis": "Diagnosis", "treatment_given": "Treatment given",
          "doctor_advised_admission": "Doctor advised admission", "amount_claimed_inr": "Amount claimed (Rs)"}


def render_case(case_input: dict) -> str:
    """Plain-text case the model can quote from exactly. Unknown (empty) facts are left out.
    What the user typed is put on one line, so only the lines written here start with "- " (record lines)."""
    lines = [f"Insurer: {one_line(case_input.get('insurer', ''))}",
             f"Rejection reason given by insurer: {one_line(case_input.get('rejection_reason_as_written', ''))}",
             "Facts:"]
    for key, label in LABELS.items():
        v = case_input.get("facts", {}).get(key)
        if v in (None, ""):
            continue
        if isinstance(v, bool):
            v = "yes" if v else "no"
        lines.append(f"- {label}: {one_line(v)}")
    f = case_input.get("facts", {})
    lines.append("- Length of stay (calculated by the system): "
                 + stay_facts(f.get("admission"), f.get("discharge"), f.get("hours_in_hospital"))["text"])
    lines += [f"Insurer's argument: {one_line(case_input.get('insurer_argument', ''))}",
              f"Policyholder's argument: {one_line(case_input.get('complainant_argument', ''))}"]
    return "\n".join(lines)


# Words that show an answer talks about a recorded fact, and words that deny it. Read one sentence at a time.
_WHO = r"(?:doctor|physician|surgeon|practitioner|specialist|consultant|medical)"
_ADVICE = r"(?:(?:advi[sc]e|recommend|instruct)\w*|order(?:s|ed)\b)"
_NONE = r"\b(?:no|without|lack of|absence of)\s+(?:(?:a|an|any|the|recorded|qualified|treating)\s+)*"
DOCTOR_ADVICE = re.compile(rf"\b{_ADVICE}.*\b(?:{_WHO}|admi)|\b(?:{_WHO}|admi).*\b{_ADVICE}", re.IGNORECASE)
NO_DOCTOR_ADVICE = re.compile(rf"{_NONE}{_WHO}(?:['\u2019]s)?\s+(?:had\s+|has\s+|ever\s+)*{_ADVICE}|\bnot\s+advised\b", re.IGNORECASE)
EMERGENCY = re.compile(r"\bemergenc(?:y|ies)\b", re.IGNORECASE)
NO_EMERGENCY = re.compile(rf"(?:{_NONE}|\bnot\s+(?:(?:a|an|any)\s+)?|\bnon[- ]?)(?:medical\s+)?emergenc", re.IGNORECASE)


def _says(text: str, fact: re.Pattern, denial: re.Pattern) -> bool:
    return any(fact.search(s) and not denial.search(s) for s in re.split(r"(?<=[.;!?])\s+|\n", text))


def unanswered_records(answer: dict, facts: dict) -> list[str]:
    """Warnings for the user when an "accept" does not deal with a recorded doctor's advice or emergency.
    Never send these to the judge: when asked to explain, it dropped a right decision instead (1 Jan, HNR-022).
    Only the facts count: what a party argues is not a record. This sees that the answer mentions the fact,
    not whether the reason is a good one."""
    if answer.get("decision") != "accept":
        return []
    grounds = answer.get("grounds", [])
    names = {g.get("ground") for g in grounds}
    said = "\n".join(str(t or "") for t in (answer.get("summary"), *(g.get("explanation") for g in grounds)))
    recorded = "\n".join(str(facts.get(k) or "") for k in ("diagnosis", "treatment_given"))
    missing = []
    if (facts.get("doctor_advised_admission") is True and "doctor_advised_admission" not in names
            and not _says(said, DOCTOR_ADVICE, NO_DOCTOR_ADVICE)):
        missing.append("a doctor advised admission")
    if (_says(recorded, EMERGENCY, NO_EMERGENCY) and "emergency_admission" not in names
            and not _says(said, EMERGENCY, NO_EMERGENCY)):
        missing.append("this was an emergency")
    return [f"The case records that {fact}, but the decision to accept the rejection does not answer this. "
            "Check this point before dropping the claim."
            for fact in missing]


def validate(answer: dict, case_input: dict) -> list[str]:
    """Problems that code can detect. The agent is asked to fix them before the answer is accepted."""
    problems = []
    if answer.get("decision") not in ("contest", "accept"):
        problems.append("decision must be 'contest' or 'accept'.")
    for g in answer.get("grounds", []):
        if g.get("ground") not in PATIENT_GROUNDS and g.get("ground") not in INSURER_GROUNDS:
            problems.append(f"'{g.get('ground')}' is not an allowed ground name; use one from the lists exactly.")
    for r in answer.get("rules", []):
        if r.get("rule") not in RULES:
            problems.append(f"'{r.get('rule')}' is not an allowed rule name; use one from the list exactly.")
    grounds = answer.get("grounds", [])
    for g in grounds:
        if not g.get("citation", {}).get("verified"):
            problems.append(f"The quote for ground '{g.get('ground')}' was not found word for word in its "
                            f"source ({g.get('citation', {}).get('problem') or 'copy it exactly'}).")
    names = {g.get("ground") for g in grounds}
    if not grounds:
        problems.append("Give 1 to 4 grounds, each with a citation.")
    elif answer.get("decision") == "contest" and not names & set(PATIENT_GROUNDS):
        problems.append("Decision is 'contest' but no ground supports contesting; add one, or change the decision.")
    elif answer.get("decision") == "accept" and not names & set(INSURER_GROUNDS):
        problems.append("Decision is 'accept' but no ground supports the insurer; add one, or change the decision.")
    rules = answer.get("rules", [])
    if not rules:
        problems.append("List at least one rule, each with a quote from a search result.")
    for r in rules:
        c = r.get("citation") or {}
        if c.get("source") == "case" or not c.get("verified"):
            problems.append(f"Rule '{r.get('rule')}' needs an exact quote from a search result "
                            "(policy or regulation text), with its chunk_id.")
    f = case_input.get("facts", {})
    stay = stay_facts(f.get("admission"), f.get("discharge"), f.get("hours_in_hospital"))
    if "stay_met_24_hours" in names and stay["met_24h"] is not True:
        problems.append(f"'stay_met_24_hours' is not supported: {stay['text']}.")
    if "no_doctor_advice_for_admission" in names and f.get("doctor_advised_admission") is True:
        problems.append("'no_doctor_advice_for_admission' is not supported: the case records that a doctor "
                        "advised admission.")
    return problems


def _items(value, key: str) -> list[dict]:
    """Model output is untrusted: turn grounds/rules into dicts with a name and a citation dict.
    A bare string becomes {key: string}; anything else unusable is dropped (validation reports it)."""
    out = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, str):
            item = {key: item}
        if not isinstance(item, dict):
            continue
        item = {**item, key: str(item.get(key) or ""),
                "citation": item.get("citation") if isinstance(item.get("citation"), dict) else {}}
        out.append(item)
    return out


def _tool_call_dict(tc) -> dict:
    return {"id": tc.id, "type": "function",
            "function": {"name": tc.function.name, "arguments": tc.function.arguments}}


def run(case_input: dict, chat_fn=chat, search_fn=search, tier: str = "fast",
        briefing: str = "", known_chunks: dict | None = None) -> dict:
    """Assess one case. Returns {decision, grounds, rules, summary, trace}.

    briefing / known_chunks: used when the agent is the team's decider. The briefing (research team's
    findings) is added to the case, and the passages already found can be cited without searching again.
    """
    from backend.ingest.pdf_reader import DOCS_FILE
    paths = {d["id"]: d["path"] for d in json.loads(DOCS_FILE.read_text(encoding="utf-8"))["documents"]}

    case_text = render_case(case_input)
    user = "Case:\n" + case_text
    if briefing:
        user += ("\n\n" + briefing + "\n\nThe chunk_ids in the briefing can be cited directly; search "
                 "only if something you need is missing. Case quotes must still come from the case text above.")
    messages = [{"role": "system", "content": _system_prompt()}, {"role": "user", "content": user}]
    tracker, trace, resubmits = CostTracker(), [], 0
    seen = {cid: {**h, "path": paths.get(h["doc_id"])} for cid, h in (known_chunks or {}).items()}

    for step in range(MAX_STEPS):
        last = step == MAX_STEPS - 1
        if last:
            messages.append({"role": "user", "content": "Step limit reached. Call submit_assessment now."})
        msg = chat_fn(messages, tools=TOOLS, tier=tier, tracker=tracker)
        calls = list(getattr(msg, "tool_calls", None) or [])
        if not calls:
            trace.append({"step": step, "text": msg.content})
            messages.append({"role": "assistant", "content": msg.content or ""})
            messages.append({"role": "user", "content": "Use the tools: search, then call submit_assessment."})
            continue

        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [_tool_call_dict(tc) for tc in calls]})
        for tc in calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if not isinstance(args, dict):
                args = {}
            if name == "submit_assessment":
                grounds = [{**g, "citation": _resolve_citation(g["citation"], seen, case_text)}
                           for g in _items(args.get("grounds"), "ground")]
                rules = [{**r, "citation": _resolve_citation(r["citation"], seen, case_text)}
                         for r in _items(args.get("rules"), "rule")]
                answer = {"decision": args.get("decision"), "grounds": grounds, "rules": rules}
                problems = validate(answer, case_input)
                if problems and resubmits < MAX_RESUBMITS:
                    resubmits += 1
                    trace.append({"step": step, "tool": name, "rejected": problems})
                    messages.append({"role": "tool", "tool_call_id": tc.id, "name": name, "content": json.dumps(
                        {"status": "rejected", "fix_these_and_submit_again": problems}, ensure_ascii=False)})
                    continue
                trace.append({"step": step, "tool": name, "unresolved_problems": problems})
                return {"decision": args.get("decision"), "summary": args.get("summary", ""),
                        "confidence": args.get("confidence"), "grounds": grounds,
                        "rules": rules, "resubmits": resubmits,
                        "unresolved_problems": problems + unanswered_records(
                            {**answer, "summary": args.get("summary")}, case_input.get("facts", {})),
                        "trace": trace, "cost_usd": round(tracker.spent_usd, 5), "steps": step + 1,
                        "models": sorted(set(tracker.models))}
            if name == "search_policy_and_rules":
                kinds = {"policy": ("policy",), "regulation": ("regulation", "order")}.get(args.get("source"))
                hits = search_fn(args.get("query", ""), k=5, kinds=kinds)
                for h in hits:
                    seen[h["chunk_id"]] = {**h, "path": paths.get(h["doc_id"])}
                result = [{"chunk_id": h["chunk_id"], "document": h["doc_title"], "page": h["page"],
                           "text": h["text"]} for h in hits]
                trace.append({"step": step, "tool": name, "query": args.get("query"),
                              "results": [h["chunk_id"] for h in hits]})
            else:
                result = {"error": f"unknown tool {name}"}
            messages.append({"role": "tool", "tool_call_id": tc.id, "name": name,
                             "content": json.dumps(result, ensure_ascii=False)})

    return {"decision": None, "grounds": [], "rules": [], "summary": "no assessment submitted",
            "trace": trace, "cost_usd": round(tracker.spent_usd, 5), "steps": MAX_STEPS}
