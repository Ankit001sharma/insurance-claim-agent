"""The one place that calls language models, so the provider can be switched in .env.

    from backend.core.llm import chat
    message = chat([{"role": "user", "content": "Hello"}], tier="fast")
    print(message.content)

Handles: model fallbacks (MODEL_FALLBACKS), pacing for free-tier per-minute limits
(LLM_MIN_INTERVAL_SECONDS), waiting on rate limits, skipping errors that retrying cannot fix,
and a spending cap per case (CostTracker).
"""
import os
import re
import time

from backend.core import config  # first: loads .env and sets LiteLLM environment options
from backend.core.tracing import span

import litellm
from litellm import completion, completion_cost
from litellm.exceptions import RateLimitError

litellm.suppress_debug_info = True  # hide the repeated "Provider List" help text

# Minimum gap between model calls, to stay inside free-tier requests-per-minute limits.
MIN_INTERVAL = float(os.getenv("LLM_MIN_INTERVAL_SECONDS", "6"))
_last_call = [0.0]

# Words in an error message that mean "try again shortly" rather than "this will never work".
TEMPORARY_ERRORS = ("503", "502", "504", "overloaded", "unavailable", "high demand",
                    "timeout", "timed out", "connection")


class BudgetExceeded(Exception):
    pass


class CostTracker:
    """Tracks spend for one case and stops before the cap is passed."""

    def __init__(self, cap_usd: float = config.settings.max_cost_per_case_usd):
        self.cap_usd = cap_usd
        self.spent_usd = 0.0
        self.models: list[str] = []   # which model answered each call

    def add(self, cost: float) -> None:
        self.spent_usd += cost
        if self.spent_usd > self.cap_usd:
            raise BudgetExceeded(f"Spent ${self.spent_usd:.4f}, cap is ${self.cap_usd:.2f}")


def _pace():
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

    last_error = None
    for name in [model, *current.fallback_models]:
        for _ in range(max_waits):
            _pace()
            try:
                response = completion(model=name, messages=messages, **kwargs)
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
            except Exception as e:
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
            except Exception:
                cost = 0.0  # price unknown to LiteLLM
            message = response.choices[0].message
            _record(name, messages, message, response, cost)
            if tracker:
                tracker.models.append(name)
                tracker.add(cost)
            return message
    raise last_error


def _record(model: str, messages: list[dict], message, response, cost: float) -> None:
    """Log one model call to Langfuse (if on): the last few messages in, the reply out, tokens, cost."""
    try:
        usage = getattr(response, "usage", None)
        calls = [{"tool": tc.function.name, "arguments": tc.function.arguments}
                 for tc in (getattr(message, "tool_calls", None) or [])]
        with span("llm call", as_type="generation", model=model,
                  input=messages[-4:] if len(messages) > 4 else messages,
                  metadata={"messages_in_conversation": len(messages)}) as g:
            g.update(output={"text": message.content, "tool_calls": calls} if calls else message.content,
                     usage_details={"input": usage.prompt_tokens, "output": usage.completion_tokens} if usage else None,
                     cost_details={"total": cost})
    except Exception:
        pass  # tracing must never break a case
