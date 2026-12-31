"""Where cases are kept: the same behaviour on SQLite and on Postgres, across restarts.

The Postgres half needs a throwaway database and is skipped without one:
    docker run -d --rm --name claim-pg-test -e POSTGRES_PASSWORD=test -p 127.0.0.1:55432:5432 postgres:17-alpine
    $env:TEST_POSTGRES_URL = "postgresql://postgres:test@127.0.0.1:55432/postgres"
Each test gets its own schema, dropped afterwards. No model calls (fake agents)."""
import os
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from fastapi.testclient import TestClient

from backend import store
from backend.api import auth, jobs
from backend.api.main import app
from backend.core import db, passwords
from backend.graph import lifecycle
from tests.clients import for_client, store_case

TEST_URL = os.getenv("TEST_POSTGRES_URL", "")
CASE = {
    "insurer": "Star Health", "rejection_date": "2025-01-20",
    "rejection_reason_as_written": "Hospitalisation not justified; treatment could be done as OPD",
    "facts": {"admission": "2025-01-03", "discharge": "2025-01-05", "diagnosis": "Acute gastroenteritis",
              "treatment_given": "IV fluids, 100% bed rest?", "doctor_advised_admission": True,
              "amount_claimed_inr": 48500},
    "insurer_argument": "Oral medicines would have been enough.",
    "complainant_argument": "I could not keep fluids down (₹48,500 spent).",
}


@pytest.fixture(params=["sqlite", "postgres"])
def storage(request, monkeypatch, tmp_path):
    """An empty database of each kind, with fake agents and the lifecycle's normal (default) saver."""
    monkeypatch.setenv("AGENTS_FAKE", "1")
    monkeypatch.setenv("ALLOW_SIMULATED_TODAY", "1")
    monkeypatch.setenv("ALLOW_NO_PASSWORD", "1")
    monkeypatch.setenv("TRACING", "off")
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.setattr("backend.core.llm.completion", lambda *a, **k: pytest.fail("a real model was called"))
    monkeypatch.setattr(jobs, "FAKE_STEP_SECONDS", 0)
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")
    monkeypatch.setattr(lifecycle, "DB_PATH", tmp_path / "cases.sqlite")
    lifecycle.use(None)
    schema = None
    if request.param == "postgres":
        if not TEST_URL:
            pytest.skip("set TEST_POSTGRES_URL to test on Postgres")
        import psycopg
        schema = f"test_{uuid.uuid4().hex[:12]}"
        with psycopg.connect(TEST_URL, autocommit=True) as conn:
            conn.execute(f"CREATE SCHEMA {schema}")
        sep = "&" if "?" in TEST_URL else "?"
        monkeypatch.setenv("POSTGRES_URL", f"{TEST_URL}{sep}options=-csearch_path%3D{schema}")
    yield request.param
    _stop()
    if schema:
        with psycopg.connect(TEST_URL, autocommit=True) as conn:
            conn.execute(f"DROP SCHEMA {schema} CASCADE")


def _stop():
    """What a process exit does: connections gone, nothing remembered in memory."""
    lifecycle.use(None)
    db.close()
    store._ready.clear()


def _finish_jobs():
    jobs._pool.submit(lambda: None).result(timeout=60)


def test_store_keeps_cases_jobs_and_progress(storage):
    first = store_case("local", "Star: ₹ and 100%?", CASE, "2025-01-20")
    second = store_case("local", "Second", CASE)
    assert (first, second) == ("CF-0001", "CF-0002")
    assert store.get_case("local", "CF-9999") is None
    case = store.get_case("local", first)
    assert case["title"] == "Star: ₹ and 100%?" and case["case_input"] == {**CASE, "id": first}
    assert case["job_status"] == "queued" and case["full_assessment"] is None
    assert {c["id"] for c in store.list_cases("local")} == {first, second}

    store.save_assessment("local", first, {"decision": "contest", "trace": ["long"]})
    store.set_job("local", first, "done")
    _stop()
    case = store.get_case("local", first)
    assert case["full_assessment"] == {"decision": "contest"} and case["job_status"] == "done"

    assert [store.add_progress("local", first, "judge", f"step {i}", {"n": i}) for i in range(3)] == [1, 2, 3]
    assert store.add_progress("local", second, "judge", "its own numbers") == 1
    assert [(p["seq"], p["details"]["n"]) for p in store.get_progress("local", first, after_seq=1)] == [(2, 1), (3, 2)]
    store.clear_progress("local", first)
    assert store.get_progress("local", first) == [] and len(store.get_progress("local", second)) == 1


def test_papers_are_kept_with_their_case(storage):
    papers = [{"name": "bill ₹.pdf", "kind": "hospital_bill", "pages": [{"page": 1, "text": "Grand Total\n49,000.00"}]}]
    sources = {"amount_claimed_inr": [{"source": "upload:1", "page": 1, "quote": "49,000.00"}]}
    with_papers = store_case("local", "With", CASE, None, papers, sources)
    typed_in = store_case("local", "Without", CASE)
    _stop()
    assert store.get_uploads("local", with_papers) == {"documents": papers, "fact_sources": sources}
    assert store.get_uploads("local", typed_in) == {"documents": [], "fact_sources": {}}


def test_cases_created_at_the_same_moment_get_different_ids(storage):
    with ThreadPoolExecutor(8) as pool:
        ids = list(pool.map(lambda i: store_case("local", f"Case {i}", CASE), range(20)))
    assert sorted(ids) == [f"CF-{n:04d}" for n in range(1, 21)]


def test_a_reminder_is_claimed_once_even_by_two_runs_at_once(storage):
    case_id = store_case("local", "Reminded", CASE)
    keys = [(case_id, "ombudsman_filing", "2026-02-21", k) for k in ("30d", "7d")]
    rows = [{"key": k, "what": "Last day to complain to the Ombudsman"} for k in keys]
    with ThreadPoolExecutor(4) as pool:
        claims = list(pool.map(lambda _: store.claim_reminders("local", rows), range(4)))
    assert sum(len(c) for c in claims) == 2                        # each key claimed by exactly one run
    assert set().union(*claims) == set(keys) == store.reminders_sent("local")
    store.release_reminders("local", keys[:1])
    assert store.reminders_sent("local") == set(keys[1:])
    assert store.claim_reminders("local", rows) == set(keys[:1])
    recent = store.recent_reminders("local")
    assert len(recent) == 2 and recent[0]["what"] == "Last day to complain to the Ombudsman"


def test_a_case_survives_a_restart_and_carries_on(storage):
    headers = {"X-Simulated-Today": "2025-01-22"}
    with TestClient(app, headers=headers) as client:
        assert client.get("/api/health").json()["storage"] == storage
        case_id = client.post("/api/cases", json=for_client(client, CASE)).json()["id"]
        _finish_jobs()
        case = client.get(f"/api/cases/{case_id}").json()
        assert case["job_status"] == "done", case["job_error"]
        assert client.post(f"/api/cases/{case_id}/drafts/insurer_complaint/approve").status_code == 200
        before = client.get(f"/api/cases/{case_id}").json()
    _stop()
    with TestClient(app, headers=headers) as client:
        after = client.get(f"/api/cases/{case_id}").json()
        assert after == before
        assert after["lifecycle"]["drafts"]["insurer_complaint"]["status"] == "approved"
        r = client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-22"})
        assert r.status_code == 200 and not r.json()["last_error"]
        assert "complaint_sent" in [e["kind"] for e in r.json()["events"]]
        assert lifecycle.list_cases() == [case_id]


def test_an_assessment_cut_off_by_a_restart_can_be_retried(storage):
    """Stopped half way through opening the case: its state is saved, but it is not waiting for anything."""
    case_id = store_case("local", "Cut off", CASE, "2025-01-20")
    store.set_job("local", case_id, "running")

    class Stopped(BaseException):
        """The process died (not an error the drafter could report)."""

    def dies(*a, **k):
        raise Stopped

    from backend.agents.fake import canned_assessment
    agents = lifecycle._fake()
    agents.pop("read_fn")
    lifecycle.use(lifecycle.build(**{**agents, "draft_fn": dies}))
    with pytest.raises(Stopped):
        lifecycle.open_case(case_id, CASE, 48500, assessment=canned_assessment(CASE),
                            events=[{"kind": "rejection_received", "on": "2025-01-20"}])
    _stop()

    with TestClient(app, headers={"X-Simulated-Today": "2025-01-22"}) as client:
        case = client.get(f"/api/cases/{case_id}").json()
        assert case["job_status"] == "failed" and "restarted" in case["job_error"]
        assert client.post(f"/api/cases/{case_id}/retry").status_code == 200
        _finish_jobs()
        case = client.get(f"/api/cases/{case_id}").json()
        assert case["job_status"] == "done", case["job_error"]
        assert case["lifecycle"]["waiting"] and case["lifecycle"]["drafts"]["insurer_complaint"]
        assert [e["kind"] for e in case["lifecycle"]["events"]] == ["rejection_received"]


def test_finished_and_failed_cases_are_left_alone_at_start(storage):
    ids = [store_case("local", s, CASE) for s in store.JOB_STATUSES]
    for case_id, status in zip(ids, store.JOB_STATUSES):
        store.set_job("local", case_id, status, "its own error" if status == "failed" else None)
    assert store.fail_unfinished("restarted") == 2
    assert [(c["job_status"], c["job_error"]) for c in (store.get_case("local", i) for i in ids)] == [
        ("failed", "restarted"), ("failed", "restarted"), ("done", None), ("failed", "its own error")]


def test_cloud_run_storage_is_temporary_only_without_postgres(storage, monkeypatch):
    monkeypatch.setenv("K_SERVICE", "claim-fighter")            # Cloud Run always needs a sign-in
    monkeypatch.setenv("SESSION_SECRET", "s" * 40)
    admin = store.create_advisor("admin@example.com", "Admin", "", passwords.hash_password("correct horse battery"))
    signed_in = {auth.COOKIE: auth.new_token(admin)}
    health = TestClient(app, cookies=signed_in).get("/api/health").json()
    assert health["storage"] == storage and health["storage_temporary"] is (storage == "sqlite")


@pytest.mark.parametrize("url", ["postgresql://me:hunter2@127.0.0.1:1/claims", "postgresql://me:hunter2@[bad/claims"])
def test_an_unreachable_database_stops_the_start_without_showing_the_password(monkeypatch, url):
    pytest.importorskip("psycopg_pool")
    monkeypatch.setenv("POSTGRES_URL", url)
    monkeypatch.setattr(db, "START_TIMEOUT_SECONDS", 0.5)
    with pytest.raises(RuntimeError, match="Cannot connect to Postgres") as e:
        db.pool()
    assert "hunter2" not in str(e.value)
