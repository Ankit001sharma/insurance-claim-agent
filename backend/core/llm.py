"""One place to call language models, so the provider can be switched in .env.

Usage:
    from backend.core.llm import complete
    text, cost = complete("Summarise this", tier="fast")
"""
from backend.core.config import settings  # first: sets LiteLLM environment options

import litellm
from litellm import completion, completion_cost

litellm.suppress_debug_info = True  # hide the repeated "Provider List" help text


class EmptyResponse(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class CostTracker:
    """Tracks spend for one case and stops before the cap is passed."""

    def __init__(self, cap_usd: float = settings.max_cost_per_case_usd):
        self.cap_usd = cap_usd
        self.spent_usd = 0.0

    def add(self, cost: float) -> None:
        self.spent_usd += cost
        if self.spent_usd > self.cap_usd:
            raise BudgetExceeded(f"Spent ${self.spent_usd:.4f}, cap is ${self.cap_usd:.2f}")


def complete(prompt: str, tier: str = "fast", system: str | None = None,
             tracker: CostTracker | None = None, **kwargs) -> tuple[str, float]:
    """Send one prompt. tier is 'fast' (extraction) or 'strong' (arguing, verifying)."""
    model = settings.model_strong if tier == "strong" else settings.model_fast
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    # Free-tier providers often return 503 "high demand" for a few seconds; retry before failing.
    kwargs.setdefault("num_retries", 3)
    # Gemini Flash is a "thinking" model: hidden reasoning uses the max_tokens budget first,
    # so a small max_tokens can leave no room for the answer. Keep thinking low by default.
    if model.startswith("gemini/"):
        kwargs.setdefault("reasoning_effort", "low")

    last_error = None
    for name in [model, *settings.fallback_models]:
        try:
            response = completion(model=name, messages=messages, **kwargs)
            break
        except Exception as e:  # try the next model (e.g. overloaded or out of quota)
            last_error = e
    else:
        raise last_error

    try:
        cost = completion_cost(completion_response=response) or 0.0
    except Exception:
        cost = 0.0  # price unknown to LiteLLM; tracked as zero
    if tracker:
        tracker.add(cost)

    choice = response.choices[0]
    text = choice.message.content
    if not text:
        raise EmptyResponse(
            f"{response.model} returned no text (finish_reason={choice.finish_reason}). "
            "If finish_reason is 'length', raise max_tokens."
        )
    return text, cost


# ---------------------------------------------------------------------------
# Multi-turn chat with tools (used by agents)
# ---------------------------------------------------------------------------
import os
import re
import time

from litellm.exceptions import RateLimitError

# Minimum gap between model calls, to stay inside free-tier requests-per-minute limits.
MIN_INTERVAL = float(os.getenv("LLM_MIN_INTERVAL_SECONDS", "6"))
_last_call = [0.0]


def _pace():
    wait = MIN_INTERVAL - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    _last_call[0] = time.time()


def chat(messages: list[dict], tools: list[dict] | None = None, tier: str = "fast",
         tracker: CostTracker | None = None, max_waits: int = 5, **kwargs):
    """One model turn. Returns the assistant message (may contain tool_calls)."""
    model = settings.model_strong if tier == "strong" else settings.model_fast
    if model.startswith("gemini/"):
        kwargs.setdefault("reasoning_effort", "low")
    if tools:
        kwargs["tools"] = tools

    last_error = None
    for name in [model, *settings.fallback_models]:
        for attempt in range(max_waits):
            _pace()
            try:
                response = completion(model=name, messages=messages, **kwargs)
                try:
                    cost = completion_cost(completion_response=response) or 0.0
                except Exception:
                    cost = 0.0
                if tracker:
                    tracker.add(cost)
                    tracker.models = getattr(tracker, "models", []) + [name]
                return response.choices[0].message
            except RateLimitError as e:
                last_error = e
                if "per day" in str(e).lower():
                    print(f"    [{name}] daily quota used up, trying next model")
                    break  # daily quota gone for this model: try the fallback model
                m = re.search(r"retry in ([\d.]+)s", str(e))
                wait = float(m.group(1)) + 2 if m else 20
                print(f"    [{name}] rate limit, waiting {wait:.0f}s")
                time.sleep(wait)
            except Exception as e:
                last_error = e
                text = str(e).lower()
                temporary = any(w in text for w in ("503", "overloaded", "unavailable", "high demand",
                                                     "timeout", "timed out", "connection", "502", "504"))
                if not temporary:  # wrong key, no subscription, bad request: retrying cannot help
                    print(f"    [{name}] {type(e).__name__}: {str(e)[:120]} - not retryable, trying next model")
                    break
                print(f"    [{name}] temporarily unavailable - retrying in 10s")
                time.sleep(10)
    raise last_error
