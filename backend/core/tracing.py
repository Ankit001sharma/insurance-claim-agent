"""Langfuse tracing, optional: with no keys (or no package) every call here does nothing.

    with case_trace(case_id, system="team"):
        with span("research", input=...) as s:
            ...
            s.update(output=...)

Model calls are recorded by backend.core.llm.chat as "generation" observations inside the current span.
Keys come from .env: LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL.
"""
import os
from contextlib import contextmanager

from backend.core.config import settings  # noqa: F401  (loads .env)

_client = None
_tried = [False]


def _langfuse():
    """The Langfuse client, or None if tracing is off. Never raises."""
    global _client
    if _tried[0]:
        return _client
    _tried[0] = True
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None
    if os.getenv("TRACING", "on").lower() == "off":
        return None
    try:
        from langfuse import get_client
        _client = get_client()
    except Exception as e:
        print(f"  (tracing off: {e})")
        _client = None
    return _client


class _NoSpan:
    def update(self, **kwargs):
        pass


@contextmanager
def span(name: str, as_type: str = "span", **kwargs):
    """One step in a trace. as_type: span, agent, tool, generation, chain, evaluator, retriever."""
    lf = _langfuse()
    if lf is None:
        yield _NoSpan()
        return
    try:
        cm = lf.start_as_current_observation(name=name, as_type=as_type, **kwargs)
        obs = cm.__enter__()
    except Exception:
        yield _NoSpan()
        return
    try:
        yield obs
    except BaseException as e:
        try:
            obs.update(level="ERROR", status_message=str(e)[:500])
        except Exception:
            pass
        cm.__exit__(type(e), e, e.__traceback__)
        raise
    cm.__exit__(None, None, None)


def current_trace_url() -> str | None:
    """Link to the current trace in the Langfuse UI (None when tracing is off or it cannot be built)."""
    lf = _langfuse()
    if lf is None:
        return None
    try:
        return lf.get_trace_url()
    except Exception:
        return None


@contextmanager
def case_trace(case_id: str, system: str, tags: list[str] | None = None):
    """Root of one case's trace. Groups everything under the case id (session) in Langfuse."""
    lf = _langfuse()
    if lf is None:
        yield _NoSpan()
        return
    from langfuse import propagate_attributes
    with span(f"{system}: {case_id}", as_type="chain") as root:
        with propagate_attributes(session_id=case_id, tags=[system, *(tags or [])],
                                  trace_name=f"{system}: {case_id}"):
            yield root


def flush():
    """Send buffered traces before the program exits."""
    lf = _langfuse()
    if lf is not None:
        try:
            lf.flush()
        except Exception:
            pass
