"""Sends plain-text email through an SMTP server: Gmail with an app password unless set otherwise.

Settings (.env, or secrets on Cloud Run), read when asked so tests can change them:
    SMTP_USER       the account that sends, e.g. you@gmail.com
    SMTP_PASSWORD   for Gmail an app password (Google Account > Security > App passwords), not your password
    REMINDER_TO     who receives reminders: one address, or several separated by commas
    SMTP_HOST       default smtp.gmail.com
    SMTP_PORT       default 587 (STARTTLS); 465 means TLS from the start
    MAIL_FROM       the From address; default SMTP_USER

The password never appears in errors or logs.
"""
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

TIMEOUT_SECONDS = 30
REQUIRED = ("SMTP_USER", "SMTP_PASSWORD", "REMINDER_TO")


class MailError(Exception):
    """Email could not be sent; the message says why in plain words."""


def recipients() -> list[str]:
    return [a.strip() for a in os.getenv("REMINDER_TO", "").split(",") if a.strip()]


def setup() -> dict:
    """What is set (never the password itself)."""
    return {"host": os.getenv("SMTP_HOST", "").strip() or "smtp.gmail.com",
            "port": os.getenv("SMTP_PORT", "").strip() or "587",
            "user": os.getenv("SMTP_USER", "").strip(),
            "sender": os.getenv("MAIL_FROM", "").strip() or os.getenv("SMTP_USER", "").strip(),
            "to": recipients(),
            "missing": [k for k in REQUIRED if not os.getenv(k, "").strip()]}


def problems() -> list[str]:
    """Why email cannot be sent with these settings (empty list = ready)."""
    s = setup()
    out = [f"{k} is not set." for k in s["missing"]]
    if not s["port"].isdigit():
        out.append(f"SMTP_PORT must be a number (got {s['port']!r}).")
    for address in s["to"] + ([s["sender"]] if s["sender"] else []):
        name, _, domain = address.partition("@")
        if not name or "." not in domain or any(c in address for c in " <>,;\r\n"):
            out.append(f"'{address}' is not an email address.")
    return out


def send(subject: str, body: str) -> list[str]:
    """Send to REMINDER_TO; returns the addresses. Raises MailError."""
    if problems():
        raise MailError("Email is not set up: " + " ".join(problems()))
    s = setup()
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, s["sender"], ", ".join(s["to"])
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid(domain=s["sender"].split("@")[1])
    msg.set_content(body)
    # Google shows app passwords in groups of four ("abcd efgh ijkl mnop"); the spaces are not part of it.
    password = os.getenv("SMTP_PASSWORD", "").replace(" ", "")
    port = int(s["port"])
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(s["host"], port, timeout=TIMEOUT_SECONDS, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(s["host"], port, timeout=TIMEOUT_SECONDS)
        with server:
            if port != 465:
                server.starttls(context=ssl.create_default_context())
            server.login(s["user"], password)
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise MailError(f"{s['host']} did not accept the user name or password for {s['user']}. "
                        "For Gmail, use an app password (2-Step Verification must be on).") from None
    except smtplib.SMTPRecipientsRefused:
        raise MailError(f"{s['host']} refused the address(es) {', '.join(s['to'])}.") from None
    except (smtplib.SMTPException, OSError) as e:
        raise MailError(f"Could not send email through {s['host']}:{port} ({type(e).__name__}).") from None
    return s["to"]
