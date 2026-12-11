"""Single agent v1: reads a case, searches the policy and rules, decides, cites.

It chooses its own searches (tool calls) and stops when it submits. Every ground must carry a
citation that is checked against the source before the answer is returned.
"""
import json
from pathlib import Path

from backend.core.llm import CostTracker, chat
from backend.knowledge.search import search
from evals.vocab import INSURER_GROUNDS, PATIENT_GROUNDS, RULES

PROMPT_FILE = Path(__file__).parent / "prompts" / "single_agent.md"
MAX_STEPS = 8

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
            "rules": {"type": "array", "items": {"type": "string", "enum": list(RULES)}}},
            "required": ["decision", "summary", "grounds", "rules"]}}},
]


def _system_prompt() -> str:
    fmt = lambda d: "\n".join(f"- {k}: {v}" for k, v in d.items())
    return (PROMPT_FILE.read_text(encoding="utf-8")
            .replace("{patient_grounds}", fmt(PATIENT_GROUNDS))
            .replace("{insurer_grounds}", fmt(INSURER_GROUNDS))
            .replace("{rules}", fmt(RULES)))


def _norm(s: str) -> str:
    return " ".join((s or "").lower().split())


def _resolve_citation(cit: dict, seen_chunks: dict, case_text: str) -> dict:
    """Attach file/page to a chunk citation and check the quote really is in its source."""
    cit = dict(cit or {})
    quote = _norm(cit.get("quote", ""))
    if cit.get("source") == "case" or not cit.get("chunk_id"):
        parts = [p.strip() for p in quote.split("|") if p.strip()]
        cit.update(source="case", verified=bool(parts) and all(p in _norm(case_text) for p in parts))
        return cit
    chunk = seen_chunks.get(cit["chunk_id"])
    if not chunk:
        cit.update(verified=False, problem="chunk_id was not in any search result")
        return cit
    cit.update(file=chunk["path"], page=chunk["page"], doc_id=chunk["doc_id"],
               verified=bool(quote) and quote in _norm(chunk["text"]))
    return cit


LABELS = {"admission": "Admission", "discharge": "Discharge", "hours_in_hospital": "Hours in hospital",
          "diagnosis": "Diagnosis", "treatment_given": "Treatment given",
          "doctor_advised_admission": "Doctor advised admission", "amount_claimed_inr": "Amount claimed (Rs)"}


def render_case(case_input: dict) -> str:
    """Plain-text case the model can quote from exactly. Unknown (empty) facts are left out."""
    lines = [f"Insurer: {case_input.get('insurer', '')}",
             f"Rejection reason given by insurer: {case_input.get('rejection_reason_as_written', '')}",
             "Facts:"]
    for key, label in LABELS.items():
        v = case_input.get("facts", {}).get(key)
        if v in (None, ""):
            continue
        if isinstance(v, bool):
            v = "yes" if v else "no"
        lines.append(f"- {label}: {v}")
    lines += [f"Insurer's argument: {case_input.get('insurer_argument', '')}",
              f"Policyholder's argument: {case_input.get('complainant_argument', '')}"]
    return "\n".join(lines)


def _tool_call_dict(tc) -> dict:
    return {"id": tc.id, "type": "function",
            "function": {"name": tc.function.name, "arguments": tc.function.arguments}}


def run(case_input: dict, chat_fn=chat, search_fn=search, tier: str = "fast") -> dict:
    """Assess one case. Returns {decision, grounds, rules, summary, trace}."""
    from backend.ingest.pdf_reader import DOCS_FILE
    paths = {d["id"]: d["path"] for d in json.loads(DOCS_FILE.read_text(encoding="utf-8"))["documents"]}

    case_text = render_case(case_input)
    messages = [{"role": "system", "content": _system_prompt()},
                {"role": "user", "content": "Case:\n" + case_text}]
    tracker, seen, trace = CostTracker(), {}, []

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
            if name == "submit_assessment":
                grounds = [{**g, "citation": _resolve_citation(g.get("citation"), seen, case_text)}
                           for g in args.get("grounds", [])]
                trace.append({"step": step, "tool": name})
                return {"decision": args.get("decision"), "summary": args.get("summary", ""),
                        "confidence": args.get("confidence"), "grounds": grounds,
                        "rules": args.get("rules", []),
                        "trace": trace, "cost_usd": round(tracker.spent_usd, 5), "steps": step + 1,
                        "models": sorted(set(getattr(tracker, "models", [])))}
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
