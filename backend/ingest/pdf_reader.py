"""Turn source PDFs into small, citable chunks: each keeps its document, page and exact text.

Run:  python scripts/ingest.py
Output: data/processed/chunks.jsonl (one chunk per line, rebuilt on every run)
"""
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
DOCS_FILE = ROOT / "data" / "documents.json"
OUT_FILE = ROOT / "data" / "processed" / "chunks.jsonl"

MAX_CHARS = 1100   # hard cap for one chunk
MIN_CHARS = 350    # don't start a new chunk at a boundary before this size
MIN_CHARS_DEFINITION = 120  # a new defined term ("Hospitalization: ...") may start a chunk earlier
MIN_LATIN_LETTERS = 60      # drop fragments (e.g. leftovers from Hindi-only pages)
DEFINITION = re.compile(r"^\s*(\d+\.\s*)?[A-Z][A-Za-z’'/()\- ]{2,60}(:\s|\s+means\s)")

# A line that starts a new unit: "Hospitalization: ...", "4.10 ...", "a) ...", "(iii) ...", "Chapter II"
BOUNDARY = re.compile(
    r"^\s*("
    r"[A-Z][A-Za-z’'/()\- ]{2,60}:\s"          # Defined term:
    r"|\d+(\.\d+)*[.)]?\s+[A-Z(]"              # 4.10 Clause / 3) Clause
    r"|\(?[ivxIVX]{1,5}[.)]\s"                 # (iii) / iv.
    r"|Chapter\s+[IVX0-9]+"
    r"|Section\s+\d+"
    r")"
)


@dataclass
class Chunk:
    id: str
    doc_id: str
    doc_title: str
    kind: str
    insurer: str | None
    effective_date: str
    page: int          # 1-based page number in the PDF viewer
    text: str


def _is_mostly_latin(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    if not letters:
        return True
    return sum(c.isascii() for c in letters) / len(letters) > 0.6


def extract_pages(path: Path) -> list[tuple[int, list[str]]]:
    """Clean lines per page: tabs to spaces, Hindi-only lines dropped, repeated headers/footers removed."""
    pages = []
    for i, page in enumerate(PdfReader(str(path)).pages, start=1):
        text = (page.extract_text() or "").replace("\t", " ")
        lines = [re.sub(r" {2,}", " ", ln).strip() for ln in text.splitlines()]
        pages.append((i, [ln for ln in lines if ln and _is_mostly_latin(ln)]))

    # lines that appear on more than 40% of pages are running headers/footers
    counts = Counter(ln for _, lines in pages for ln in set(lines))
    limit = max(3, int(len(pages) * 0.4))
    page_no = re.compile(r"^(page\s*)?\d+\s*(/|of)\s*\d+$", re.IGNORECASE)
    return [(i, [ln for ln in lines if counts[ln] < limit and not page_no.match(ln)]) for i, lines in pages]


def chunk_page(lines: list[str]) -> list[str]:
    chunks, cur = [], ""
    for ln in lines:
        starts_unit = bool(BOUNDARY.match(ln))
        min_size = MIN_CHARS_DEFINITION if DEFINITION.match(ln) else MIN_CHARS
        if cur and ((starts_unit and len(cur) >= min_size) or len(cur) + len(ln) > MAX_CHARS):
            chunks.append(cur.strip())
            cur = ""
        cur += ("" if not cur or cur.endswith("-") else " ") + ln
    if cur.strip():
        chunks.append(cur.strip())
    # fold a tiny last chunk into the previous one
    if len(chunks) > 1 and len(chunks[-1]) < 120:
        last = chunks.pop()
        chunks[-1] += " " + last
    return [c for c in chunks if sum(ch.isascii() and ch.isalpha() for ch in c) >= MIN_LATIN_LETTERS]


def build_chunks() -> list[Chunk]:
    registry = json.loads(DOCS_FILE.read_text(encoding="utf-8"))["documents"]
    out = []
    for doc in registry:
        for page, lines in extract_pages(ROOT / doc["path"]):
            if page in doc.get("skip_pages", []):
                continue
            for n, text in enumerate(chunk_page(lines), start=1):
                out.append(Chunk(f"{doc['id']}:p{page}:c{n}", doc["id"], doc["title"], doc["kind"],
                                 doc["insurer"], doc["effective_date"], page, text))
    return out


def write_chunks(chunks: list[Chunk]) -> Path:
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    return OUT_FILE


def load_chunks() -> list[dict]:
    return [json.loads(line) for line in OUT_FILE.read_text(encoding="utf-8").splitlines()]
