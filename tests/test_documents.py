"""Uploaded papers: reading the PDFs, the document reader's checks, and creating a case from them.
Uses the made-up papers in data/synthetic_docs. No model calls."""
import io
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfWriter

from backend.agents import document_reader as reader
from backend.agents.fake import fake_chat
from backend.ingest import ocr, uploads
from backend.rules.parse import parse_amount, parse_hours, parse_time
from tests.fakes import scripted, text_only

DOCS = Path(__file__).resolve().parents[1] / "data" / "synthetic_docs"
NAMES = {"rejection-letter": "rejection_letter", "discharge-summary": "discharge_summary", "hospital-bill": "hospital_bill"}


def paper(name: str) -> dict:
    return {"name": f"{name}.pdf", "kind": NAMES[name], "pages": uploads.read_file((DOCS / f"{name}.pdf").read_bytes())["pages"]}


@pytest.fixture(scope="module")
def papers() -> list[dict]:
    return [paper(n) for n in NAMES]


def doc(text: str, kind="discharge_summary", name="d.pdf") -> dict:
    return {"name": name, "kind": kind, "pages": [{"page": 1, "text": text}]}


def read(documents, *facts):
    """The reader's answer when the model submits (field, document, value, quote) facts."""
    keys = ("field", "document", "value", "quote")
    return reader.read_documents(documents, chat_fn=scripted("submit_facts", {"facts": [dict(zip(keys, f)) for f in facts]}))


def values(found, field=None):
    return [(f["field"], f["value"]) for f in found["facts"] if field in (None, f["field"])]


# ---------- the PDF reader ----------
def _blank_pdf(pages=1, password=None) -> bytes:
    writer, out = PdfWriter(), io.BytesIO()
    for _ in range(pages):
        writer.add_blank_page(200, 200)
    if password:
        writer.encrypt(password)
    writer.write(out)
    return out.getvalue()


def test_text_is_read_page_by_page():
    read_ = uploads.read_file((DOCS / "discharge-summary.pdf").read_bytes())
    pages = read_["pages"]
    assert [(p["page"], p["scanned"]) for p in pages] == [(1, False), (2, False)]
    assert read_["unreadable_pages"] == [] and read_["scans"] == []
    assert "Date & Time of Admission 03/01/2025 09:40 PM" in pages[0]["text"]
    assert "Tab. Cefixime" in pages[1]["text"]


def test_pages_without_text_are_reported():
    writer, out = PdfWriter(clone_from=str(DOCS / "hospital-bill.pdf")), io.BytesIO()
    writer.add_blank_page(200, 200)
    writer.write(out)
    read_ = uploads.read_file(out.getvalue())
    assert [p["page"] for p in read_["pages"]] == [1] and read_["unreadable_pages"] == [2]


def _png(width=60, height=60) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(out, "PNG")
    return out.getvalue()


@pytest.mark.parametrize("data, why", [
    (b"hello", "not a PDF, JPG or PNG"), (b"GIF89a" + b"0" * 50, "not a PDF, JPG or PNG"),
    (b"%PDF-1.7 broken", "could not be opened"), (_png()[:60], "could not be opened"),
    (_blank_pdf(), "No printed text"), (_png(), "No printed text"),
    (_blank_pdf(password="secret"), "password"), (_blank_pdf(uploads.MAX_PAGES + 1), "the most is")])
def test_files_that_cannot_be_read_say_why(data, why):
    with pytest.raises(uploads.CannotRead, match=why):
        uploads.read_file(data)


def test_too_many_scanned_pages_or_pixels_are_refused_before_the_slow_part(monkeypatch):
    monkeypatch.setattr(ocr, "read_image", lambda image: pytest.fail("started reading"))
    monkeypatch.setattr(uploads, "MAX_SCANNED", 1)
    with pytest.raises(uploads.CannotRead, match="more than 1 scanned"):
        uploads.read_file((DOCS / "discharge-summary-scan.pdf").read_bytes())
    monkeypatch.setattr(uploads, "MAX_PIXELS", 100)
    with pytest.raises(uploads.CannotRead, match="too large"):
        uploads.read_file(_png())


# ---------- scans and photos (real text recognition, on this machine) ----------
@pytest.fixture(scope="module")
def scanned() -> dict:
    return uploads.read_file((DOCS / "discharge-summary-scan.pdf").read_bytes())


def test_a_scanned_pdf_reads_like_the_original(scanned):
    original = uploads.read_file((DOCS / "discharge-summary.pdf").read_bytes())
    squeeze = lambda text: "".join(text.split())                      # a scan may gain or lose a space
    assert [p["page"] for p in scanned["pages"]] == [1, 2] and all(p["scanned"] for p in scanned["pages"])
    for scan, printed in zip(scanned["pages"], original["pages"]):
        assert [squeeze(l) for l in scan["text"].splitlines()] == [squeeze(l) for l in printed["text"].splitlines()]
    for page, scan in zip(scanned["pages"], scanned["scans"]):
        assert scan["page"] == page["page"] and scan["image"].startswith("data:image/jpeg;base64,")
        assert len(scan["boxes"]) == len(page["text"].splitlines())
        assert all(0 <= l < r <= 1 and 0 <= t < b <= 1 for l, t, r, b in scan["boxes"])


def test_facts_from_a_scan_are_checked_the_same_way(scanned):
    paper_ = {"name": "scan.pdf", "kind": "discharge_summary", "pages": scanned["pages"]}
    found = reader.read_documents([paper_], chat_fn=fake_chat)
    assert {("admission", "2025-01-03"), ("discharge", "2025-01-05"), ("hours_in_hospital", "37.5")} <= set(values(found))


def test_a_photo_taken_sideways_is_turned():
    photo, out = Image.open(DOCS / "hospital-bill-photo.jpg"), io.BytesIO()
    photo.rotate(90, expand=True).save(out, "JPEG", quality=80)
    page = uploads.read_file(out.getvalue())["pages"][0]
    assert page["scanned"] and "Grand Total 49,000.00" in page["text"].splitlines()


def _piece(text, x, y, width=100, tilt=0.0):
    end = y + width * tilt
    return [[x, y], [x + width, end], [x + width, end + 20], [x, y + 20]], text, 0.99


def test_pieces_on_one_tilted_line_are_joined():
    tilt = 0.05                                        # by the right edge the line has dropped a whole line's height
    pieces = [_piece("03/01/2025", 700, 135, tilt=tilt), _piece("Admission", 100, 105, tilt=tilt),
              _piece("05/01/2025", 700, 165, tilt=tilt), _piece("Discharge", 100, 135, tilt=tilt),
              _piece("A long line that shows the tilt", 100, 180, 700, tilt=tilt), _piece("  ", 5, 5)]
    assert [t for t, _ in ocr.rows(pieces)] == ["Admission 03/01/2025", "Discharge 05/01/2025", "A long line that shows the tilt"]
    assert ocr.rows([]) == []


def test_characters_a_database_refuses_are_removed():
    assert uploads._clean("a\x00b |  c\n\n\ud800d") == "ab c\nd"


# ---------- reading times, hours and amounts ----------
@pytest.mark.parametrize("text, hhmm", [
    ("03/01/2025 09:40 PM", "21:40"), ("03.01.2025 10.30 am", "10:30"), ("3 Jan 2025, 14:20 hrs", "14:20"),
    ("03/01/2025 1420 hrs", "14:20"), ("12:05 AM", "00:05"), ("12 pm", "12:00"), ("21:15:30", "21:15"),
    ("03/01/2025", None), ("10.30", None), ("36 hours", None), ("25:10", None), ("13:00 PM", None),
    ("10:30 AM to 11:30 AM", None)])
def test_parse_time(text, hhmm):
    got = parse_time(text)
    assert (got and got.strftime("%H:%M")) == hhmm


def test_parse_hours_and_amount():
    assert [parse_hours(t) for t in ("about 36 hours", "22.5 hrs", "10:30 hrs", "24 to 36 hours", "2 days")] == \
        [36, 22.5, None, 36, None]
    assert [parse_amount(t) for t in ("48,500.00", "Rs. 48,500/-", "1,48,500", "Rs 10 and Rs 20", "Nil")] == \
        [48500, 48500, 148500, None, None]


# ---------- what the model may and may not do ----------
def test_dates_and_hours_are_worked_out_by_code(papers):
    found = read(papers,
                 ("admission", 2, "03/01/2025", "Date & Time of Admission 03/01/2025 09:40 PM"),
                 ("admission_time", 2, "03/01/2025 09:40 PM", "Date & Time of Admission 03/01/2025 09:40 PM"),
                 ("discharge_time", 2, "05/01/2025 11:10 AM", "Date & Time of Discharge 05/01/2025 11:10 AM"))
    assert values(found) == [("admission", "2025-01-03"), ("hours_in_hospital", "37.5")] and found["dropped"] == 0
    assert found["facts"][0]["citations"] == [{
        "source": "upload:2", "document": "discharge-summary.pdf", "page": 1, "value": "03/01/2025",
        "quote": "Date & Time of Admission 03/01/2025 09:40 PM"}]
    assert len(found["facts"][1]["citations"]) == 2


@pytest.mark.parametrize("fact", [
    ("diagnosis", 2, "Typhoid", "Final Diagnosis: Typhoid"),                                # not in the paper
    ("diagnosis", 2, "Typhoid", "Final Diagnosis: Acute gastroenteritis"),                  # value not in its quote
    ("diagnosis", 3, "Acute gastroenteritis", "Final Diagnosis: Acute gastroenteritis"),    # another paper
    ("diagnosis", 9, "Food poisoning", "Provisional Diagnosis: Food poisoning"),            # no such paper
    ("diagnosis", "2", "Food poisoning", "Provisional Diagnosis: Food poisoning"),
    ("amount_claimed_inr", 1, "8,500/-", "Amount claimed Rs. 48,500/-"),                    # part of a number
    ("admission", 2, "3 January 2025", "Date & Time of Admission 03/01/2025 09:40 PM"),     # rewritten date
    ("admission", 2, "09:40 PM", "Date & Time of Admission 03/01/2025 09:40 PM"),           # not a date
    ("blood_group", 2, "Food poisoning", "Provisional Diagnosis: Food poisoning"),          # not a field
    ("diagnosis", 2, "", ""), ("diagnosis", 2, None, None)])
def test_facts_code_cannot_confirm_are_dropped(papers, fact):
    found = read(papers, fact)
    assert found["facts"] == [] and found["dropped"] == 1


def test_the_insurers_letter_never_proves_treatment_or_advice():
    letter = doc("You were given IV fluids. Dr. Rao advised admission.", "rejection_letter")
    summary = doc("Reason: treatment was not needed. Dated 20/01/2025")
    found = read([letter, summary], ("treatment_given", 1, "IV fluids", "You were given IV fluids."),
                 ("doctor_advised_admission", 1, "advised admission", "Dr. Rao advised admission."),
                 ("rejection_reason_as_written", 2, "treatment was not needed", "Reason: treatment was not needed."),
                 ("rejection_date", 2, "20/01/2025", "Dated 20/01/2025"))
    assert found["facts"] == [] and found["dropped"] == 4


def test_the_user_sees_the_whole_line_and_the_right_page():
    paper_ = {"name": "d.pdf", "kind": "doctor_note", "pages": [
        {"page": 1, "text": "Nothing here"}, {"page": 4, "text": "Patient was not advised admission by the\nduty doctor."}]}
    cite = read([paper_], ("doctor_advised_admission", 1, "advised admission", "advised admission"))["facts"][0]["citations"][0]
    assert cite["page"] == 4 and cite["quote"] == "Patient was not advised admission by the"


def test_papers_that_disagree_give_a_choice_and_agreeing_ones_one_fact(papers):
    found = read(papers, ("amount_claimed_inr", 1, "Rs. 48,500/-", "Amount claimed Rs. 48,500/-"),
                 ("amount_claimed_inr", 3, "49,000.00", "Grand Total 49,000.00"),
                 ("admission", 1, "03/01/2025", "from 03/01/2025 to 05/01/2025"),
                 ("admission", 2, "03/01/2025", "Date & Time of Admission 03/01/2025"))
    assert values(found) == [("admission", "2025-01-03"), ("amount_claimed_inr", "48500"), ("amount_claimed_inr", "49000")]
    assert [c["document"] for c in found["facts"][0]["citations"]] == ["rejection-letter.pdf", "discharge-summary.pdf"]


def test_treatments_become_one_answer(papers):
    line = "Treatment given: IV Ringer Lactate 3 litres over 24 hours, IV Ceftriaxone 1 g twice daily, IV Ondansetron 4 mg"
    found = read(papers, ("treatment_given", 2, "IV Ringer Lactate 3 litres over 24 hours", line),
                 ("treatment_given", 2, "IV Ondansetron 4 mg", line))       # the quote runs over two printed lines
    assert values(found) == [("treatment_given", "IV Ringer Lactate 3 litres over 24 hours; IV Ondansetron 4 mg")]


def test_a_model_that_does_not_answer_gives_nothing(papers):
    assert reader.read_documents(papers, chat_fn=text_only())["facts"] == []
    assert reader.read_documents(papers, chat_fn=scripted("submit_facts", {"facts": "none"}))["facts"] == []


def test_prompt_lists_every_field():
    assert "{fields}" not in reader._prompt() and all(f"- {f}:" in reader._prompt() for f in reader.FIELDS)


# ---------- sources sent back with the new case ----------
def test_sources_are_kept_only_while_they_match_the_form(papers):
    found = reader.read_documents(papers, chat_fn=fake_chat)["facts"]
    pick = {f["field"]: f for f in reversed(found)}                 # the first choice for each field
    facts = {k: pick[k]["value"] for k in ("admission", "discharge", "treatment_given")}
    case = {"insurer": pick["insurer"]["value"], "facts": {
        **facts, "diagnosis": "Something the user typed", "doctor_advised_admission": True,
        "amount_claimed_inr": 48500.0, "hours_in_hospital": 37.5}}
    sources = {k: f["citations"] for k, f in pick.items()}
    kept = reader.check_sources(case, "2025-01-20", papers, sources)
    assert set(kept) == {"insurer", "rejection_date", "admission", "discharge", "treatment_given",
                         "doctor_advised_admission", "amount_claimed_inr", "hours_in_hospital"}

    forged = [{**sources["admission"][0], "quote": "Date of Admission 03/01/2025, confirmed"}]
    assert reader.check_sources(case, None, papers, {"admission": forged}) == {}
    for bad in ("case", "upload:0", "upload:9", "upload:x"):
        assert reader.check_sources(case, None, papers, {"admission": [{**sources["admission"][0], "source": bad}]}) == {}
    letter = [{**c, "source": "upload:1"} for c in sources["doctor_advised_admission"]]
    assert reader.check_sources(case, None, papers, {"doctor_advised_admission": letter, "admission": [], "x": letter}) == {}


# ---------- through the API ----------
pytest.importorskip("fastapi")
from tests.clients import CONSENT, for_client
from tests.test_api import CASE, _events, client  # noqa: F401

READ = f"/api/documents/read?consent_version={CONSENT['version']}"


def test_from_upload_to_a_case_that_shows_its_sources(client):  # noqa: F811
    documents = []
    for name, kind in NAMES.items():
        r = client.post(READ, content=(DOCS / f"{name}.pdf").read_bytes(),
                        headers={"Content-Type": "application/pdf"})
        assert r.status_code == 200 and r.json()["unreadable_pages"] == []
        documents.append({"name": f"{name}.pdf", "kind": kind, "pages": r.json()["pages"]})
    r = client.post("/api/documents/facts", json=for_client(client, {"documents": documents}))
    assert r.status_code == 200, r.text
    admission = next(f for f in r.json()["facts"] if f["field"] == "admission")
    diagnosis = next(f for f in r.json()["facts"] if f["field"] == "diagnosis")
    body = {**for_client(client, CASE), "documents": documents, "fact_sources": {
        "admission": admission["citations"], "diagnosis": diagnosis["citations"]}}   # CASE has another diagnosis
    case_id = client.post("/api/cases", json=body).json()["id"]
    assert _events(client, case_id)[-1][0] == "done"
    case = client.get(f"/api/cases/{case_id}").json()
    assert case["documents"] == documents and case["fact_sources"] == {"admission": admission["citations"]}
    assert "documents" not in case["case_input"] and "Sahyog" not in case["case_text"]


def test_a_typed_in_case_has_no_documents(client):  # noqa: F811
    case_id = client.post("/api/cases", json=for_client(client, CASE)).json()["id"]
    _events(client, case_id)
    case = client.get(f"/api/cases/{case_id}").json()
    assert case["documents"] == [] and case["fact_sources"] == {}


def test_api_refuses_what_it_cannot_read(client, monkeypatch):  # noqa: F811
    r = client.post(READ, content=b"hello")
    assert r.status_code == 422 and "not a PDF" in r.json()["detail"]
    monkeypatch.setattr("backend.api.routes.documents.MAX_BYTES", 100)
    assert client.post(READ, content=b"%PDF-" + b"x" * 200).status_code == 413
    long = [{"name": f"{i}.pdf", "kind": "other", "pages": [{"page": 1, "text": "x" * 40_000}]} for i in range(2)]
    assert "too long" in client.post("/api/documents/facts", json=for_client(client, {"documents": long})).json()["detail"]
    monkeypatch.setattr(reader, "read_documents", lambda *a, **k: 1 / 0)
    r = client.post("/api/documents/facts", json=for_client(client, {"documents": long[:1]}))
    assert r.status_code == 503 and "type the facts" in r.json()["detail"]


def test_documents_need_a_sign_in(client, monkeypatch):  # noqa: F811
    monkeypatch.delenv("ALLOW_NO_PASSWORD")
    assert client.post(READ, content=b"%PDF-").status_code == 401
