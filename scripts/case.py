"""Run a claim through its life after rejection, from the command line.

    python -m scripts.case open C-1 --eval-case HNR-001 --from-run team --amount 45000
    python -m scripts.case event C-1 rejection_received 2025-01-10
    python -m scripts.case event C-1 complaint_sent 2025-01-15
    python -m scripts.case event C-1 insurer_reply 2025-02-01 --outcome rejected --no-ombudsman-details
    python -m scripts.case --today 2026-01-20 check C-1      (simulated date: see what is due by then)
    python -m scripts.case status C-1
    python -m scripts.case draft C-1 insurer_complaint          (the letter, its citations, the blanks)
    python -m scripts.case approve C-1 insurer_complaint
    python -m scripts.case revise C-1 insurer_complaint "Mention the doctor's certificate first"
    python -m scripts.case reply C-1 reply.txt     (reads the insurer's letter; prints the event to record)
    python -m scripts.case list

--from-run SYSTEM reuses that system's decision from its latest dev eval report (no model calls);
without it the team assesses the case (about 13 model calls). Drafting a letter takes 1-3 model calls.
Cases (and their drafts) are saved in data/app/cases.sqlite, which git ignores.
"""
import argparse
import json
from pathlib import Path

from backend.core.clock import set_today
from backend.core.text import format_inr
from backend.graph import lifecycle
from backend.rules.deadlines import DRAFT_KINDS, RULES


def _show(st: dict) -> None:
    s = st["status"]
    a = st.get("assessment") or {}
    print(f"\nCase {st['case_id']}  |  today {s.get('today')}  |  stage: {s.get('stage')}"
          + ("" if st["waiting"] else "  (closed)"))
    if a:
        print(f"Assessment: {a.get('decision')} - {a.get('summary') or ''}")
    if s.get("recommendation"):
        print(f"Recommendation: {s['recommendation']}")
    for err in s.get("last_error") or []:
        print(f"  REFUSED: {err}")
    if st["events"]:
        print("Events:")
        for e in st["events"]:
            extra = f" ({e['outcome']})" if e.get("outcome") else ""
            print(f"  {e['on']}  {e['kind']}{extra}")
    if s.get("deadlines"):
        print("Deadlines:")
        for d in s["deadlines"]:
            when = (f"{d['days_left']} days left" if "days_left" in d else
                    f"{d['days_late']} days late" if "days_late" in d else "")
            print(f"  {d['due']}  {d['what']:<40} {d['status']:<8} {when}  [{_source(d['rule'])}]")
    if s.get("actions"):
        print("Next:")
        for x in s["actions"]:
            print(f"  - {x['action']}: {x['why']}")
    for w in s.get("warnings") or []:
        print(f"  ! {w['warning']}  [{_source(w['rule'])}]")
    if s.get("penalty_due_inr"):
        print(f"Penalty owed by insurer so far: Rs {s['penalty_due_inr']:,}")
    for x in s.get("assumptions") or []:
        print(f"  (assumed: {x})")
    advice = st.get("advice")
    if advice and st["waiting"]:
        print(f"Advice: {advice['explanation']}")
        for o in advice.get("options", []):
            print(f"  * {o['action']}: {o['what_it_involves']}")
        rec = advice.get("recommendation")
        if rec:
            print(f"  Recommended: {rec['action']} - " + "; ".join(
                r["text"] + (f" [{_source(r['rule'])}]" if r.get("rule") else "") for r in rec["reasons"]))
    done = {e["kind"] for e in st["events"]}
    for kind, d in (st.get("drafts") or {}).items():
        state = (f"approved on {d['approved_on']}" if d["status"] == "approved" else
                 "not approved; already sent" if lifecycle.DONE_BY[kind] in done else "waiting for approval")
        print(f"Draft: {kind} v{d['version']} ({state}): python -m scripts.case draft {st['case_id']} {kind}")


def _show_draft(case_id: str, kind: str) -> None:
    d = (lifecycle.status(case_id).get("drafts") or {}).get(kind)
    if not d:
        raise SystemExit(f"Case {case_id} has no {kind} draft yet.")
    state = f"approved on {d['approved_on']}" if d["status"] == "approved" else "NOT approved yet"
    print(f"\n{kind} - version {d['version']} - {state}\n")
    print("Paragraphs and their sources:")
    for n, p in enumerate(d["paragraphs"], 1):
        print(f"\n[{n}] ({p['purpose']}) {p['text']}")
        for c in p["citations"]:
            where = f"{c['chunk_id']}, page {c.get('page')}" if c.get("chunk_id") else c.get("source", "case")
            print(f"     source ({where}): \"{c['quote']}\"")
    if d.get("removed"):
        print("\nLeft out because they failed the checks (no source, or a typed date/amount):")
        for r in d["removed"]:
            print(f"  - ({r['purpose']}) {r['text'][:200]}\n      why: {'; '.join(r['why'])}")
    for p in d.get("problems") or []:
        print(f"  ! {p}")
    print("\n" + "=" * 72 + "\n" + d["text"] + "\n" + "=" * 72)
    if d.get("placeholders_left"):
        print("Fill in before sending: " + ", ".join(d["placeholders_left"]))
    print("The system never sends anything: approve it, send it yourself, then record the event.")


def _show_reading(case_id: str, r: dict) -> None:
    print("\nThe insurer's reply, as read (nothing recorded yet):")
    print(f"  outcome: {r['outcome']}   date: {r['reply_date'] or '?'} (written \"{r['reply_date_text']}\")")
    offered = r["amount_offered_inr"]
    print(f"  amount offered: {format_inr(offered) if offered is not None else '-'}   "
          f"Ombudsman details given: {'yes' if r['ombudsman_details_given'] else 'no'}")
    for x in r["reasons"]:
        print(f"  - {x['reason']}{' (NEW reason)' if x['new'] else ''}: \"{x['citation']['quote']}\"")
    if r["dropped"]:
        print(f"  ({r['dropped']} reason(s) left out: their quotes are not in the letter)")
    for c in r["needs_confirmation"]:
        print(f"  ? {c}")
    e = r["proposed_event"]
    cmd = f"python -m scripts.case event {case_id} insurer_reply {e['on'] or 'YYYY-MM-DD'} --outcome {e['outcome'] or 'OUTCOME'}"
    cmd += "" if e["ombudsman_details_given"] else " --no-ombudsman-details"
    cmd += f" --offered {e['amount_offered_inr']:g}" if e["amount_offered_inr"] is not None else ""
    print(f"Check it, then record it (edit anything that is wrong):\n  {cmd}")


def _source(rule_key: str | None) -> str:
    r = RULES.get(rule_key or "")
    return (r["chunk_id"] or "not in index") if r else "-"


def _assessment_from_run(system: str, case_id: str) -> dict:
    from evals.compare import latest
    report = json.loads(latest(system, "dev").read_text(encoding="utf-8"))
    for r in report["results"]:
        if r["case"] == case_id and not r.get("error"):
            return r["answer"]
    raise SystemExit(f"Case {case_id} has no finished answer in the latest '{system}' dev report.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", help="simulated date YYYY-MM-DD")
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open")
    o.add_argument("case_id")
    src = o.add_mutually_exclusive_group(required=True)
    src.add_argument("--eval-case", help="use a dev/held-out case as the input, e.g. HNR-001")
    src.add_argument("--input", help="JSON file with the case input")
    o.add_argument("--set", default="dev", choices=["dev", "heldout"])
    o.add_argument("--from-run", metavar="SYSTEM", help="reuse this system's decision from its latest dev report")
    o.add_argument("--amount", type=float, help="claim amount in rupees")
    e = sub.add_parser("event")
    e.add_argument("case_id")
    e.add_argument("kind")
    e.add_argument("on", help="YYYY-MM-DD")
    e.add_argument("--outcome")
    e.add_argument("--no-ombudsman-details", action="store_true",
                   help="insurer_reply: the letter did not give the Ombudsman's contact details")
    e.add_argument("--offered", type=float, help="insurer_reply: amount offered in rupees")
    r = sub.add_parser("reply")
    r.add_argument("case_id")
    r.add_argument("file", help="text file with the insurer's reply letter")
    for name in ("status", "check"):
        sub.add_parser(name).add_argument("case_id")
    for name in ("draft", "approve", "revise"):
        d = sub.add_parser(name)
        d.add_argument("case_id")
        d.add_argument("draft_kind", choices=DRAFT_KINDS)
        if name == "revise":
            d.add_argument("note", help="what to change")
    sub.add_parser("list")
    a = ap.parse_args()
    if a.today:
        set_today(a.today)

    if a.cmd == "open":
        if a.eval_case:
            from evals.cases import load_cases, system_input
            case = next((c for c in load_cases(which=a.set) if c["id"] == a.eval_case), None)
            if not case:
                raise SystemExit(f"No case {a.eval_case} in the {a.set} set.")
            case_input = system_input(case)
            amount = a.amount or case.get("facts", {}).get("amount_claimed_inr")
        else:
            case_input = json.loads(Path(a.input).read_text(encoding="utf-8"))
            amount = a.amount or case_input.get("facts", {}).get("amount_claimed_inr")
        assessment = _assessment_from_run(a.from_run, a.eval_case) if a.from_run and a.eval_case else None
        _show(lifecycle.open_case(a.case_id, case_input, claim_amount_inr=amount, assessment=assessment))
    elif a.cmd == "event":
        ev = {"kind": a.kind, "on": a.on, "outcome": a.outcome, "amount_offered_inr": a.offered}
        if a.kind == "insurer_reply":
            ev["ombudsman_details_given"] = not a.no_ombudsman_details
        _show(lifecycle.record_event(a.case_id, ev))
    elif a.cmd == "reply":
        text = Path(a.file).read_text(encoding="utf-8")
        _show_reading(a.case_id, lifecycle.propose_reply(a.case_id, text))
    elif a.cmd == "status":
        _show(lifecycle.status(a.case_id))
    elif a.cmd == "check":
        _show(lifecycle.check(a.case_id))
    elif a.cmd == "draft":
        _show_draft(a.case_id, a.draft_kind)
    elif a.cmd == "approve":
        _show(lifecycle.approve_draft(a.case_id, a.draft_kind))
    elif a.cmd == "revise":
        _show(lifecycle.request_revision(a.case_id, a.draft_kind, a.note))
    else:
        for cid in lifecycle.list_cases():
            st = lifecycle.status(cid)
            print(f"{cid:12} {st['status'].get('stage'):24} {'waiting' if st['waiting'] else 'closed'}")


if __name__ == "__main__":
    main()
