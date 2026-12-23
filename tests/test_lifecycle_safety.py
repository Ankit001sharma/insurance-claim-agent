"""Audit batch 4 in the lifecycle: one change to a case at a time (B5), a bounded log (B10), and warnings
in plain words without the exception's text (B11). No API calls: fake assessor, drafter and advisor."""
import threading
import time

import pytest

pytest.importorskip("langgraph")

from langgraph.checkpoint.memory import InMemorySaver

from backend.core.clock import set_today
from backend.graph import lifecycle

CASE = {"id": "C-1", "facts": {}, "rejection_reason_as_written": "hospitalisation not required"}
drafted = []


def contest(inp):
    return {"decision": "contest", "summary": "s", "grounds": [], "rules": [], "cost_usd": 0.0,
            "evidence": {"medical": {}}}


def slow_draft(kind, case_input, assessment, status, events=None, note=None, extra_texts=None):
    """Long enough that two requests at once would overlap without a lock."""
    time.sleep(0.3)
    drafted.append((kind, note))
    return {"kind": kind, "subject": "s", "paragraphs": [], "removed": [], "placeholders_left": [],
            "problems": [], "text": f"letter {len(drafted)}", "cost_usd": 0.0}


def no_advice(status, assessment, reply_reading=None):
    return {"explanation": "e", "options": [], "recommendation": None, "dropped": [], "cost_usd": 0.0}


@pytest.fixture(autouse=True)
def fresh():
    drafted.clear()
    lifecycle.use(lifecycle.build(assess_fn=contest, checkpointer=InMemorySaver(), draft_fn=slow_draft,
                                  advise_fn=no_advice))
    set_today("2025-02-20")
    lifecycle.open_case("C-1", CASE, events=[{"kind": "rejection_received", "on": "2025-01-10"}])
    yield
    set_today(None)
    lifecycle.use(None)


# ---------- B5: two requests for one case at the same moment ----------
def test_two_revision_requests_at_once_are_both_kept():
    """A double click on "Request revision": both requests are recorded, one after the other."""
    assert lifecycle.status("C-1")["drafts"]["insurer_complaint"]["version"] == 1
    threads = [threading.Thread(target=lifecycle.request_revision, args=("C-1", "insurer_complaint", note))
               for note in ("shorter", "mention the doctor")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    st = lifecycle.status("C-1")
    revisions = [e for e in st["events"] if e["kind"] == "draft_revision_requested"]
    assert sorted(e["note"] for e in revisions) == ["mention the doctor", "shorter"]
    assert st["drafts"]["insurer_complaint"]["version"] == 3


def test_the_same_event_twice_at_once_is_recorded_once():
    results = []
    threads = [threading.Thread(target=lambda: results.append(
        lifecycle.record_event("C-1", {"kind": "complaint_sent", "on": "2025-01-15"}))) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    kinds = [e["kind"] for e in lifecycle.status("C-1")["events"]]
    assert kinds.count("complaint_sent") == 1
    assert sum(bool(r["status"]["last_error"]) for r in results) == 1      # the second one was refused


# ---------- B10: the log keeps the most recent entries only ----------
def test_the_log_is_capped(monkeypatch):
    monkeypatch.setattr(lifecycle, "LOG_LIMIT", 20)
    first = lifecycle.status("C-1")["log"][0]
    for _ in range(15):
        lifecycle.check("C-1")
    log = lifecycle.status("C-1")["log"]
    assert len(log) == 20
    assert first not in log                                     # the oldest entries were dropped
    assert [x["did"] for x in log[-3:]].count("re-checked") == 1   # the newest are kept


# ---------- B11: a failed draft is explained without the exception's text ----------
def test_a_failed_draft_warns_in_plain_words():
    def broken_draft(*a, **k):
        raise RuntimeError("litellm.APIError: https://generativelanguage.googleapis.com/v1beta key=AIza...")
    lifecycle.use(lifecycle.build(assess_fn=contest, checkpointer=InMemorySaver(), draft_fn=broken_draft,
                                  advise_fn=no_advice))
    st = lifecycle.open_case("C-2", CASE, events=[{"kind": "rejection_received", "on": "2025-01-10"}])
    warnings = " ".join(w["warning"] for w in st["status"]["warnings"])
    assert "Could not draft the insurer complaint" in warnings
    assert "googleapis" not in warnings and "AIza" not in warnings
    failed = [x for x in st["log"] if x.get("did") == "insurer_complaint failed"]
    assert failed and "RuntimeError" in failed[-1]["error"]        # the details stay in the case log


def test_failed_advice_warns_in_plain_words():
    def broken_advice(*a, **k):
        raise RuntimeError("secret detail https://example.internal/x")
    lifecycle.use(lifecycle.build(assess_fn=contest, checkpointer=InMemorySaver(), draft_fn=slow_draft,
                                  advise_fn=broken_advice))
    st = lifecycle.open_case("C-3", CASE, events=[{"kind": "rejection_received", "on": "2025-01-10"}])
    warnings = " ".join(w["warning"] for w in st["status"]["warnings"])
    assert "Could not prepare advice" in warnings and "example.internal" not in warnings
