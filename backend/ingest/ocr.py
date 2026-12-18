"""Text recognition for scans and photos, on this machine (RapidOCR): nothing is sent anywhere, and no
model quota is used. It can misread a character, so the picture of each line goes back to the browser for
the user to compare; pictures are never stored.

    scan = read_image(image)  -> {"rows": ["Date & Time of Admission 03/01/2025 09:40 PM", ...],
                                  "boxes": [[0.12, 0.2, 0.9, 0.22], ...],      one per row, as parts of the page
                                  "image": "data:image/jpeg;base64,..."}       upright, for the browser

Handwriting is mostly not readable this way. About 5 seconds a page on a laptop, 8 on one CPU;
about 350 MB of memory once used.
"""
import base64
import io
import os
import threading

FIND_LINES_AT = 1280         # lines are found on a copy this long, then read at full size (960 loses small print)
READ_AT = 2200               # longest side of the picture the text is read from
SHOW_AT = 1500               # ... and of the picture sent to the browser
SURE = 0.85                  # average certainty below which the page may be upside down
_lock = threading.Lock()     # one page at a time: it uses every CPU, and pdfium is not thread-safe
_engine = None


def _read(image) -> list[tuple[list, str, float]]:
    """[(corner points, text, certainty)] for every piece of text found."""
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR
        _engine = RapidOCR(params={
            "Global.use_cls": False, "Global.log_level": "error",
            "Det.limit_type": "max", "Det.limit_side_len": FIND_LINES_AT,
            "EngineConfig.onnxruntime.intra_op_num_threads": min(4, os.cpu_count() or 1),
            "EngineConfig.onnxruntime.inter_op_num_threads": 1})
    import numpy as np
    found = _engine(np.asarray(image)[:, :, ::-1])         # it expects blue, green, red
    if found.txts is None:
        return []
    return [(box.tolist(), text, float(score)) for box, text, score in zip(found.boxes, found.txts, found.scores)]


def _certainty(pieces) -> float:
    letters = sum(len(t) for _, t, _ in pieces)
    return sum(len(t) * s for _, t, s in pieces) / letters if letters else 0.0


def _upright(image) -> tuple:
    """(image, pieces), turned the right way up: a sideways page has tall boxes, an upside-down one reads badly."""
    pieces = _read(image)
    tall = sum(1 for b, t, _ in pieces if len(t) > 3 and abs(b[3][1] - b[0][1]) > 1.5 * abs(b[1][0] - b[0][0]))
    if pieces and tall > len(pieces) / 2:
        image = image.rotate(90, expand=True)
        pieces = _read(image)
    if pieces and _certainty(pieces) < SURE:
        turned = image.rotate(180)
        again = _read(turned)
        if _certainty(again) > _certainty(pieces):
            return turned, again
    return image, pieces


def rows(pieces: list[tuple[list, str, float]]) -> list[tuple[str, list[float]]]:
    """Joins pieces that stand on one printed line (a table's label and value), allowing for a tilted or
    curved page. Returns (text, [left, top, right, bottom]) per line, top to bottom."""
    items = []
    for box, text, _ in pieces:
        if not text.strip():
            continue
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = box       # top left, top right, bottom right, bottom left
        left, right = ((ax + dx) / 2, (ay + dy) / 2), ((bx + cx) / 2, (by + cy) / 2)
        width = max(right[0] - left[0], 1.0)
        items.append({"text": text.strip(), "x": left[0], "mid": (left[0] + right[0]) / 2, "y": (left[1] + right[1]) / 2,
                      "width": width, "slope": (right[1] - left[1]) / width, "height": ((dy - ay) + (cy - by)) / 2,
                      "box": [min(ax, dx), min(ay, by), max(bx, cx), max(cy, dy)]})
    if not items:
        return []
    middle = sum(i["mid"] for i in items) / len(items)
    for i in items:          # the tilt around here, mostly from the longest lines; then the height at mid-page
        near = [j for j in items if abs(j["y"] - i["y"]) < 8 * max(i["height"], 1)]
        tilt = sum(j["slope"] * j["width"] ** 2 for j in near) / sum(j["width"] ** 2 for j in near)
        i["level"] = i["y"] - tilt * (i["mid"] - middle)
    lines: list[list[dict]] = []
    for i in sorted(items, key=lambda i: i["level"]):
        last = lines[-1] if lines else None
        if last and i["level"] - sum(j["level"] for j in last) / len(last) < 0.5 * min(i["height"], last[-1]["height"]):
            last.append(i)
        else:
            lines.append([i])
    out = []
    for line in lines:
        line.sort(key=lambda i: i["x"])
        boxes = [i["box"] for i in line]
        out.append((" ".join(i["text"] for i in line), [min(b[0] for b in boxes), min(b[1] for b in boxes),
                                                        max(b[2] for b in boxes), max(b[3] for b in boxes)]))
    return out


def _smaller(image, side: int):
    image = image.copy()
    image.thumbnail((side, side))
    return image


def read_image(image) -> dict:
    """image: a PIL picture of one page. See the top of this file."""
    with _lock:
        image, pieces = _upright(_smaller(image.convert("RGB"), READ_AT))
    width, height = image.size
    out = io.BytesIO()
    _smaller(image, SHOW_AT).save(out, "JPEG", quality=70)
    lines = rows(pieces)
    return {"rows": [t for t, _ in lines],
            "boxes": [[round(min(max(v / size, 0), 1), 4) for v, size in zip(box, (width, height) * 2)] for _, box in lines],
            "image": "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()}


def pdf_page(data: bytes, number: int):
    """A picture of one PDF page (1 = first)."""
    import pypdfium2
    with _lock:
        pdf = pypdfium2.PdfDocument(data)
        try:
            page = pdf[number - 1]
            return page.render(scale=READ_AT / max(*page.get_size(), 1)).to_pil()
        finally:
            pdf.close()
