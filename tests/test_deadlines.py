"""Escalation deadlines: date maths, each stage, and that every quoted rule is really in its document."""
import json
from datetime import date
from pathlib import Path

import pytest

from backend.core.clock import set_today, today
from backend.core.text import norm
from backend.rules.deadlines import RULES, add_months, assess

CHUNKS = Path(__file__).resolve().parents[1] / "data" / "processed" / "chunks.jsonl"


def _by_id(result, key):
    return next(d for d in result["deadlines"] if d["id"] == key)


def _actions(result):
    return [a["action"] for a in result["actions"]]


@pytest.mark.skipif(not CHUNKS.exists(), reason="chunks.jsonl not built")
def test_every_quoted_rule_is_word_for_word_in_its_chunk():
    chunks = {c["id"]: c["text"] for c in map(json.loads, CHUNKS.read_text(encoding="utf-8").splitlines())}
    for key, rule in RULES.items():
        if rule["chunk_id"] is None:
            assert rule.get("source_note"), f"{key}: no chunk and no source note"
            continue
        assert norm(rule["quote"]) in norm(chunks[rule["chunk_id"]]), key


def test_months_clamp_to_month_end():
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert add_months(date(2025, 11, 15), 3) == date(2026, 2, 15)
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)


def test_only_rejected_asks_for_a_complaint_first():
    r = assess([{"kind": "rejection_received", "on": "2025-01-10"}], date(2025, 1, 12))
    assert r["stage"] == "rejected" and _actions(r) == ["send_complaint_to_insurer"] and not r["deadlines"]


def test_no_reply_waits_one_month_then_ombudsman_with_year_from_sending():
    events = [{"kind": "rejection_received", "on": "2025-01-10"}, {"kind": "complaint_sent", "on": "2025-01-15"},
              {"kind": "complaint_received", "on": "2025-01-18"}]
    r = assess(events, date(2025, 2, 5))
    assert _by_id(r, "insurer_reply")["status"] == "overdue"            # 14 days from 18 Jan = 1 Feb
    assert "wait_for_insurer" in _actions(r)                             # Ombudsman only from 18 Feb
    r = assess(events, date(2025, 2, 18))
    assert "file_with_ombudsman" in _actions(r) and "escalate_on_bima_bharosa" in _actions(r)
    assert _by_id(r, "ombudsman_filing")["due"] == "2026-02-15"          # sent 15 Jan + 1 month + 1 year


def test_rejection_reply_opens_ombudsman_at_once_and_flags_missing_ombudsman_details():
    events = [{"kind": "complaint_sent", "on": "2025-03-01"},
              {"kind": "insurer_reply", "on": "2025-03-10", "outcome": "rejected", "ombudsman_details_given": False}]
    r = assess(events, date(2025, 3, 11))
    assert _by_id(r, "insurer_reply")["status"] == "met"
    assert _by_id(r, "ombudsman_filing")["due"] == "2026-03-10"
    assert "file_with_ombudsman" in _actions(r)
    assert any(w["rule"] == "reply_must_name_ombudsman" for w in r["warnings"])
    assert any("received the complaint is not known" in a for a in r["assumptions"])


def test_deadline_warning_close_to_the_limit_and_resolved_case_closes():
    events = [{"kind": "complaint_sent", "on": "2025-03-01"},
              {"kind": "insurer_reply", "on": "2025-03-10", "outcome": "partly"}]
    r = assess(events, date(2026, 2, 20))
    assert any("Ombudsman deadline in 18 day(s)" in w["warning"] for w in r["warnings"])
    r = assess([{"kind": "complaint_sent", "on": "2025-03-01"},
                {"kind": "insurer_reply", "on": "2025-03-05", "outcome": "resolved"}], date(2025, 4, 1))
    assert r["stage"] == "closed_paid" and not r["actions"]


def test_award_deadline_and_penalty_counted_by_code():
    events = [{"kind": "complaint_sent", "on": "2025-01-01"},
              {"kind": "insurer_reply", "on": "2025-01-10", "outcome": "rejected"},
              {"kind": "ombudsman_filed", "on": "2025-02-01"},
              {"kind": "award_received", "on": "2025-04-20", "outcome": "allowed"}]
    r = assess(events, date(2025, 5, 30))
    assert _by_id(r, "ombudsman_award")["status"] == "met"               # due 1 May
    comp = _by_id(r, "award_compliance")
    assert comp["due"] == "2025-05-20" and comp["status"] == "overdue" and comp["days_late"] == 10
    assert r["penalty_due_inr"] == 50000 and r["stage"] == "award_passed"


def test_claim_over_50_lakh_and_late_filing_are_flagged():
    events = [{"kind": "complaint_sent", "on": "2023-01-01"},
              {"kind": "insurer_reply", "on": "2023-01-10", "outcome": "rejected"},
              {"kind": "ombudsman_filed", "on": "2024-03-01"}]
    rules = [w["rule"] for w in assess(events, date(2024, 3, 2), claim_amount_inr=60_00_000)["warnings"]]
    assert "ombudsman_cap_50_lakh" in rules and "ombudsman_delay_condonable" in rules


def test_simulated_clock():
    set_today("2030-01-01")
    assert today() == date(2030, 1, 1)
    set_today(None)
    assert today() != date(2030, 1, 1)
