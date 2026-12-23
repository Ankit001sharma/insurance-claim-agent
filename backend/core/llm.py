"""The one place that calls language models, so the provider can be switched in .env.

    from backend.core.llm import chat
    message = chat([{"role": "user", "content": "Hello"}], tier="fast")
    print(message.content)

Handles: model fallbacks (MODEL_FALLBACKS), pacing for free-tier per-minute limits
(LLM_MIN_INTERVAL_SECONDS), waiting on rate limits, skipping errors that retrying cannot fix,
and a spending cap per case: every call inside `with case_budget():` counts towards one cap, whichever
agent makes it (each agent's own CostTracker still reports that agent's cost).
Personal details are masked before each call and put back in the reply (backend/core/privacy.py).
"""
import os
import re
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar

import litellm
from litellm import completion, completion_cost
from litellm.exceptions import RateLimitError

from backend.core import (
    config,  # first: loads .env and sets LiteLLM environment options
    privacy,
)
from backend.core.tracing import content_on, span

litellm.suppress_debug_info = True  # hide the repeated "Provider List" help text

# Minimum gap between model calls, to stay inside free-tier requests-per-minute limits.
MIN_INTERVAL_DEFAULT = 5.0      # free tier: keeps under 15 calls a minute (the value in .env.example and DEPLOY.md)
MIN_INTERVAL = float(os.getenv("LLM_MIN_INTERVAL_SECONDS", str(MIN_INTERVAL_DEFAULT)))
_last_call = [0.0]
_pace_lock = threading.Lock()        # API requests and the worker can call at the same time

# Words in an error message that mean "try again shortly" rather than "this will never work".
TEMPORARY_ERRORS = ("503", "502", "504", "overloaded", "unavailable", "high demand",
                    "timeout", "timed out", "connection")


class BudgetExceeded(Exception):
    pass


class CostTracker:
    """Tracks spend for one case and stops before the cap is passed."""

    def __init__(self, cap_usd: float | None = None):
        # read now, not at import: config.use_models() and tests can change it
        self.cap_usd = config.settings.max_cost_per_case_usd if cap_usd is None else cap_usd
        self.spent_usd = 0.0
        self.models: list[str] = []   # which model answered each call

    def add(self, cost: float) -> None:
        self.spent_usd += cost
        if self.spent_usd > self.cap_usd:
            raise BudgetExceeded(f"Spent ${self.spent_usd:.4f}, cap is ${self.cap_usd:.2f}")


_case_tracker: ContextVar[CostTracker | None] = ContextVar("case_tracker", default=None)


@contextmanager
def case_budget(cap_usd: float | None = None):
    """One spending cap for everything inside (one case: all of the team's agents). Nested: the outer one counts."""
    if _case_tracker.get() is not None:
        yield _case_tracker.get()
        return
    tracker = CostTracker(cap_usd)
    token = _case_tracker.set(tracker)
    try:
        yield tracker
    finally:
        _case_tracker.reset(token)


def _pace():
    """Wait until MIN_INTERVAL has passed since the last call. The lock makes threads queue, so two
    calls started together are still spaced out."""
    with _pace_lock:
        wait = MIN_INTERVAL - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()


def chat(messages: list[dict], tools: list[dict] | None = None, tier: str = "fast",
         tracker: CostTracker | None = None, max_waits: int = 5, **kwargs):
    """One model turn. Returns the assistant message (.content, and .tool_calls when tools are given).

    tier: "strong" (the team's judge) or "fast" (every other agent), mapped to MODEL_STRONG / MODEL_FAST.
    """
    current = config.settings          # read now, so config.use_models() takes effect
    model = current.model_strong if tier == "strong" else current.model_fast
    if model.startswith("gemini/"):
        # Gemini Flash models "think" first and that uses the token budget: keep it low.
        kwargs.setdefault("reasoning_effort", "low")
    if tools:
        kwargs["tools"] = tools
    # Lowest randomness by default, so a re-run of the same case gives (nearly) the same answer and
    # score changes reflect our changes, not chance.
    kwargs.setdefault("temperature", 0)

    hidden, key = privacy.mask_messages(messages)     # what the provider sees
    last_error = None
    for name in [model, *current.fallback_models]:
        for _ in range(max_waits):
            _pace()
            try:
                response = completion(model=name, messages=hidden, **kwargs)
            except RateLimitError as e:
                last_error = e
                if "per day" in str(e).lower():
                    print(f"    [{name}] daily quota used up, trying next model")
                    break
                m = re.search(r"retry in ([\d.]+)s", str(e))
                wait = float(m.group(1)) + 2 if m else 20
                print(f"    [{name}] rate limit, waiting {wait:.0f}s")
                time.sleep(wait)
                continue
            except Exception as e:  # noqa: BLE001 - provider errors vary; sorted below
                last_error = e
                if not any(w in str(e).lower() for w in TEMPORARY_ERRORS):
                    # wrong key, no subscription, bad request: retrying cannot help
                    print(f"    [{name}] {type(e).__name__}: {str(e)[:120]} - not retryable, trying next model")
                    break
                print(f"    [{name}] temporarily unavailable - retrying in 10s")
                time.sleep(10)
                continue
            # Success. Cost is recorded OUTSIDE the error handling above, so BudgetExceeded stops the
            # case immediately instead of being mistaken for a failed call.
            try:
                cost = completion_cost(completion_response=response) or 0.0
            except Exception:  # noqa: BLE001 - price unknown to LiteLLM
                cost = 0.0
            message = response.choices[0].message
            _record(name, hidden, message, response, cost, key)     # before the real values go back in
            _unmask(message, key)
            case = _case_tracker.get()
            for t in (tracker, case if case is not tracker else None):
                if t:
                    t.models.append(name)
                    t.add(cost)
            return message
    if last_error is None:
        raise RuntimeError("no model was tried (max_waits is 0 or there is no model)")
    raise last_error


def _unmask(message, key: privacy.Key) -> None:
    """Put the real values back in the model's reply: its text and its tool-call arguments (JSON)."""
    if not key.real:
        return
    if isinstance(getattr(message, "content", None), str):
        message.content = key.show(message.content)
    for tc in getattr(message, "tool_calls", None) or []:
        fn = getattr(tc, "function", None)
        if isinstance(getattr(fn, "arguments", None), str):
            fn.arguments = key.show(fn.arguments, in_json=True)


def _record(model: str, messages: list[dict], message, response, cost: float, key: privacy.Key) -> None:
    """Log one model call to Langfuse (if on): model, tokens, cost and which tools were called. The text in
    and out only with TRACE_CONTENT=on, masked (the reply too: a model can write a name it was not shown)."""
    try:
        usage = getattr(response, "usage", None)
        calls = [{"tool": tc.function.name, "arguments": key.hide(tc.function.arguments)}
                 for tc in (getattr(message, "tool_calls", None) or [])]
        text = {"input": messages[-4:] if len(messages) > 4 else messages} if content_on() else {}
        with span("llm call", as_type="generation", model=model,
                  metadata={"messages_in_conversation": len(messages), "tools_called": [c["tool"] for c in calls]},
                  **text) as g:
            reply = key.hide(message.content) if isinstance(message.content, str) else message.content
            output = ({"text": reply, "tool_calls": calls} if calls else reply) \
                if content_on() else None
            g.update(output=output,
                     usage_details={"input": usage.prompt_tokens, "output": usage.completion_tokens} if usage else None,
                     cost_details={"total": cost})
    except Exception:  # noqa: BLE001, S110 - tracing must never break a case
        pass
