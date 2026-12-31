"""Email reminders before deadlines (backend/notify/reminders.py).

POST /api/reminders/run is for Cloud Scheduler, once a day: it needs no sign-in, but the X-Reminder-Token
header must equal REMINDER_TOKEN (docs/DEPLOY.md). The other two are for the signed-in advisor: their own
cases, and their own address.
"""
import hmac
import logging
import threading
import time

from fastapi import APIRouter, Header, HTTPException

from backend import store
from backend.api import auth
from backend.api.schemas import EmailSent, ReminderRun, ReminderSetup
from backend.notify import mail, reminders

router = APIRouter(prefix="/api/reminders", tags=["reminders"])
log = logging.getLogger(__name__)
TEST_EMAIL_EVERY_SECONDS = 30   # nobody should be able to hammer Gmail (it locks accounts)
_last_test = [0.0]
_test_lock = threading.Lock()


def _problems_for(advisor: dict) -> list[str]:
    """What stops this advisor from getting reminders. Only the local user has no address of their own."""
    return reminders.problems() + ([] if reminders.addresses_for(advisor) else ["REMINDER_TO is not set."])


def _refuse(found: list[str]) -> None:
    if found:
        raise HTTPException(503, "Reminders are not set up: " + " ".join(found))


@router.post("/run", response_model=ReminderRun, responses={401: {}, 502: {}, 503: {}})
def run(x_reminder_token: str = Header("", max_length=200)) -> dict:
    """Send the reminders due today, one email to each advisor (none due: no email). Each reminder is sent once."""
    if not reminders.scheduler_ready():
        raise HTTPException(503, f"Reminders are off: REMINDER_TOKEN must be set to at least "
                                 f"{reminders.MIN_TOKEN_LENGTH} random characters.")
    if not hmac.compare_digest(x_reminder_token.encode(), reminders.token().encode()):
        raise HTTPException(401, "Wrong or missing X-Reminder-Token.")
    _refuse(reminders.problems())
    try:
        return reminders.run()
    except (mail.MailError, ValueError) as e:
        log.warning("Reminder run failed: %s", e)        # shows in Cloud Run's logs (no password in it)
        raise HTTPException(502 if isinstance(e, mail.MailError) else 409, str(e)) from None


@router.get("", response_model=ReminderSetup)
def setup(advisor: auth.CurrentAdvisor) -> dict:
    """How reminders are set up and, for this advisor's cases (an admin: every case), what the next run would
    send and the last ones sent. `to` is where this advisor's own reminders go."""
    s = mail.setup()
    try:
        days = list(reminders.days())
        due_now = reminders.pending(advisor["id"])
    except ValueError:          # bad REMINDER_DAYS: listed in problems
        days, due_now = [], []
    found = _problems_for(advisor)
    return {"email_ready": not found, "problems": found, "to": reminders.addresses_for(advisor), "sender": s["sender"],
            "host": s["host"], "days": days, "app_url": reminders.app_url(),
            "scheduler_ready": reminders.scheduler_ready(), "due_now": due_now, "recent": store.recent_reminders(advisor["id"])}


@router.post("/test", response_model=EmailSent, responses={429: {}, 502: {}, 503: {}})
def send_test_email(advisor: auth.CurrentAdvisor) -> dict:
    """Send a test email to where this advisor's reminders go. Records nothing. At most one every 30 seconds."""
    _refuse(_problems_for(advisor))
    with _test_lock:
        wait = _last_test[0] + TEST_EMAIL_EVERY_SECONDS - time.monotonic()
        if wait > 0:
            raise HTTPException(429, f"A test email was just sent. Try again in {int(wait) + 1} seconds.")
        _last_test[0] = time.monotonic()
    try:
        return {"to": reminders.send_test(reminders.addresses_for(advisor))}
    except mail.MailError as e:
        log.warning("Test email failed: %s", e)
        raise HTTPException(502, str(e)) from None
