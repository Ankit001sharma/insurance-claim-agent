"""Retrieval checks: for each question, the right passage must be in the top 5.

Run with: python -m pytest tests -q
Keyword search is always tested; hybrid search is tested too once embeddings exist.
"""
import pytest

from backend.knowledge import search as search_module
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


def _stored_vector(doc_id: str, page: int) -> tuple:
    """The saved embedding of a chunk on that page: a query vector that needs no API call."""
    chunks, _, vectors = search_module._index()
    i = next(i for i, c in enumerate(chunks) if c["doc_id"] == doc_id and c["page"] == page)
    return tuple(vectors[i])


@pytest.mark.skipif(not EMBED_FILE.exists(), reason="run scripts/build_index.py first")
@pytest.mark.parametrize("question, doc_id, page", QUESTIONS)
def test_hybrid_search_fuses_both_rankings(question, doc_id, page, monkeypatch):
    """Meaning search runs (method "hybrid", not a quiet fall back to keywords) and the fused
    ranking keeps the passage in the top 5. No API: the query vector is a stored one."""
    monkeypatch.setattr(search_module, "_query_vector", lambda q: _stored_vector(doc_id, page))
    hits = search(question, k=5)
    assert hits and all(h["method"] == "hybrid" for h in hits)
    assert _hit(hits, doc_id, page), [(h["doc_id"], h["page"]) for h in hits]


def test_search_uses_keywords_when_the_embedding_api_fails():
    """conftest.py blocks the API, so meaning search is unavailable: keyword results, not an error."""
    search_module._embed_cached.cache_clear()
    hits = search(QUESTIONS[0][0], k=5)
    assert hits and all(h["method"] == "keyword" for h in hits)


@pytest.mark.live
@pytest.mark.skipif(not EMBED_FILE.exists(), reason="run scripts/build_index.py first")
@pytest.mark.parametrize("question, doc_id, page", QUESTIONS)
def test_hybrid_search_finds_passage_live(question, doc_id, page):
    """The real embedding API (one call per question). Run with RUN_LIVE_API=1."""
    hits = search(question, k=5)
    assert hits and hits[0]["method"] == "hybrid", "the embedding API did not answer"
    assert _hit(hits, doc_id, page), [(h["doc_id"], h["page"]) for h in hits]


def test_filters_and_citation_fields():
    hits = search("hospitalization", k=3, kinds=("policy",), use_embeddings=False)
    assert hits and all(h["kind"] == "policy" for h in hits)
    assert {"doc_id", "page", "text", "chunk_id"} <= set(hits[0])
