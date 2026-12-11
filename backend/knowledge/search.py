"""Search the policy and rules. Every hit carries document, page and exact text, ready to cite.

Two methods, combined:
- keyword (BM25): exact terms like "24 consecutive", "Excl 04". Always available, no API.
- meaning (embeddings): finds "admitted only for tests" when the text says "diagnostics and
  evaluation". Needs data/processed/embeddings.json, built by `python scripts/build_index.py`.
If embeddings are missing, search falls back to keywords only.

    from backend.knowledge.search import search
    hits = search("minimum hospitalisation period", k=5)
"""
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from backend.ingest.pdf_reader import OUT_FILE as CHUNKS_FILE

EMBED_FILE = CHUNKS_FILE.parent / "embeddings.json"
STOPWORDS = set("a an the of to in for on and or is are be by with as at from that this which any such "
                "it its was were been has have had not no shall will may under per".split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        # light normalisation so hospitalisation/hospitalization and plurals match
        w = w.replace("isation", "ization").replace("ise", "ize")
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.avgdl = sum(map(len, docs)) / max(len(docs), 1)
        self.tf = [Counter(d) for d in docs]
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for tf, d in zip(self.tf, self.docs):
            s = 0.0
            for t in query:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avgdl))
            out.append(s)
        return out


@lru_cache(maxsize=1)
def _index():
    chunks = [json.loads(l) for l in CHUNKS_FILE.read_text(encoding="utf-8").splitlines()]
    bm25 = BM25([tokenize(c["text"]) for c in chunks])
    vectors = None
    if EMBED_FILE.exists():
        stored = json.loads(EMBED_FILE.read_text(encoding="utf-8"))
        if stored.get("chunk_ids") == [c["id"] for c in chunks]:  # stale index is ignored, not trusted
            vectors = stored["vectors"]
    return chunks, bm25, vectors


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _ranks(scores: list[float]) -> dict[int, int]:
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    return {i: r for r, i in enumerate(order)}


def search(query: str, k: int = 5, kinds: tuple[str, ...] | None = None,
           doc_ids: tuple[str, ...] | None = None, use_embeddings: bool = True) -> list[dict]:
    """Best k chunks for the query. kinds: e.g. ("policy",) or ("regulation", "order")."""
    chunks, bm25, vectors = _index()
    allowed = [i for i, c in enumerate(chunks)
               if (not kinds or c["kind"] in kinds) and (not doc_ids or c["doc_id"] in doc_ids)]

    kw = bm25.scores(tokenize(query))
    kw_rank = _ranks([kw[i] if i in set(allowed) else -1 for i in range(len(chunks))])

    if use_embeddings and vectors is not None:
        from backend.knowledge.embed import embed_query
        q = embed_query(query)
        sem = [_cosine(q, v) for v in vectors]
        sem_rank = _ranks([sem[i] if i in set(allowed) else -1 for i in range(len(chunks))])
        # reciprocal rank fusion: good in either method => near the top
        fused = {i: 1 / (60 + kw_rank[i]) + 1 / (60 + sem_rank[i]) for i in allowed}
        method = "hybrid"
    else:
        fused = {i: kw[i] for i in allowed if kw[i] > 0}
        method = "keyword"

    best = sorted(fused, key=lambda i: -fused[i])[:k]
    return [{"chunk_id": chunks[i]["id"], "doc_id": chunks[i]["doc_id"], "doc_title": chunks[i]["doc_title"],
             "kind": chunks[i]["kind"], "page": chunks[i]["page"], "effective_date": chunks[i]["effective_date"],
             "text": chunks[i]["text"], "score": round(fused[i], 4), "method": method} for i in best]
