"""Escalation advisor: explains in plain words the options open now, and recommends one.

The options come from the deadline engine (status["actions"]), never from the model. Code drops any
option or recommendation that is not one of those actions, any reason that cites neither a deadline
rule nor a checked quote, and any text with a typed date or amount (the model writes placeholders
such as {shortfall} and code fills them). Actions the model leaves out are added with the engine's own
explanation, so the user always sees every option.

    advice = advise(status, full_assessment, reply_reading)
"""
import json
import re
from pathlib import Path

from backend.agents.drafter import number_problems
from backend.core.llm import CostTracker, chat
from backend.core.text import format_date, format_inr, norm
from backend.rules.deadlines import RULES

PROMPT_FILE = Path(__file__).parent / "prompts" / "advisor.md"
MAX_RESUBMITS = 1

TOOLS = [{"type": "function", "function": {
    "name": "submit_advice",
    "description": "Submit the explanation, the options and a recommendation. Call once.",
    "parameters": {"type": "object", "properties": {
        "explanation": {"type": "string", "description": "2-4 sentences: where the case stands"},
        "options": {"type": "array", "items": {"type": "object", "properties": {
            "action": {"type": "string"}, "what_it_involves": {"type": "string"}},
            "required": ["action", "what_it_involves"]}},
        "recommendation": {"type": "object", "properties": {
            "action": {"type": "string"},
            "reasons": {"type": "array", "items": {"type": "object", "properties": {
                "text": {"type": "string"},
                "rule": {"type": "string", "description": "a deadline rule key from the list"},
                "quote": {"type": "string", "description": "a quote copied from the findings or the reply"}},
                "required": ["text"]}}},
            "required": ["action", "reasons"]}},
        "required": ["explanation", "options", "recommendation"]}}}]


def values(status: dict) -> dict:
    """Placeholder -> text, all worked out by code."""
    a = status.get("amounts") or {}
    out = {name: format_inr(a[key]) for name, key in (("amount_claimed", "claimed_inr"),
           ("amount_offered", "offered_inr"), ("shortfall", "shortfall_inr")) if a.get(key) is not None}
    out |= {f"due_{d['id']}": format_date(d["due"]) for d in status.get("deadlines", [])}
    out["penalty_due"] = format_inr(status.get("penalty_due_inr") or 0)
    return out


def _known_quotes(full_assessment: dict, reply_reading: dict | None) -> list[str]:
    cits = [x.get("citation") for key in ("grounds", "rules") for x in (full_assessment or {}).get(key) or []]
    cits += [r.get("citation") for r in (reply_reading or {}).get("reasons", [])]
    return [norm(c["quote"]) for c in cits if isinstance(c, dict) and c.get("quote")]


def _text_problems(text: str, vals: dict) -> list[str]:
    unknown = [n for n in re.findall(r"\{([^{}]*)\}", text) if n not in vals]
    typed = [p.split(": use")[0] + ": use a placeholder from the list instead" for p in number_problems(text)]
    return typed + [f"unknown placeholder {{{n}}}" for n in unknown]


MIN_QUOTE_WORDS = 4      # fewer words ("the", "rejected the") are found in almost any text


def _reason_ok(r: dict, quotes: list[str]) -> bool:
    """A reason is backed by a deadline rule, or by whole words of a quote the team or the reply reader used."""
    if r.get("rule") in RULES:
        return True
    q = norm(str(r.get("quote") or ""))
    whole_words = re.compile(rf"(?<!\w){re.escape(q)}(?!\w)")
    return len(q.split()) >= MIN_QUOTE_WORDS and any(whole_words.search(k) for k in quotes)


def _problems(args: dict, allowed: set, vals: dict, quotes: list[str]) -> list[str]:
    out = [f"explanation: {p}" for p in _text_problems(str(args.get("explanation") or ""), vals)]
    for o in args.get("options") if isinstance(args.get("options"), list) else []:
        if not isinstance(o, dict) or o.get("action") not in allowed:
            out.append(f"option '{o.get('action') if isinstance(o, dict) else o}' is not open now; "
                       f"use only: {', '.join(sorted(allowed))}")
        else:
            out += [f"option {o['action']}: {p}" for p in _text_problems(str(o.get("what_it_involves") or ""), vals)]
    rec = args.get("recommendation") if isinstance(args.get("recommendation"), dict) else {}
    if rec.get("action") not in allowed:
        out.append(f"recommendation '{rec.get('action')}' is not open now; use only: {', '.join(sorted(allowed))}")
    for r in rec.get("reasons") if isinstance(rec.get("reasons"), list) else []:
        if not isinstance(r, dict):
            continue
        if not _reason_ok(r, quotes):
            out.append(f"reason \"{str(r.get('text'))[:60]}\" needs a rule key from the list or a quote "
                       "copied exactly from the findings or the reply")
        out += [f"reason: {p}" for p in _text_problems(str(r.get("text") or ""), vals)]
    return out


def _fill(text: str, vals: dict) -> str:
    return re.sub(r"\{([a-z_]+)\}", lambda m: vals.get(m.group(1), m.group(0)), text)


def _brief(status: dict, full_assessment: dict, reply_reading: dict | None, vals: dict) -> str:
    a = full_assessment or {}
    parts = [f"Stage: {status.get('stage')}",
             "Options open now (action - why - rule):\n" + "\n".join(
                 f"- {x['action']} - {x['why']} - {x.get('rule') or 'none'}" for x in status.get("actions", [])),
             "Deadlines:\n" + ("\n".join(f"- {d['id']}: {d['what']} ({d['status']}, rule {d['rule']}, "
                                         f"placeholder {{due_{d['id']}}})" for d in status.get("deadlines", []))
                               or "(none)"),
             "Warnings:\n" + ("\n".join(f"- {w['warning']} (rule {w.get('rule') or 'none'})"
                                        for w in status.get("warnings", [])) or "(none)"),
             f"Team's assessment: {a.get('decision')} - {a.get('summary') or ''}"]
    quotes = [f"- {g.get('ground') or g.get('rule')}: \"{g['citation']['quote']}\""
              for key in ("grounds", "rules") for g in a.get(key) or [] if (g.get("citation") or {}).get("quote")]
    if quotes:
        parts.append("Quotes from the team's findings:\n" + "\n".join(quotes))
    if reply_reading:
        parts.append(f"The insurer's reply: outcome {reply_reading.get('outcome')}; reasons:\n" + "\n".join(
            f"- {r['reason']}: \"{r['citation']['quote']}\"" for r in reply_reading.get("reasons", [])))
    parts.append("Deadline rule keys you may cite:\n" + "\n".join(f"- {k}: {r['says']}" for k, r in RULES.items()))
    parts.append("Placeholders you may use (code fills them): " + ", ".join("{" + k + "}" for k in vals))
    return "\n\n".join(parts)


def advise(lifecycle_status: dict, full_assessment: dict | None, reply_reading: dict | None = None,
           chat_fn=chat, tracker: CostTracker | None = None) -> dict:
    """Returns {stage, explanation, options: [{action, what_it_involves, by}], recommendation, dropped, cost_usd}."""
    status, tracker = lifecycle_status, tracker or CostTracker()
    allowed = {x["action"] for x in status.get("actions", [])}
    vals, quotes = values(status), _known_quotes(full_assessment, reply_reading)
    messages = [{"role": "system", "content": PROMPT_FILE.read_text(encoding="utf-8")},
                {"role": "user", "content": _brief(status, full_assessment, reply_reading, vals)}]
    args, resubmits = {}, 0
    for _ in range(MAX_RESUBMITS + 2):
        msg = chat_fn(messages, tools=TOOLS, tier="fast", tracker=tracker)
        call = next((tc for tc in getattr(msg, "tool_calls", None) or [] if tc.function.name == "submit_advice"), None)
        if not call:
            messages += [{"role": "assistant", "content": msg.content or ""},
                         {"role": "user", "content": "Call submit_advice now."}]
            continue
        try:
            args = json.loads(call.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        args = args if isinstance(args, dict) else {}
        problems = _problems(args, allowed, vals, quotes)
        if not problems or resubmits >= MAX_RESUBMITS:
            break
        resubmits += 1
        messages += [{"role": "assistant", "content": msg.content or "", "tool_calls": [
                         {"id": call.id, "type": "function",
                          "function": {"name": "submit_advice", "arguments": call.function.arguments}}]},
                     {"role": "tool", "tool_call_id": call.id, "name": "submit_advice", "content": json.dumps(
                         {"status": "rejected", "fix_these_and_submit_again": problems}, ensure_ascii=False)}]

    dropped, options, seen = [], [], set()
    for o in args.get("options") if isinstance(args.get("options"), list) else []:
        text = str(o.get("what_it_involves") or "") if isinstance(o, dict) else ""
        if not isinstance(o, dict) or o.get("action") not in allowed or o["action"] in seen \
                or _text_problems(text, vals):
            dropped.append({"option": o})
            continue
        seen.add(o["action"])
        options.append({"action": o["action"], "what_it_involves": _fill(text, vals), "by": "advisor"})
    options += [{"action": x["action"], "what_it_involves": x["why"], "by": "deadline engine"}
                for x in status.get("actions", []) if x["action"] not in seen]

    rec = args.get("recommendation") if isinstance(args.get("recommendation"), dict) else {}
    recommendation = None
    if rec.get("action") in allowed:
        reasons = []
        for r in rec.get("reasons") if isinstance(rec.get("reasons"), list) else []:
            if isinstance(r, dict) and _reason_ok(r, quotes) and not _text_problems(str(r.get("text") or ""), vals):
                reasons.append({"text": _fill(str(r["text"]), vals), "rule": r.get("rule") if r.get("rule") in RULES
                                else None, "quote": None if r.get("rule") in RULES else r.get("quote")})
            else:
                dropped.append({"reason": r})
        recommendation = {"action": rec["action"], "reasons": reasons} if reasons else None
    if rec and not recommendation:
        dropped.append({"recommendation": rec.get("action")})

    explanation = str(args.get("explanation") or "")
    if _text_problems(explanation, vals):
        dropped.append({"explanation": explanation})
        explanation = ""
    return {"stage": status.get("stage"), "explanation": _fill(explanation, vals) or
            "These are the options open now, worked out from the dates you recorded.",
            "options": options, "recommendation": recommendation, "dropped": dropped,
            "cost_usd": round(tracker.spent_usd, 5)}
