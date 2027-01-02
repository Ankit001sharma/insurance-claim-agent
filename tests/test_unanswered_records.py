"""The user is warned when an "accept" does not answer a recorded doctor's advice or emergency; the judge is
never sent back for it. Made-up cases, no API calls."""
import pytest

from backend.agents.single_agent import run, unanswered_records, validate
from tests.fakes import empty_findings, scripted, tool_message

ADVISED = {"doctor_advised_admission": True, "diagnosis": "Fever", "treatment_given": "Tests and tablets"}
HIT = {"chunk_id": "p:p1:c1", "doc_id": "star-comp-v24", "doc_title": "Policy", "page": 1,
       "text": "Expenses related to any admission primarily for diagnostics are excluded"}
CASE = {"id": "T-9", "insurer": "X", "rejection_reason_as_written": "evaluation only",
        "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", **ADVISED},
        "insurer_argument": "tests only", "complainant_argument": "I was ill"}


def _accept(summary="Only tests were done.", ground="evaluation_only_no_active_treatment", explanation=None):
    return {"decision": "accept", "summary": summary, "confidence": "medium",
            "grounds": [{"ground": ground, "explanation": explanation,
                         "citation": {"source": "case", "quote": "Treatment given: Tests and tablets"}}],
            "rules": [{"rule": "policy_diagnostic_exclusion",
                       "citation": {"chunk_id": HIT["chunk_id"], "quote": "primarily for diagnostics"}}]}


def test_accept_that_skips_the_doctors_advice_gets_a_warning():
    [problem] = unanswered_records(_accept(), ADVISED)
    assert "a doctor advised admission" in problem
    assert "Check this point before dropping the claim" in problem


@pytest.mark.parametrize("summary", [
    "Although the treating doctor advised admission, only tests were done.",
    "Only tests were done. Admission was recommended, but no treatment needed a hospital.",
    "The physician's advice to admit does not change this: only tablets were given.",
    "The patient was admitted on medical advice, yet only tests followed.",
])
def test_answering_it_in_the_summary_is_enough(summary):
    assert unanswered_records(_accept(summary), ADVISED) == []


def test_answering_it_in_a_ground_is_enough():
    assert unanswered_records(_accept(explanation="The doctor advised admission, but only for tests."), ADVISED) == []
    both = _accept()
    both["grounds"].append({"ground": "doctor_advised_admission"})
    assert unanswered_records(both, ADVISED) == []


@pytest.mark.parametrize("summary", [
    "No doctor advised admission.",
    "The stay was without any doctor's advice.",
    "Admission was not advised.",
    "In order to be payable, medical treatment must be active.",
    "Tests and specialist referrals only.",
    "", None,
])
def test_denying_or_missing_the_record_is_not_an_answer(summary):
    assert len(unanswered_records(_accept(summary), ADVISED)) == 1


@pytest.mark.parametrize("advised", [False, None])
def test_no_recorded_advice_means_nothing_to_answer(advised):
    assert unanswered_records(_accept(), {**ADVISED, "doctor_advised_admission": advised}) == []


def test_contest_is_never_asked():
    assert unanswered_records({**_accept(), "decision": "contest"}, {**ADVISED, "diagnosis": "Emergency"}) == []


def test_recorded_emergency_must_be_answered():
    facts = {"diagnosis": "Chest pain", "treatment_given": "Seen as an emergency; ECG"}
    assert "this was an emergency" in unanswered_records(_accept(), facts)[0]
    assert unanswered_records(_accept("It was an emergency, but only an ECG was done."), facts) == []
    assert len(unanswered_records(_accept("There was no emergency."), facts)) == 1
    for text in ("No emergency; planned tests", "Non-emergency admission", "Not an emergency"):
        assert unanswered_records(_accept(), {"treatment_given": text}) == []


def test_an_emergency_only_the_policyholder_claims_is_not_a_record():
    case = {**CASE, "complainant_argument": "It was an emergency",
            "facts": {**CASE["facts"], "doctor_advised_admission": None}}
    assert unanswered_records(_accept(), case["facts"]) == []


def test_no_doctor_advice_ground_cannot_contradict_the_record():
    bad = _accept(ground="no_doctor_advice_for_admission")
    assert any("'no_doctor_advice_for_admission' is not supported" in p for p in validate(bad, CASE))
    unknown = {**CASE, "facts": {**CASE["facts"], "doctor_advised_admission": None}}
    assert not any("is not supported" in p for p in validate(bad, unknown))


def _run(*answers):
    fake = scripted("submit_assessment", *answers)
    return run(CASE, chat_fn=fake, known_chunks={HIT["chunk_id"]: HIT}), fake


def test_judge_is_not_sent_back_for_it_but_the_user_is_warned():
    assert validate(_accept(), CASE) == validate(_accept("The doctor advised admission, but only for tests."), CASE)
    out, fake = _run(_accept())
    assert len(fake.seen) == 1 and out["resubmits"] == 0 and out["decision"] == "accept"
    [warning] = out["unresolved_problems"]
    assert "a doctor advised admission" in warning


def _team(monkeypatch, answer, verifier_says=()):
    """The whole team with a fixed judge; returns the answer and how often the judge was asked."""
    pytest.importorskip("langgraph")
    from backend.graph import team
    monkeypatch.setenv("TRACING", "off")
    asked = []

    def judge(inp):
        asked.append(1)
        return dict(answer)

    def others(messages, tools=None, tier="fast", tracker=None):
        if tools[-1]["function"]["name"] == "submit_checks":
            return tool_message("submit_checks", {"checks": [], "ignored_records": list(verifier_says)})
        return empty_findings(messages, tools, tier, tracker)
    return team.run(CASE, decide_fn=judge, chat_fn=others), len(asked)


def test_team_warns_the_user_without_asking_the_judge_again(monkeypatch):
    out, asked = _team(monkeypatch, _run(_accept())[0])
    assert asked == 1 and out["decision"] == "accept"
    [warning] = out["unresolved_problems"]
    assert "a doctor advised admission" in warning


def test_team_gives_no_warning_when_the_advice_is_answered(monkeypatch):
    out, asked = _team(monkeypatch, _run(_accept("The doctor advised admission, but only tests were done."))[0])
    assert asked == 1 and out["unresolved_problems"] == []


def test_team_does_not_say_it_twice_when_the_verifier_already_did(monkeypatch):
    out, _ = _team(monkeypatch, _run(_accept())[0], ["- Doctor advised admission: yes"])
    assert len(out["unresolved_problems"]) == 1 and "does not deal with this record" in out["unresolved_problems"][0]
