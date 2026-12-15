"""Run with: python -m pytest tests -q"""
import json

import pytest

from backend.ingest.pdf_reader import DOCS_FILE, build_chunks


@pytest.fixture(scope="module")
def chunks():
    return build_chunks()


def _find(chunks, phrase):
    phrase = phrase.lower()
    return [c for c in chunks if phrase in " ".join(c.text.split()).lower()]


@pytest.mark.parametrize("phrase, doc_id, page", [
    ("Hospitalization means admission in a Hospital for a minimum period of 24", "star-comp-v24", 4),
    ("Claims Review Committee", "irdai-mc-health-2024", 23),
    ("within one year", "ombudsman-rules-2017", 9),
])
def test_key_rules_are_findable_with_page(chunks, phrase, doc_id, page):
    hits = [c for c in _find(chunks, phrase) if c.doc_id == doc_id]
    assert hits, f"'{phrase}' not found in {doc_id}"
    assert hits[0].page == page


def test_test_sets_are_never_searchable():
    """Award book (dev set) and court judgments (held-out set) must never be in the search index."""
    docs = json.loads(DOCS_FILE.read_text(encoding="utf-8"))["documents"]
    for d in docs:
        assert "awards" not in d["path"] and "heldout" not in d["path"], d["path"]


def test_no_junk_chunks(chunks):
    assert all(60 <= len(c.text) <= 1200 for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)
