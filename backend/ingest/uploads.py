"""Reads a file the user uploads (rejection letter, discharge summary, bill) into plain text, page by page.

    read_file(data)  -> {"pages": [{"page": 1, "text": "...", "scanned": False}],
                         "unreadable_pages": [3],                    nothing could be read on it
                         "scans": [{"page": 2, "image": ..., "boxes": [...]}]}

PDFs with text are read as they are. Scanned pages and photos go through text recognition on this machine
(backend/ingest/ocr.py), which can misread: "scanned" marks them, and "scans" has the picture with one box
per line of text, for the user to compare. Only the text is ever kept. Every later quote is checked against it.
"""
import io
import re

from pypdf import PdfReader

from backend.ingest import ocr

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 30
MAX_SCANNED = 10             # pages of one file: each takes seconds
MAX_PIXELS = 80_000_000
MIN_LETTERS = 20             # a page with fewer has nothing to read
FEW_LETTERS = 200            # a page with a picture and fewer is a scan with a printed header or stamp
PICTURES = ("JPEG", "PNG", "WEBP")


class CannotRead(ValueError):
    """Why the file was refused, in words for the user."""


def _clean(text: str) -> str:
    """Lines as printed, spaces tidied, characters no database accepts removed. "|" (table rules) becomes a
    space, because in a quote it joins two pieces (backend/core/citations.py)."""
    lines = (re.sub(r"[ \t\u00a0|]+", " ", ln).strip() for ln in text.replace("\x00", "").splitlines())
    return "\n".join(ln for ln in lines if ln).encode("utf-8", "ignore").decode("utf-8")


def _letters(text: str) -> int:
    return sum(c.isalpha() for c in text)


def _scan(number: int, image) -> tuple[dict, dict] | None:
    """(page, scan) from a picture, or None if no text was found in it."""
    found = ocr.read_image(image)
    lines = [(_clean(text), box) for text, box in zip(found["rows"], found["boxes"])]
    lines = [(text, box) for text, box in lines if text]               # one box per line of the text
    text = "\n".join(t for t, _ in lines)
    if _letters(text) < MIN_LETTERS:
        return None
    return ({"page": number, "text": text, "scanned": True},
            {"page": number, "image": found["image"], "boxes": [b for _, b in lines]})


def _picture(data: bytes):
    """The photo in the file, turned the way the phone held it; None if it is not a picture."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        image = Image.open(io.BytesIO(data), formats=PICTURES)
        if image.width * image.height > MAX_PIXELS:
            raise CannotRead("This picture is too large. Save a smaller copy and upload that.")
        return ImageOps.exif_transpose(image)
    except UnidentifiedImageError:
        return None
    except CannotRead:
        raise
    except Exception as e:  # noqa: BLE001 - a damaged file can fail anywhere
        raise CannotRead("This picture could not be opened. It may be damaged.") from e


def _pdf_texts(data: bytes) -> list[tuple[str, bool]]:
    """(text, is it a scan) for each page."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise CannotRead("This PDF has a password. Save a copy without one and upload that.")
        count = len(reader.pages)
        if count > MAX_PAGES:
            raise CannotRead(f"This PDF has {count} pages; the most is {MAX_PAGES}. Upload only the pages that matter.")
        out = []
        for page in reader.pages:
            text = _clean(page.extract_text() or "")
            out.append((text, _letters(text) < FEW_LETTERS and len(page.images) > 0))
        return out
    except CannotRead:
        raise
    except Exception as e:  # noqa: BLE001 - a damaged file can fail anywhere inside pypdf
        raise CannotRead("This PDF could not be opened. It may be damaged.") from e


def read_file(data: bytes) -> dict:
    """A PDF or a photo (see the top of this file). Raises CannotRead."""
    if len(data) > MAX_BYTES:
        raise CannotRead(f"This file is larger than {MAX_BYTES // 1024 // 1024} MB.")
    pages, scans, unreadable = [], [], []

    def add_scan(number: int, image) -> bool:
        found = _scan(number, image)
        if found:
            pages.append(found[0])
            scans.append(found[1])
        return bool(found)

    if b"%PDF-" in data[:1024]:
        texts = _pdf_texts(data)
        if sum(scanned for _, scanned in texts) > MAX_SCANNED:
            raise CannotRead(f"This PDF has more than {MAX_SCANNED} scanned pages. Upload only the pages that matter.")
        for number, (text, scanned) in enumerate(texts, start=1):
            if scanned and add_scan(number, _page_picture(data, number)):
                continue
            if _letters(text) >= MIN_LETTERS:
                pages.append({"page": number, "text": text, "scanned": False})
            else:
                unreadable.append(number)
    else:
        image = _picture(data)
        if image is None:
            raise CannotRead("This is not a PDF, JPG or PNG file. Save it as one of those and upload that.")
        add_scan(1, image)
    if not pages:
        raise CannotRead("No printed text could be read in this file. If it is a photo, take it again in good light, "
                         "flat and close up. Handwriting cannot be read: type its facts into the form.")
    return {"pages": pages, "unreadable_pages": unreadable, "scans": scans}


def _page_picture(data: bytes, number: int):
    try:
        return ocr.pdf_page(data, number)
    except Exception as e:  # noqa: BLE001 - pypdf opened it but the renderer cannot
        raise CannotRead(f"Page {number} of this PDF could not be opened. It may be damaged.") from e
