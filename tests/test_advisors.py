"""Advisor accounts: password hashes, signing in, being signed out, guessing limits, the first admin, and the
command line (scripts/advisors.py). What touches the database runs on SQLite and on Postgres (the `storage`
fixture, see tests/test_storage.py). No model calls."""
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from fastapi.testclient import TestClient

from backend import store
from backend.api import auth
from backend.api.main import app
from backend.api.routes import signin
from backend.core import db, passwords
from scripts import advisors as cli
from tests.clients import for_client, store_case
from tests.test_storage import CASE, storage  # noqa: F401 - the fixture

SECRET, PASSWORD = "s" * 40, "correct horse battery"
ADMIN = {"email": "admin@example.com", "password": "the first admin's password"}


@pytest.fixture
def accounts(storage, monkeypatch):  # noqa: F811
    """An empty database with sign-in on. Hashes are cheap here; the real cost has its own test."""
    monkeypatch.delenv("ALLOW_NO_PASSWORD")
    monkeypatch.setenv("SESSION_SECRET", SECRET)
    monkeypatch.setattr(passwords, "N", 2 ** 4)
    monkeypatch.setattr(signin, "WRONG_PASSWORD_DELAY_SECONDS", 0)
    monkeypatch.setattr(signin, "_failures", {})
    return storage


@pytest.fixture
def on_cloud_run(accounts, monkeypatch):
    monkeypatch.setenv("K_SERVICE", "claim-fighter")


def _add(email="asha@example.com", **kw) -> dict:
    return store.create_advisor(email, kw.pop("name", "Asha Rao"), "Rao Insurance", passwords.hash_password(PASSWORD), **kw)


def _browser() -> TestClient:
    return TestClient(app, base_url="https://testserver")       # https: the session cookie is Secure


def _sign_in(browser, email="asha@example.com", password=PASSWORD, ip="198.51.100.1"):
    return browser.post("/api/login", json={"email": email, "password": password}, headers={"X-Forwarded-For": ip})


# ---------- passwords ----------

def test_a_hash_checks_its_own_password_only():
    """With the real cost settings."""
    stored = passwords.hash_password("naïve ₹ pass phrase")
    assert stored.startswith("scrypt$32768$8$3$") and "pass phrase" not in stored
    assert passwords.verify("naïve ₹ pass phrase", stored)
    assert not passwords.verify("naive ₹ pass phrase", stored) and not passwords.verify("", stored)
    assert not passwords.verify("anything", None)


def test_the_same_password_never_gives_the_same_hash(monkeypatch):
    monkeypatch.setattr(passwords, "N", 2 ** 4)
    assert passwords.hash_password(PASSWORD) != passwords.hash_password(PASSWORD)


def test_old_hashes_still_work_after_the_cost_is_raised(monkeypatch):
    monkeypatch.setattr(passwords, "N", 2 ** 4)
    old = passwords.hash_password(PASSWORD)
    monkeypatch.setattr(passwords, "N", 2 ** 5)
    assert passwords.verify(PASSWORD, old)


@pytest.mark.parametrize("bad", ["", "eleven char", "x" * 201])
def test_short_or_endless_passwords_are_refused(bad):
    with pytest.raises(ValueError, match="characters"):
        passwords.hash_password(bad)


# ---------- signing in ----------

def test_sign_in_and_who_am_i(accounts):
    _add(irdai_licence="POSP-1")
    browser = _browser()
    assert browser.get("/api/me").status_code == 401
    assert _sign_in(browser, "  Asha@Example.com ").status_code == 204          # case and spaces do not matter
    me = browser.get("/api/me")
    assert me.status_code == 200 and "scrypt" not in me.text and "session_version" not in me.text
    body = me.json()
    assert (body["email"], body["name"], body["firm"], body["role"], body["irdai_licence"]) == (
        "asha@example.com", "Asha Rao", "Rao Insurance", "advisor", "POSP-1")
    assert body["last_login_at"]


def test_a_new_case_belongs_to_whoever_made_it(accounts):
    _add("admin@example.com", role="admin")
    asha = _add()
    browser = _browser()
    _sign_in(browser)
    case_id = browser.post("/api/cases", json=for_client(browser, CASE)).json()["id"]
    assert store.get_case(store.SYSTEM, case_id)["owner_advisor_id"] == asha["id"]


def test_wrong_password_unknown_email_and_disabled_account_look_the_same(accounts, monkeypatch):
    _add()
    store.disable_advisor(_add("gone@example.com")["id"])
    hashes, real = [], passwords._key
    monkeypatch.setattr(passwords, "_key", lambda pw, salt, *cost: (hashes.append(cost), real(pw, salt, *cost))[1])
    answers = []
    for n, (email, password) in enumerate([
            ("asha@example.com", "wrong"), ("nobody@example.com", PASSWORD), ("gone@example.com", PASSWORD),
            ("not an email", PASSWORD), ("\x00@example.com", PASSWORD)]):
        monkeypatch.setattr(signin, "_client", lambda request, n=n: f"198.51.100.{n}")
        r = _sign_in(_browser(), email, password)
        answers.append((r.status_code, r.json(), "set-cookie" in r.headers))
    assert answers == [(401, {"detail": signin.WRONG}, False)] * 5
    assert hashes == [(passwords.N, passwords.R, passwords.P)] * 5              # one check each, at the same cost


def test_unknown_email_takes_as_long_as_a_wrong_password(accounts, monkeypatch):
    """Measured with the real cost, because that is what an attacker would time."""
    monkeypatch.setattr(passwords, "N", 2 ** 15)
    _add()

    def fastest(email):
        times = []
        for _ in range(3):
            start = time.perf_counter()
            assert signin._check_password(email, "wrong") is None
            times.append(time.perf_counter() - start)
        return min(times)

    known, unknown = fastest("asha@example.com"), fastest("nobody@example.com")
    assert unknown > known * 0.6 and known > unknown * 0.6, (known, unknown)


def test_disabling_an_advisor_signs_them_out(accounts):
    asha = _add()
    browser = _browser()
    _sign_in(browser)
    assert browser.get("/api/cases").status_code == 200
    store.disable_advisor(asha["id"])
    assert browser.get("/api/cases").status_code == 401 and browser.get("/api/me").status_code == 401
    assert browser.get("/api/health").json()["signed_in"] is False
    assert _sign_in(browser).status_code == 401


def test_a_password_reset_ends_old_sessions(accounts):
    asha = _add()
    laptop, phone, colleague = _browser(), _browser(), _browser()
    _add("ravi@example.com")
    for browser, email in ((laptop, "asha@example.com"), (phone, "asha@example.com"), (colleague, "ravi@example.com")):
        assert _sign_in(browser, email).status_code == 204
    store.set_password(asha["id"], passwords.hash_password("another long password"))
    assert laptop.get("/api/cases").status_code == 401 and phone.get("/api/cases").status_code == 401
    assert colleague.get("/api/cases").status_code == 200                       # nobody else is signed out
    assert _sign_in(laptop).status_code == 401
    assert _sign_in(laptop, password="another long password").status_code == 204
    assert laptop.get("/api/cases").status_code == 200


# ---------- guessing (the per-client and overall limits: tests/test_auth.py) ----------

@pytest.mark.parametrize("email", ["asha@example.com", "nobody@example.com"])
def test_one_email_is_locked_whoever_guesses_and_whether_or_not_it_exists(on_cloud_run, email):
    _add()
    _add("ravi@example.com")
    for n in range(signin.MAX_FAILS_PER_CLIENT):
        assert _sign_in(_browser(), email, "wrong", ip=f"198.51.100.{n}").status_code == 401
    locked = _sign_in(_browser(), email.upper(), ip="192.0.2.1")                # even the right password
    assert locked.status_code == 429 and int(locked.headers["retry-after"]) > 0
    assert locked.json()["detail"].startswith("Too many wrong passwords.")
    assert _sign_in(_browser(), "ravi@example.com", ip="192.0.2.1").status_code == 204


def test_signing_in_to_your_own_account_does_not_buy_more_guesses(on_cloud_run):
    _add()
    for name in "abcdef":
        _add(f"{name}@example.com")
    codes = []
    for name in "abcdef":
        codes.append(_sign_in(_browser(), f"{name}@example.com", "wrong").status_code)
        _sign_in(_browser())                                                    # own account, right password
    assert codes == [401] * signin.MAX_FAILS_PER_CLIENT + [429]


def test_guesses_sent_all_at_once_are_still_limited(on_cloud_run, monkeypatch):
    _add()
    checked, all_in = [], threading.Barrier(signin.MAX_FAILS_PER_CLIENT)

    def slow(email, password):
        checked.append(password)
        all_in.wait(timeout=20)              # every allowed guess is being checked at the same moment

    monkeypatch.setattr(signin, "_check_password", slow)
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda n: _sign_in(_browser(), password=f"guess {n}").status_code, range(12)))
    assert len(checked) == signin.MAX_FAILS_PER_CLIENT and sorted(codes) == [401] * 5 + [429] * 7


def test_a_database_error_is_not_counted_as_a_wrong_password(on_cloud_run, monkeypatch):
    _add()
    with monkeypatch.context() as m:
        m.setattr(signin, "_check_password", lambda *a: 1 / 0)
        for _ in range(signin.MAX_FAILS_PER_CLIENT + 1):
            with pytest.raises(ZeroDivisionError):
                _sign_in(_browser())
    assert _sign_in(_browser()).status_code == 204


# ---------- the first admin, and cases from before accounts ----------

def _set_admin(monkeypatch, email=ADMIN["email"], password=ADMIN["password"]):
    monkeypatch.setenv("ADMIN_EMAIL", email)
    monkeypatch.setenv("ADMIN_PASSWORD", password)


def _unowned_case() -> str:
    """A case from before accounts (and clients) existed."""
    case_id = store_case("local", "Old", CASE)
    with store._open() as run:
        run("UPDATE cases SET owner_advisor_id = NULL, client_id = NULL, consent = NULL WHERE id = ?", (case_id,))
    return case_id


def test_the_first_admin_is_made_once_and_gets_the_unowned_cases(on_cloud_run, monkeypatch, capsys):
    old, local = _unowned_case(), store_case("local", "Local", CASE)
    asha = _add()
    hers = store_case(asha["id"], "Hers", CASE)
    _set_admin(monkeypatch)
    with TestClient(app, base_url="https://testserver") as browser:
        assert _sign_in(browser, **ADMIN).status_code == 204
        assert browser.get("/api/me").json()["role"] == "admin"
    admin = store.find_advisor(ADMIN["email"])
    assert [store.get_case(store.SYSTEM, c)["owner_advisor_id"] for c in (old, local, hers)] == [admin["id"], admin["id"], asha["id"]]
    assert store.client_of_case(store.SYSTEM, local)["owner_advisor_id"] == admin["id"]     # goes with its case
    assert store.client_of_case(store.SYSTEM, hers)["owner_advisor_id"] == asha["id"]
    assert ADMIN["password"] not in capsys.readouterr().out

    monkeypatch.setenv("ADMIN_PASSWORD", "a different long password")           # a restart changes nothing
    with TestClient(app, base_url="https://testserver") as browser:
        assert _sign_in(browser, **ADMIN).status_code == 204
    assert sorted(a["role"] for a in store.list_advisors()) == ["admin", "advisor"]


def test_a_database_from_before_accounts_is_upgraded(accounts, monkeypatch):
    """The `cases` table as it was released before owner_advisor_id existed, with a case in it."""
    old_table = ("CREATE TABLE cases (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, title TEXT NOT NULL, "
                 "case_input TEXT NOT NULL, rejection_date TEXT, job_status TEXT NOT NULL, job_error TEXT, "
                 "full_assessment TEXT)")
    old_case = "INSERT INTO cases VALUES ('CF-0007', '2026-12-01', 'Old case', '{}', NULL, 'done', NULL, NULL)"
    if accounts == "postgres":
        with db.pool().connection() as conn:
            conn.execute(old_table)
            conn.execute(old_case)
    else:
        conn = sqlite3.connect(store.DB_PATH)
        conn.execute(old_table)
        conn.execute(old_case)
        conn.commit()
        conn.close()
    _set_admin(monkeypatch)
    auth.check_settings()
    case = store.get_case(store.SYSTEM, "CF-0007")
    assert case["title"] == "Old case" and case["owner_advisor_id"] == store.first_admin()["id"]
    assert case["client_id"] is None and case["client_name"] is None and case["consent"] is None
    store._ready.clear()                                                        # the next start finds it done
    assert store_case("local", "Next", CASE) == "CF-0008"


@pytest.mark.parametrize("settings", [{}, {"ADMIN_EMAIL": "a@example.com"}, {"ADMIN_PASSWORD": "long enough password"}])
def test_cloud_run_refuses_to_start_without_an_admin(on_cloud_run, monkeypatch, settings):
    monkeypatch.setenv("ALLOW_NO_PASSWORD", "1")                                # ignored on Cloud Run
    _add()                                                                      # an ordinary advisor is not enough
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match="Set ADMIN_EMAIL and ADMIN_PASSWORD") as e, TestClient(app):
        pass
    assert "ALLOW_NO_PASSWORD" not in str(e.value)                              # no use there, so not suggested
    assert _browser().get("/api/cases").status_code == 401


@pytest.mark.parametrize("email, password", [("not an email", "long enough password"), ("a@example.com", "short")])
def test_a_bad_first_admin_stops_the_start_without_showing_the_password(accounts, monkeypatch, email, password):
    _set_admin(monkeypatch, email, password)
    with pytest.raises(RuntimeError, match="first admin could not be made") as e:
        auth.check_settings()
    assert password not in str(e.value) and store.list_advisors() == []


def test_two_starts_at_once_make_one_admin(accounts):
    hashed = passwords.hash_password(PASSWORD)
    with ThreadPoolExecutor(8) as pool:
        made = list(pool.map(lambda n: store.create_first_admin(f"a{n}@example.com", hashed), range(8)))
    assert len({a["id"] for a in made}) == 1 == len(store.list_advisors())


def test_without_sign_in_everyone_is_the_local_advisor(accounts, monkeypatch):
    monkeypatch.setenv("ALLOW_NO_PASSWORD", "1")
    browser = _browser()
    me = browser.get("/api/me").json()
    assert me["id"] == "local" and me["role"] == "admin" and store.list_advisors() == []
    case_id = browser.post("/api/cases", json=for_client(browser, CASE)).json()["id"]
    assert store.get_case(store.SYSTEM, case_id)["owner_advisor_id"] == "local"


def test_cloud_run_warns_when_accounts_would_not_be_kept(on_cloud_run, accounts, monkeypatch, capsys):
    _set_admin(monkeypatch)
    auth.check_settings()
    assert ("accounts and cases are lost" in capsys.readouterr().out) is (accounts == "sqlite")


# ---------- scripts/advisors.py ----------

@pytest.fixture
def run_cli(accounts, monkeypatch, capsys):
    """run_cli(["add", ...], typed passwords...) -> (exit code, everything printed)"""
    def run(args, *typed):
        answers = iter(typed)
        monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: next(answers))
        code = cli.main(args)
        out = capsys.readouterr()
        return code, out.out + out.err
    return run


ADD = ["add", "Asha@Example.com", "--name", "Asha Rao", "--firm", "Rao Insurance"]


def test_cli_adds_an_account_that_can_sign_in(run_cli):
    code, printed = run_cli([*ADD, "--licence", "POSP-1"], PASSWORD, PASSWORD)
    assert code == 0 and "Added asha@example.com (advisor)" in printed and PASSWORD not in printed
    assert _sign_in(_browser()).status_code == 204
    code, printed = run_cli(["list"])
    assert code == 0 and "asha@example.com  advisor  active  Asha Rao, Rao Insurance  licence: POSP-1" in printed
    assert "scrypt" not in printed


def test_cli_refuses_mistakes(run_cli):
    assert "not the same" in run_cli(ADD, PASSWORD, PASSWORD + "x")[1]
    assert "at least 12" in run_cli(ADD, "short")[1]
    assert "not an email" in run_cli(["add", "asha", "--name", "A", "--firm", "F"])[1]
    assert store.list_advisors() == []
    run_cli(ADD, PASSWORD, PASSWORD)
    for args, why in ((ADD, "already an account"), (["disable", "x@example.com"], "no account")):
        code, printed = run_cli(args)
        assert code == 1 and why in printed
    with pytest.raises(SystemExit):
        run_cli([*ADD, "--password", PASSWORD])                                 # there is no such option


def test_cli_disable_and_reset(run_cli):
    run_cli([*ADD, "--admin"], PASSWORD, PASSWORD)
    code, printed = run_cli(["disable", "asha@example.com"])
    assert code == 1 and "only active admin" in printed
    _add("second@example.com", role="admin")
    browser = _browser()
    _sign_in(browser)
    assert run_cli(["reset-password", "ASHA@example.com"], "another long password", "another long password")[0] == 0
    assert browser.get("/api/me").status_code == 401
    assert _sign_in(browser, password="another long password").status_code == 204
    assert run_cli(["disable", "asha@example.com"])[0] == 0
    assert browser.get("/api/me").status_code == 401
    assert "disabled" in run_cli(["list"])[1]


def test_cli_says_which_database_it_changes(run_cli, accounts):
    assert ("Postgres" if accounts == "postgres" else "app.sqlite") in run_cli(["list"])[1]
