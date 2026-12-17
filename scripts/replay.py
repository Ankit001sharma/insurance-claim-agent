"""Replay a scenario (data/scenarios/*.json) on the simulated clock with fake agents: no model calls.

    python -m scripts.replay data/scenarios/no_reply_from_insurer.json
    python -m scripts.replay data/scenarios            (every scenario in the folder)

A scenario is synthetic (no real people):
    {"name", "description", "case_input" (or "eval_case"), "decision": "contest"|"accept",
     "claim_amount_inr", "steps": [{"today": "YYYY-MM-DD", <one action>, "expect": {...}}]}
Actions: "open": {"events": [...]} (first step only) | "event": {...} | "check": true |
         "approve": KIND | "revise": [KIND, NOTE] |
         "reply_text": "...", "reading": {what a model would submit}, "confirm": {fields to change}
Expect: stage, actions_include, actions_exclude, warnings_include/_exclude (substrings), drafts_include,
        drafts_exclude, closed, penalty_due_inr, advice_mentions, refused (substring of last_error),
        needs_confirmation (count).
The real code runs throughout (deadlines, quote checks, date and amount parsing); only the model
answers are faked. Exit code 1 if any expectation fails.
"""
import json
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace as NS

from langgraph.checkpoint.memory import InMemorySaver

from backend.agents import advisor, drafter
from backend.agents.fake import canned_assessment, fake_chat
from backend.agents.reply_reader import read_reply
from backend.core.clock import set_today
from backend.graph import lifecycle


def _reading_model(args: dict):
    return lambda messages, tools=None, tier="fast", tracker=None: NS(content=None, tool_calls=[
        NS(id="fake-1", function=NS(name="submit_reading", arguments=json.dumps(args)))])


def _case_input(sc: dict) -> dict:
    if "case_input" in sc:
        return sc["case_input"]
    from evals.cases import load_cases, system_input
    return system_input(next(c for c in load_cases(which=sc.get("set", "dev")) if c["id"] == sc["eval_case"]))


def _check(expect: dict, st: dict, extra: dict) -> list[str]:
    s, fails = st["status"], []
    actions = [a["action"] for a in s.get("actions", [])]
    warnings = " | ".join(w["warning"] for w in s.get("warnings", []))
    advice = st.get("advice") or {}
    advice_text = " ".join([advice.get("explanation", "")] + [o["what_it_involves"] for o in advice.get("options", [])])
    tests = {
        "stage": lambda v: s.get("stage") == v,
        "actions_include": lambda v: set(v) <= set(actions),
        "actions_exclude": lambda v: not set(v) & set(actions),
        "warnings_include": lambda v: all(w in warnings for w in v),
        "warnings_exclude": lambda v: not any(w in warnings for w in v),
        "drafts_include": lambda v: set(v) <= set(st.get("drafts") or {}),
        "drafts_exclude": lambda v: not set(v) & set(st.get("drafts") or {}),
        "closed": lambda v: (not st["waiting"]) == v,
        "penalty_due_inr": lambda v: s.get("penalty_due_inr") == v,
        "advice_mentions": lambda v: v in advice_text,
        "refused": lambda v: any(v in e for e in s.get("last_error") or []),
        "needs_confirmation": lambda v: len(extra.get("needs_confirmation", [])) == v,
    }
    for key, want in expect.items():
        if key not in tests:
            fails.append(f"unknown expectation '{key}'")
        elif not tests[key](want):
            got = {"stage": s.get("stage"), "actions_include": actions, "actions_exclude": actions,
                   "warnings_include": warnings, "warnings_exclude": warnings, "closed": not st["waiting"], "penalty_due_inr": s.get("penalty_due_inr"),
                   "advice_mentions": advice_text, "refused": s.get("last_error"),
                   "needs_confirmation": extra.get("needs_confirmation")}.get(key, sorted(st.get("drafts") or {}))
            fails.append(f"{key}: wanted {want!r}, got {got!r}")
    return fails


def _do(step: dict, case_id: str, sc: dict) -> tuple[str, dict, dict]:
    """Run one step. Returns (label for the timeline, lifecycle status, extra info)."""
    if "open" in step:
        st = lifecycle.open_case(case_id, _case_input(sc), claim_amount_inr=sc.get("claim_amount_inr"),
                                 events=step["open"].get("events", []))
        return "open case", st, {}
    if "event" in step:
        e = step["event"]
        return f"event {e['kind']}" + (f" ({e['outcome']})" if e.get("outcome") else ""), \
            lifecycle.record_event(case_id, e), {}
    if "approve" in step:
        return f"approve {step['approve']}", lifecycle.approve_draft(case_id, step["approve"]), {}
    if "revise" in step:
        return f"revise {step['revise'][0]}", lifecycle.request_revision(case_id, *step["revise"]), {}
    if "reply_text" in step:
        reading = lifecycle.propose_reply(case_id, step["reply_text"],
                                          read_fn=partial(read_reply, chat_fn=_reading_model(step["reading"])))
        event = {**reading["proposed_event"], **step.get("confirm", {})}
        st = lifecycle.record_event(case_id, event)
        amount = reading["amount_offered_inr"]
        label = (f"reply read: {reading['outcome']}" + (f", offer Rs {amount:,.0f}" if amount else "")
                 + f", dated {reading['reply_date'] or '?'}")
        return label, st, reading
    if step.get("check"):
        return "re-check", lifecycle.check(case_id), {}
    raise ValueError(f"Step has no action: {step}")


def run(path: Path, out=print) -> list[str]:
    """Replay one scenario; print its timeline; return the failed expectations."""
    sc = json.loads(Path(path).read_text(encoding="utf-8"))
    decision = sc.get("decision", "contest")
    lifecycle.use(lifecycle.build(assess_fn=lambda case_input: canned_assessment(case_input, decision),
                                  checkpointer=InMemorySaver(),
                                  draft_fn=partial(drafter.draft, chat_fn=fake_chat),
                                  advise_fn=partial(advisor.advise, chat_fn=fake_chat)))
    out(f"\n=== {sc['name']}: {sc.get('description', '')}")
    failures = []
    try:
        for n, step in enumerate(sc["steps"], 1):
            set_today(step["today"])
            label, st, extra = _do(step, sc.get("case_id", "SCN-1"), sc)
            s = st["status"]
            actions = ", ".join(a["action"] for a in s.get("actions", [])) or "-"
            out(f"{step['today']}  {label:<52} stage: {s.get('stage'):<22} next: {actions}")
            for w in s.get("warnings", []):
                if "court, consumer commission" not in w["warning"]:      # shown at every step; skip the noise
                    out(f"{'':12}! {w['warning']}")
            for err in s.get("last_error") or []:
                out(f"{'':12}REFUSED: {err}")
            for c in extra.get("needs_confirmation", []):
                out(f"{'':12}? {c}")
            fails = _check(step.get("expect", {}), st, extra)
            failures += [f"step {n} ({label}): {f}" for f in fails]
            out(f"{'':12}{'ok' if not fails else 'FAIL: ' + '; '.join(fails)}")
        drafts = lifecycle.status(sc.get("case_id", "SCN-1"))["drafts"]
        if drafts:
            out("Drafts: " + ", ".join(f"{k} v{d['version']} ({d['status']})" for k, d in drafts.items()))
    finally:
        set_today(None)
        lifecycle.use(None)
    return failures


def main() -> None:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "data/scenarios")
    paths = sorted(target.glob("*.json")) if target.is_dir() else [target]
    failures = [f"{p.name}: {f}" for p in paths for f in run(p)]
    print("\n" + ("All expectations met." if not failures else "FAILED:\n" + "\n".join(failures)))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
