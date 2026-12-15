"""Build the meaning-search index (embeddings) for all chunks. Run after scripts/ingest.py.

    python scripts/build_index.py

Paced for the free tier: about 8 minutes for ~670 chunks. If it stops, run it again:
it resumes from where it stopped.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.core.config import settings
from backend.ingest.pdf_reader import load_chunks
from backend.knowledge.embed import DIMENSIONS, embed_texts
from backend.knowledge.search import EMBED_FILE

PARTIAL = EMBED_FILE.with_suffix(".partial.json")

chunks = load_chunks()
ids = [c["id"] for c in chunks]

done: list = []
if PARTIAL.exists():
    saved = json.loads(PARTIAL.read_text(encoding="utf-8"))
    if saved["chunk_ids"] == ids[: len(saved["vectors"])] and saved.get("model") == settings.model_embed:
        done = saved["vectors"]
        print(f"Resuming: {len(done)}/{len(ids)} already embedded")


def save_partial(new_vectors):
    vectors = done + new_vectors
    PARTIAL.write_text(json.dumps({"model": settings.model_embed, "chunk_ids": ids[: len(vectors)],
                                   "vectors": vectors}), encoding="utf-8")


start = time.time()
todo = [c["text"] for c in chunks[len(done):]]
print(f"Embedding {len(todo)} chunks (paced for the free tier, about {len(todo) * 0.75 / 60:.0f} min)...")
vectors = done + embed_texts(todo, on_batch=save_partial)

EMBED_FILE.write_text(json.dumps({"model": settings.model_embed, "model_dims": DIMENSIONS,
                                  "chunk_ids": ids, "vectors": vectors}),
                      encoding="utf-8")
PARTIAL.unlink(missing_ok=True)
print(f"Done: {len(vectors)} chunks in {time.time() - start:.0f}s -> {EMBED_FILE}")
