"""Shared citation checking (no API calls)."""
import pytest

from backend.core.citations import load_chunks, verify

CASE_TEXT = "Facts:\n- Treatment given: IV antibiotics\n- Doctor advised admission: yes"
CHUNKS = {"pol:p4:c8": {"chunk_id": "pol:p4:c8", "doc_title": "Star policy", "page": 4,
                        "text": "Expenses for diagnostics and   evaluation purposes only are excluded"}}


def test_case_quotes_may_join_lines():
    assert verify({"source": "case", "quote": "iv ANTIBIOTICS"}, CASE_TEXT, {}) == \
        {"source": "case", "quote": "iv ANTIBIOTICS"}
    assert verify({"quote": "IV antibiotics | Doctor advised admission: yes"}, CASE_TEXT, {})
    assert verify({"quote": "IV antibiotics | came by ambulance"}, CASE_TEXT, {}) is None
    assert verify({"quote": "  "}, CASE_TEXT, {}) is None and verify("a string", CASE_TEXT, {}) is None


def test_chunk_quotes_must_be_in_that_chunk():
    cit = verify({"chunk_id": "pol:p4:c8", "quote": "diagnostics and evaluation purposes"}, CASE_TEXT, CHUNKS)
    assert cit == {"chunk_id": "pol:p4:c8", "quote": "diagnostics and evaluation purposes", "page": 4,
                   "document": "Star policy"}
    assert verify({"chunk_id": "pol:p4:c8", "quote": "IV antibiotics"}, CASE_TEXT, CHUNKS) is None
    assert verify({"chunk_id": "unknown", "quote": "excluded"}, CASE_TEXT, CHUNKS) is None
    # marked as a case quote: checked against the case, whatever chunk_id says
    assert verify({"source": "case", "chunk_id": "pol:p4:c8", "quote": "IV antibiotics"}, CASE_TEXT, CHUNKS)


def test_named_extra_texts():
    reply = "We regret that the claim is not payable as the treatment could be taken as OPD."
    extra = {"insurer_reply": reply}
    assert verify({"source": "insurer_reply", "quote": "could be taken as OPD"}, CASE_TEXT, {}, extra) == \
        {"source": "insurer_reply", "quote": "could be taken as OPD"}
    assert verify({"source": "insurer_reply", "quote": "IV antibiotics"}, CASE_TEXT, {}, extra) is None


def test_load_chunks_from_the_index():
    got = load_chunks(["ombudsman-rules-2017:p9:c4", "no-such-chunk"])
    if not got:
        pytest.skip("document index not built (data/processed/chunks.jsonl)")
    c = got["ombudsman-rules-2017:p9:c4"]
    assert list(got) == ["ombudsman-rules-2017:p9:c4"] and c["chunk_id"] == "ombudsman-rules-2017:p9:c4"
    assert "court or consumer forum or arbitrator" in c["text"] and c["page"] == 9
