"""The app's own records: cases as the user entered them, the assessment job, and its live progress.
All SQL lives in this file. SQLite (data/app/app.sqlite) by default; Postgres when POSTGRES_URL is set
(backend/core/db.py). The statements are the same for both.
(The case lifecycle keeps its state separately, in LangGraph's checkpointer.)

    cid = create_case(title, case_input, rejection_date="2025-01-10")   -> "CF-0001"
    set_job(cid, "running"); add_progress(cid, "judge", "decision: contest"); save_assessment(cid, answer)

data/app/ is gitignored: it holds real people's health data.
"""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from backend.core import db

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "app" / "app.sqlite"
JOB_STATUSES = ("queued", "running", "done", "failed")
PG_LOCK = 4_250_001          # any fixed number: the advisory lock that makes writers take turns
_ready: set[str] = set()     # databases whose tables exist
_setup = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, title TEXT NOT NULL, case_input TEXT NOT NULL,
    rejection_date TEXT, job_status TEXT NOT NULL, job_error TEXT, full_assessment TEXT);
CREATE TABLE IF NOT EXISTS progress (
    case_id TEXT NOT NULL, seq INTEGER NOT NULL, at TEXT NOT NULL, agent TEXT NOT NULL, did TEXT NOT NULL,
    details TEXT, PRIMARY KEY (case_id, seq));
CREATE TABLE IF NOT EXISTS uploads (
    case_id TEXT PRIMARY KEY, documents TEXT NOT NULL, fact_sources TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reminders (
    case_id TEXT NOT NULL, deadline_id TEXT NOT NULL, due TEXT NOT NULL, kind TEXT NOT NULL, what TEXT NOT NULL,
    sent_at TEXT NOT NULL, PRIMARY KEY (case_id, deadline_id, due, kind));
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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
    out["full_assessment"] = json.loads(out["full_assessment"]) if out["full_assessment"] else None
    return out


def create_case(title: str, case_input: dict, rejection_date: str | None = None,
                documents: list[dict] | None = None, fact_sources: dict | None = None) -> str:
    """Store a new case (job queued) and return its id: CF-0001, CF-0002, ...
    documents: the text of the papers it was made from; fact_sources: field -> citations into them."""
    with _open(one_writer=True) as run:              # no two cases can get the same number
        n = run("SELECT COALESCE(MAX(CAST(SUBSTR(id, 4) AS INTEGER)), 0) + 1 AS n FROM cases").fetchone()["n"]
        case_id = f"CF-{n:04d}"
        run("INSERT INTO cases (id, created_at, title, case_input, rejection_date, job_status) "
            "VALUES (?, ?, ?, ?, ?, 'queued')",
            (case_id, _now(), title, json.dumps({**case_input, "id": case_id}), rejection_date))
        if documents:
            run("INSERT INTO uploads VALUES (?, ?, ?)",
                (case_id, json.dumps(documents), json.dumps(fact_sources or {})))
    return case_id


def get_uploads(case_id: str) -> dict:
    """{"documents": [{name, kind, pages}], "fact_sources": {field: [citation]}}; empty for a typed-in case."""
    with _open() as run:
        row = run("SELECT * FROM uploads WHERE case_id = ?", (case_id,)).fetchone()
    return {k: json.loads(row[k]) for k in ("documents", "fact_sources")} if row else {"documents": [], "fact_sources": {}}


def get_case(case_id: str) -> dict | None:
    with _open() as run:
        return _case(run("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone())


def list_cases() -> list[dict]:
    with _open() as run:
        return [_case(r) for r in run("SELECT * FROM cases ORDER BY created_at DESC, id DESC")]


def set_job(case_id: str, status: str, error: str | None = None) -> None:
    if status not in JOB_STATUSES:
        raise ValueError(f"job status must be one of {JOB_STATUSES}")
    with _open() as run:
        run("UPDATE cases SET job_status = ?, job_error = ? WHERE id = ?", (status, error, case_id))


def fail_unfinished(error: str) -> int:
    """At start-up: an assessment the last process never finished will not resume by itself. Marking it
    failed lets the user retry it. Returns how many there were."""
    with _open() as run:
        return run("UPDATE cases SET job_status = 'failed', job_error = ? "
                   "WHERE job_status IN ('queued', 'running')", (error,)).rowcount


def save_assessment(case_id: str, answer: dict) -> None:
    with _open() as run:
        run("UPDATE cases SET full_assessment = ? WHERE id = ?",
            (json.dumps({k: v for k, v in answer.items() if k != "trace"}, default=str), case_id))


def add_progress(case_id: str, agent: str, did: str, details: dict | None = None) -> int:
    """Append one step of the assessment; returns its sequence number (1, 2, ...)."""
    with _open(one_writer=True) as run:
        seq = run("SELECT COALESCE(MAX(seq), 0) + 1 AS n FROM progress WHERE case_id = ?",
                  (case_id,)).fetchone()["n"]
        run("INSERT INTO progress VALUES (?, ?, ?, ?, ?, ?)",
            (case_id, seq, _now(), agent, did, json.dumps(details or {}, default=str)))
    return seq


def get_progress(case_id: str, after_seq: int = 0) -> list[dict]:
    with _open() as run:
        rows = run("SELECT * FROM progress WHERE case_id = ? AND seq > ? ORDER BY seq",
                   (case_id, after_seq)).fetchall()
    return [{**dict(r), "details": json.loads(r["details"] or "{}")} for r in rows]


def clear_progress(case_id: str) -> None:
    """Before a retry: the old steps belong to the failed run."""
    with _open() as run:
        run("DELETE FROM progress WHERE case_id = ?", (case_id,))


# ---------- deadline reminders (backend/notify/reminders.py) ----------
# A reminder's key: (case_id, deadline_id, due, kind). A row means it was sent, or is being sent right now.

def reminders_sent() -> set[tuple[str, str, str, str]]:
    with _open() as run:
        return {(r["case_id"], r["deadline_id"], r["due"], r["kind"])
                for r in run("SELECT case_id, deadline_id, due, kind FROM reminders")}


def claim_reminders(reminders: list[dict]) -> set[tuple]:
    """Record these reminders ({"key": (case_id, deadline_id, due, kind), "what": ...}) as sent, before
    sending; returns the keys not already recorded. Two runs at once (a scheduler retry) cannot both claim
    the same reminder, so nobody gets it twice."""
    claimed = set()
    with _open(one_writer=True) as run:
        for r in reminders:
            k = tuple(r["key"])
            if run("INSERT INTO reminders (case_id, deadline_id, due, kind, what, sent_at) "
                   "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING", (*k, r["what"], _now())).rowcount:
                claimed.add(k)
    return claimed


def release_reminders(keys) -> None:
    """The email could not be sent: forget the claim so the next run tries again."""
    with _open() as run:
        for k in keys:
            run("DELETE FROM reminders WHERE case_id = ? AND deadline_id = ? AND due = ? AND kind = ?", tuple(k))


def recent_reminders(limit: int = 10) -> list[dict]:
    with _open() as run:
        return [dict(r) for r in run("SELECT * FROM reminders ORDER BY sent_at DESC, case_id, deadline_id LIMIT ?",
                                     (limit,))]
