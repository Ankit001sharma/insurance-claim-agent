"""Deadline reminders by email, from the command line (the same as Cloud Scheduler's daily run).

    python -m scripts.reminders --dry-run                     what would be sent today (sends nothing)
    python -m scripts.reminders --dry-run --today 2026-02-15  ...on a simulated date (dry runs only)
    python -m scripts.reminders --test                        send a test email to REMINDER_TO
    python -m scripts.reminders                               send the reminders due today

Each advisor gets one email about their own cases; REMINDER_TO gets the cases with no active advisor to email.
Settings come from .env: SMTP_USER, SMTP_PASSWORD (a Gmail app password), REMINDER_TO, and optionally
REMINDER_DAYS (30,7,1), APP_URL, SMTP_HOST, SMTP_PORT, MAIL_FROM. See backend/notify/.
"""
import argparse
import sys
from datetime import date

from backend.core.clock import set_today
from backend.notify import mail, reminders


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dry-run", action="store_true", help="show what is due; send nothing, record nothing")
    p.add_argument("--today", type=date.fromisoformat, help="simulated date YYYY-MM-DD (with --dry-run only)")
    p.add_argument("--test", action="store_true", help="send a test email and stop")
    args = p.parse_args()
    if args.today and not args.dry_run:
        p.error("--today needs --dry-run: a reminder sent on a made-up date would count as sent for real")
    if args.today:
        set_today(args.today)
    try:
        if args.test:
            print("Test email sent to " + ", ".join(reminders.send_test(mail.recipients())))
            return 0
        result = reminders.run(dry_run=args.dry_run)
    except (mail.MailError, ValueError) as e:
        print(f"Not sent: {e}", file=sys.stderr)
        return 1
    items = result["reminders"]
    if not items:
        print(f"{result['today']}: no reminders due.")
        return 0
    if result["sent"]:
        print(f"{result['today']}: sent {len(items)} reminder(s) to {', '.join(result['to'])}.")
    else:
        print(f"{result['today']}: {len(items)} reminder(s) due (dry run, nothing sent).")
        for email in result["emails"]:
            subject, body = reminders.compose(email["reminders"], result["today"], reminders.app_url(), email["fallback"])
            print(f"\nTo: {', '.join(email['to']) or 'nobody (REMINDER_TO is not set)'}\nSubject: {subject}\n\n{body}")
        if reminders.problems():
            print("\nNot set up yet: " + " ".join(reminders.problems()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
