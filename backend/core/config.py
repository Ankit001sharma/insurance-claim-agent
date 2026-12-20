"""Settings loaded from .env. Import `settings` everywhere instead of reading os.environ."""
import os
from dataclasses import dataclass, replace
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", override=True)  # .env always wins over leftover terminal variables

# Use LiteLLM's built-in price list instead of downloading it at every start (slow, often times out).
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

# LiteLLM model prefix -> the .env key that provider needs. LiteLLM reads these keys itself.
PROVIDER_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "openai": "OPENAI_API_KEY",
}


@dataclass(frozen=True)
class Settings:
    # Defaults match the free tier: Gemini Flash-Lite (500 calls/day). Change in .env.
    model_strong: str = os.getenv("MODEL_STRONG", "gemini/gemini-flash-lite-latest")
    model_fast: str = os.getenv("MODEL_FAST", "gemini/gemini-flash-lite-latest")
    model_embed: str = os.getenv("MODEL_EMBED", "gemini/gemini-embedding-001")
    # Tried in order if the main model fails (overloaded, out of quota). Comma-separated in .env.
    fallback_models: tuple = tuple(
        m.strip() for m in os.getenv("MODEL_FALLBACKS", "gemini/gemini-flash-latest").split(",") if m.strip()
    )
    max_cost_per_case_usd: float = float(os.getenv("MAX_COST_PER_CASE_USD", "0.50"))
    data_dir: Path = ROOT / "data"

    def missing_keys(self) -> list[str]:
        """The .env keys needed by the configured models (fallbacks included) that are not set."""
        needed = set()
        for model in (self.model_strong, self.model_fast, self.model_embed, *self.fallback_models):
            provider = model.split("/", 1)[0]
            if provider in PROVIDER_KEYS:
                needed.add(PROVIDER_KEYS[provider])
        return sorted(k for k in needed if not os.getenv(k))


settings = Settings()


def use_models(**changes) -> Settings:
    """Change the models for the rest of this process, e.g. use_models(model_strong="gemini/gemini-flash-latest",
    fallback_models=()). For evals that compare models without editing .env (which wins over the terminal).
    backend.core.llm reads the new values; modules that copied `settings` earlier keep the old ones."""
    global settings
    settings = replace(settings, **changes)
    return settings


def flag(name: str) -> bool:
    """An on/off switch from .env (1/true/yes), read when asked so tests can change it:
    AGENTS_FAKE (no model calls), ALLOW_SIMULATED_TODAY (honour the X-Simulated-Today header)."""
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes")
