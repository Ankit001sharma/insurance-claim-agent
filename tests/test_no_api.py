"""Tests must never reach a model or the embedding API (audit B1): conftest.py blocks both."""
import pytest

from backend.core import llm
from backend.knowledge import embed
from tests.conftest import NoApiInTests


def test_a_test_cannot_call_the_chat_model():
    with pytest.raises(NoApiInTests):
        llm.completion(model="x", messages=[{"role": "user", "content": "hi"}])


def test_a_test_cannot_call_the_embedding_api():
    with pytest.raises(NoApiInTests):
        embed.embedding(model="x", input=["hi"])


def test_chat_reports_the_block_instead_of_retrying(monkeypatch):
    """llm.chat treats the block as not retryable: one try per model, no sleeping."""
    monkeypatch.setattr(llm, "MIN_INTERVAL", 0)
    with pytest.raises(NoApiInTests):
        llm.chat([{"role": "user", "content": "hi"}], max_waits=1)


def test_tests_send_nothing_to_langfuse(monkeypatch):
    """Even with Langfuse keys in the environment, no trace leaves a test."""
    from backend.core import tracing
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    assert tracing._langfuse() is None
    with tracing.span("test") as s:
        assert isinstance(s, tracing._NoSpan)
