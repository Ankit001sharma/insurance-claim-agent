"""The agent loop, tested with a scripted fake model (no API calls)."""
import json
from types import SimpleNamespace as NS

from backend.agents.single_agent import render_case, run
from evals.cases import load_cases, system_input
from evals.scorer import check_citation, score_case

HIT = {"chunk_id": "star-comp-v24:p4:c8", "doc_id": "star-comp-v24", "doc_title": "Star policy",
       "kind": "policy", "page": 4, "effective_date": "2025", "score": 1.0, "method": "keyword",
       "text": "Hospitalization: Hospitalization means admission in a Hospital for a minimum period of "
               "24 consecutive 'In-patient Care' hours except for specified procedures"}
RULE = {"rule": "policy_24_hour_condition",
        "citation": {"chunk_id": HIT["chunk_id"], "quote": "minimum period of 24 consecutive"}}


def _call(name, args, i):
    return NS(id=f"c{i}", function=NS(name=name, arguments=json.dumps(args)))


def _search(i):
    return NS(content=None, tool_calls=[_call("search_policy_and_rules", {"query": "minimum 24 hours"}, i)])


def _submit(i, grounds, rules, decision="contest"):
    return NS(content=None, tool_calls=[_call("submit_assessment", {
        "decision": decision, "summary": "s", "confidence": "medium", "grounds": grounds, "rules": rules}, i)])


def _fake(script):
    calls = []

    def fake_chat(messages, tools=None, tier="fast", tracker=None):
        calls.append([dict(m) for m in messages])
        return script[len(calls) - 1]
    return fake_chat, calls


def _case(cid):
    return system_input(next(c for c in load_cases() if c["id"] == cid))


def test_valid_answer_is_accepted_with_verified_citations():
    inp = _case("HNR-003")
    good = [{"ground": "active_treatment_given",
             "citation": {"source": "case", "quote": "Treatment given: " + inp["facts"]["treatment_given"]}}]
    fake, _calls = _fake([_search(1), _submit(2, good, [RULE])])
    out = run(inp, chat_fn=fake, search_fn=lambda q, k, kinds=None: [HIT])
    assert out["decision"] == "contest" and out["resubmits"] == 0 and not out["unresolved_problems"]
    assert out["rules"][0]["citation"]["verified"] and out["rules"][0]["citation"]["page"] == 4
    assert check_citation(out["rules"][0]["citation"]) == "verified"
    assert score_case(next(c for c in load_cases() if c["id"] == "HNR-003"), out).rules_recall == 1.0


def test_invalid_answer_is_sent_back_and_fixed():
    inp = _case("HNR-015")   # dates only, next day: 24 hours cannot be confirmed
    bad = [{"ground": "stay_met_24_hours", "citation": {"source": "case", "quote": "Admission: 2009-08-18"}},
           {"ground": "active_treatment_given", "citation": {"source": "case", "quote": "an invented quote"}}]
    fixed = [{"ground": "under_24_hours_not_exempt",
              "citation": {"source": "case", "quote": "Admission: 2009-08-18 | Discharge: 2009-08-19"}}]
    # the corrected answer accepts the rejection, backed by an insurer-side ground
    fake, calls = _fake([_search(1), _submit(2, bad, []), _submit(3, fixed, [RULE], decision="accept")])
    out = run(inp, chat_fn=fake, search_fn=lambda q, k, kinds=None: [HIT])

    rejection = json.loads(calls[2][-1]["content"])          # what the agent was told after submit #1
    problems = " ".join(rejection["fix_these_and_submit_again"])
    assert "stay_met_24_hours" in problems and "invented" not in problems  # names ground, not the quote text
    assert "at least one rule" in problems and "not found word for word" in problems
    assert out["resubmits"] == 1 and not out["unresolved_problems"]
    assert [g["ground"] for g in out["grounds"]] == ["under_24_hours_not_exempt"]


def test_render_case_shows_calculated_stay_and_hides_empty_facts():
    text = render_case(_case("HNR-015"))
    assert "Length of stay (calculated by the system)" in text and "CANNOT be confirmed" in text
    text2 = render_case(_case("HNR-025"))
    assert "21 hours in hospital" in text2
    assert "None" not in render_case(_case("HNR-002"))


def test_system_prompt_lists_every_ground():
    from backend.agents.single_agent import _system_prompt
    from backend.core.vocab import ALL_GROUNDS
    p = _system_prompt()
    assert all(g in p for g in ALL_GROUNDS) and "{patient_grounds}" not in p


def test_misspelled_ground_is_rejected():
    from backend.agents.single_agent import validate
    ans = {"decision": "contest", "rules": [],
           "grounds": [{"ground": "stay_net_24_hours", "citation": {"verified": True}}]}
    assert any("not an allowed ground" in p for p in validate(ans, _case("HNR-002")))
