"""Escalation deadlines for a rejected claim, worked out by code from the case's dated events.

Path: claim rejected -> written complaint to the insurer -> (optional) IRDAI Bima Bharosa
-> Insurance Ombudsman -> award -> insurer pays.

    from backend.rules.deadlines import assess
    status = assess(events, today=date(2025, 3, 1), claim_amount_inr=85000)

events: list of {"kind": ..., "on": "YYYY-MM-DD", ...details}. Kinds:
    rejection_received          the insurer's rejection letter
    complaint_sent              written representation to the insurer (grievance)
    complaint_received          when the insurer received it (optional; defaults to complaint_sent)
    insurer_reply               outcome: "resolved" | "partly" | "rejected"; ombudsman_details_given: bool;
                                amount_offered_inr (optional: what a partly reply offers)
    bima_bharosa_filed          complaint escalated on IRDAI's Bima Bharosa portal
    ombudsman_filed
    ombudsman_requirements_complete   all documents the Ombudsman asked for were given (optional)
    award_received              outcome: "allowed" | "partly" | "dismissed"
    award_complied              the insurer paid as the award says
    draft_approved              draft: "insurer_complaint" | "ombudsman_complaint" (no effect on deadlines)
    draft_revision_requested    draft, note: what to change (no effect on deadlines)

Every deadline names the rule it comes from. Rules quoted from documents in our index carry a
chunk_id and an exact quote (tests check the quote is really in that chunk); a rule whose document
is not in the index yet says so in "source_note".
"""
from calendar import monthrange
from datetime import date, timedelta

RULES = {
    "insurer_resolve_14_days": {
        "says": "The insurer must resolve a complaint and send its final letter within 14 days.",
        "chunk_id": None, "quote": None,
        "source_note": "IRDAI Master Circular on Protection of Policyholders' Interests, 5 Sep 2024 "
                       "(not yet in the document index)"},
    "ombudsman_after_rejection": {
        "says": "The Ombudsman can be approached once the insurer has rejected the complaint.",
        "chunk_id": "ombudsman-rules-2017:p9:c2", "quote": "had rejected the complaint"},
    "ombudsman_after_one_month_no_reply": {
        "says": "The Ombudsman can be approached if there is no reply within one month of the insurer receiving the complaint.",
        "chunk_id": "ombudsman-rules-2017:p9:c2",
        "quote": "the complainant had not received any reply within a period of one month after the insurer"},
    "ombudsman_if_not_satisfied": {
        "says": "The Ombudsman can be approached if the insurer's reply is not satisfactory.",
        "chunk_id": "ombudsman-rules-2017:p9:c3",
        "quote": "the complainant is not satisfied with the reply given to him by the insurer"},
    "ombudsman_within_one_year": {
        "says": "The Ombudsman complaint must be made within one year of the insurer's rejection or "
                "unsatisfactory reply, or of the end of the one month without a reply.",
        "chunk_id": "ombudsman-rules-2017:p9:c3", "quote": "The complaint is made within one year"},
    "ombudsman_one_year_no_reply_start": {
        "says": "With no reply, the year starts one month after the complaint was SENT.",
        "chunk_id": "ombudsman-rules-2017:p9:c4",
        "quote": "after expiry of a period of one month from the date of sending the written representation to the insurer"},
    "ombudsman_delay_condonable": {
        "says": "The Ombudsman may condone a late complaint.",
        "chunk_id": "ombudsman-rules-2017:p9:c4", "quote": "The Ombudsman shall be empowered to condone the delay"},
    "ombudsman_not_if_in_court": {
        "says": "No Ombudsman complaint on a matter pending before, or decided by, a court, consumer forum or arbitrator.",
        "chunk_id": "ombudsman-rules-2017:p9:c4",
        "quote": "No complaint before the Insurance Ombudsman shall be maintainable on the same subject matter"},
    "ombudsman_cap_50_lakh": {
        "says": "The Ombudsman cannot award more than Rs 50 lakh.",
        "chunk_id": "ombudsman-rules-2017:p11:c1", "quote": "not award compensation exceeding rupees"},
    "ombudsman_award_3_months": {
        "says": "The Ombudsman must pass an award within three months of receiving all requirements.",
        "chunk_id": "ombudsman-rules-2017:p11:c1",
        "quote": "pass an award within a period of three months of the receipt of all requirements from the complainant"},
    "insurer_comply_30_days": {
        "says": "The insurer must comply with the award within 30 days of receiving it.",
        "chunk_id": "ombudsman-rules-2017:p11:c1", "quote": "shall comply with the award within thirty days of the receipt of the award"},
    "award_penalty_5000_per_day": {
        "says": "If the insurer does not honour the award, it pays Rs 5,000 a day to the complainant.",
        "chunk_id": "irdai-mc-health-2024:p24:c4", "quote": "a penalty of Rs. 5000/- per day shall be payable to the complainant"},
    "reply_must_name_ombudsman": {
        "says": "The insurer's reply to a complaint must give the contact details of the Ombudsman.",
        "chunk_id": "irdai-mc-health-2024:p24:c3",
        "quote": "The response letter of the Insurer in any grievance shall include the contact details of concerned insurance ombudsmen"},
    "bima_bharosa_optional": {
        "says": "A complaint can also be escalated on IRDAI's Bima Bharosa portal; it is not required before the Ombudsman.",
        "chunk_id": None, "quote": None,
        "source_note": "IRDAI Bima Bharosa portal (bimabharosa.irdai.in); not in the document index"},
}

OMBUDSMAN_CAP_INR = 50_00_000
PENALTY_PER_DAY_INR = 5000
WARN_DAYS = 30            # warn when a deadline is this close


def add_months(d: date, months: int) -> date:
    """Same day of the month, `months` later; clamped to the month's last day (31 Jan + 1 month = 28/29 Feb)."""
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(d.day, monthrange(y, m)[1]))


def _d(value) -> date | None:
    return date.fromisoformat(value) if isinstance(value, str) else value


def _deadline(key, what, who, due, done_on, today, rule, note=None) -> dict:
    if done_on:
        status = "met" if done_on <= due else "missed"
    elif today > due:
        status = "overdue"
    else:
        status = "open"
    out = {"id": key, "what": what, "who": who, "due": due.isoformat(), "status": status, "rule": rule}
    if status == "open":
        out["days_left"] = (due - today).days
    if status in ("overdue", "missed"):
        out["days_late"] = ((done_on or today) - due).days
    if note:
        out["note"] = note
    return out


def as_of(deadline: dict, today: date) -> dict:
    """A deadline from an earlier assessment, with status and days counted again from today.
    (Met and missed deadlines do not change.)"""
    if deadline.get("status") not in ("open", "overdue"):
        return deadline
    due = _d(deadline["due"])
    out = {k: v for k, v in deadline.items() if k not in ("days_left", "days_late")}
    if today > due:
        out.update(status="overdue", days_late=(today - due).days)
    else:
        out.update(status="open", days_left=(due - today).days)
    return out


def assess(events: list[dict], today: date, claim_amount_inr: float | None = None) -> dict:
    """Where the case stands: stage, deadlines (with status), what can be done next, warnings."""
    first = {}
    for e in sorted(events, key=lambda e: e["on"]):
        first.setdefault(e["kind"], {**e, "on": _d(e["on"])})
    on = {k: v["on"] for k, v in first.items()}
    deadlines, actions, warnings, assumptions = [], [], [], []

    sent, reply = on.get("complaint_sent"), first.get("insurer_reply")
    received = on.get("complaint_received") or sent
    if sent and "complaint_received" not in on:
        assumptions.append("Date the insurer received the complaint is not known; using the date it was sent.")

    # --- complaint to the insurer ---
    if not sent:
        actions.append({"action": "send_complaint_to_insurer",
                        "why": "The Ombudsman needs a written complaint to the insurer first.",
                        "rule": "ombudsman_after_rejection"})
    else:
        deadlines.append(_deadline("insurer_reply", "Insurer resolves the complaint", "insurer",
                                   received + timedelta(days=14), reply and reply["on"], today,
                                   "insurer_resolve_14_days"))
        if reply and reply.get("ombudsman_details_given") is False and not on.get("ombudsman_filed"):
            warnings.append({"warning": "The insurer's reply does not give the Ombudsman's contact details.",
                             "rule": "reply_must_name_ombudsman"})
        if reply and reply.get("outcome") == "partly" and not on.get("ombudsman_filed"):
            actions.append({"action": "accept_offer", "rule": None,
                            "why": "Accept what the insurer offered and close the case (record 'closed_by_user')."})

    offered = (reply or {}).get("amount_offered_inr")
    amounts = {"claimed_inr": claim_amount_inr, "offered_inr": offered,
               "shortfall_inr": (round(claim_amount_inr - offered, 2)
                                 if claim_amount_inr is not None and offered is not None else None)}

    # --- when the Ombudsman becomes available, and the one-year limit ---
    eligible_from, limit_start, eligible_rule = None, None, None
    if reply and reply.get("outcome") in ("rejected", "partly"):
        eligible_from = limit_start = reply["on"]
        eligible_rule = "ombudsman_after_rejection" if reply["outcome"] == "rejected" else "ombudsman_if_not_satisfied"
    elif sent and not reply:
        eligible_from = add_months(received, 1)
        limit_start = add_months(sent, 1)
        eligible_rule = "ombudsman_after_one_month_no_reply"
    resolved = bool(reply and reply.get("outcome") == "resolved")

    if eligible_from and not resolved:
        filed = on.get("ombudsman_filed")
        limit = add_months(limit_start, 12)
        deadlines.append(_deadline("ombudsman_filing", "Last day to complain to the Ombudsman", "policyholder",
                                   limit, filed, today, "ombudsman_within_one_year",
                                   note="the year runs from one month after the complaint was sent"
                                   if eligible_rule == "ombudsman_after_one_month_no_reply" else None))
        if filed and filed > limit:
            warnings.append({"warning": "Filed after the one-year limit; ask the Ombudsman to condone the delay.",
                             "rule": "ombudsman_delay_condonable"})
        if not filed:
            if today >= eligible_from:
                actions.append({"action": "file_with_ombudsman", "rule": eligible_rule,
                                "why": f"Allowed since {eligible_from.isoformat()}; last day {limit.isoformat()}."})
                if (limit - today).days <= WARN_DAYS:
                    warnings.append({"warning": f"Ombudsman deadline in {(limit - today).days} day(s).",
                                     "rule": "ombudsman_within_one_year"})
            else:
                actions.append({"action": "wait_for_insurer", "rule": eligible_rule,
                                "why": f"Ombudsman possible from {eligible_from.isoformat()} if no reply."})
            if "bima_bharosa_filed" not in on and sent and (reply or today > received + timedelta(days=14)):
                actions.append({"action": "escalate_on_bima_bharosa", "rule": "bima_bharosa_optional",
                                "why": "Optional escalation to IRDAI; can run alongside the Ombudsman route."})
        warnings.append({"warning": "The Ombudsman cannot hear the case if the same matter is before a court, "
                                    "consumer commission or arbitrator.", "rule": "ombudsman_not_if_in_court"})
    if claim_amount_inr and claim_amount_inr > OMBUDSMAN_CAP_INR:
        warnings.append({"warning": "The claim is above the Ombudsman's Rs 50 lakh limit.",
                         "rule": "ombudsman_cap_50_lakh"})

    # --- at the Ombudsman ---
    if on.get("ombudsman_filed"):
        start = on.get("ombudsman_requirements_complete") or on["ombudsman_filed"]
        if "ombudsman_requirements_complete" not in on:
            assumptions.append("Date the Ombudsman had all requirements is not known; using the filing date.")
        deadlines.append(_deadline("ombudsman_award", "Ombudsman passes the award", "ombudsman",
                                   add_months(start, 3), on.get("award_received"), today, "ombudsman_award_3_months"))

    # --- after the award ---
    award = first.get("award_received")
    penalty = 0
    if award and award.get("outcome") in ("allowed", "partly"):
        due = award["on"] + timedelta(days=30)
        assumptions.append("Insurer assumed to receive the award the day the policyholder did.")
        dl = _deadline("award_compliance", "Insurer pays as the award says", "insurer", due,
                       on.get("award_complied"), today, "insurer_comply_30_days")
        deadlines.append(dl)
        if dl["status"] in ("overdue", "missed"):
            penalty = dl["days_late"] * PENALTY_PER_DAY_INR
            warnings.append({"warning": f"Insurer is {dl['days_late']} day(s) late: penalty so far Rs {penalty:,}.",
                             "rule": "award_penalty_5000_per_day"})

    stage = ("closed_paid" if on.get("award_complied") or resolved else
             "closed_award_dismissed" if award and award.get("outcome") == "dismissed" else
             "award_passed" if award else
             "at_ombudsman" if on.get("ombudsman_filed") else
             "insurer_replied" if reply else
             "complaint_with_insurer" if sent else
             "rejected" if "rejection_received" in on else "new")
    return {"today": today.isoformat(), "stage": stage, "deadlines": deadlines, "actions": actions,
            "warnings": warnings, "penalty_due_inr": penalty, "assumptions": assumptions, "amounts": amounts}


# ---------- checking events before they are recorded ----------
EVENT_KINDS = {
    "rejection_received": {}, "complaint_sent": {}, "complaint_received": {"needs": "complaint_sent"},
    "insurer_reply": {"needs": "complaint_sent", "outcomes": ("resolved", "partly", "rejected")},
    "bima_bharosa_filed": {"needs": "complaint_sent"},
    "ombudsman_filed": {"needs": "complaint_sent"},
    "ombudsman_requirements_complete": {"needs": "ombudsman_filed"},
    "award_received": {"needs": "ombudsman_filed", "outcomes": ("allowed", "partly", "dismissed")},
    "award_complied": {"needs": "award_received"},
    "decided_to_contest": {},      # the policyholder goes ahead although the assessment advised against
    "closed_by_user": {},
    "draft_approved": {"draft": True},                         # a human approved a drafted letter
    "draft_revision_requested": {"draft": True, "note": True}, # ...or asked for changes
}
DRAFT_KINDS = ("insurer_complaint", "ombudsman_complaint")
REPEATABLE = ("decided_to_contest", "draft_approved", "draft_revision_requested")


def validate_event(event: dict, events: list[dict], today: date) -> list[str]:
    """Problems that stop an event being recorded (empty list = fine)."""
    kind, problems = event.get("kind"), []
    if kind not in EVENT_KINDS:
        return [f"Unknown event '{kind}'. Use one of: {', '.join(EVENT_KINDS)}."]
    try:
        on = _d(event.get("on"))
    except (TypeError, ValueError):
        return [f"Date '{event.get('on')}' is not a date (use YYYY-MM-DD)."]
    if on is None:
        return ["The event needs a date (YYYY-MM-DD)."]
    if on > today:
        problems.append(f"{on} is in the future (today is {today}).")
    done = {e["kind"]: _d(e["on"]) for e in events}
    rule = EVENT_KINDS[kind]
    if kind in done and kind not in REPEATABLE:
        problems.append(f"'{kind}' is already recorded (on {done[kind]}).")
    if rule.get("draft") and event.get("draft") not in DRAFT_KINDS:
        problems.append(f"'{kind}' needs the draft it is about: {', '.join(DRAFT_KINDS)}.")
    if rule.get("note") and not str(event.get("note") or "").strip():
        problems.append(f"'{kind}' needs a note saying what to change.")
    if rule.get("needs") and rule["needs"] not in done:
        problems.append(f"'{kind}' needs '{rule['needs']}' to be recorded first.")
    elif rule.get("needs") and on < done[rule["needs"]]:
        problems.append(f"'{kind}' on {on} is before '{rule['needs']}' on {done[rule['needs']]}.")
    if "rejection_received" in done and on < done["rejection_received"]:
        problems.append(f"{on} is before the rejection ({done['rejection_received']}).")
    if kind == "rejection_received":            # recorded late: it must still come before everything else
        earlier = sorted((d, k) for k, d in done.items() if d < on)
        if earlier:
            problems.append(f"The rejection on {on} is after '{earlier[0][1]}' on {earlier[0][0]}: "
                            "the rejection comes first.")
    if rule.get("outcomes") and event.get("outcome") not in rule["outcomes"]:
        problems.append(f"'{kind}' needs an outcome: {', '.join(rule['outcomes'])}.")
    offered = event.get("amount_offered_inr")
    if offered is not None and (isinstance(offered, bool) or not isinstance(offered, (int, float)) or offered < 0):
        problems.append(f"Amount offered '{offered}' must be a number of rupees, 0 or more.")
    return problems
