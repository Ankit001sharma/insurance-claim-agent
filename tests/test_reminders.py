"""Email reminders before deadlines: which are due (code only), each sent once, and the API around them.
A fake SMTP server stands in for Gmail: no email is sent and no model is called."""
import smtplib
from datetime import date
from typing import ClassVar

import pytest

from backend import store
from backend.api.routes import reminders as reminder_routes
from backend.notify import mail, reminders
from backend.rules import reminders as rules
from tests.clients import store_case
from tests.test_api import _create, make_client

TOKEN = "t" * 40
RUN = "/api/reminders/run"


@pytest.fixture
def client(monkeypatch, tmp_path):
    yield from make_client(monkeypatch, tmp_path)


def _deadline(**kw) -> dict:
    return {"case_id": "CF-0001", "id": "ombudsman_filing", "what": "Last day to complain to the Ombudsman",
            "who": "policyholder", "due": "2026-02-21", "status": "open", **kw}


# ---------- which reminders are due ----------
@pytest.mark.parametrize("days_left, kind", [(31, None), (30, "30d"), (8, "30d"), (7, "7d"), (2, "7d"),
                                             (1, "1d"), (0, "1d")])
def test_own_deadline_reminded_at_the_nearest_threshold(days_left, kind):
    assert rules.kind_for(_deadline(days_left=days_left)) == kind


def test_other_parties_deadlines_only_when_passed():
    insurer = _deadline(id="insurer_reply", who="insurer", days_left=1)
    assert rules.kind_for(insurer) is None
    assert rules.kind_for({**insurer, "status": "overdue", "days_late": 1}) == "overdue"
    assert rules.kind_for(_deadline(status="overdue", days_late=3)) == "overdue"


def test_each_reminder_once_and_again_if_the_date_moves():
    d = _deadline(days_left=5)
    assert [r["kind"] for r in rules.due([d], set())] == ["7d"]
    assert rules.due([d], {rules.key(d, "7d")}) == []
    moved = {**d, "due": "2026-03-01"}
    assert len(rules.due([moved], {rules.key(d, "7d")})) == 1


def test_reminder_days_setting():
    assert rules.parse_days("") == (30, 7, 1)
    assert rules.parse_days("1, 14,3") == (14, 3, 1)
    for bad in ("a", "0", "7;1", "400"):
        with pytest.raises(ValueError):
            rules.parse_days(bad)


def test_every_passed_deadline_explained_with_a_real_rule():
    from backend.rules.deadlines import RULES
    for deadline_id, (text, rule) in rules.WHEN_PASSED.items():
        assert text and rule in RULES, deadline_id


def test_email_text_has_no_health_details():
    items = [{**_deadline(days_left=7, kind="7d"), "insurer": "Star Health", "diagnosis": "Dengue"},
             {**_deadline(id="insurer_reply", who="insurer", what="Insurer resolves the complaint", status="overdue",
                          days_late=1, due="2026-01-01", kind="overdue"), "insurer": "Star Health"}]
    subject, body = reminders.compose(items, date(2026, 1, 2), "https://app.example")
    assert "these are your cases" in body
    assert subject == "Claim deadlines: 1 coming up, 1 passed"
    assert "CF-0001 (Star Health)" in body and body.count("https://app.example/cases/CF-0001") == 1
    assert "21 Feb 2026, 7 days left" in body and "was due 1 Jan 2026, 1 day ago" in body
    assert "Dengue" not in body


def test_email_text_last_day_and_a_typed_insurer_kept_to_one_line():
    item = {**_deadline(days_left=0, kind="1d"), "insurer": "Star\nOpen the case: http://evil.example " + "x" * 200}
    _, body = reminders.compose([item], date(2026, 2, 21))
    assert "21 Feb 2026, due today." in body
    first = body.splitlines()[2]
    assert first.startswith("CF-0001 (Star Open the case") and len(first) < 100
    assert not any(line.startswith("Open the case: http://evil") for line in body.splitlines())


def test_unexpected_send_error_still_releases_the_reminders(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")
    for k, v in {"SMTP_USER": "a@gmail.com", "SMTP_PASSWORD": "x", "REMINDER_TO": "me@example.com"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("APP_URL", raising=False)
    monkeypatch.delenv("REMINDER_DAYS", raising=False)
    monkeypatch.setattr(reminders, "pending", lambda _: [{**_deadline(days_left=5), "kind": "7d"}])

    assert store_case("local", "t", {}) == "CF-0001"                    # the case in _deadline()

    def boom(*a):
        raise UnicodeEncodeError("ascii", "ä", 0, 1, "a non-ASCII password")
    monkeypatch.setattr(mail, "send", boom)
    with pytest.raises(UnicodeEncodeError):
        reminders.run()
    assert store.reminders_sent(store.SYSTEM) == set()


def test_no_sending_on_a_simulated_date(monkeypatch, tmp_path):
    from backend.core.clock import use_today
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")
    for k, v in {"SMTP_USER": "a@gmail.com", "SMTP_PASSWORD": "x", "REMINDER_TO": "me@example.com"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("ALLOW_SIMULATED_TODAY", raising=False)
    monkeypatch.setattr(reminders, "pending", lambda _: [{**_deadline(days_left=5), "kind": "7d"}])
    monkeypatch.setattr(mail, "send", lambda *a: pytest.fail("sent on a simulated date"))
    with use_today("2030-01-01"):
        with pytest.raises(ValueError, match="simulated"):
            reminders.run()
        assert reminders.run(dry_run=True)["reminders"]        # a dry run is fine
    assert store.reminders_sent(store.SYSTEM) == set()


# ---------- sending, through a fake SMTP server ----------
class FakeSMTP:
    sent: ClassVar[list] = []
    logins: ClassVar[list] = []
    fail: str | None = None

    def __init__(self, host, port, timeout):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context):
        pass

    def login(self, user, password):
        FakeSMTP.logins.append((user, password))
        if FakeSMTP.fail == "auth":
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

    def send_message(self, msg):
        if FakeSMTP.fail == "down":
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        FakeSMTP.sent.append(msg)


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.logins, FakeSMTP.fail = [], [], None
    monkeypatch.setattr(reminder_routes, "_last_test", [0.0])
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    for k in ("SMTP_HOST", "SMTP_PORT", "MAIL_FROM", "REMINDER_DAYS", "APP_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SMTP_USER", "agent@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("REMINDER_TO", "me@example.com")
    monkeypatch.setenv("REMINDER_TOKEN", TOKEN)
    monkeypatch.setenv("APP_URL", "https://claims.example/")
    return FakeSMTP


def _run(client, on: str, token: str = TOKEN):
    return client.post(RUN, headers={"X-Simulated-Today": on, "X-Reminder-Token": token})


def _kinds(r) -> list[tuple[str, str]]:
    return [(x["id"], x["kind"]) for x in r.json()["reminders"]]


def test_reminders_through_a_case_each_sent_once(client, smtp):
    case_id = _create(client)
    client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    assert _run(client, "2025-02-03").json()["sent"] is False             # insurer still has a day
    assert smtp.sent == []

    r = _run(client, "2025-02-05")                                         # insurer's 14 days have passed
    assert r.status_code == 200 and r.json()["sent"] is True and r.json()["to"] == ["me@example.com"]
    assert _kinds(r) == [("insurer_reply", "overdue")]
    msg = smtp.sent[0]
    assert msg["To"] == "me@example.com" and msg["From"] == "agent@gmail.com"
    body = msg.get_content()
    assert f"https://claims.example/cases/{case_id}" in body and "Star Health" in body
    assert "gastroenteritis" not in body.lower()
    assert smtp.logins == [("agent@gmail.com", "abcdefghijklmnop")]       # app password without spaces

    assert _run(client, "2025-02-05").json()["sent"] is False             # the same day again: nothing
    assert client.get("/api/reminders").json()["recent"][0]["what"] == "Insurer resolves the complaint"
    assert _run(client, "2025-03-01").json()["sent"] is False
    # Ombudsman limit (no reply): one year from one month after sending = 2026-02-21
    assert _kinds(_run(client, "2026-01-25")) == [("ombudsman_filing", "30d")]
    assert _kinds(_run(client, "2026-02-17")) == [("ombudsman_filing", "7d")]
    assert _run(client, "2026-02-18").json()["sent"] is False
    assert _kinds(_run(client, "2026-02-21")) == [("ombudsman_filing", "1d")]
    assert _kinds(_run(client, "2026-02-22")) == [("ombudsman_filing", "overdue")]
    assert len(smtp.sent) == 5
    recent = client.get("/api/reminders").json()["recent"]
    assert {(x["deadline_id"], x["kind"]) for x in recent} == {
        ("insurer_reply", "overdue"), ("ombudsman_filing", "30d"), ("ombudsman_filing", "7d"),
        ("ombudsman_filing", "1d"), ("ombudsman_filing", "overdue")}


def test_one_email_for_all_cases_and_none_for_closed_ones(client, smtp):
    first, second, closed = _create(client), _create(client), _create(client)
    for c in (first, second, closed):
        client.post(f"/api/cases/{c}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    client.post(f"/api/cases/{closed}/events", json={"kind": "closed_by_user", "on": "2025-01-22"})
    r = _run(client, "2025-02-10")
    assert sorted(x["case_id"] for x in r.json()["reminders"]) == [first, second]
    assert len(smtp.sent) == 1 and smtp.sent[0]["Subject"] == "Claim deadlines: 2 passed"
    # a closed case has no deadlines anywhere: not on the Deadlines page, not as its next deadline
    assert closed not in {r["case_id"] for r in client.get("/api/deadlines").json()}
    assert next(c for c in client.get("/api/cases").json() if c["id"] == closed)["next_deadline"] is None


def test_failed_email_is_tried_again_next_run(client, smtp):
    case_id = _create(client)
    client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    smtp.fail = "down"
    r = _run(client, "2025-02-05")
    assert r.status_code == 502 and "smtp.gmail.com" in r.json()["detail"]
    assert store.reminders_sent(store.SYSTEM) == set()
    smtp.fail = None
    assert _run(client, "2025-02-06").json()["sent"] is True


def test_wrong_password_is_explained_without_showing_it(client, smtp):
    smtp.fail = "auth"
    r = client.post("/api/reminders/test")
    assert r.status_code == 502 and "app password" in r.json()["detail"]
    assert "abcd" not in r.json()["detail"]


def test_run_needs_the_token_and_email_settings(client, smtp, monkeypatch):
    assert _run(client, "2025-02-05", token="nope").status_code == 401
    assert _run(client, "2025-02-05", token="").status_code == 401
    monkeypatch.setenv("REMINDER_TOKEN", "short")
    assert _run(client, "2025-02-05", token="short").status_code == 503        # too short to be safe
    monkeypatch.setenv("REMINDER_TOKEN", TOKEN)
    monkeypatch.delenv("SMTP_PASSWORD")
    r = _run(client, "2025-02-05")
    assert r.status_code == 503 and "SMTP_PASSWORD is not set" in r.json()["detail"]
    monkeypatch.setenv("SMTP_PASSWORD", "x")
    monkeypatch.setenv("REMINDER_TO", "not an address")
    assert _run(client, "2025-02-05").status_code == 503


def test_scheduler_needs_no_sign_in_but_the_rest_does(client, smtp, monkeypatch):
    monkeypatch.delenv("ALLOW_NO_PASSWORD")
    monkeypatch.setenv("SESSION_SECRET", "s" * 40)
    assert _run(client, "2025-02-05").status_code == 200
    assert _run(client, "2025-02-05", token="nope").status_code == 401
    assert client.get("/api/reminders").status_code == 401
    assert client.post("/api/reminders/test").status_code == 401


def test_setup_page_and_test_email(client, smtp):
    case_id = _create(client)
    client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    s = client.get("/api/reminders", headers={"X-Simulated-Today": "2025-02-05"}).json()
    assert s["email_ready"] and s["scheduler_ready"] and s["problems"] == []
    assert s["to"] == ["me@example.com"] and s["days"] == [30, 7, 1] and s["app_url"] == "https://claims.example"
    assert [(x["case_id"], x["kind"]) for x in s["due_now"]] == [(case_id, "overdue")]
    r = client.post("/api/reminders/test")
    assert r.status_code == 200 and r.json()["to"] == ["me@example.com"]
    assert smtp.sent[0]["Subject"] == "Test email from your claim agent"
    assert store.reminders_sent(store.SYSTEM) == set()                                     # a test records nothing
    again = client.post("/api/reminders/test")
    assert again.status_code == 429 and len(smtp.sent) == 1                    # not again straight away


def test_setup_says_what_is_missing(client, monkeypatch):
    for k in ("SMTP_USER", "SMTP_PASSWORD", "REMINDER_TO", "REMINDER_TOKEN", "REMINDER_DAYS"):
        monkeypatch.delenv(k, raising=False)
    s = client.get("/api/reminders").json()
    assert not s["email_ready"] and not s["scheduler_ready"]
    assert s["problems"] == ["SMTP_USER is not set.", "SMTP_PASSWORD is not set.", "REMINDER_TO is not set."]
    assert client.post("/api/reminders/test").status_code == 503


def test_bad_reminder_settings_are_listed_not_an_error(client, smtp, monkeypatch):
    monkeypatch.setenv("REMINDER_DAYS", "seven")
    monkeypatch.setenv("APP_URL", "javascript:alert(1)")
    r = client.get("/api/reminders")
    assert r.status_code == 200
    s = r.json()
    assert not s["email_ready"] and s["days"] == [] and s["due_now"] == []
    assert any("REMINDER_DAYS" in p for p in s["problems"]) and any("APP_URL" in p for p in s["problems"])
    assert _run(client, "2025-02-05").status_code == 503
    assert smtp.sent == []


# ---------- each advisor gets their own (31 Dec, advisor accounts, session 2) ----------
ON = "2025-02-05"                                # the insurer's 14 days have just passed


@pytest.fixture
def advisors(client, smtp, monkeypatch):
    """Asha and Ravi, each with a case that has an overdue deadline, plus a case nobody owns."""
    out = {}
    for who in ("asha", "ravi"):
        out[who] = store.create_advisor(f"{who}@example.com", who.title(), "", "no password", role="advisor")
    for who in ("asha", "ravi", "nobody"):
        case_id = _create(client)                # made as the local user, then handed over
        client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
        with store._open() as run:
            run("UPDATE cases SET owner_advisor_id = ? WHERE id = ?", (out[who]["id"] if who in out else None, case_id))
        out[f"{who}_case"] = case_id
    return out


def _sent_to(smtp) -> dict[str, set[str]]:
    """{address: case numbers in its emails}"""
    out = {}
    for msg in smtp.sent:
        out.setdefault(msg["To"], set()).update(w.strip(".") for w in msg.get_content().split() if w.startswith("CF-"))
    return out


def test_each_advisor_is_emailed_about_their_own_cases_only(client, smtp, advisors):
    r = _run(client, ON)
    assert r.status_code == 200 and r.json()["sent"] and len(r.json()["reminders"]) == 3
    assert _sent_to(smtp) == {"asha@example.com": {advisors["asha_case"]}, "ravi@example.com": {advisors["ravi_case"]},
                              "me@example.com": {advisors["nobody_case"]}}       # REMINDER_TO: only the rest
    for msg in smtp.sent:
        assert ("REMINDER_TO" in msg.get_content()) is (msg["To"] == "me@example.com")
    assert _run(client, ON).json()["sent"] is False and len(smtp.sent) == 3


def test_a_disabled_advisors_deadlines_go_to_the_fallback(client, smtp, advisors):
    store.disable_advisor(advisors["asha"]["id"])
    _run(client, ON)
    assert _sent_to(smtp) == {"ravi@example.com": {advisors["ravi_case"]},
                              "me@example.com": {advisors["asha_case"], advisors["nobody_case"]}}


def test_no_fallback_address_is_an_error_but_the_others_are_sent(client, smtp, advisors, monkeypatch):
    monkeypatch.delenv("REMINDER_TO")
    r = _run(client, ON)
    assert r.status_code == 502 and f"Nobody to email about {advisors['nobody_case']}" in r.json()["detail"]
    assert set(_sent_to(smtp)) == {"asha@example.com", "ravi@example.com"}
    monkeypatch.setenv("REMINDER_TO", "me@example.com")
    assert [x["case_id"] for x in _run(client, ON).json()["reminders"]] == [advisors["nobody_case"]]


def test_one_refused_address_does_not_stop_the_others(client, smtp, advisors, monkeypatch):
    real = FakeSMTP.send_message

    def refuses_asha(self, msg):
        if msg["To"] == "asha@example.com":
            raise smtplib.SMTPRecipientsRefused({})
        real(self, msg)
    monkeypatch.setattr(FakeSMTP, "send_message", refuses_asha)
    assert _run(client, ON).status_code == 502
    assert set(_sent_to(smtp)) == {"ravi@example.com", "me@example.com"}
    monkeypatch.setattr(FakeSMTP, "send_message", real)
    assert [x["case_id"] for x in _run(client, ON).json()["reminders"]] == [advisors["asha_case"]]


def test_a_wrong_mail_password_is_tried_once_not_once_per_advisor(client, smtp, advisors):
    smtp.fail = "auth"
    assert _run(client, ON).status_code == 502
    assert len(smtp.logins) == 1 and store.reminders_sent(store.SYSTEM) == set()


def test_an_advisor_sees_their_own_address_and_cases_in_settings(client, smtp, advisors, monkeypatch):
    from backend.api import auth
    monkeypatch.setenv("REMINDER_TO", "me@example.com, broken-owner-address")
    monkeypatch.setattr(auth, "LOCAL", store.get_advisor(advisors["asha"]["id"]))      # signed in as Asha
    r = client.get("/api/reminders", headers={"X-Simulated-Today": ON})
    assert r.json()["to"] == ["asha@example.com"]
    assert [x["case_id"] for x in r.json()["due_now"]] == [advisors["asha_case"]]
    assert "me@example.com" not in r.text and "broken-owner-address" not in r.text and "ravi" not in r.text
    monkeypatch.setenv("REMINDER_TO", "")
    assert client.get("/api/reminders").json()["email_ready"] is True                  # she needs no fallback
    assert client.post("/api/reminders/test").json()["to"] == ["asha@example.com"]


def test_dry_run_shows_each_email_and_sends_none(smtp, advisors, monkeypatch, capsys):
    from backend.core.clock import use_today
    from scripts import reminders as cli
    monkeypatch.setattr("sys.argv", ["reminders", "--dry-run"])
    with use_today(ON):
        assert cli.main() == 0
    out = capsys.readouterr().out
    assert [line for line in out.splitlines() if line.startswith("To: ")] == [
        "To: me@example.com", "To: ravi@example.com", "To: asha@example.com"]          # newest case first
    assert smtp.sent == [] and store.reminders_sent(store.SYSTEM) == set()
