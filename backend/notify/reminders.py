"""Email reminders before deadlines: each run sends each advisor one email, listing the reminders due on their
own cases (none: no email). Cases with nobody to email (no owner, or a disabled account) go to REMINDER_TO.

Cloud Scheduler calls POST /api/reminders/run once a day (docs/DEPLOY.md); `python -m scripts.reminders`
does the same by hand. Which reminders are due is decided by backend/rules/reminders.py; this file
gathers the deadlines, records what was sent (store.reminders) and sends the email (notify/mail.py).

Settings: REMINDER_DAYS (default 30,7,1), APP_URL (for links to each case, e.g. https://....run.app),
REMINDER_TOKEN (the secret the scheduler sends), and the email settings in notify/mail.py.

The email says only the case number, insurer, deadline and date: no diagnosis or other health details,
since email passes through other servers.
"""
import os
from datetime import date

from backend import store
from backend.api import views
from backend.core.clock import real_today, today
from backend.core.config import flag
from backend.notify import mail
from backend.rules import reminders as rules

MIN_TOKEN_LENGTH = 32
MAX_INSURER_CHARS = 80


def days() -> tuple[int, ...]:
    """REMINDER_DAYS; raises ValueError when it is not a list of days (problems() says so in words)."""
    return rules.parse_days(os.getenv("REMINDER_DAYS"))


def app_url() -> str:
    return os.getenv("APP_URL", "").strip().rstrip("/")


def token() -> str:
    return os.getenv("REMINDER_TOKEN", "").strip()


def scheduler_ready() -> bool:
    return len(token()) >= MIN_TOKEN_LENGTH


def problems() -> list[str]:
    """Why reminders cannot be sent with these settings (empty list = ready)."""
    out = mail.problems()
    try:
        days()
    except ValueError as e:
        out.append(str(e))
    url = app_url()
    if url and not url.startswith(("https://", "http://")):
        out.append(f"APP_URL must start with https:// (got {url!r}).")
    return out


def pending(advisor_id) -> list[dict]:
    """The reminders a run would send now, for the cases this advisor may see."""
    return rules.due(views.all_deadlines(advisor_id), store.reminders_sent(advisor_id), days())


def addresses_for(advisor: dict | None) -> list[str]:
    """Where an advisor's reminders go: their own address, or REMINDER_TO if they cannot get them."""
    return [advisor["email"]] if advisor and advisor["active"] and advisor["email"] else mail.recipients()


def emails(items: list[dict]) -> list[dict]:
    """[{"to": [address], "reminders": [...], "fallback": bool}], one per advisor, in the order given."""
    advisors = {a["id"]: a for a in store.list_advisors()}
    out: dict[tuple, dict] = {}
    for i in items:
        owner = advisors.get(i.get("owner_advisor_id"))
        fallback = not (owner and owner["active"])
        to = addresses_for(owner)
        out.setdefault((fallback, *to), {"to": to, "reminders": [], "fallback": fallback})["reminders"].append(i)
    return list(out.values())


def _date(value: str) -> str:
    d = date.fromisoformat(value)
    return f"{d.day} {d:%b %Y}"


def _days(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'}"


def _one_line(text: str) -> str:
    """The insurer as typed by the user: one short line, so it cannot add lines of its own to the email."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= MAX_INSURER_CHARS else text[:MAX_INSURER_CHARS - 1] + "…"


def compose(items: list[dict], now: date, url: str = "", fallback: bool = False) -> tuple[str, str]:
    """(subject, plain-text body) for these reminders."""
    soon = sum(1 for i in items if i["kind"] != rules.OVERDUE)
    passed = len(items) - soon
    parts = ([f"{soon} coming up"] if soon else []) + ([f"{passed} passed"] if passed else [])
    subject = f"Claim deadlines: {', '.join(parts)}"
    lines = [f"Deadlines on your claim cases, as of {_date(now.isoformat())}.", ""]
    by_case: dict[str, list[dict]] = {}
    for i in items:
        by_case.setdefault(i["case_id"], []).append(i)
    for case_id, case_items in by_case.items():
        insurer = _one_line(case_items[0].get("insurer"))
        lines.append(f"{case_id}" + (f" ({insurer})" if insurer else ""))
        for i in case_items:
            if i["kind"] == rules.OVERDUE:
                lines.append(f"  {i['what']}: was due {_date(i['due'])}, {_days(i['days_late'])} ago.")
                meaning = rules.WHEN_PASSED.get(i["id"])
                if meaning:
                    lines.append(f"  {meaning[0]}")
            else:
                left = "due today" if i["days_left"] == 0 else f"{_days(i['days_left'])} left"
                lines.append(f"  {i['what']}: {_date(i['due'])}, {left}.")
        lines.append(f"  Open the case: {url}/cases/{case_id}" if url else f"  Open case {case_id} in the app.")
        lines.append("")
    lines += ["Nothing is ever sent for you: open the case to record what happened or to approve a letter.",
              "You get this email because " + ("your address is in REMINDER_TO where the app runs, and these "
                                               "cases have no active advisor to email." if fallback else
                                               "these are your cases.")]
    return subject, "\n".join(lines)


def run(dry_run: bool = False) -> dict:
    """Send the reminders due now, one email per advisor. Raises mail.MailError, or ValueError for bad settings
    or a simulated date. A reminder that could not be sent is not recorded, so the next run tries it again; the
    ones already sent are not repeated."""
    now = today()
    if problems() and not dry_run:
        raise mail.MailError("Reminders are not set up: " + " ".join(problems()))
    if not dry_run and now != real_today() and not flag("ALLOW_SIMULATED_TODAY"):
        # A reminder sent on a made-up date is recorded as sent for real, and would never go out on the day.
        raise ValueError(f"Today is simulated ({now}); reminders are only sent on the real date. Use --dry-run.")
    items = pending(store.SYSTEM)
    result = {"today": now, "reminders": items, "sent": False, "to": [], "emails": emails(items)}
    if dry_run or not items:
        return result
    sent, to, failed = [], [], []
    for email in result["emails"]:
        if not email["to"]:
            cases = ", ".join(sorted({i["case_id"] for i in email["reminders"]}))
            failed.append(f"Nobody to email about {cases}: set REMINDER_TO.")
            continue
        try:
            sent += _send_one(email, now)
            to += email["to"]
        except mail.AddressRefused as e:          # the others can still get theirs
            failed.append(str(e))
    if failed:
        raise mail.MailError(" ".join(failed) + (f" The other {len(sent)} reminder(s) were sent." if sent else ""))
    return {**result, "reminders": sent, "sent": bool(sent), "to": list(dict.fromkeys(to)) if sent else []}


def _send_one(email: dict, now: date) -> list[dict]:
    """One advisor's email. Returns the reminders in it: none if another run has just sent them."""
    claimed = store.claim_reminders(store.SYSTEM, [{**i, "key": rules.key(i, i["kind"])} for i in email["reminders"]])
    items = [i for i in email["reminders"] if rules.key(i, i["kind"]) in claimed]
    if not items:
        return []
    try:
        mail.send(*compose(items, now, app_url(), email["fallback"]), email["to"])
    except BaseException:          # whatever went wrong, the email did not go: try again next run
        store.release_reminders(store.SYSTEM, claimed)
        raise
    return items


def send_test(to: list[str]) -> list[str]:
    """A test email to these addresses, to check the settings. Records nothing. Raises mail.MailError."""
    when = ", ".join(_days(d) for d in days())
    return mail.send("Test email from your claim agent",
                     "Email reminders are working.\n\n"
                     f"You will get an email when your own deadline is {when} away, and when any deadline "
                     "passes (yours, the insurer's or the Ombudsman's).\n"
                     + (f"\nThe app: {app_url()}\n" if app_url() else ""), to)
