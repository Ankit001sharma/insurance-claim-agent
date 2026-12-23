"""Policy researcher: searches the policy wording and regulations and hands the team the passages
the case will turn on, for both sides. Every quote is checked against the search result it came from.
"""
import json
from pathlib import Path

from backend.agents.single_agent import TOOLS as AGENT_TOOLS
from backend.agents.single_agent import _tool_call_dict
from backend.core.llm import CostTracker, chat
from backend.core.text import norm
from backend.core.vocab import RULES
from backend.knowledge.search import search

PROMPT_FILE = Path(__file__).parent / "prompts" / "policy_researcher.md"
MAX_STEPS = 6
SIDES = ("insurer", "patient", "neutral")

SEARCH_TOOL = next(t for t in AGENT_TOOLS if t["function"]["name"] == "search_policy_and_rules")
TOOLS = [SEARCH_TOOL, {"type": "function", "function": {
    "name": "submit_findings",
    "description": "Submit the passages the case turns on. Call once, at the end.",
    "parameters": {"type": "object", "properties": {
        "passages": {"type": "array", "items": {"type": "object", "properties": {
            "rule": {"type": "string", "enum": list(RULES)},
            "helps": {"type": "string", "enum": list(SIDES)},
            "chunk_id": {"type": "string"},
            "quote": {"type": "string"},
            "applies_because": {"type": "string"}},
            "required": ["rule", "helps", "chunk_id", "quote"]}}},
        "required": ["passages"]}}}]


def _prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").replace(
        "{rules}", "\n".join(f"- {k}: {v}" for k, v in RULES.items()))


def _check(passages, seen: dict) -> tuple[list[dict], int]:
    """Keep passages whose quote is word for word in a chunk the researcher actually retrieved."""
    kept, dropped = [], 0
    for p in passages if isinstance(passages, list) else []:
        if not isinstance(p, dict):
            dropped += 1
            continue
        chunk = seen.get(str(p.get("chunk_id", "")))
        quote = str(p.get("quote", ""))
        if (not chunk or not norm(quote) or norm(quote) not in norm(chunk["text"])
                or p.get("rule") not in RULES):
            dropped += 1
            continue
        kept.append({"rule": p["rule"], "helps": p.get("helps") if p.get("helps") in SIDES else "neutral",
                     "chunk_id": chunk["chunk_id"], "quote": quote, "document": chunk.get("doc_title"),
                     "page": chunk.get("page"), "applies_because": str(p.get("applies_because", ""))[:300]})
    return kept, dropped


def run(case_text: str, chat_fn=chat, search_fn=search, tracker: CostTracker | None = None) -> dict:
    """Returns {passages: [...verified...], seen: {chunk_id: chunk}, searches: [...], dropped: n}."""
    tracker = tracker or CostTracker()
    messages = [{"role": "system", "content": _prompt()}, {"role": "user", "content": "Case:\n" + case_text}]
    seen, searches = {}, []
    for step in range(MAX_STEPS):
        if step == MAX_STEPS - 1:
            messages.append({"role": "user", "content": "Step limit reached. Call submit_findings now."})
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        calls = list(getattr(msg, "tool_calls", None) or [])
        if not calls:
            messages += [{"role": "assistant", "content": msg.content or ""},
                         {"role": "user", "content": "Use the tools: search, then call submit_findings."}]
            continue
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [_tool_call_dict(tc) for tc in calls]})
        for tc in calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            args = args if isinstance(args, dict) else {}
            if tc.function.name == "submit_findings":
                passages, dropped = _check(args.get("passages"), seen)
                return {"passages": passages, "seen": seen, "searches": searches, "dropped": dropped,
                        "cost_usd": round(tracker.spent_usd, 5)}
            if tc.function.name == "search_policy_and_rules":
                kinds = {"policy": ("policy",), "regulation": ("regulation", "order")}.get(args.get("source"))
                hits = search_fn(args.get("query", ""), k=5, kinds=kinds)
                for h in hits:
                    seen[h["chunk_id"]] = h
                searches.append(args.get("query", ""))
                result = [{"chunk_id": h["chunk_id"], "document": h["doc_title"], "page": h["page"],
                           "text": h["text"]} for h in hits]
            else:
                result = {"error": f"unknown tool {tc.function.name}"}
            messages.append({"role": "tool", "tool_call_id": tc.id, "name": tc.function.name,
                             "content": json.dumps(result, ensure_ascii=False)})
    return {"passages": [], "seen": seen, "searches": searches, "dropped": 0,
            "cost_usd": round(tracker.spent_usd, 5)}
