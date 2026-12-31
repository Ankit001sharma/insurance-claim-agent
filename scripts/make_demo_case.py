"""Build the sample cases the public /demo page shows: frontend/src/demo/demo.json.

    python scripts/make_demo_case.py            # writes the bundle
    python scripts/make_demo_case.py --check    # fails if the committed bundle is out of date

Every answer comes from the real API, run here with the fake agents (backend/agents/fake.py): no model
calls, no quota, and a temporary store, so data/app is never read or written. The cases are synthetic:
the papers are data/synthetic_docs (made-up people, hospital and insurer) and the other insurers are
made-up names. Before writing, the bundle is checked for email addresses, phone, Aadhaar and PAN numbers,
and every uploaded paper must carry the "SYNTHETIC TEST DOCUMENT" line.

The page answers each GET the app makes from this file and refuses every change (frontend/src/demo/).
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "frontend" / "src" / "demo" / "demo.json"
PAPERS = ROOT / "data" / "synthetic_docs"
TODAY = "2025-02-14"   # the sample's frozen "today": every deadline in the bundle is worked out on it
SYNTHETIC_NAMES = {"Asha Verma"}   # the made-up patient in data/synthetic_docs
# Made-up clients, one per case in the order they are made (Ravi Sample has two).
CLIENTS = ["Asha Verma", "Ravi Sample", "Meera Sample", "Ravi Sample", "Farhan Sample"]
# The made-up advisor whose app this is. Not an admin; no email (the bundle must have none, see PERSONAL).
ADVISOR = {"name": "Nisha Sample", "firm": "Sample Insurance Advisors", "irdai_licence": "SAMPLE-0001",
           "role": "advisor", "email": ""}
SYNTHETIC_MARK = "SYNTHETIC TEST DOCUMENT"

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

# Importing backend loads .env; _fake_mode then overrides what matters.
from backend import store
from backend.agents import fake
from backend.api import auth, jobs
from backend.core import llm
from backend.graph import lifecycle

MACHINE_SETTINGS = ("SMTP_", "REMINDER_", "MAIL_", "APP_", "ADMIN_", "SESSION_", "MASK_", "SIMULATED_", "ALLOW_", "AGENTS_",
                    "POSTGRES_", "DATABASE_", "LANGFUSE_", "TRACING", "TRACE_", "MODEL_", "K_SERVICE")


def _no_model(*a, **k):
    raise RuntimeError("make_demo_case: a real model call was attempted")


def _fake_mode():
    """For this process only (build() calls it): fake agents, no model, no tracing, mail or Postgres. Nothing
    from .env or this machine's settings: the bundle must be the same everywhere (CI runs --check)."""
    from dotenv import dotenv_values
    machine = set(dotenv_values(ROOT / ".env")) | {k for k in os.environ if k.startswith(MACHINE_SETTINGS)}
    for key in machine:
        os.environ.pop(key, None)
    os.environ.update({"AGENTS_FAKE": "1", "ALLOW_SIMULATED_TODAY": "1", "ALLOW_NO_PASSWORD": "1", "TRACING": "off",
                       "POSTGRES_URL": "", "LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": "", "SMTP_HOST": "",
                       "SIMULATED_TODAY": ""})
    llm.completion = _no_model
    jobs.FAKE_STEP_SECONDS = 0
    auth.LOCAL = {**auth.LOCAL, **ADVISOR}      # sign-in is off: every request is this advisor
    # One sample shows the system concluding "this rejection looks valid" (CLAUDE.md rule 6): the fake answer
    # is "accept" for a rejection that says the stay was for evaluation only.
    canned = fake.canned_assessment
    fake.canned_assessment = lambda ci, **k: canned(
        ci, decision="accept" if "evaluation only" in ci.get("rejection_reason_as_written", "").lower() else "contest")


def typed_case(insurer, rejected, admission, discharge, diagnosis, treatment, amount, reason, insurer_says, patient_says):
    return {"insurer": insurer, "rejection_reason_as_written": reason, "rejection_date": rejected,
            "facts": {"admission": admission, "discharge": discharge, "diagnosis": diagnosis,
                      "treatment_given": treatment, "doctor_advised_admission": True, "amount_claimed_inr": amount},
            "insurer_argument": insurer_says, "complainant_argument": patient_says}


OTHERS = [   # made-up insurers; (case, events to record after the assessment, drafts to approve first)
    (typed_case("Sahyadri Health Insurance", "2024-12-16", "2024-12-02", "2024-12-05",
                "Dengue fever with low platelet count", "IV fluids, platelet count every 6 hours, IV paracetamol",
                62400, "Hospitalisation not required; could have been managed on OPD basis",
                "Platelets were above the level that needs admission.",
                "My platelets were falling every day and the doctor wanted them checked every six hours."),
     [{"kind": "complaint_sent", "on": "2024-12-20"}], ["insurer_complaint"]),
    (typed_case("Kaveri Health Insurance", "2025-02-03", "2025-01-28", "2025-01-29",
                "Chest pain, cause not found", "ECG, blood tests, observation overnight", 21800,
                "Admission was for evaluation only; no active treatment was given",
                "Only tests were done; no treatment needed a hospital bed.",
                "The pain was severe and I was kept overnight to be safe."),
     [], []),
    (typed_case("Ganga Mutual Health Insurance", "2024-10-07", "2024-09-22", "2024-09-26",
                "Acute pyelonephritis", "IV ceftriaxone, IV fluids, urine culture", 88200,
                "Hospitalisation not justified; oral antibiotics would have sufficed",
                "Oral antibiotics would have been enough.",
                "I had high fever and vomiting and could not keep tablets down."),
     [{"kind": "complaint_sent", "on": "2024-10-10"},
      {"kind": "insurer_reply", "on": "2024-11-04", "outcome": "rejected", "ombudsman_details_given": True},
      {"kind": "ombudsman_filed", "on": "2024-11-20"}],
     ["insurer_complaint", "ombudsman_complaint"]),
    (typed_case("Narmada General Insurance", "2024-08-12", "2024-07-30", "2024-08-01",
                "Viral fever with dehydration", "IV fluids, IV antiemetics", 34500,
                "Treatment could have been taken as OPD",
                "The patient could have been treated at home.",
                "I fainted twice at home and the doctor said I needed fluids through a drip."),
     [{"kind": "complaint_sent", "on": "2024-08-16"},
      {"kind": "insurer_reply", "on": "2024-09-09", "outcome": "resolved"}],
     ["insurer_complaint"]),
]

PAPER_FILES = [("rejection-letter.pdf", "rejection_letter"), ("discharge-summary.pdf", "discharge_summary"),
               ("hospital-bill.pdf", "hospital_bill")]
FACT_FIELDS = {"admission", "discharge", "hours_in_hospital", "diagnosis", "treatment_given",
               "doctor_advised_admission", "amount_claimed_inr"}
CASE_FIELDS = {"insurer", "rejection_date", "rejection_reason_as_written"}
RETYPED = {"treatment_given": "IV Ringer Lactate 3 litres over 24 hours, IV Ceftriaxone 1 g twice daily, "
                              "IV Ondansetron 4 mg",
           "rejection_reason_as_written": "Hospitalisation was not required. The treatment could have been given "
                                          "on an outpatient (OPD) basis."}


def _ok(r, what: str):
    if r.status_code >= 400:
        raise SystemExit(f"{what}: HTTP {r.status_code} {r.text[:300]}")
    return r.json()


def _client(client: TestClient, name: str) -> dict:
    """The part of a new case that says whose it is, and that they agreed."""
    known = {c["name"]: c["id"] for c in _ok(client.get("/api/clients"), "clients")}
    client_id = known.get(name) or _ok(client.post("/api/clients", json={"name": name}), "add client")["id"]
    return {"client_id": client_id,
            "consent": {"agreed": True, "version": _ok(client.get("/api/consent"), "consent")["version"]}}


def _from_papers(client: TestClient, whose: dict) -> dict:
    """The main sample, made the way the New case page makes it: read the papers, accept the facts found."""
    documents = []
    for name, kind in PAPER_FILES:
        read = _ok(client.post(f"/api/documents/read?consent_version={whose['consent']['version']}", content=(PAPERS / name).read_bytes(),
                               headers={"Content-Type": "application/pdf"}), f"read {name}")
        documents.append({"name": name, "kind": kind, "pages": read["pages"]})
    found = _ok(client.post("/api/documents/facts", json={**whose, "documents": documents}), "find facts")["facts"]
    facts, top, sources = {}, {}, {}
    for f in found:   # one proposal per field, as a user would accept it (the final diagnosis, not the provisional)
        field = f["field"]
        if field not in FACT_FIELDS | CASE_FIELDS or (field in sources and field != "diagnosis"):
            continue
        value = f["value"]
        if field == "doctor_advised_admission":
            value = value == "yes"
        elif field in ("amount_claimed_inr", "hours_in_hospital"):
            value = float(value)
        (facts if field in FACT_FIELDS else top)[field] = value
        sources[field] = f["citations"]
    missing = {"admission", "discharge", "diagnosis"} - facts.keys() | {"insurer", "rejection_reason_as_written"} - top.keys()
    if missing:
        raise SystemExit(f"the fake reader found no {sorted(missing)} in the synthetic papers")
    # The fake reader reads one line at a time, so these two stop at a line break. The user types them in full,
    # and a typed value has no citation.
    for field, value in RETYPED.items():
        (facts if field in FACT_FIELDS else top)[field] = value
        sources.pop(field, None)
    return {**whose, **top, "patient_name": "Asha Verma", "facts": facts, "documents": documents, "fact_sources": sources,
            "insurer_argument": "The patient's vitals were stable; oral medication would have been sufficient.",
            "complainant_argument": "I could not keep any fluids down, and the doctor in the emergency department "
                                    "advised admission for drips and monitoring."}


def _create(client: TestClient, body: dict) -> str:
    case_id = _ok(client.post("/api/cases", json=body), "create case")["id"]
    with client.stream("GET", f"/api/cases/{case_id}/stream") as r:   # read to the end: the assessment is done
        for _ in r.iter_lines():
            pass
    detail = _ok(client.get(f"/api/cases/{case_id}"), "case")
    if detail["job_status"] != "done":
        raise SystemExit(f"{case_id}: assessment ended '{detail['job_status']}'")
    return case_id


def _record(client: TestClient, case_id: str, events: list[dict], approve: list[str]):
    url = f"/api/cases/{case_id}"
    for event in events:
        for kind in approve:   # approve each draft once it exists, before the step that sends it
            draft = (_ok(client.get(url), "case")["lifecycle"]["drafts"] or {}).get(kind)
            if draft and draft["status"] != "approved":
                _ok(client.post(f"{url}/drafts/{kind}/approve"), f"approve {kind}")
        life = _ok(client.post(f"{url}/events", json=event), f"event {event['kind']}")
        if life["last_error"]:
            raise SystemExit(f"{case_id}: {event['kind']} refused: {life['last_error']}")


def _chunk_ids(value) -> set[str]:
    if isinstance(value, dict):
        found = {value["chunk_id"]} if isinstance(value.get("chunk_id"), str) else set()
        return found.union(*(_chunk_ids(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(_chunk_ids(v) for v in value))
    return set()


def _case_number(path: str) -> int | None:
    m = re.search(r"/CF-(\d{4})", path)
    return int(m.group(1)) if m else None


def _freeze(value, case: int | None):
    """Clock times (when a case was made, when each agent step ran) are this run's real time. They become
    fixed times on the sample's 'today', so the bundle is the same on every run (--check)."""
    if isinstance(value, list):
        for v in value:
            _freeze(v, case)
    elif isinstance(value, dict):
        n = _case_number("/" + value["id"]) if str(value.get("id", "")).startswith("CF-") else case
        for key, v in value.items():
            if key == "created_at" and "case_count" in value:                # a client
                value[key] = f"{TODAY}T08:00:00+00:00"
            elif key in ("at", "created_at") and isinstance(v, str) and "T" in v and n is not None:
                value[key] = f"{TODAY}T{8 + n:02d}:{int(value.get('seq', 0)) if key == 'at' else 0:02d}:00+00:00"
            else:
                _freeze(v, n)


PERSONAL = {   # what must never be in the public sample
    "email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "phone number": re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    "Aadhaar number": re.compile(r"(?<!\d)\d{4}\s\d{4}\s\d{4}(?!\d)|(?<!\d)\d{12}(?!\d)"),
    "PAN": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
}


def check_synthetic(bundle: dict) -> list[str]:
    """Problems that would make the bundle unfit to publish."""
    problems = []
    text = json.dumps(bundle, ensure_ascii=False)
    for what, pattern in PERSONAL.items():
        problems += [f"{what} in the bundle: {m.group(0)!r}" for m in pattern.finditer(text)]
    if {k: bundle["routes"]["/api/me"][k] for k in ADVISOR} != ADVISOR:
        problems.append("the signed-in advisor is not the made-up one")
    for client in bundle["routes"]["/api/clients"]:
        if client["name"] not in CLIENTS or client["phone"] or client["email"]:
            problems.append(f"client {client['name']!r} is not one of the made-up ones")
    for path, body in bundle["routes"].items():
        if not re.fullmatch(r"/api/cases/CF-\d{4}", path):
            continue
        if (body["consent"] or {}).get("advisor_name") != ADVISOR["name"]:
            problems.append(f"{path}: the consent was not ticked by the made-up advisor")
        name = body["case_input"].get("patient_name")
        if name and name not in SYNTHETIC_NAMES:
            problems.append(f"{path}: patient name {name!r} is not one of the synthetic ones")
        for doc in body.get("documents") or []:
            if not any(SYNTHETIC_MARK in p["text"] for p in doc["pages"]):
                problems.append(f"{path}: paper {doc['name']!r} does not say {SYNTHETIC_MARK!r}")
    return problems


def build() -> dict:
    _fake_mode()
    with tempfile.TemporaryDirectory() as tmp:
        store.DB_PATH = Path(tmp) / "app.sqlite"
        lifecycle.DB_PATH = Path(tmp) / "cases.sqlite"
        agents = fake.fake_agents()
        agents.pop("read_fn")
        lifecycle.use(lifecycle.build(**agents, checkpointer=InMemorySaver()))
        from backend.api.main import app
        with TestClient(app, headers={"X-Simulated-Today": TODAY}) as client:
            main = _create(client, _from_papers(client, _client(client, CLIENTS[0])))
            for name, (body, events, approve) in zip(CLIENTS[1:], OTHERS, strict=True):
                _record(client, _create(client, {**body, **_client(client, name)}), events, approve)

            get = lambda path: _ok(client.get(path), path)
            routes = {p: get(p) for p in ("/api/health", "/api/me", "/api/rules", "/api/cases", "/api/approvals",
                                          "/api/deadlines", "/api/reminders", "/api/clients", "/api/consent")}
            for row in routes["/api/clients"]:
                routes[f"/api/clients/{row['id']}"] = get(f"/api/clients/{row['id']}")
            for row in routes["/api/cases"]:
                url = f"/api/cases/{row['id']}"
                routes[url] = get(url)
                routes[f"{url}/progress"] = get(f"{url}/progress")
                for kind in (routes[url]["lifecycle"] or {}).get("drafts") or {}:
                    routes[f"{url}/drafts/{kind}"] = get(f"{url}/drafts/{kind}")
            for chunk_id in sorted(_chunk_ids(routes)):
                routes[f"/api/sources/{chunk_id}"] = get(f"/api/sources/{chunk_id}")
        lifecycle.use(None)
    # Client ids are random: numbered instead, in the order they are listed.
    text = json.dumps(routes)
    for n, row in enumerate(list(routes["/api/clients"]), 1):
        text = text.replace(row["id"], f"sample-{n}")
    routes = json.loads(text)
    for path, body in routes.items():
        _freeze(body, _case_number(path))
    # The sample shows its own setup, not this machine's: fake agents, no models, no storage.
    routes["/api/health"] = {"ok": True, "today": TODAY, "password_required": False, "signed_in": True,
                             "fake_agents": True, "simulated_today_allowed": False}
    return {"note": "Generated by scripts/make_demo_case.py from synthetic cases on fake agents. Do not edit.",
            "today": TODAY, "main_case": main, "routes": routes}


def main():
    bundle = build()
    problems = check_synthetic(bundle)
    if problems:
        raise SystemExit("Not written:\n  " + "\n  ".join(problems))
    text = json.dumps(bundle, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{OUT.relative_to(ROOT)} is out of date: run python scripts/make_demo_case.py")
        print("demo bundle up to date")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    cases = bundle["routes"]["/api/cases"]
    print(f"wrote {OUT.relative_to(ROOT)}: {len(cases)} cases, {len(bundle['routes'])} answers, "
          f"main {bundle['main_case']}")
    for c in cases:
        print(f"  {c['id']} {c['insurer']}: {c['stage']}")


if __name__ == "__main__":
    main()
