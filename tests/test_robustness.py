"""Tests for the code-review fixes of 15 Dec (budget cap, resume, search fallback, bad model output,
validation, length of stay, index model check). No API calls: everything external is faked."""
import json
from types import SimpleNamespace as NS

import pytest

import backend.core.llm as llm
import backend.knowledge.search as search_mod
from backend.agents.single_agent import _items, validate
from backend.rules.stay import stay_facts
from evals.cases import load_cases, system_input


# ---------- A1: the budget cap stops the case and never tries another model ----------
def test_budget_cap_stops_without_trying_fallback(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.config, "settings", NS(model_fast="gemini/a", model_strong="gemini/a",
                                            fallback_models=("gemini/b",)))
    monkeypatch.setattr(llm, "_pace", lambda: None)
    monkeypatch.setattr(llm, "completion", lambda model, **k: calls.append(model) or
                        NS(choices=[NS(message=NS(content="hi", tool_calls=None))]))
    monkeypatch.setattr(llm, "completion_cost", lambda **k: 1.0)
    tracker = llm.CostTracker(cap_usd=0.5)
    with pytest.raises(llm.BudgetExceeded):
        llm.chat([{"role": "user", "content": "x"}], tracker=tracker)
    assert calls == ["gemini/a"]            # fallback model "gemini/b" was NOT called
    assert tracker.models == ["gemini/a"]


def test_rate_limit_waits_then_retries_same_model(monkeypatch):
    calls = []

    class FakeRateLimit(llm.RateLimitError):
        """Real LiteLLM's RateLimitError needs provider/model arguments; this stand-in only needs a message."""
        def __init__(self, message):
            Exception.__init__(self, message)
            self.message = message

        def __str__(self):
            return self.message

    def fake_completion(model, **k):
        calls.append(model)
        if len(calls) == 1:
            raise FakeRateLimit("per minute limit; Please retry in 0.0s")
        return NS(choices=[NS(message=NS(content="ok", tool_calls=None))])
    monkeypatch.setattr(llm.config, "settings", NS(model_fast="gemini/a", model_strong="gemini/a",
                                            fallback_models=("gemini/b",)))
    monkeypatch.setattr(llm, "_pace", lambda: None)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm, "completion", fake_completion)
    monkeypatch.setattr(llm, "completion_cost", lambda **k: 0.0)
    assert llm.chat([{"role": "user", "content": "x"}]).content == "ok"
    assert calls == ["gemini/a", "gemini/a"]


# ---------- A2: --resume re-runs cases that failed, reuses cases that finished ----------
def test_resume_retries_failed_cases(monkeypatch, tmp_path):
    import evals.run_eval as run_eval
    attempts = {}

    def flaky(inp):
        attempts[inp["id"]] = attempts.get(inp["id"], 0) + 1
        if inp["id"] == "HNR-002" and attempts[inp["id"]] == 1:
            raise RuntimeError("daily quota used up")
        return {"decision": "contest", "grounds": [], "rules": []}
    monkeypatch.setattr(run_eval, "RUNS_DIR", tmp_path)
    monkeypatch.setitem(run_eval.SYSTEMS, "flaky", flaky)

    first = run_eval.run("flaky", limit=2)
    assert first["summary"]["errors"] == 1
    second = run_eval.run("flaky", limit=2, resume=True)
    assert second["summary"]["errors"] == 0
    assert attempts == {"HNR-001": 1, "HNR-002": 2}      # only the failed case was run again


# ---------- A3: search falls back to keywords when the embedding API fails ----------
def test_search_falls_back_to_keywords_when_embedding_fails(monkeypatch):
    chunks = [{"id": "d:p1:c1", "doc_id": "d", "doc_title": "D", "kind": "policy", "page": 1,
               "effective_date": "2025", "text": "hospitalization means admission for 24 hours"},
              {"id": "d:p2:c1", "doc_id": "d", "doc_title": "D", "kind": "policy", "page": 2,
               "text": "cumulative bonus increases the sum insured", "effective_date": "2025"}]
    bm25 = search_mod.BM25([search_mod.tokenize(c["text"]) for c in chunks])
    monkeypatch.setattr(search_mod, "_index", lambda: (chunks, bm25, [[1.0, 0.0], [0.0, 1.0]]))

    def broken(q):
        raise RuntimeError("quota")
    monkeypatch.setattr(search_mod, "_embed_cached", broken)
    hits = search_mod.search("hospitalization 24 hours", k=1)
    assert hits[0]["chunk_id"] == "d:p1:c1" and hits[0]["method"] == "keyword"


# ---------- A4: malformed model output never crashes ----------
def test_items_cleans_untrusted_model_output():
    out = _items(["doctor_advised_admission", {"ground": None}, 42, {"ground": "x", "citation": "bad"}], "ground")
    assert out[0] == {"ground": "doctor_advised_admission", "citation": {}}
    assert out[1]["ground"] == "" and out[2]["citation"] == {}
    assert len(out) == 3 and _items("not a list", "ground") == []


# ---------- A5: grounds required and consistent with the decision ----------
def _case(cid):
    return system_input(next(c for c in load_cases() if c["id"] == cid))


def _ok(ground):
    return {"ground": ground, "citation": {"verified": True}}


RULE_OK = [{"rule": "policy_24_hour_condition", "citation": {"verified": True, "chunk_id": "x"}}]


def test_validate_requires_grounds():
    p = validate({"decision": "contest", "grounds": [], "rules": RULE_OK}, _case("HNR-001"))
    assert any("Give 1 to 4 grounds" in x for x in p)


def test_validate_decision_must_match_grounds():
    p = validate({"decision": "contest", "grounds": [_ok("treatment_possible_as_opd")], "rules": RULE_OK},
                 _case("HNR-001"))
    assert any("no ground supports contesting" in x for x in p)
    p = validate({"decision": "accept", "grounds": [_ok("doctor_advised_admission")], "rules": RULE_OK},
                 _case("HNR-001"))
    assert any("no ground supports the insurer" in x for x in p)
    p = validate({"decision": "contest", "grounds": [_ok("doctor_advised_admission"), _ok("nursing_care_only")],
                  "rules": RULE_OK}, _case("HNR-001"))
    assert p == []                                         # mixed grounds are fine (partial wins)


# ---------- A6: length of stay edge cases ----------
def test_same_day_discharge_is_under_24_hours():
    s = stay_facts("2009-08-18", "2009-08-18")
    assert s["met_24h"] is False and "same day" in s["text"]


def test_impossible_dates_are_flagged():
    assert "look wrong" in stay_facts("2009-08-19", "2009-08-18")["text"]
    assert "look wrong" in stay_facts("2009-08-18 10:00", "2009-08-18 09:00")["text"]
    assert stay_facts("2009-08-19", "2009-08-18")["met_24h"] is None


# ---------- B8: the meaning index is ignored if another embedding model built it ----------
def test_index_built_by_other_model_is_not_used(monkeypatch, tmp_path):
    chunk = {"id": "d:p1:c1", "doc_id": "d", "doc_title": "D", "kind": "policy", "page": 1,
             "effective_date": "2025", "text": "hospitalization"}
    cf, ef = tmp_path / "chunks.jsonl", tmp_path / "embeddings.json"
    cf.write_text(json.dumps(chunk) + "\n", encoding="utf-8")
    ef.write_text(json.dumps({"model": "other/model", "chunk_ids": ["d:p1:c1"], "vectors": [[1.0]]}),
                  encoding="utf-8")
    monkeypatch.setattr(search_mod, "CHUNKS_FILE", cf)
    monkeypatch.setattr(search_mod, "EMBED_FILE", ef)
    search_mod._index.cache_clear()
    try:
        assert search_mod._index()[2] is None
    finally:
        search_mod._index.cache_clear()


# ---------- runner stops early when the API cannot be reached ----------
def test_runner_stops_after_repeated_network_errors(monkeypatch, tmp_path):
    import evals.run_eval as run_eval
    tried = []

    def offline(inp):
        tried.append(inp["id"])
        raise RuntimeError("litellm.APIConnectionError: GeminiException - [Errno 11001] getaddrinfo failed")
    monkeypatch.setattr(run_eval, "RUNS_DIR", tmp_path)
    monkeypatch.setitem(run_eval.SYSTEMS, "offline", offline)
    run_eval.run("offline", limit=10)
    assert len(tried) == run_eval.MAX_NETWORK_FAILURES      # stopped, did not try all 10
