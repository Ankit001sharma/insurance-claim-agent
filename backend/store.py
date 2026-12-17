"""The app's own records: cases as the user entered them, the assessment job, and its live progress.
All SQL lives in this file, so Postgres can replace SQLite later without touching anything else.
(The case lifecycle keeps its state separately, in LangGraph's checkpointer: data/app/cases.sqlite.)

    cid = create_case(title, case_input, rejection_date="2025-01-10")   -> "CF-0001"
    set_job(cid, "running"); add_progress(cid, "judge", "decision: contest"); save_assessment(cid, answer)

data/app/ is gitignored: it holds real people's health data.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "app" / "app.sqlite"
JOB_STATUSES = ("queued", "running", "done", "failed")
_ready: set[str] = set()

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, title TEXT NOT NULL, case_input TEXT NOT NULL,
    rejection_date TEXT, job_status TEXT NOT NULL, job_error TEXT, full_assessment TEXT);
CREATE TABLE IF NOT EXISTS progress (
    case_id TEXT NOT NULL, seq INTEGER NOT NULL, at TEXT NOT NULL, agent TEXT NOT NULL, did TEXT NOT NULL,
    details TEXT, PRIMARY KEY (case_id, seq));
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    """A new connection per call (safe across threads). WAL lets the API read while the job writes."""
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    if str(path) not in _ready:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        _ready.add(str(path))
    return conn


def _case(row) -> dict | None:
    if row is None:
        return None
    out = dict(row)
    out["case_input"] = json.loads(out["case_input"])
    out["full_assessment"] = json.loads(out["full_assessment"]) if out["full_assessment"] else None
    return out


def create_case(title: str, case_input: dict, rejection_date: str | None = None) -> str:
    """Store a new case (job queued) and return its id: CF-0001, CF-0002, ..."""
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")              # no two cases can get the same number
        n = conn.execute("SELECT COALESCE(MAX(CAST(SUBSTR(id, 4) AS INTEGER)), 0) + 1 FROM cases").fetchone()[0]
        case_id = f"CF-{n:04d}"
        conn.execute("INSERT INTO cases (id, created_at, title, case_input, rejection_date, job_status) "
                     "VALUES (?, ?, ?, ?, ?, 'queued')",
                     (case_id, _now(), title, json.dumps({**case_input, "id": case_id}), rejection_date))
    return case_id


def get_case(case_id: str) -> dict | None:
    with _connect() as conn:
        return _case(conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone())


def list_cases() -> list[dict]:
    with _connect() as conn:
        return [_case(r) for r in conn.execute("SELECT * FROM cases ORDER BY created_at DESC, id DESC")]


def set_job(case_id: str, status: str, error: str | None = None) -> None:
    if status not in JOB_STATUSES:
        raise ValueError(f"job status must be one of {JOB_STATUSES}")
    with _connect() as conn:
        conn.execute("UPDATE cases SET job_status = ?, job_error = ? WHERE id = ?", (status, error, case_id))


def save_assessment(case_id: str, answer: dict) -> None:
    with _connect() as conn:
        conn.execute("UPDATE cases SET full_assessment = ? WHERE id = ?",
                     (json.dumps({k: v for k, v in answer.items() if k != "trace"}, default=str), case_id))


def add_progress(case_id: str, agent: str, did: str, details: dict | None = None) -> int:
    """Append one step of the assessment; returns its sequence number (1, 2, ...)."""
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        seq = conn.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM progress WHERE case_id = ?",
                           (case_id,)).fetchone()[0]
        conn.execute("INSERT INTO progress VALUES (?, ?, ?, ?, ?, ?)",
                     (case_id, seq, _now(), agent, did, json.dumps(details or {}, default=str)))
    return seq


def get_progress(case_id: str, after_seq: int = 0) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM progress WHERE case_id = ? AND seq > ? ORDER BY seq",
                            (case_id, after_seq)).fetchall()
    return [{**dict(r), "details": json.loads(r["details"] or "{}")} for r in rows]


def clear_progress(case_id: str) -> None:
    """Before a retry: the old steps belong to the failed run."""
    with _connect() as conn:
        conn.execute("DELETE FROM progress WHERE case_id = ?", (case_id,))
