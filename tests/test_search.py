"""Retrieval checks: for each question, the right passage must be in the top 5.

Run with: python -m pytest tests -q
Keyword search is always tested; hybrid search is tested too once embeddings exist.
"""
import pytest

from backend.knowledge.search import EMBED_FILE, search

QUESTIONS = [
    ("minimum hospitalisation period of 24 hours", "star-comp-v24", 4),
    ("day care treatment less than 24 hours because of technological advancement", "star-comp-v24", 3),
    ("admission only for diagnostics and evaluation excluded", "star-comp-v24", 33),
    ("claim cannot be rejected without approval of claims review committee", "irdai-mc-health-2024", 23),
    ("rejection letter must refer to specific terms and conditions of the policy", "irdai-mc-health-2024", 24),
    ("time limit to file complaint with insurance ombudsman one year", "ombudsman-rules-2017", 9),
]


def _hit(hits, doc_id, page):
    return any(h["doc_id"] == doc_id and h["page"] == page for h in hits)


@pytest.mark.parametrize("question, doc_id, page", QUESTIONS)
def test_keyword_search_finds_passage(question, doc_id, page):
    hits = search(question, k=5, use_embeddings=False)
    assert _hit(hits, doc_id, page), [(h["doc_id"], h["page"]) for h in hits]


@pytest.mark.skipif(not EMBED_FILE.exists(), reason="run scripts/build_index.py first")
@pytest.mark.parametrize("question, doc_id, page", QUESTIONS)
def test_hybrid_search_finds_passage(question, doc_id, page):
    hits = search(question, k=5)
    assert _hit(hits, doc_id, page), [(h["doc_id"], h["page"]) for h in hits]


def test_filters_and_citation_fields():
    hits = search("hospitalization", k=3, kinds=("policy",), use_embeddings=False)
    assert hits and all(h["kind"] == "policy" for h in hits)
    assert {"doc_id", "page", "text", "chunk_id"} <= set(hits[0])
