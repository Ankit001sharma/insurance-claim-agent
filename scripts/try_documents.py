"""Try the document reader on papers, with the REAL model (one call). Prints each fact it found and where.

    python -m scripts.try_documents                                   # the made-up papers in data/synthetic_docs
    python -m scripts.try_documents letter.pdf:rejection_letter scan.jpg:discharge_summary

Kinds: rejection_letter, discharge_summary, hospital_bill, doctor_note, other.
Only made-up or public papers: their text goes to the model provider.
"""
import sys
import time
from pathlib import Path

from backend.agents.document_reader import KINDS, read_documents
from backend.ingest.uploads import read_file

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "synthetic_docs"
DEFAULT = [(SAMPLES / "rejection-letter.pdf", "rejection_letter"),
           (SAMPLES / "discharge-summary-scan.pdf", "discharge_summary"),
           (SAMPLES / "hospital-bill-photo.jpg", "hospital_bill")]


def main(args: list[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    papers = [(Path(a.rsplit(":", 1)[0]), a.rsplit(":", 1)[1]) for a in args] if args else DEFAULT
    docs = []
    for path, kind in papers:
        if kind not in KINDS:
            sys.exit(f"Unknown kind '{kind}'. Use one of: {', '.join(KINDS)}")
        start = time.time()
        read = read_file(path.read_bytes())
        scanned = sum(p["scanned"] for p in read["pages"])
        print(f"read {path.name}: {len(read['pages'])} page(s), {scanned} from a picture, "
              f"unreadable {read['unreadable_pages'] or 'none'} ({time.time() - start:.0f} s)")
        docs.append({"name": path.name, "kind": kind, "pages": read["pages"]})

    print("\nAsking the model (one call)...\n")
    found = read_documents(docs)
    for fact in found["facts"]:
        print(f"{fact['field']:28} {fact['value'][:60]}")
        for c in fact["citations"]:
            print(f"{'':28}   <- {c['document']} p{c['page']}: \"{c['quote'][:90]}\"")
    print(f"\nfacts: {len(found['facts'])}   dropped by the checks: {found['dropped']}   cost: ${found['cost_usd']}")


if __name__ == "__main__":
    main(sys.argv[1:])
