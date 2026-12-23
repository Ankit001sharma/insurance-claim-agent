"""Email reminders before deadlines: one email a run, listing every reminder due (none: no email).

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


def pending() -> list[dict]:
    """The reminders a run would send now."""
    return rules.due(views.all_deadlines(), store.reminders_sent(), days())


def _date(value: str) -> str:
    d = date.fromisoformat(value)
    return f"{d.day} {d:%b %Y}"


def _days(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'}"


def _one_line(text: str) -> str:
    """The insurer as typed by the user: one short line, so it cannot add lines of its own to the email."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= MAX_INSURER_CHARS else text[:MAX_INSURER_CHARS - 1] + "…"


def compose(items: list[dict], now: date, url: str = "") -> tuple[str, str]:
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
              "You get these emails because your address is in REMINDER_TO where the app runs."]
    return subject, "\n".join(lines)


def run(dry_run: bool = False) -> dict:
    """Send the reminders due now, in one email. Raises mail.MailError, or ValueError for bad settings or a
    simulated date; nothing is recorded as sent then."""
    now = today()
    if problems() and not dry_run:
        raise mail.MailError("Reminders are not set up: " + " ".join(problems()))
    if not dry_run and now != real_today() and not flag("ALLOW_SIMULATED_TODAY"):
        # A reminder sent on a made-up date is recorded as sent for real, and would never go out on the day.
        raise ValueError(f"Today is simulated ({now}); reminders are only sent on the real date. Use --dry-run.")
    items = pending()
    result = {"today": now, "reminders": items, "sent": False, "to": []}
    if dry_run or not items:
        return result
    claimed = store.claim_reminders([{**i, "key": rules.key(i, i["kind"])} for i in items])
    items = [i for i in items if rules.key(i, i["kind"]) in claimed]   # another run may have sent the rest
    if not items:
        return {**result, "reminders": []}
    try:
        to = mail.send(*compose(items, now, app_url()))
    except BaseException:          # whatever went wrong, the email did not go: try again next run
        store.release_reminders(claimed)
        raise
    return {**result, "reminders": items, "sent": True, "to": to}


def send_test() -> list[str]:
    """A test email, to check the settings. Records nothing. Raises mail.MailError."""
    when = ", ".join(_days(d) for d in days())
    return mail.send("Test email from your claim agent",
                     "Email reminders are working.\n\n"
                     f"You will get an email when your own deadline is {when} away, and when any deadline "
                     "passes (yours, the insurer's or the Ombudsman's).\n"
                     + (f"\nThe app: {app_url()}\n" if app_url() else ""))
