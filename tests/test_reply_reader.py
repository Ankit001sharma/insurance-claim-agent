"""Reply reader and the date/amount parsers, with scripted fake models (no API calls)."""
import json
from datetime import date
from types import SimpleNamespace as NS

import pytest

from backend.agents.reply_reader import read_reply
from backend.rules.parse import parse_amounts, parse_date

CASE = {"id": "T-1", "insurer": "Star Health", "rejection_reason_as_written": "Hospitalisation not justified",
        "facts": {"admission": "2025-01-03", "discharge": "2025-01-05", "amount_claimed_inr": 48500}}
REPLY = """Ref: GRV/2025/118                                   Date: 18th March 2025
Dear Sir,
We have reviewed your grievance. The admission was primarily for investigation and evaluation, and the
treatment could have been taken on an OPD basis. However, as a goodwill gesture we offer Rs. 30,000/- as
full and final settlement. If you are not satisfied you may approach the Insurance Ombudsman, Chennai,
at bimalokpal.chennai@cioins.co.in."""


def _model(args):
    return lambda messages, tools=None, tier="fast", tracker=None: NS(content=None, tool_calls=[
        NS(id="c1", function=NS(name="submit_reading", arguments=json.dumps(args)))])


GOOD = {"outcome": "partly", "amount_offered_inr": 30000, "amount_quote": "Rs. 30,000/-",
        "ombudsman_details_given": True, "reply_date_text": "18th March 2025",
        "reasons": [{"reason": "admitted for evaluation", "quote": "primarily for investigation and evaluation", "new": True},
                    {"reason": "OPD possible", "quote": "could have been taken on an OPD basis", "new": False}]}


@pytest.mark.parametrize("text,expected", [
    ("03/01/2025", date(2025, 1, 3)), ("3 Jan 2025", date(2025, 1, 3)), ("3rd January 2025", date(2025, 1, 3)),
    ("2025-01-03", date(2025, 1, 3)), ("03-01-25", date(2025, 1, 3)), ("January 3, 2025", date(2025, 1, 3)),
    ("Date: 18th March 2025", date(2025, 3, 18)), ("31/02/2025", None), ("last Tuesday", None), ("", None)])
def test_dates_parsed_by_code(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Rs. 30,000/-", [30000.0]), ("INR 1,48,500.50", [148500.5]), ("₹48500", [48500.0]),
    ("30,000/- only", [30000.0]), ("Rs 1.5 lakh", [150000.0]), ("rupees 500 and Rs 700", [500.0, 700.0]),
    ("clause 4.1 of 2025", [])])
def test_amounts_parsed_by_code(text, expected):
    assert parse_amounts(text) == expected


def test_a_good_reading_proposes_the_event():
    r = read_reply(REPLY, CASE, chat_fn=_model(GOOD))
    assert r["proposed_event"] == {"kind": "insurer_reply", "on": "2025-03-18", "outcome": "partly",
                                   "ombudsman_details_given": True, "amount_offered_inr": 30000.0}
    assert r["needs_confirmation"] == [] and r["dropped"] == 0
    assert [g["reason"] for g in r["new_grounds"]] == ["admitted for evaluation"]
    assert r["reasons"][0]["citation"] == {"source": "insurer_reply", "quote": "primarily for investigation and evaluation"}


def test_made_up_reason_is_dropped():
    args = {**GOOD, "reasons": GOOD["reasons"] + [{"reason": "pre-existing disease", "quote": "pre-existing disease"}]}
    r = read_reply(REPLY, CASE, chat_fn=_model(args))
    assert r["dropped"] == 1 and len(r["reasons"]) == 2


def test_amount_mismatch_is_flagged_and_the_letter_wins():
    r = read_reply(REPLY, CASE, chat_fn=_model({**GOOD, "amount_offered_inr": 3000}))
    assert r["amount_offered_inr"] == 30000.0
    assert any("Rs 30,000" in c and "Rs 3,000" in c for c in r["needs_confirmation"])


def test_amount_quote_not_in_letter_is_not_used():
    r = read_reply(REPLY, CASE, chat_fn=_model({**GOOD, "amount_quote": "Rs. 35,000/-"}))
    assert r["amount_offered_inr"] is None and any("not in the letter" in c for c in r["needs_confirmation"])


def test_date_comes_from_code_and_unreadable_date_needs_confirmation():
    r = read_reply(REPLY, CASE, chat_fn=_model({**GOOD, "reply_date_text": "mid March"}))
    assert r["proposed_event"]["on"] is None and any("date" in c for c in r["needs_confirmation"])
    # a date that is not written in the letter is not trusted either
    r = read_reply(REPLY, CASE, chat_fn=_model({**GOOD, "reply_date_text": "20th March 2025"}))
    assert r["proposed_event"]["on"] is None


def test_ombudsman_details_checked_against_the_letter():
    no_mention = REPLY.split("If you are")[0]
    r = read_reply(no_mention, CASE, chat_fn=_model(GOOD))
    assert r["ombudsman_details_given"] is False
    r = read_reply(REPLY, CASE, chat_fn=_model({**GOOD, "ombudsman_details_given": False}))
    assert any("mentions the Ombudsman" in c for c in r["needs_confirmation"])


def test_unclear_outcome_and_no_tool_call():
    r = read_reply(REPLY, CASE, chat_fn=_model({**GOOD, "outcome": "maybe"}))
    assert r["outcome"] == "unclear" and r["proposed_event"]["outcome"] is None
    silent = lambda messages, tools=None, tier="fast", tracker=None: NS(content="I think it is rejected", tool_calls=None)
    r = read_reply(REPLY, CASE, chat_fn=silent)
    assert r["outcome"] == "unclear" and r["reasons"] == [] and r["proposed_event"]["on"] is None
