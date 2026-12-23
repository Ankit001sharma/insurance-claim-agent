"""Langfuse tracing, optional: with no keys (or no package) every call here does nothing.

    with case_trace(case_id, system="team"):
        with span("research", input=...) as s:
            ...
            s.update(output=...)

Model calls are recorded by backend.core.llm.chat as "generation" observations inside the current span.
Keys come from .env: LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL.

No case text goes to Langfuse (audit D1): steps, timings, token counts, costs and the shape of each step's
output ("text, 120 characters", "3 items"). TRACE_CONTENT=on adds the text, with personal details already
masked, for debugging on test data; a deployed app (Cloud Run sets K_SERVICE) ignores it.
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
    except Exception as e:  # noqa: BLE001 - tracing must never break a case
        print(f"  (tracing off: {e})")
        _client = None
    return _client


def content_on() -> bool:
    """TRACE_CONTENT=on: traces include text. Read when asked, so tests can change it. Never on Cloud Run."""
    if os.getenv("K_SERVICE"):
        return False
    return os.getenv("TRACE_CONTENT", "off").strip().lower() in ("on", "1", "true", "yes")


def outline(value, depth: int = 0):
    """What a value looks like, without its text: what traces show while TRACE_CONTENT is off."""
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str):
        return f"text, {len(value)} characters"
    if isinstance(value, list | tuple | set):
        return f"{len(value)} items"
    if isinstance(value, dict):
        if depth >= 2:
            return f"{len(value)} keys"
        return {str(k): outline(v, depth + 1) for k, v in value.items()}
    return type(value).__name__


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
    except Exception:  # noqa: BLE001 - tracing must never break a case
        yield _NoSpan()
        return
    try:
        yield obs
    except BaseException as e:
        try:
            obs.update(level="ERROR", status_message=str(e)[:500] if content_on() else type(e).__name__)
        except Exception:  # noqa: BLE001, S110 - tracing must never break a case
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
    except Exception:  # noqa: BLE001 - tracing must never break a case
        return None


@contextmanager
def case_trace(case_id: str, system: str, tags: list[str] | None = None):
    """Root of one case's trace. Groups everything under the case id (session) in Langfuse."""
    lf = _langfuse()
    if lf is None:
        yield _NoSpan()
        return
    from langfuse import propagate_attributes
    with (span(f"{system}: {case_id}", as_type="chain") as root,
          propagate_attributes(session_id=case_id, tags=[system, *(tags or [])], trace_name=f"{system}: {case_id}")):
        yield root


def flush():
    """Send buffered traces before the program exits."""
    lf = _langfuse()
    if lf is not None:
        try:
            lf.flush()
        except Exception:  # noqa: BLE001, S110 - tracing must never break a case
            pass
