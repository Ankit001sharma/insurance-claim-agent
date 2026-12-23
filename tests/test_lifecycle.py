"""Case lifecycle: pause, resume, refused events, closing, and surviving a restart (no API calls)."""
import pytest

pytest.importorskip("langgraph")

from langgraph.checkpoint.memory import InMemorySaver

from backend.core.clock import set_today
from backend.graph import lifecycle

CASE = {"id": "C-1", "facts": {}, "rejection_reason_as_written": "hospitalisation not required"}
calls = []
drafted = []          # (kind, note) for every draft the fake drafter wrote


def contest(inp):
    calls.append(inp["id"])
    return {"decision": "contest", "summary": "doctor advised admission", "grounds": [], "rules": [],
            "trace": ["dropped"], "cost_usd": 0.01, "evidence": {"medical": {}}}


def fake_draft(kind, case_input, assessment, status, events=None, note=None, extra_texts=None):
    drafted.append((kind, note))
    return {"kind": kind, "subject": "s", "paragraphs": [], "removed": [], "placeholders_left": [],
            "problems": [], "text": f"letter {len(drafted)}", "cost_usd": 0.0, "seen_assessment": assessment,
            "seen_texts": extra_texts}


advised = []          # stage of every advice given


def fake_advise(status, assessment, reply_reading=None):
    advised.append(status["stage"])
    return {"explanation": "e", "options": [], "recommendation": None, "dropped": [], "cost_usd": 0.0,
            "seen_reading": reply_reading}


def _build(assess_fn=contest, checkpointer=None, draft_fn=fake_draft, advise_fn=fake_advise):
    return lifecycle.build(assess_fn=assess_fn, checkpointer=checkpointer or InMemorySaver(),
                           draft_fn=draft_fn, advise_fn=advise_fn)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("TRACING", "off")
    calls.clear()
    drafted.clear()
    advised.clear()
    lifecycle.use(_build())
    set_today("2025-02-20")
    yield
    set_today(None)
    lifecycle.use(None)


def _actions(st):
    return [a["action"] for a in st["status"]["actions"]]


def test_case_pauses_and_resumes_through_to_the_ombudsman():
    st = lifecycle.open_case("C-1", CASE, events=[{"kind": "rejection_received", "on": "2025-01-10"}])
    assert st["waiting"] and calls == ["C-1"] and "trace" not in st["assessment"]
    assert _actions(st) == ["approve_draft", "send_complaint_to_insurer"]
    st = lifecycle.record_event("C-1", {"kind": "complaint_sent", "on": "2025-01-15"})
    assert st["status"]["stage"] == "complaint_with_insurer"
    assert "file_with_ombudsman" in _actions(st)          # no reply for over a month by 20 Feb
    st = lifecycle.record_event("C-1", {"kind": "ombudsman_filed", "on": "2025-02-20"})
    assert st["status"]["stage"] == "at_ombudsman" and calls == ["C-1"]    # assessed only once


def test_refused_event_is_explained_and_not_recorded():
    lifecycle.open_case("C-1", CASE)
    st = lifecycle.record_event("C-1", {"kind": "insurer_reply", "on": "2025-02-01", "outcome": "rejected"})
    assert st["waiting"] and "needs 'complaint_sent'" in st["status"]["last_error"][0]
    assert st["events"] == []
    st = lifecycle.record_event("C-1", {"kind": "complaint_sent", "on": "2026-01-01"})
    assert "in the future" in st["status"]["last_error"][0]


def test_check_moves_with_the_clock():
    lifecycle.open_case("C-1", CASE, events=[{"kind": "complaint_sent", "on": "2025-02-10"}])
    assert "wait_for_insurer" in _actions(lifecycle.status("C-1"))
    set_today("2025-03-15")
    st = lifecycle.check("C-1")
    assert "file_with_ombudsman" in _actions(st)
    assert next(d for d in st["status"]["deadlines"] if d["id"] == "insurer_reply")["status"] == "overdue"


def test_accept_assessment_advises_against_until_user_decides():
    lifecycle.use(_build(assess_fn=lambda i: {"decision": "accept"}))
    st = lifecycle.open_case("C-2", CASE, events=[{"kind": "rejection_received", "on": "2025-01-10"}])
    assert _actions(st) == ["review_assessment"] and drafted == [] and st["drafts"] == {}
    st = lifecycle.record_event("C-2", {"kind": "decided_to_contest", "on": "2025-02-20"})
    assert _actions(st) == ["approve_draft", "send_complaint_to_insurer"]
    assert drafted == [("insurer_complaint", None)]


def test_closing_ends_the_graph():
    lifecycle.open_case("C-1", CASE)
    st = lifecycle.record_event("C-1", {"kind": "closed_by_user", "on": "2025-02-20"})
    assert not st["waiting"] and st["status"]["stage"] == "closed_by_user"
    with pytest.raises(ValueError):
        lifecycle.record_event("C-1", {"kind": "complaint_sent", "on": "2025-02-20"})


def test_case_survives_a_restart(tmp_path):
    db = tmp_path / "cases.sqlite"
    lifecycle.use(_build(checkpointer=lifecycle.sqlite_saver(db)))
    lifecycle.open_case("C-9", CASE, events=[{"kind": "complaint_sent", "on": "2025-02-01"}])
    lifecycle.use(_build(checkpointer=lifecycle.sqlite_saver(db)))  # "new process"
    st = lifecycle.status("C-9")
    assert st["waiting"] and st["events"][0]["kind"] == "complaint_sent"
    assert lifecycle.list_cases() == ["C-9"] and len(calls) == 1     # not re-assessed after restart


# ---------- drafts ----------
REJECTED = [{"kind": "rejection_received", "on": "2025-01-10"}]


def test_no_complaint_draft_before_the_rejection_is_recorded():
    st = lifecycle.open_case("C-1", CASE)
    assert _actions(st) == ["send_complaint_to_insurer"] and drafted == []
    st = lifecycle.record_event("C-1", REJECTED[0])
    assert drafted == [("insurer_complaint", None)] and st["drafts"]["insurer_complaint"]["version"] == 1


def test_draft_once_redraft_on_revision_then_approve():
    st = lifecycle.open_case("C-1", CASE, events=REJECTED)
    d = st["drafts"]["insurer_complaint"]
    assert d["status"] == "draft" and d["seen_assessment"]["evidence"] == {"medical": {}}   # full answer
    lifecycle.check("C-1")
    assert len(drafted) == 1                                           # a re-check does not re-draft
    st = lifecycle.request_revision("C-1", "insurer_complaint", "Lead with the IV antibiotics")
    assert drafted[-1] == ("insurer_complaint", "Lead with the IV antibiotics")
    assert st["drafts"]["insurer_complaint"]["version"] == 2 and st["drafts"]["insurer_complaint"]["text"] == "letter 2"
    st = lifecycle.approve_draft("C-1", "insurer_complaint")
    d = st["drafts"]["insurer_complaint"]
    assert d["status"] == "approved" and d["approved_on"] == "2025-02-20" and d["version"] == 2
    assert _actions(st) == ["send_complaint_to_insurer"] and len(drafted) == 2
    st = lifecycle.approve_draft("C-1", "insurer_complaint")
    assert "already approved" in st["status"]["last_error"][0]
    st = lifecycle.request_revision("C-1", "insurer_complaint", "Shorter")    # changes after approval
    assert st["drafts"]["insurer_complaint"]["version"] == 3 and st["drafts"]["insurer_complaint"]["status"] == "draft"


def test_drafter_gets_the_claim_amount_given_at_opening():
    seen = []

    def spy(kind, case_input, *args, **kwargs):
        seen.append(case_input["facts"].get("amount_claimed_inr"))
        return fake_draft(kind, case_input, *args, **kwargs)
    lifecycle.use(_build(draft_fn=spy))
    lifecycle.open_case("C-1", CASE, claim_amount_inr=45000, events=REJECTED)
    assert seen == [45000] and CASE["facts"] == {}


def test_draft_events_are_checked():
    st = lifecycle.open_case("C-1", CASE)
    st = lifecycle.approve_draft("C-1", "insurer_complaint")
    assert "no insurer complaint draft" in st["status"]["last_error"][0]
    st = lifecycle.record_event("C-1", {"kind": "draft_approved", "draft": "letter", "on": "2025-02-20"})
    assert "needs the draft" in st["status"]["last_error"][0]
    lifecycle.record_event("C-1", REJECTED[0])
    st = lifecycle.request_revision("C-1", "insurer_complaint", "  ")
    assert "needs a note" in st["status"]["last_error"][0]


def test_sending_without_an_approved_draft_warns_and_ombudsman_draft_follows():
    lifecycle.open_case("C-1", CASE, events=REJECTED)
    st = lifecycle.record_event("C-1", {"kind": "complaint_sent", "on": "2025-01-15"})
    assert any("without an approved draft" in w["warning"] for w in st["status"]["warnings"])
    assert _actions(st)[:2] == ["approve_draft", "file_with_ombudsman"]    # no reply for a month by 20 Feb
    assert st["status"]["actions"][0]["draft"] == "ombudsman_complaint"
    assert [k for k, _ in drafted] == ["insurer_complaint", "ombudsman_complaint"]


def test_advice_only_when_the_stage_changes():
    lifecycle.open_case("C-1", CASE, events=REJECTED)
    assert advised == ["new", "rejected"]
    lifecycle.check("C-1")
    lifecycle.approve_draft("C-1", "insurer_complaint")
    assert advised == ["new", "rejected"]
    st = lifecycle.record_event("C-1", {"kind": "complaint_sent", "on": "2025-01-15"})
    assert advised[-1] == "complaint_with_insurer" and st["advice"]["stage"] == "complaint_with_insurer"


REPLY = "Date: 1 Feb 2025. Your claim stays rejected as treatment was possible on OPD basis."


def test_reply_is_proposed_not_recorded_and_later_drafts_can_quote_it():
    lifecycle.open_case("C-1", CASE, events=REJECTED + [{"kind": "complaint_sent", "on": "2025-01-15"}])
    reading = {"proposed_event": {"kind": "insurer_reply", "on": "2025-02-01", "outcome": "rejected",
                                  "ombudsman_details_given": False, "amount_offered_inr": None}, "reasons": []}
    got = lifecycle.propose_reply("C-1", REPLY, read_fn=lambda text, case_input: reading)
    st = lifecycle.status("C-1")
    assert got is reading and [e["kind"] for e in st["events"]] == ["rejection_received", "complaint_sent"]
    assert st["documents"] == {"insurer_reply": REPLY} and st["reply_reading"] == reading
    st = lifecycle.record_event("C-1", reading["proposed_event"])
    assert st["status"]["stage"] == "insurer_replied" and "amount_offered_inr" not in st["events"][-1]
    assert st["advice"]["seen_reading"] == reading
    d = st["drafts"]["ombudsman_complaint"]           # drafted before the reply, so re-drafted with it
    assert d["version"] == 2 and d["seen_texts"] == {"insurer_reply": REPLY}
    assert drafted[-1] == ("ombudsman_complaint", ("The insurer has replied since the last version: take its "
                                                   "reply into account."))
    lifecycle.check("C-1")
    assert lifecycle.status("C-1")["drafts"]["ombudsman_complaint"]["version"] == 2     # only once


def test_a_failed_draft_is_a_warning_and_is_retried():
    attempts = []

    def flaky(kind, *args, **kwargs):
        attempts.append(kind)
        if len(attempts) == 1:
            raise RuntimeError("network down")
        return fake_draft(kind, *args, **kwargs)
    lifecycle.use(_build(draft_fn=flaky))
    st = lifecycle.open_case("C-1", CASE, events=REJECTED)
    assert st["drafts"] == {} and any(w["warning"] == "Could not draft the insurer complaint. It will be tried "
                                      "again at the next check." for w in st["status"]["warnings"])
    assert any(x.get("error") == "RuntimeError: network down" for x in st["log"])   # details in the case log
    st = lifecycle.check("C-1")
    assert st["drafts"]["insurer_complaint"]["version"] == 1
