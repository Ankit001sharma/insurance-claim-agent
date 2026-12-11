"""Embeddings through LiteLLM, so the provider follows MODEL_EMBED in .env.

Free tiers limit requests per minute (Gemini free: 100 texts/minute, each text counts),
so batches are paced and a rate-limit error waits and retries instead of crashing.
"""
import re
import time

from litellm import embedding
from litellm.exceptions import RateLimitError

from backend.core.config import settings

DIMENSIONS = 768        # smaller vectors: plenty for ~1,000 chunks, faster in plain Python
BATCH = 40              # texts per call
PAUSE_SECONDS = 30      # between batches: 40 texts / 30 s = 80 per minute, under the 100 limit
MAX_WAITS = 6


def _embed_once(texts: list[str]) -> list[list[float]]:
    for attempt in range(MAX_WAITS):
        try:
            resp = embedding(model=settings.model_embed, input=texts, dimensions=DIMENSIONS)
            return [d["embedding"] for d in resp.data]
        except RateLimitError as e:
            m = re.search(r"retry in ([\d.]+)s", str(e))
            wait = float(m.group(1)) + 2 if m else 30
            if "per day" in str(e).lower():
                raise RuntimeError("Daily embedding quota used up; run again tomorrow (progress is saved).") from e
            print(f"  rate limit hit, waiting {wait:.0f}s (attempt {attempt + 1}/{MAX_WAITS})")
            time.sleep(wait)
    raise RuntimeError("Still rate-limited after several waits; try again in a few minutes.")


def embed_texts(texts: list[str], on_batch=None) -> list[list[float]]:
    """Embed many texts, pacing calls. on_batch(done_vectors) is called after each batch (for saving)."""
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        if i:
            time.sleep(PAUSE_SECONDS)
        out.extend(_embed_once(texts[i:i + BATCH]))
        print(f"  embedded {len(out)}/{len(texts)}")
        if on_batch:
            on_batch(out)
    return out


def embed_query(text: str) -> list[float]:
    return _embed_once([text])[0]
