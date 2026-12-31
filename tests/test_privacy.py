"""Personal details are hidden from the model provider and no case text goes to Langfuse (audit D1).
No API calls: llm.completion is replaced by a fake that records what it was sent."""
import json
from types import SimpleNamespace as NS

import pytest

from backend.agents.document_reader import read_documents
from backend.agents.fake import tool_message
from backend.core import llm, privacy, tracing

LETTER = """Date: 20/01/2025 To, Ms. Asha Verma Pune 411001
Subject: Claim No. NGI/HL/2025/00417, Policy No. 9900/1234/2024
Dear Ms. Verma,
Amount claimed Rs. 48,500/- Amount approved Nil
Reason for rejection: Hospitalisation was not required. The treatment could have been given on an outpatient basis."""
SUMMARY = """Patient name Asha Verma Age / Sex 42 / F  UHID SH-2025-7781
Mobile: +91 98200 12345  Email: asha.verma@example.com
Address: 12 Lakshmi Nagar, Kothrud, Pune
DOB: 14/03/1982  Aadhaar 2345 6789 0123  PAN ABCDE1234F
Date & Time of Admission 03/01/2025 09:40 PM
Consultant Dr. R. Kale, MD (Medicine)
Seen in the emergency department by Dr. Kale, who advised admission for intravenous rehydration and monitoring.
Treatment given: IV Ringer Lactate 3 litres over 24 hours, IV Ceftriaxone 1 g twice daily"""
SECRETS = ["Asha", "Verma", "NGI/HL/2025/00417", "9900/1234/2024", "SH-2025-7781", "98200 12345",
           "asha.verma@example.com", "Lakshmi Nagar", "14/03/1982", "2345 6789 0123", "ABCDE1234F", "Kale"]
KEPT = ["03/01/2025 09:40 PM", "Rs. 48,500/-", "42 / F", "IV Ringer Lactate 3 litres over 24 hours",
        "Hospitalisation was not required", "intravenous rehydration"]


@pytest.fixture(autouse=True)
def masking_on(monkeypatch):
    monkeypatch.delenv("MASK_PERSONAL_DETAILS", raising=False)
    monkeypatch.delenv("TRACE_CONTENT", raising=False)
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.setattr(privacy, "public_values", lambda: frozenset())
    monkeypatch.setattr(llm, "_pace", lambda: None)
    monkeypatch.setattr(llm, "completion_cost", lambda **k: 0.0)
    monkeypatch.setattr(llm.config, "settings", NS(model_fast="test/a", model_strong="test/a", fallback_models=(),
                                                  max_cost_per_case_usd=1.0))


def _model(monkeypatch, answer):
    """A fake provider: records the messages it is sent; answer(messages) gives its reply."""
    sent = []

    def completion(model, messages, **kw):
        sent.append(json.loads(json.dumps(messages)))
        return NS(choices=[NS(message=answer(messages))])
    monkeypatch.setattr(llm, "completion", completion)
    return sent


# ---------- what is found ----------
def test_personal_details_are_found_and_medical_facts_are_not():
    found = {v for _, v in privacy.find(LETTER + "\n" + SUMMARY)}
    for secret in ["Asha Verma", "NGI/HL/2025/00417", "9900/1234/2024", "SH-2025-7781", "+91 98200 12345",
                   "asha.verma@example.com", "12 Lakshmi Nagar, Kothrud, Pune", "14/03/1982", "2345 6789 0123",
                   "ABCDE1234F", "R. Kale", "Kale"]:
        assert secret in found, secret
    assert not any(kept in value or value in kept for value in found for kept in KEPT)


@pytest.mark.parametrize("text", ["Basic Sum Insured: Basic Sum Insured means the sum", "clause 4.2 of the policy",
                                  "Insurer Name: Star Health", "co-payment of 10%", "IV fluids for 24 hours",
                                  "Date of Admission: 03/01/2025", "Amount claimed Rs. 48,500"])
def test_ordinary_policy_and_medical_text_is_left_alone(text):
    assert privacy.find(text) == []


# ---------- what the provider is sent, and what comes back ----------
def test_the_provider_sees_placeholders_and_the_agent_sees_real_values(monkeypatch):
    def answer(messages):
        seen = messages[-1]["content"]
        claim = seen.split("Claim No. ")[1].split(",")[0]                # a placeholder, as the model saw it
        name = seen.split("Dear Ms. ")[1].split(",")[0]
        return NS(content=f"The claim {claim} of Ms. {name} was rejected.",
                  tool_calls=[NS(id="1", function=NS(name="submit", arguments=json.dumps({"claim": claim, "who": name})))])
    sent = _model(monkeypatch, answer)
    message = llm.chat([{"role": "system", "content": "Read the letter."}, {"role": "user", "content": LETTER}])
    seen = json.dumps(sent)
    assert not [s for s in ["Asha", "Verma", "NGI/HL/2025/00417", "9900/1234/2024"] if s in seen]
    assert "[ID_NUMBER_1]" in seen and "[PERSON_1]" in seen and "Rs. 48,500/-" in seen
    assert message.content == "The claim NGI/HL/2025/00417 of Ms. Verma was rejected."
    assert json.loads(message.tool_calls[0].function.arguments) == {"claim": "NGI/HL/2025/00417", "who": "Verma"}


def test_a_citation_quoted_with_a_placeholder_still_matches_its_source(monkeypatch):
    """The document reader drops any fact whose quote is not in the paper: so the fact surviving proves the
    real words went back in exactly."""
    def answer(messages):
        seen = messages[-1]["content"]
        line = next(x for x in seen.splitlines() if "advised admission" in x)
        assert "Kale" not in line and "[DOCTOR_" in line
        return tool_message("submit_facts", {"facts": [
            {"field": "doctor_advised_admission", "document": 1, "value": line, "quote": line}]})
    _model(monkeypatch, answer)
    found = read_documents([{"name": "summary.pdf", "kind": "discharge_summary",
                             "pages": [{"page": 1, "text": SUMMARY}]}], chat_fn=llm.chat)
    fact = next(f for f in found["facts"] if f["field"] == "doctor_advised_admission")
    assert "by Dr. Kale, who advised admission" in fact["citations"][0]["quote"]
    assert found["dropped"] == 0


def test_placeholders_stay_the_same_across_turns(monkeypatch):
    sent = _model(monkeypatch, lambda messages: NS(content="noted", tool_calls=None))
    messages = [{"role": "user", "content": SUMMARY}]
    llm.chat(messages)
    messages += [{"role": "assistant", "content": "The patient Asha Verma was seen by Dr. Kale."},
                 {"role": "user", "content": "Write to Ms. Verma at asha.verma@example.com."}]
    llm.chat(messages)
    first, second = sent
    assert second[0] == first[0]                                       # the same paper, the same placeholders
    assert "Asha" not in json.dumps(second) and "example.com" not in json.dumps(second)


def test_text_that_already_looks_like_a_placeholder_is_not_changed(monkeypatch):
    _model(monkeypatch, lambda messages: NS(content=messages[-1]["content"], tool_calls=None))
    text = "The form says [PERSON_1] in the name box. Patient name Asha Verma"
    assert llm.chat([{"role": "user", "content": text}]).content == text


def test_public_values_from_the_knowledge_base_are_not_hidden(monkeypatch):
    monkeypatch.setattr(privacy, "public_values", lambda: frozenset({"oio.pune@cioins.co.in"}))
    sent = _model(monkeypatch, lambda messages: NS(content="ok", tool_calls=None))
    llm.chat([{"role": "user", "content": "Write to oio.pune@cioins.co.in for Patient name Asha Verma"}])
    assert "oio.pune@cioins.co.in" in json.dumps(sent) and "Asha" not in json.dumps(sent)


def test_masking_can_be_turned_off_locally_but_not_on_cloud_run(monkeypatch):
    monkeypatch.setenv("MASK_PERSONAL_DETAILS", "off")
    assert privacy.mask_messages([{"role": "user", "content": LETTER}])[0][0]["content"] == LETTER
    monkeypatch.setenv("K_SERVICE", "claim-fighter")
    assert "Asha" not in privacy.mask_messages([{"role": "user", "content": LETTER}])[0][0]["content"]


# ---------- Langfuse ----------
@pytest.fixture
def trace(monkeypatch):
    """A fake Langfuse: records everything each observation is given."""
    got = []

    class Obs:
        def __init__(self, kw):
            self.kw = kw

        def update(self, **kw):
            got.append(kw)

    class Client:
        def start_as_current_observation(self, **kw):
            got.append(kw)
            obs = Obs(kw)
            return NS(__enter__=lambda: obs, __exit__=lambda *a: None)
    monkeypatch.setattr(tracing, "_langfuse", lambda: Client())
    return got


def _ask(monkeypatch):
    _model(monkeypatch, lambda messages: tool_message("submit", {"quote": "Seen by Dr. Kale for vomiting"}))
    llm.chat([{"role": "user", "content": SUMMARY}])


def test_model_calls_send_no_text_to_langfuse(monkeypatch, trace):
    _ask(monkeypatch)
    recorded = json.dumps(trace, default=str)
    assert not [s for s in [*SECRETS, *KEPT, "vomiting"] if s in recorded]
    assert trace[0]["metadata"] == {"messages_in_conversation": 1, "tools_called": ["submit"]}


def test_trace_content_on_sends_masked_text_and_is_ignored_on_cloud_run(monkeypatch, trace):
    monkeypatch.setenv("TRACE_CONTENT", "on")
    _ask(monkeypatch)
    recorded = json.dumps(trace, default=str)
    assert "IV Ringer Lactate" in recorded and "vomiting" in recorded
    assert not [s for s in SECRETS if s in recorded]                  # even then, masked
    trace.clear()
    monkeypatch.setenv("K_SERVICE", "claim-fighter")
    _ask(monkeypatch)
    assert "IV Ringer Lactate" not in json.dumps(trace, default=str)


def test_a_failed_step_records_the_error_type_only(trace):
    with pytest.raises(ValueError), tracing.span("step"):
        raise ValueError("Patient name Asha Verma could not be read")
    assert "Asha" not in json.dumps(trace, default=str) and trace[-1]["status_message"] == "ValueError"


def test_team_steps_record_the_shape_of_their_output_not_its_text(trace):
    pytest.importorskip("langgraph")
    from backend.graph import team
    node = team._traced("medical", lambda cf: {"case_text": SUMMARY, "medical_findings": {
        "findings": [{"quote": "Seen by Dr. Kale"}], "summary": "Dehydration with vomiting", "steps": 3}})
    node({"next_step": "medical"})
    recorded = json.dumps(trace, default=str)
    assert "Kale" not in recorded and "vomiting" not in recorded
    assert trace[-1]["output"] == {"medical_findings": {"findings": "1 items", "summary": "text, 25 characters",
                                                        "steps": 3}}


# ---------- the patient's name given on the case: hidden even with no label or title ----------
NAMED = "My husband Ramesh could not keep fluids down. RAMESH KUMAR VERMA was admitted; Dear Mrs. Kulkarni."


def test_a_known_name_is_hidden_wherever_it_appears(monkeypatch):
    sent = _model(monkeypatch, lambda messages: NS(content="Ramesh's claim: [PERSON_1], [PERSON_3]", tool_calls=None))
    with privacy.known_names("ramesh kumar verma"):
        message = llm.chat([{"role": "user", "content": NAMED}])
    seen = json.dumps(sent)
    assert not [s for s in ["Ramesh", "RAMESH", "VERMA", "KUMAR", "Kulkarni"] if s in seen]
    assert "Mrs." in seen and "fluids" in seen
    # as typed is [PERSON_1], then Title Case and CAPITALS, then the parts: each goes back exactly
    assert message.content == "Ramesh's claim: ramesh kumar verma, RAMESH KUMAR VERMA"


def test_a_title_typed_with_the_name_is_not_hidden_as_a_word():
    with privacy.known_names("Mrs. Asha Verma"):
        hidden, _ = privacy.mask_messages([{"role": "user", "content": "Mrs. Asha Verma and Mrs Kale"}])
    assert hidden[0]["content"].startswith("[PERSON_1] and Mrs ")


def test_the_name_is_hidden_only_inside_its_own_case(monkeypatch):
    sent = _model(monkeypatch, lambda messages: NS(content="ok", tool_calls=None))
    with privacy.known_names("Ramesh Verma"):
        llm.chat([{"role": "user", "content": "Ramesh was admitted"}])
    llm.chat([{"role": "user", "content": "Ramesh was admitted"}])          # another case, no name given
    assert "Ramesh" not in json.dumps(sent[0]) and "Ramesh" in json.dumps(sent[1])


def test_the_team_never_sends_the_patient_name(monkeypatch):
    pytest.importorskip("langgraph")
    from backend.graph import team
    empty = {"findings": [], "passages": [], "points": [], "answers": [], "concede": [], "checks": []}
    sent = _model(monkeypatch, lambda messages: None)
    monkeypatch.setattr(llm, "completion", lambda model, messages, tools=None, **kw: (
        sent.append(json.loads(json.dumps(messages))),
        NS(choices=[NS(message=tool_message(tools[-1]["function"]["name"], empty))]))[1])
    case = {"id": "T-1", "patient_name": "Ramesh Verma", "rejection_reason_as_written": "hospitalisation not required",
            "facts": {"admission": "2024-01-01", "discharge": "2024-01-03", "diagnosis": "fever"},
            "insurer_argument": "Mr. Verma was stable", "complainant_argument": "Ramesh could not keep fluids down"}
    team.run(case, decide_fn=lambda inp: {"decision": "contest", "grounds": [], "rules": [], "cost_usd": 0.0},
             search_fn=lambda *a, **k: [])
    assert sent and "fluids" in json.dumps(sent)
    assert "Ramesh" not in json.dumps(sent) and "Verma" not in json.dumps(sent)


def test_drafts_advice_and_reply_reading_run_with_the_patient_name_hidden():
    pytest.importorskip("langgraph")
    from langgraph.checkpoint.memory import InMemorySaver

    from backend.core.clock import set_today
    from backend.graph import lifecycle
    seen = []

    def draft(kind, case_input, assessment, status, events=None, note=None, extra_texts=None):
        seen.append(("draft", privacy.active_names()))
        return {"kind": kind, "subject": "s", "paragraphs": [], "removed": [], "placeholders_left": [],
                "problems": [], "text": "letter", "cost_usd": 0.0}

    def advise(status, assessment, reply_reading=None):
        seen.append(("advise", privacy.active_names()))
        return {"explanation": "e", "options": [], "recommendation": None, "dropped": [], "cost_usd": 0.0}

    def read(text, case_input):
        seen.append(("read", privacy.active_names()))
        return {"outcome": "rejected", "proposed_event": {"kind": "insurer_reply", "on": "2025-02-10",
                                                          "outcome": "rejected"}}
    lifecycle.use(lifecycle.build(assess_fn=lambda inp: {"decision": "contest", "summary": "s", "grounds": [],
                                                         "rules": [], "cost_usd": 0.0, "evidence": {"medical": {}}},
                                  checkpointer=InMemorySaver(), draft_fn=draft, advise_fn=advise))
    set_today("2025-02-20")
    try:
        lifecycle.open_case("C-1", {"id": "C-1", "patient_name": "Ramesh Verma", "facts": {},
                                    "rejection_reason_as_written": "hospitalisation not required"},
                            events=[{"kind": "rejection_received", "on": "2025-01-10"},
                                    {"kind": "complaint_sent", "on": "2025-01-20"}])
        lifecycle.propose_reply("C-1", "We have reviewed your complaint.", read_fn=read)
    finally:
        set_today(None)
        lifecycle.use(None)
    assert {kind for kind, _ in seen} == {"draft", "advise", "read"}
    assert all(names == ("Ramesh Verma",) for _, names in seen), seen
    assert privacy.active_names() == ()


def test_the_document_reader_proposes_the_patient_name_without_seeing_it(monkeypatch):
    def answer(messages):
        line = next(x for x in messages[-1]["content"].splitlines() if x.startswith("Patient name"))
        return tool_message("submit_facts", {"facts": [
            {"field": "patient_name", "document": 1, "value": line.split()[2], "quote": line}]})
    sent = _model(monkeypatch, answer)
    documents = [{"name": "summary.pdf", "kind": "discharge_summary", "pages": [{"page": 1, "text": SUMMARY}]}]
    found = read_documents(documents, chat_fn=llm.chat)
    assert "Asha" not in json.dumps(sent)
    fact = next(f for f in found["facts"] if f["field"] == "patient_name")
    assert fact["value"] == "Asha Verma" and fact["citations"][0]["quote"].startswith("Patient name Asha Verma")


def test_a_case_keeps_the_patient_name_and_limits_its_length(monkeypatch, tmp_path):
    pytest.importorskip("fastapi")
    pytest.importorskip("langgraph")
    from tests.clients import for_client
    from tests.test_api import CASE, _create, make_client
    client = next(make_client(monkeypatch, tmp_path))
    case_id = _create(client, {**CASE, "patient_name": "Asha Verma"})
    detail = client.get(f"/api/cases/{case_id}").json()
    assert detail["case_input"]["patient_name"] == "Asha Verma" and "Asha" not in detail["case_text"]
    assert client.post("/api/cases", json={**for_client(client, CASE), "patient_name": "x" * 201}).status_code == 422
