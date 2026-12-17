"""The debate: the patient's advocate and the insurer's counsel each argue one side, then each answers
the other. Every point must carry a quote that code finds in the case or in a passage the policy
researcher retrieved; points that fail are removed before the judge sees them.

    opening = argue("patient", case_text, briefing, known_chunks)
    reply = rebut("insurer", case_text, opponent_points=opening["points"], known_chunks=known_chunks)
"""
import json
from pathlib import Path

from backend.core.citations import verify
from backend.core.llm import CostTracker, chat
from backend.core.vocab import INSURER_GROUNDS, PATIENT_GROUNDS

PROMPTS = Path(__file__).parent / "prompts"

SIDES = {
    "patient": {
        "role": "the policyholder's advocate",
        "goal": "paying the claim (in full, or at least in part)",
        "grounds": PATIENT_GROUNDS,
        "strengths": """- A record that a doctor advised admission, or of treatment that needs a hospital (IV drugs,
  surgery, a procedure, monitoring of a serious condition).
- The insurer relies on an exclusion, so it must prove the exclusion applies. A rejection backed only
  by the insurer's own statement, with no medical opinion or record, is weak.
- Records that are missing hurt the side that needed them: if the insurer claims "tests only" but no
  record shows that, say so.
- If only part of the treatment is payable, argue for that part.""",
    },
    "insurer": {
        "role": "the insurer's counsel",
        "goal": "upholding the rejection",
        "grounds": INSURER_GROUNDS,
        "strengths": """- Records showing only tests or evaluation, oral medicine, plaster, rest, physiotherapy or nursing care.
- No record that a doctor advised admission; a stay under 24 hours that is not a day-care procedure.
- Records that contradict the claim or each other.
- The policyholder's statements are claims, not records, unless a document backs them.""",
    },
}


def _verify(citation, case_text: str, chunks: dict) -> dict | None:
    """Kept for older callers and tests; the check lives in backend.core.citations."""
    return verify(citation, case_text, chunks)


def _cite_schema():
    return {"type": "object", "properties": {"source": {"type": "string"}, "chunk_id": {"type": "string"},
                                             "quote": {"type": "string"}}, "required": ["quote"]}


def _call_tool(messages, tools, name, chat_fn, tracker) -> dict:
    """Ask once (plus one nudge) for a call to `name`; return its arguments or {}."""
    for _ in range(2):
        msg = chat_fn(messages, tools=tools, tier="fast", tracker=tracker)
        for tc in getattr(msg, "tool_calls", None) or []:
            if tc.function.name == name:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    return {}
                return args if isinstance(args, dict) else {}
        messages = messages + [{"role": "assistant", "content": msg.content or ""},
                               {"role": "user", "content": f"Call {name} now."}]
    return {}


def argue(side: str, case_text: str, briefing: str, known_chunks: dict | None = None,
          chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """Opening argument for one side. Returns {side, points: [verified], weakness, dropped, cost_usd}."""
    cfg, tracker, chunks = SIDES[side], tracker or CostTracker(), known_chunks or {}
    tools = [{"type": "function", "function": {
        "name": "submit_argument", "description": "Submit your points. Call once.",
        "parameters": {"type": "object", "properties": {
            "points": {"type": "array", "items": {"type": "object", "properties": {
                "ground": {"type": "string", "enum": list(cfg["grounds"])},
                "claim": {"type": "string"}, "citation": _cite_schema()},
                "required": ["ground", "claim", "citation"]}},
            "weakness": {"type": "string"}}, "required": ["points"]}}}]
    prompt = ((PROMPTS / "advocate.md").read_text(encoding="utf-8")
              .replace("{role}", cfg["role"]).replace("{goal}", cfg["goal"])
              .replace("{strengths}", cfg["strengths"])
              .replace("{grounds}", "\n".join(f"- {k}: {v}" for k, v in cfg["grounds"].items())))
    user = "Case:\n" + case_text + ("\n\n" + briefing if briefing else "")
    args = _call_tool([{"role": "system", "content": prompt}, {"role": "user", "content": user}],
                      tools, "submit_argument", chat_fn, tracker)
    points, dropped = [], 0
    for p in args.get("points") if isinstance(args.get("points"), list) else []:
        cit = _verify(p.get("citation"), case_text, chunks) if isinstance(p, dict) else None
        if not cit or p.get("ground") not in cfg["grounds"]:
            dropped += 1
            continue
        points.append({"ground": p["ground"], "claim": str(p.get("claim", ""))[:500], "citation": cit})
    return {"side": side, "points": points[:4], "weakness": str(args.get("weakness", ""))[:300],
            "dropped": dropped, "cost_usd": round(tracker.spent_usd, 5)}


def rebut(side: str, case_text: str, opponent_points: list[dict], known_chunks: dict | None = None,
          chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """One side answers the other's points. Returns {side, answers: [...], concedes: [n...], cost_usd}."""
    tracker, chunks = tracker or CostTracker(), known_chunks or {}
    if not opponent_points:
        return {"side": side, "answers": [], "concedes": [], "cost_usd": 0.0}
    tools = [{"type": "function", "function": {
        "name": "submit_rebuttal", "description": "Answer or concede the other side's points. Call once.",
        "parameters": {"type": "object", "properties": {
            "answers": {"type": "array", "items": {"type": "object", "properties": {
                "to": {"type": "integer", "description": "number of their point"},
                "response": {"type": "string"}, "citation": _cite_schema()},
                "required": ["to", "response"]}},
            "concede": {"type": "array", "items": {"type": "integer"}}}}}}]
    prompt = (PROMPTS / "rebuttal.md").read_text(encoding="utf-8").replace("{role}", SIDES[side]["role"])
    listed = "\n".join(f"{i}. [{p['ground']}] {p['claim']} (quote: \"{p['citation']['quote']}\")"
                       for i, p in enumerate(opponent_points, 1))
    args = _call_tool([{"role": "system", "content": prompt},
                       {"role": "user", "content": f"Case:\n{case_text}\n\nThe other side's points:\n{listed}"}],
                      tools, "submit_rebuttal", chat_fn, tracker)
    n = len(opponent_points)
    concedes = sorted({c for c in args.get("concede") or [] if isinstance(c, int) and 1 <= c <= n})
    answers = []
    for a in args.get("answers") if isinstance(args.get("answers"), list) else []:
        if not isinstance(a, dict) or not isinstance(a.get("to"), int) or not 1 <= a["to"] <= n \
                or a["to"] in concedes:
            continue
        cited = a.get("citation")
        cit = _verify(cited, case_text, chunks) if cited else None
        answers.append({"to": a["to"], "response": str(a.get("response", ""))[:500], "citation": cit,
                        "unsupported_quote": bool(cited) and not cit})
    return {"side": side, "answers": answers, "concedes": concedes, "cost_usd": round(tracker.spent_usd, 5)}
