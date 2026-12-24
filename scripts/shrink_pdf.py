"""Make a small copy of a scanned source PDF for data/raw/, when the official file is too big for git.

    python scripts/shrink_pdf.py OFFICIAL.pdf data/raw/regulations/NAME.pdf --keep 1,21-37,50-62

Only the page pictures change: each becomes a greyscale JPEG, 120 dpi on the --keep pages (the ones
documents.json indexes) and 50 dpi on the rest. The text layer, the page count and so the page numbers
stay as in the official file, so every chunk and quote is the same. --check-against compares the chunks
of both files. Record the official file's address and SHA-256 in data/SOURCES.md.
"""
import argparse
import hashlib
import io
import sys
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, NumberObject

Image.MAX_IMAGE_PIXELS = None   # official scans are up to 600 dpi A4 in colour (35 million pixels)
POINTS_PER_INCH = 72
KEEP_DPI, OTHER_DPI = 120, 50


def pages_arg(text: str) -> set[int]:
    out = set()
    for part in text.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def shrink(src: Path, dst: Path, keep: set[int], quality: int = 50):
    writer = PdfWriter(clone_from=PdfReader(str(src)))
    for number, page in enumerate(writer.pages, start=1):
        dpi = KEEP_DPI if number in keep else OTHER_DPI
        width_in = float(page.mediabox.width) / POINTS_PER_INCH
        xobjects = (page.get("/Resources") or {}).get_object().get("/XObject") or {}
        for ref in xobjects.get_object().values():
            image = ref.get_object()
            if image.get("/Subtype") != "/Image" or image.get("/Filter") != "/DCTDecode":
                continue
            picture = Image.open(io.BytesIO(image._data)).convert("L")
            target = max(1, round(width_in * dpi))
            if picture.width > target:
                picture = picture.resize((target, round(picture.height * target / picture.width)), Image.LANCZOS)
            out = io.BytesIO()
            picture.save(out, "JPEG", quality=quality, optimize=True)
            image._data = out.getvalue()   # still DCTDecode: the JPEG bytes as they are
            image[NameObject("/Width")] = NumberObject(picture.width)
            image[NameObject("/Height")] = NumberObject(picture.height)
            image[NameObject("/ColorSpace")] = NameObject("/DeviceGray")
            image[NameObject("/BitsPerComponent")] = NumberObject(8)
            image[NameObject("/Length")] = NumberObject(len(image._data))
            image.pop(NameObject("/DecodeParms"), None)
    writer.compress_identical_objects()
    with dst.open("wb") as f:
        writer.write(f)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("dst", type=Path)
    p.add_argument("--keep", type=pages_arg, required=True, help="pages the index uses, e.g. 1,21-37,50-62")
    p.add_argument("--check-against", action="store_true", help="fail unless both files give the same text")
    args = p.parse_args()
    shrink(args.src, args.dst, args.keep)
    print(f"{args.src.name}: {args.src.stat().st_size / 1e6:.1f} MB, sha256 "
          f"{hashlib.sha256(args.src.read_bytes()).hexdigest()}")
    print(f"{args.dst}: {args.dst.stat().st_size / 1e6:.1f} MB")
    if args.check_against:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from backend.ingest.pdf_reader import extract_pages
        if extract_pages(args.src) != extract_pages(args.dst):
            raise SystemExit("The copy's text differs from the official file's.")
        print("Same text on every page.")


if __name__ == "__main__":
    main()
