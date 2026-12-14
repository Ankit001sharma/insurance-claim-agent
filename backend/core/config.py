"""Settings loaded from .env. Import `settings` everywhere instead of reading os.environ."""
import os
from dataclasses import dataclass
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
    # Gemini Pro has no free-tier quota, so Flash does both jobs until billing is added.
    model_strong: str = os.getenv("MODEL_STRONG", "gemini/gemini-flash-latest")
    model_fast: str = os.getenv("MODEL_FAST", "gemini/gemini-flash-latest")
    # Gemini reads PDFs and scans directly, so "OCR" is the fast model reading the document.
    model_ocr: str = os.getenv("MODEL_OCR", "gemini/gemini-flash-latest")
    model_embed: str = os.getenv("MODEL_EMBED", "gemini/gemini-embedding-001")
    # Tried in order if the main model fails (overloaded, out of quota). Comma-separated in .env.
    fallback_models: tuple = tuple(
        m.strip() for m in os.getenv("MODEL_FALLBACKS", "gemini/gemini-flash-lite-latest").split(",") if m.strip()
    )
    max_cost_per_case_usd: float = float(os.getenv("MAX_COST_PER_CASE_USD", "0.50"))
    database_url: str = os.getenv("DATABASE_URL", "")
    data_dir: Path = ROOT / "data"

    def missing_keys(self) -> list[str]:
        """The .env keys needed by the configured models that are not set."""
        needed = set()
        for model in (self.model_strong, self.model_fast, self.model_ocr, self.model_embed):
            provider = model.split("/", 1)[0]
            if provider in PROVIDER_KEYS:
                needed.add(PROVIDER_KEYS[provider])
        return sorted(k for k in needed if not os.getenv(k))


settings = Settings()
