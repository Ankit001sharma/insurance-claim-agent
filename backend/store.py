"""The app's own records: advisor accounts, their clients, cases as the user entered them, the assessment job,
and its live progress.
All SQL lives in this file. SQLite (data/app/app.sqlite) by default; Postgres when POSTGRES_URL is set
(backend/core/db.py). The statements are the same for both.
(The case lifecycle keeps its state separately, in LangGraph's checkpointer.)

    client = create_client(advisor_id, "Asha Verma")
    cid = create_case(advisor_id, title, case_input, client_id=client, consent=consent.record(...))   -> "CF-0001"
    get_case(advisor_id, cid)            -> the case; None if it is another advisor's (an admin sees every case)

data/app/ is gitignored: it holds real people's health data.
"""
import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from backend.core import db

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "app" / "app.sqlite"
JOB_STATUSES = ("queued", "running", "done", "failed")
ROLES = ("admin", "advisor")
LOCAL_ADVISOR_ID = "local"    # owns cases made with sign-in off (backend/api/auth.py LOCAL); never a row
EMAIL = re.compile(r"[a-z0-9._%+'-]+@[a-z0-9-]+(\.[a-z0-9-]+)+")
PG_LOCK = 4_250_001          # any fixed number: the advisory lock that makes writers take turns
_ready: set[str] = set()     # databases whose tables exist
_setup = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, title TEXT NOT NULL, case_input TEXT NOT NULL,
    rejection_date TEXT, job_status TEXT NOT NULL, job_error TEXT, full_assessment TEXT);
CREATE TABLE IF NOT EXISTS advisors (
    id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL, firm TEXT NOT NULL, irdai_licence TEXT,
    password_hash TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL, session_version INTEGER NOT NULL,
    created_at TEXT NOT NULL, last_login_at TEXT);
CREATE TABLE IF NOT EXISTS clients (
    id TEXT PRIMARY KEY, owner_advisor_id TEXT NOT NULL, name TEXT NOT NULL, phone TEXT, email TEXT,
    created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS progress (
    case_id TEXT NOT NULL, seq INTEGER NOT NULL, at TEXT NOT NULL, agent TEXT NOT NULL, did TEXT NOT NULL,
    details TEXT, PRIMARY KEY (case_id, seq));
CREATE TABLE IF NOT EXISTS uploads (
    case_id TEXT PRIMARY KEY, documents TEXT NOT NULL, fact_sources TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reminders (
    case_id TEXT NOT NULL, deadline_id TEXT NOT NULL, due TEXT NOT NULL, kind TEXT NOT NULL, what TEXT NOT NULL,
    sent_at TEXT NOT NULL, PRIMARY KEY (case_id, deadline_id, due, kind));
"""
# Columns added after a table was first released: (table, column, type). Older databases get them on first use.
ADDED_COLUMNS = [("cases", "owner_advisor_id", "TEXT"), ("cases", "client_id", "TEXT"), ("cases", "consent", "TEXT")]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _add_columns_sqlite(conn) -> None:
    with conn:
        conn.execute("BEGIN IMMEDIATE")                  # another process may be starting too
        for table, column, kind in ADDED_COLUMNS:
            if column not in {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


@contextmanager
def _sqlite(one_writer: bool):
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10)
    try:
        conn.row_factory = sqlite3.Row
        with _setup:                                     # SQLite refuses two threads doing this at once
            if str(path) not in _ready:
                conn.execute("PRAGMA journal_mode=WAL")  # the API can read while the job writes
                conn.executescript(SCHEMA)
                _add_columns_sqlite(conn)
                _ready.add(str(path))
        with conn:
            if one_writer:
                conn.execute("BEGIN IMMEDIATE")
            yield conn.execute
    finally:
        conn.close()


@contextmanager
def _postgres(one_writer: bool):
    url = db.postgres_url()
    with db.pool().connection() as conn, conn.transaction():
        if one_writer or url not in _ready:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (PG_LOCK,))    # released at the end
        if url not in _ready:
            conn.execute(SCHEMA)
            for table, column, kind in ADDED_COLUMNS:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {kind}")
        yield lambda sql, params=(): conn.execute(sql.replace("?", "%s"), params)
    _ready.add(url)


def _open(one_writer: bool = False):
    """`with _open() as run: run(sql, params)`: one transaction on its own connection (safe across
    threads). one_writer: nobody else can write until it ends, for "read the last number, use the next"."""
    return _postgres(one_writer) if db.postgres_url() else _sqlite(one_writer)


def _case(row) -> dict | None:
    if row is None:
        return None
    out = dict(row)
    out["case_input"] = json.loads(out["case_input"])
    for key in ("full_assessment", "consent"):
        out[key] = json.loads(out[key]) if out[key] else None
    return out


# ---------- advisor accounts (backend/api/auth.py, scripts/advisors.py) ----------

def _advisor(row) -> dict | None:
    """An account without its password hash: only password_hash_of() returns that."""
    if row is None:
        return None
    return {**{k: v for k, v in dict(row).items() if k != "password_hash"}, "active": bool(row["active"])}


def clean_email(email: str) -> str:
    """Lower case, no spaces around it. ValueError if it cannot be an email address."""
    out = email.strip().lower()
    if len(out) > 254 or not EMAIL.fullmatch(out):
        raise ValueError(f"'{email}' is not an email address")
    return out


def _insert_advisor(run, email, name, firm, password_hash, irdai_licence, role) -> dict:
    email = clean_email(email)
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    if run("SELECT id FROM advisors WHERE email = ?", (email,)).fetchone():
        raise ValueError(f"there is already an account for {email}")
    advisor_id = uuid.uuid4().hex       # random: a wiped database must not give an old cookie's id to someone new
    run("INSERT INTO advisors (id, email, name, firm, irdai_licence, password_hash, role, active, session_version, "
        "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 1, ?)",
        (advisor_id, email, name, firm, irdai_licence or None, password_hash, role, _now()))
    return _advisor(run("SELECT * FROM advisors WHERE id = ?", (advisor_id,)).fetchone())


def create_advisor(email: str, name: str, firm: str, password_hash: str, irdai_licence: str | None = None,
                   role: str = "advisor") -> dict:
    """A new active account. ValueError if the email is taken or is not an email address."""
    with _open(one_writer=True) as run:
        return _insert_advisor(run, email, name, firm, password_hash, irdai_licence, role)


def _first_admin(run) -> dict | None:
    return _advisor(run("SELECT * FROM advisors WHERE role = 'admin' AND active = 1 "
                        "ORDER BY created_at, id LIMIT 1").fetchone())


def first_admin() -> dict | None:
    """The oldest active admin."""
    with _open() as run:
        return _first_admin(run)


def create_first_admin(email: str, password_hash: str) -> dict:
    """The admin account made at start-up, unless another process has just made one."""
    with _open(one_writer=True) as run:
        return _first_admin(run) or _insert_advisor(run, email, "Admin", "", password_hash, None, "admin")


def give_unowned_cases_to(advisor_id: str) -> int:
    """Cases from before accounts existed, or made with sign-in off, go to this advisor, and so do the clients
    made with sign-in off. Returns how many cases."""
    with _open() as run:
        run("UPDATE clients SET owner_advisor_id = ? WHERE owner_advisor_id = ?", (advisor_id, LOCAL_ADVISOR_ID))
        return run("UPDATE cases SET owner_advisor_id = ? WHERE owner_advisor_id IS NULL OR owner_advisor_id = ?",
                   (advisor_id, LOCAL_ADVISOR_ID)).rowcount


def get_advisor(advisor_id: str) -> dict | None:
    with _open() as run:
        return _advisor(run("SELECT * FROM advisors WHERE id = ?", (advisor_id,)).fetchone())


def find_advisor(email: str) -> dict | None:
    with _open() as run:
        return _advisor(run("SELECT * FROM advisors WHERE email = ?", (clean_email(email),)).fetchone())


def password_hash_of(advisor_id: str) -> str:
    """For checking a password only: never return it from the API or print it."""
    with _open() as run:
        return run("SELECT password_hash FROM advisors WHERE id = ?", (advisor_id,)).fetchone()["password_hash"]


def list_advisors() -> list[dict]:
    with _open() as run:
        return [_advisor(r) for r in run("SELECT * FROM advisors ORDER BY created_at, email")]


def disable_advisor(advisor_id: str) -> None:
    """They can no longer sign in, and their sessions end. ValueError for the last active admin: nobody could
    manage the app after that."""
    with _open(one_writer=True) as run:
        others = run("SELECT COUNT(*) AS n FROM advisors WHERE role = 'admin' AND active = 1 AND id <> ?",
                     (advisor_id,)).fetchone()["n"]
        row = run("SELECT role FROM advisors WHERE id = ?", (advisor_id,)).fetchone()
        if row and row["role"] == "admin" and not others:
            raise ValueError("this is the only active admin; add another admin first")
        run("UPDATE advisors SET active = 0, session_version = session_version + 1 WHERE id = ?", (advisor_id,))


def enable_advisor(advisor_id: str) -> None:
    """They can sign in again, with the password they had. Sessions from before stay ended."""
    with _open() as run:
        run("UPDATE advisors SET active = 1 WHERE id = ?", (advisor_id,))


def update_advisor(advisor_id: str, name: str, firm: str, irdai_licence: str | None) -> None:
    """Correct an account's details. Consents already ticked keep the name as it was then."""
    with _open() as run:
        run("UPDATE advisors SET name = ?, firm = ?, irdai_licence = ? WHERE id = ?",
            (name, firm, irdai_licence or None, advisor_id))


def change_password(advisor_id: str, old_hash: str, new_hash: str) -> dict | None:
    """The advisor's own change, which also ends their sessions. Returns the account, or None if it was disabled or
    its password was reset since old_hash was read: that must not be undone."""
    with _open(one_writer=True) as run:
        if not run("UPDATE advisors SET password_hash = ?, session_version = session_version + 1 "
                   "WHERE id = ? AND password_hash = ? AND active = 1", (new_hash, advisor_id, old_hash)).rowcount:
            return None
        return _advisor(run("SELECT * FROM advisors WHERE id = ?", (advisor_id,)).fetchone())


def set_password(advisor_id: str, password_hash: str) -> None:
    """A new password from an admin, which also ends the advisor's sessions."""
    with _open() as run:
        run("UPDATE advisors SET password_hash = ?, session_version = session_version + 1 WHERE id = ?",
            (password_hash, advisor_id))


def record_login(advisor_id: str) -> None:
    with _open() as run:
        run("UPDATE advisors SET last_login_at = ? WHERE id = ?", (_now(), advisor_id))


# ---------- whose case or client it is ----------
# Everything below that reads, lists or changes a case or a client takes the advisor who is asking as its first argument,
# and the SQL itself leaves out other advisors' cases: a route that forgets to check still gets nothing.

class _System:
    def __repr__(self):
        return "SYSTEM"


# Every case, for work nobody is asking for: the background assessment (checked when it was queued) and the
# daily reminder run. Never for a request: tests/test_isolation_advisors.py checks the routes do not use it.
SYSTEM = _System()


class NoSuchCase(LookupError):
    """There is no such case, or it belongs to someone else: the caller must not learn which (404)."""

    def __init__(self, case_id: str):
        super().__init__(f"No case '{case_id}'.")


class NoSuchClient(LookupError):
    """As NoSuchCase, for a client."""

    def __init__(self, client_id: str):
        super().__init__(f"No client '{client_id}'.")


def _sees(advisor_id, table: str = "cases") -> tuple[str, tuple]:
    """(SQL condition on `cases` or `clients`, its parameters): their own rows, or every row for an admin. The
    account is read again here, so a disabled advisor sees nothing even if the caller did not notice."""
    if advisor_id is SYSTEM or advisor_id == LOCAL_ADVISOR_ID:       # local: sign-in is off, one user
        return "1 = 1", ()
    if not isinstance(advisor_id, str) or not advisor_id:
        raise TypeError(f"which advisor is asking? got {advisor_id!r}")
    allowed = ("EXISTS (SELECT 1 FROM advisors a WHERE a.id = ? AND a.active = 1 "
               f"AND (a.role = 'admin' OR a.id = {table}.owner_advisor_id))")
    return allowed, (advisor_id,)


def _must_see(run, advisor_id, case_id: str) -> None:
    where, who = _sees(advisor_id)
    if run(f"SELECT 1 FROM cases WHERE id = ? AND {where}", (case_id, *who)).fetchone() is None:
        raise NoSuchCase(case_id)


# ---------- clients ----------

def create_client(advisor_id: str, name: str, phone: str | None = None, email: str | None = None) -> str:
    """A new client of this advisor's; returns its id (random, so it says nothing about other clients)."""
    if not isinstance(advisor_id, str) or not advisor_id:
        raise TypeError(f"a client needs an owner, got {advisor_id!r}")
    client_id = uuid.uuid4().hex
    with _open() as run:
        run("INSERT INTO clients (id, owner_advisor_id, name, phone, email, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (client_id, advisor_id, name, phone or None, email or None, _now()))
    return client_id


_CLIENT = "SELECT *, (SELECT COUNT(*) FROM cases WHERE cases.client_id = clients.id) AS case_count FROM clients"


def require_client(advisor_id, client_id: str) -> dict:
    """The client, with case_count. NoSuchClient if there is none, or it is someone else's."""
    where, who = _sees(advisor_id, "clients")
    with _open() as run:
        row = run(f"{_CLIENT} WHERE id = ? AND {where}", (client_id, *who)).fetchone()
    if row is None:
        raise NoSuchClient(client_id)
    return dict(row)


def list_clients(advisor_id) -> list[dict]:
    """By name."""
    where, who = _sees(advisor_id, "clients")
    with _open() as run:
        return [dict(r) for r in run(f"{_CLIENT} WHERE {where} ORDER BY LOWER(name), created_at, id", who)]


def update_client(advisor_id, client_id: str, name: str, phone: str | None, email: str | None) -> None:
    where, who = _sees(advisor_id, "clients")
    with _open() as run:
        if not run(f"UPDATE clients SET name = ?, phone = ?, email = ? WHERE id = ? AND {where}",
                   (name, phone or None, email or None, client_id, *who)).rowcount:
            raise NoSuchClient(client_id)


def client_of_case(advisor_id, case_id: str) -> dict | None:
    """Whose case it is, for hiding their details from the model. None for a case from before clients were
    added, or one this advisor may not see."""
    where, who = _sees(advisor_id)
    with _open() as run:
        row = run(f"SELECT * FROM clients WHERE id = (SELECT client_id FROM cases WHERE id = ? AND {where})",
                  (case_id, *who)).fetchone()
    return dict(row) if row else None


# ---------- cases ----------
# Every read of a case brings its client's name along (null for a case from before clients were added).
_CASE = "SELECT *, (SELECT name FROM clients WHERE clients.id = cases.client_id) AS client_name FROM cases"


def create_case(advisor_id: str, title: str, case_input: dict, rejection_date: str | None = None,
                documents: list[dict] | None = None, fact_sources: dict | None = None, *,
                client_id: str, consent: dict) -> str:
    """Store a new case of this advisor's (job queued) and return its id: CF-0001, CF-0002, ...
    client_id: one of the advisor's OWN clients (NoSuchClient otherwise, for an admin too: a case and its client
    always have the same owner). consent: backend/core/consent.record(), ticked by this advisor.
    documents: the text of the papers it was made from; fact_sources: field -> citations into them."""
    if not isinstance(advisor_id, str) or not advisor_id:
        raise TypeError(f"a case needs an owner, got {advisor_id!r}")
    if not consent or not consent.get("sentence") or consent.get("advisor_id") != advisor_id:
        raise ValueError("a case needs its advisor's record of the client's consent")
    with _open(one_writer=True) as run:              # no two cases can get the same number
        if run("SELECT 1 FROM clients WHERE id = ? AND owner_advisor_id = ?", (client_id, advisor_id)).fetchone() is None:
            raise NoSuchClient(client_id)
        n = run("SELECT COALESCE(MAX(CAST(SUBSTR(id, 4) AS INTEGER)), 0) + 1 AS n FROM cases").fetchone()["n"]
        case_id = f"CF-{n:04d}"
        run("INSERT INTO cases (id, created_at, title, case_input, rejection_date, job_status, owner_advisor_id, "
            "client_id, consent) VALUES (?, ?, ?, ?, ?, 'queued', ?, ?, ?)",
            (case_id, _now(), title, json.dumps({**case_input, "id": case_id}), rejection_date, advisor_id,
             client_id, json.dumps(consent)))
        if documents:
            run("INSERT INTO uploads VALUES (?, ?, ?)",
                (case_id, json.dumps(documents), json.dumps(fact_sources or {})))
    return case_id


def get_uploads(advisor_id, case_id: str) -> dict:
    """{"documents": [{name, kind, pages}], "fact_sources": {field: [citation]}}; empty for a typed-in case."""
    where, who = _sees(advisor_id)
    with _open() as run:
        row = run("SELECT * FROM uploads WHERE case_id = ? "
                  f"AND case_id IN (SELECT id FROM cases WHERE {where})", (case_id, *who)).fetchone()
    return {k: json.loads(row[k]) for k in ("documents", "fact_sources")} if row else {"documents": [], "fact_sources": {}}


def get_case(advisor_id, case_id: str) -> dict | None:
    """None if there is no such case, or it is someone else's."""
    where, who = _sees(advisor_id)
    with _open() as run:
        return _case(run(f"{_CASE} WHERE id = ? AND {where}", (case_id, *who)).fetchone())


def require_case(advisor_id, case_id: str) -> dict:
    """get_case, but NoSuchCase instead of None."""
    case = get_case(advisor_id, case_id)
    if case is None:
        raise NoSuchCase(case_id)
    return case


def list_cases(advisor_id, client_id: str | None = None) -> list[dict]:
    """Newest first; only one client's with client_id."""
    where, who = _sees(advisor_id)
    if client_id is not None:
        where, who = f"{where} AND client_id = ?", (*who, client_id)
    with _open() as run:
        return [_case(r) for r in run(f"{_CASE} WHERE {where} ORDER BY created_at DESC, id DESC", who)]


def set_job(advisor_id, case_id: str, status: str, error: str | None = None) -> None:
    if status not in JOB_STATUSES:
        raise ValueError(f"job status must be one of {JOB_STATUSES}")
    with _open() as run:
        _must_see(run, advisor_id, case_id)
        run("UPDATE cases SET job_status = ?, job_error = ? WHERE id = ?", (status, error, case_id))


def fail_unfinished(error: str) -> int:
    """At start-up, on every case: an assessment the last process never finished will not resume by itself.
    Marking it failed lets the user retry it. Returns how many there were."""
    with _open() as run:
        return run("UPDATE cases SET job_status = 'failed', job_error = ? "
                   "WHERE job_status IN ('queued', 'running')", (error,)).rowcount


def save_assessment(advisor_id, case_id: str, answer: dict) -> None:
    with _open() as run:
        _must_see(run, advisor_id, case_id)
        run("UPDATE cases SET full_assessment = ? WHERE id = ?",
            (json.dumps({k: v for k, v in answer.items() if k != "trace"}, default=str), case_id))


def add_progress(advisor_id, case_id: str, agent: str, did: str, details: dict | None = None) -> int:
    """Append one step of the assessment; returns its sequence number (1, 2, ...)."""
    with _open(one_writer=True) as run:
        _must_see(run, advisor_id, case_id)
        seq = run("SELECT COALESCE(MAX(seq), 0) + 1 AS n FROM progress WHERE case_id = ?",
                  (case_id,)).fetchone()["n"]
        run("INSERT INTO progress VALUES (?, ?, ?, ?, ?, ?)",
            (case_id, seq, _now(), agent, did, json.dumps(details or {}, default=str)))
    return seq


def get_progress(advisor_id, case_id: str, after_seq: int = 0) -> list[dict]:
    where, who = _sees(advisor_id)
    with _open() as run:
        rows = run("SELECT * FROM progress WHERE case_id = ? AND seq > ? "
                   f"AND case_id IN (SELECT id FROM cases WHERE {where}) ORDER BY seq",
                   (case_id, after_seq, *who)).fetchall()
    return [{**dict(r), "details": json.loads(r["details"] or "{}")} for r in rows]


def clear_progress(advisor_id, case_id: str) -> None:
    """Before a retry: the old steps belong to the failed run."""
    with _open() as run:
        _must_see(run, advisor_id, case_id)
        run("DELETE FROM progress WHERE case_id = ?", (case_id,))


# ---------- deadline reminders (backend/notify/reminders.py) ----------
# A reminder's key: (case_id, deadline_id, due, kind). A row means it was sent, or is being sent right now.

def reminders_sent(advisor_id) -> set[tuple[str, str, str, str]]:
    where, who = _sees(advisor_id)
    with _open() as run:
        return {(r["case_id"], r["deadline_id"], r["due"], r["kind"])
                for r in run("SELECT case_id, deadline_id, due, kind FROM reminders "
                             f"WHERE case_id IN (SELECT id FROM cases WHERE {where})", who)}


def claim_reminders(advisor_id, reminders: list[dict]) -> set[tuple]:
    """Record these reminders ({"key": (case_id, deadline_id, due, kind), "what": ...}) as sent, before
    sending; returns the keys not already recorded. Two runs at once (a scheduler retry) cannot both claim
    the same reminder, so nobody gets it twice."""
    claimed = set()
    with _open(one_writer=True) as run:
        for r in reminders:
            k = tuple(r["key"])
            _must_see(run, advisor_id, k[0])
            if run("INSERT INTO reminders (case_id, deadline_id, due, kind, what, sent_at) "
                   "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING", (*k, r["what"], _now())).rowcount:
                claimed.add(k)
    return claimed


def release_reminders(advisor_id, keys) -> None:
    """The email could not be sent: forget the claim so the next run tries again."""
    with _open() as run:
        for k in keys:
            _must_see(run, advisor_id, k[0])
            run("DELETE FROM reminders WHERE case_id = ? AND deadline_id = ? AND due = ? AND kind = ?", tuple(k))


def recent_reminders(advisor_id, limit: int = 10) -> list[dict]:
    where, who = _sees(advisor_id)
    with _open() as run:
        return [dict(r) for r in run(f"SELECT * FROM reminders WHERE case_id IN (SELECT id FROM cases WHERE {where}) "
                                     "ORDER BY sent_at DESC, case_id, deadline_id LIMIT ?", (*who, limit))]
