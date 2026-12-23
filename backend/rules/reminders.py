"""Which deadline reminders are due today. Code only, no AI; sending them is backend/notify/reminders.py.

    from backend.rules.reminders import due
    due(deadlines, already_sent=set(), days=(30, 7, 1))   -> the deadlines to remind about, each with "kind"

deadlines: open and overdue deadlines from backend.rules.deadlines (status and days counted as of today,
see deadlines.as_of), each with the "case_id" it belongs to.

- The policyholder's own deadline (who = "policyholder", the last day to go to the Ombudsman):
  a reminder when it comes within each of `days` (30, 7 and 1 day by default), and one when it passes.
  If a run was missed, only the nearest threshold is sent (5 days left: the 7-day reminder, not the 30-day one).
- Deadlines of the insurer or the Ombudsman: one notice when they pass, because that is when the
  policyholder may act (record the reply, escalate, claim the penalty).
Each reminder is sent once: its key is (case id, deadline id, due date, kind). A deadline whose due date
changes (a later event moved it) is a new deadline and is reminded again.
"""
REMIND_DAYS = (30, 7, 1)
OVERDUE = "overdue"

# What a passed deadline means for the policyholder (rule ids from backend.rules.deadlines.RULES).
WHEN_PASSED = {
    "ombudsman_filing": (("The one-year limit has passed. The Ombudsman may still accept a late complaint "
                          "if you explain the delay."), "ombudsman_delay_condonable"),
    "insurer_reply": (("The insurer has not resolved your complaint within 14 days. Record its reply if it "
                       "came; if not, see the case for what you can do next."), "insurer_resolve_14_days"),
    "ombudsman_award": (("The Ombudsman has not passed an award within three months. Record the award if it "
                         "came."), "ombudsman_award_3_months"),
    "award_compliance": (("The insurer has not paid as the award says within 30 days. It owes Rs 5,000 for "
                          "each day late. Record the payment if it came."), "award_penalty_5000_per_day"),
}


def parse_days(text: str | None) -> tuple[int, ...]:
    """'30,7,1' -> (30, 7, 1). Empty means the default. Raises ValueError for anything else."""
    if not (text or "").strip():
        return REMIND_DAYS
    try:
        days = {int(part) for part in text.split(",") if part.strip()}
    except ValueError:
        raise ValueError(f"REMINDER_DAYS must be whole numbers of days separated by commas, e.g. 30,7,1 (got {text!r}).") from None
    if not days or min(days) < 1 or max(days) > 366:
        raise ValueError(f"REMINDER_DAYS must be between 1 and 366 days (got {text!r}).")
    return tuple(sorted(days, reverse=True))


def kind_for(deadline: dict, days: tuple[int, ...] = REMIND_DAYS) -> str | None:
    """'30d', '7d', '1d' (the nearest threshold crossed), 'overdue', or None if nothing to remind."""
    if deadline.get("status") == "overdue":
        return OVERDUE
    if deadline.get("status") != "open" or deadline.get("who") != "policyholder":
        return None
    crossed = [d for d in days if deadline["days_left"] <= d]
    return f"{min(crossed)}d" if crossed else None


def key(deadline: dict, kind: str) -> tuple[str, str, str, str]:
    """(case id, deadline id, due date as YYYY-MM-DD, kind): how a sent reminder is recorded."""
    return (deadline["case_id"], deadline["id"], str(deadline["due"]), kind)


def due(deadlines: list[dict], already_sent: set[tuple], days: tuple[int, ...] = REMIND_DAYS) -> list[dict]:
    """The deadlines to remind about now, each with its "kind", in the order given."""
    out = []
    for d in deadlines:
        kind = kind_for(d, days)
        if kind and key(d, kind) not in already_sent:
            out.append({**d, "kind": kind})
    return out
