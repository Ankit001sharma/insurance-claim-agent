"""Rebuild data/processed/chunks.jsonl from the documents listed in data/documents.json.

    python scripts/ingest.py
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.ingest.pdf_reader import build_chunks, write_chunks

chunks = build_chunks()
path = write_chunks(chunks)
for doc, n in Counter(c.doc_id for c in chunks).items():
    print(f"{doc}: {n} chunks")
print(f"{len(chunks)} chunks written to {path}")
