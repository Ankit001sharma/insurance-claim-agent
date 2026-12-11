"""The agent loop, tested with a scripted fake model (no API calls)."""
import json
from types import SimpleNamespace as NS

from backend.agents.single_agent import run
from evals.cases import load_cases, system_input
from evals.scorer import check_citation

HIT = {"chunk_id": "star-comp-v24:p4:c8", "doc_id": "star-comp-v24", "doc_title": "Star policy",
       "kind": "policy", "page": 4, "effective_date": "2025", "score": 1.0, "method": "keyword",
       "text": "Hospitalization: Hospitalization means admission in a Hospital for a minimum period of "
               "24 consecutive 'In-patient Care' hours except for specified procedures"}


def _call(name, args, i):
    return NS(id=f"c{i}", function=NS(name=name, arguments=json.dumps(args)))


def fake_chat_factory(case_quote):
    script = [
        NS(content=None, tool_calls=[_call("search_policy_and_rules", {"query": "minimum 24 hours"}, 1)]),
        NS(content=None, tool_calls=[_call("submit_assessment", {
            "decision": "contest", "summary": "Stay met the definition.", "confidence": "medium",
            "rules": ["policy_24_hour_condition"],
            "grounds": [
                {"ground": "stay_met_24_hours", "explanation": "x",
                 "citation": {"chunk_id": HIT["chunk_id"], "quote": "minimum period of 24 consecutive"}},
                {"ground": "active_treatment_given", "explanation": "y",
                 "citation": {"source": "case", "quote": case_quote}},
                {"ground": "doctor_advised_admission", "explanation": "invented",
                 "citation": {"source": "case", "quote": "this text is not in the case"}},
            ]}, 2)]),
    ]
    calls = []

    def fake_chat(messages, tools=None, tier="fast", tracker=None):
        calls.append(messages)
        return script[len(calls) - 1]
    return fake_chat, calls


def test_agent_loop_searches_submits_and_verifies_citations():
    case = next(c for c in load_cases() if c["id"] == "HNR-003")
    inp = system_input(case)
    quote = "Treatment given: " + inp["facts"]["treatment_given"] + " | Hours in hospital: 25"
    fake_chat, calls = fake_chat_factory(quote)
    out = run(inp, chat_fn=fake_chat, search_fn=lambda q, k, kinds=None: [HIT])

    assert out["decision"] == "contest" and len(calls) == 2
    g = {x["ground"]: x["citation"] for x in out["grounds"]}
    assert g["stay_met_24_hours"]["verified"] and g["stay_met_24_hours"]["page"] == 4
    assert g["stay_met_24_hours"]["file"].endswith(".pdf")
    assert g["active_treatment_given"]["verified"]
    assert not g["doctor_advised_admission"]["verified"]          # invented quote is caught
    assert check_citation(g["doctor_advised_admission"]) == "quote_not_found"
    assert check_citation(g["active_treatment_given"]) == "verified_case"


def test_system_prompt_lists_every_ground():
    from backend.agents.single_agent import _system_prompt
    from evals.vocab import ALL_GROUNDS
    p = _system_prompt()
    assert all(g in p for g in ALL_GROUNDS) and "{patient_grounds}" not in p


def test_render_case_is_quotable_and_hides_empty_facts():
    from backend.agents.single_agent import render_case
    case = next(c for c in load_cases() if c["id"] == "HNR-002")
    text = render_case(system_input(case))
    assert "Admission: 2009-10-01" in text and "Discharge: 2009-10-05" in text
    assert "Hours in hospital" not in text          # unknown fact left out
    assert "None" not in text
