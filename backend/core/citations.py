"""Citation checking shared by every agent: a quote is kept only if code finds it, word for word
(after norm()), in the source it names.

    verify({"source": "case", "quote": "Doctor advised admission: yes"}, case_text, chunks)
    verify({"chunk_id": "ombudsman-rules-2017:p9:c4", "quote": "..."}, case_text, chunks)
    verify({"source": "insurer_reply", "quote": "..."}, case_text, chunks, {"insurer_reply": reply})

Sources:
- the case text (the default): a quote may join two lines with " | ", each part must be found;
- a document chunk (chunk_id): the quote must be in that chunk's text;
- a named extra text (e.g. the insurer's reply the user pasted), same " | " rule as the case.
"""
import json
from functools import lru_cache

from backend.core.text import norm


def _found_in(quote: str, text: str) -> bool:
    parts = [p.strip() for p in quote.split("|") if p.strip()]
    return bool(parts) and all(p in norm(text) for p in parts)


def verify(citation, case_text: str, chunks: dict, extra_texts: dict | None = None) -> dict | None:
    """Return the cleaned citation, or None if its quote cannot be found where it says."""
    if not isinstance(citation, dict):
        return None
    quote = norm(str(citation.get("quote", "")))
    if not quote:
        return None
    source = citation.get("source")
    if extra_texts and source in extra_texts:
        return {"source": source, "quote": citation["quote"]} if _found_in(quote, extra_texts[source]) else None
    if citation.get("chunk_id") and source != "case":
        chunk = chunks.get(str(citation["chunk_id"]))
        if chunk and quote in norm(chunk["text"]):
            return {"chunk_id": chunk.get("chunk_id") or chunk.get("id"), "quote": citation["quote"],
                    "page": chunk.get("page"), "document": chunk.get("doc_title")}
        return None
    return {"source": "case", "quote": citation["quote"]} if _found_in(quote, case_text) else None


@lru_cache(maxsize=1)
def _all_chunks() -> dict:
    from backend.ingest.pdf_reader import OUT_FILE
    if not OUT_FILE.exists():
        return {}
    out = {}
    for line in OUT_FILE.read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        out[c["id"]] = {"chunk_id": c["id"], "doc_id": c.get("doc_id"), "doc_title": c.get("doc_title"),
                        "kind": c.get("kind"), "page": c.get("page"), "text": c["text"]}
    return out


def load_chunks(ids) -> dict:
    """Chunks from the document index by id, in the shape search results have. Unknown ids are skipped."""
    every = _all_chunks()
    return {i: every[i] for i in ids if i in every}


@lru_cache(maxsize=1)
def _documents() -> dict:
    from backend.ingest.pdf_reader import DOCS_FILE
    if not DOCS_FILE.exists():
        return {}
    return {d["id"]: d for d in json.loads(DOCS_FILE.read_text(encoding="utf-8"))["documents"]}


def source(chunk_id: str) -> dict | None:
    """One indexed passage with where it comes from (the PDF file and the rule's effective date)."""
    chunk = load_chunks([chunk_id]).get(chunk_id)
    if not chunk:
        return None
    doc = _documents().get(chunk["doc_id"], {})
    return {**chunk, "file": doc.get("path"), "effective_date": doc.get("effective_date")}
