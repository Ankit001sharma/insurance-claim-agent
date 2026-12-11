"""One place to call language models, so the provider can be switched in .env.

Usage:
    from backend.core.llm import complete
    text, cost = complete("Summarise this", tier="fast")
"""
from litellm import completion, completion_cost

from backend.core.config import settings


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
