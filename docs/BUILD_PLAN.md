# Build plan: Day 18 to Day 25

This is the work plan for the next 8 build days. It is written for Claude Code in VS Code.
One day = one session (about 4 hours). Do the days in order: each one builds on the last.

---

## 0. How to use this file (read first, every session)

At the start of every session:
1. Read `CLAUDE.md` (project rules), `PROGRESS.md` (what is done), then the day's section below.
2. Run `python -m pytest tests evals -q`. Everything must pass before you change anything.
   If something fails, fix that first and tell the owner.
3. Work through the day's tasks in the order given. Each task says which files to touch.
4. Finish with the day's "Done when" checklist, then add a dated section to `PROGRESS.md`,
   then give the owner the commit command at the end of the day's section.

Hard rules for every session (in addition to `CLAUDE.md`):
- **Do not spend the model quota.** The project runs on Gemini's free tier (about 500 calls a day,
  shared with the owner's eval runs). Tests must use fake models (see `tests/test_team.py`,
  `tests/test_debate.py` for the pattern: a function that returns `SimpleNamespace` tool calls).
  Never run `evals.run_eval` with a real system, `scripts/check_setup.py`, or anything that calls
  Gemini unless the owner asks. From Day 21 on, use `AGENTS_FAKE=1` for all UI work.
- **The model never does arithmetic or dates.** Dates, deadlines, amounts and eligibility stay in
  `backend/rules/` as plain Python.
- **Every quote is checked by code** against its source (the case text, a search result, or a
  letter the user pasted). Unverified quotes are removed or sent back, never shown as fact.
- **No auto-submission.** The system drafts; a human approves and sends.
- **Personal data stays out of git.** `data/app/` (live cases) is gitignored; keep it that way.
- **Keep prompts in `backend/agents/prompts/*.md`**, never inline in Python.
- **Small, readable code.** Match the existing style: short functions, a docstring on each module
  saying what it does, comments only where the reason is not obvious.
- If a task needs something not covered here (a new dependency, a schema change to a test case,
  a change of scope), stop and ask the owner.

The owner works on Windows (PowerShell, `.venv`, Python 3.14). Give commands for PowerShell.

---

## 1. Where the project stands (end of Day 17)

### What it does
A rejected Indian health insurance claim ("hospitalisation not required") goes through a team of
agents that research it, debate both sides and decide whether to contest. A long-running case
then tracks the escalation path with legal deadlines worked out by code.

### Code map
| File | What it is |
|---|---|
| `backend/core/config.py` | Loads `.env`, model names (`settings.model_fast`, `model_strong`, `model_embed`, `fallback_models`) |
| `backend/core/llm.py` | `chat(messages, tools, tier, tracker)`: the only place that calls a model. Pacing, retries, fallbacks, cost cap (`CostTracker`), Langfuse logging |
| `backend/core/tracing.py` | Optional Langfuse: `span(name, as_type)`, `case_trace(case_id, system)`, `flush()`. No keys or `TRACING=off`: does nothing |
| `backend/core/clock.py` | `today()`, `set_today()`: simulated clock (also `SIMULATED_TODAY` in `.env`) |
| `backend/core/vocab.py` | Fixed vocabulary: `PATIENT_GROUNDS`, `INSURER_GROUNDS`, `ALL_GROUNDS`, `RULES` |
| `backend/core/text.py` | `norm(text)`: lower-case, collapse whitespace (used for every quote check) |
| `backend/knowledge/search.py` | `search(query, k=5, kinds=None)`: hybrid BM25 + embeddings over `data/processed/chunks.jsonl` |
| `backend/rules/stay.py` | `stay_facts(admission, discharge, hours)`: length of stay by code |
| `backend/rules/deadlines.py` | `assess(events, today, claim_amount_inr)`, `validate_event(...)`, `RULES` (each with chunk_id + exact quote), `EVENT_KINDS`, `add_months` |
| `backend/agents/single_agent.py` | Tool loop that decides a case; `render_case()`, `validate()`. Used as the team's judge (`run(..., briefing=, known_chunks=)`) |
| `backend/agents/policy_researcher.py` | Searches policy/regulations, returns verified passages (`passages`, `seen`) |
| `backend/agents/medical_evidence.py` | Findings per medical point; code labels each `record` / `insurer_claim` / `patient_claim`; `case_sections()`, `locate()` |
| `backend/agents/debate.py` | `argue(side, ...)`, `rebut(side, ...)`; `_verify(citation, case_text, chunks)` |
| `backend/agents/verifier.py` | Does each quote prove its point; ignored records |
| `backend/graph/state.py` | `CaseFile` (shared case file of the team), `entry()` log helper |
| `backend/graph/briefing.py` | `render()` research briefing, `render_debate()` for the judge |
| `backend/graph/team.py` | LangGraph team: intake → case_manager → policy_research → medical_evidence → patient_advocate → insurer_counsel → rebuttal → judge → verify (→ judge once more if problems). `run(case_input)` |
| `backend/graph/lifecycle.py` | LangGraph case lifecycle with pause/resume (SQLite checkpointer, `data/app/cases.sqlite`): `open_case`, `record_event`, `check`, `status`, `list_cases` |
| `scripts/case.py` | CLI for the lifecycle (`open`, `event`, `check`, `status`, `list`, `--today`, `--from-run`) |
| `evals/` | `run_eval.py` (systems: always_contest, always_accept, single_agent, team), `scorer.py`, `compare.py`, `cases.py` |
| `tests/` | 67 tests, all without API calls |

### Shapes you will need
**Case input** (what a user gives; `evals/cases.py::system_input` makes the same from a test case):
```json
{
  "id": "C-0001",
  "insurer": "Star Health",
  "rejection_reason_as_written": "Hospitalisation not justified; treatment could be done as OPD",
  "facts": {
    "admission": "2025-01-03", "discharge": "2025-01-05", "hours_in_hospital": null,
    "diagnosis": "Acute gastroenteritis with dehydration", "treatment_given": "IV fluids, IV antibiotics",
    "doctor_advised_admission": true, "amount_claimed_inr": 48500
  },
  "insurer_argument": "...", "complainant_argument": "..."
}
```
**Team answer** (`backend/graph/team.py::run`): `decision` ("contest"/"accept"), `summary`,
`confidence`, `grounds[]` and `rules[]` (each with a verified `citation`), `unresolved_problems`,
`cost_usd`, `team_log[]` (agent, did, details), `evidence` (`medical.findings/missing`,
`policy` passages), `debate` (`patient`, `insurer`, `rebuttals`), `verification`, `judge_rounds`.

**Citation**: case quote `{"source": "case", "quote": "..."}`; document quote
`{"chunk_id": "ombudsman-rules-2017:p9:c3", "quote": "...", "page": 9, "document": "..."}`.
Chunks in `chunks.jsonl` look like `{"id", "doc_id", "doc_title", "kind", "page", "text", ...}`.

**Lifecycle status** (`lifecycle.status(case_id)`): `waiting`, `status` (stage, deadlines[],
actions[], warnings[], penalty_due_inr, assumptions[], recommendation, last_error[]), `events[]`,
`assessment` (short), `log[]`.

### Known gaps going into Day 18
- ~~The insurer's 14-day complaint deadline comes from the IRDAI Master Circular on Protection of
  Policyholders' Interests (5 Sep 2024), which is not in the document index yet (`source_note`).~~ Indexed
  24 Dec 2026 (`irdai-mc-ppi-2024`); the rule now quotes it.
- Cases are typed in as facts; no document upload/extraction yet (planned after Day 25).
- The lifecycle keeps only a short assessment; the UI needs the full one (Day 21).
- `CLAUDE.md` "Agents" and "Stack" sections are out of date (fix on Day 18, task 1).

---

## 2. Decisions already made

| Topic | Decision |
|---|---|
| Frontend | React + Vite + TypeScript, Tailwind CSS, React Router, TanStack Query |
| Backend API | FastAPI in `backend/api/`, wrapping existing functions; no logic duplicated in routes |
| Case intake | Typed form first (Day 22). Document upload + extraction agent is a later phase |
| Long jobs | Assessment runs as a background job (one worker); UI shows agent steps live (SSE) |
| Storage | SQLite locally (`data/app/`), behind one small store module so Postgres can replace it later |
| Deploy | One Cloud Run container (FastAPI serves the built frontend), in the project's own new GCP project |
| Safety | Drafts need human approval; nothing is sent by the system; "not legal advice" notice in the UI |
| UI dev | `AGENTS_FAKE=1` returns a canned assessment instantly, so UI work never uses the model quota |

Visual style "Calm authority" (effective 23 Dec 2026, approved by the owner on the style board
https://claude.ai/artifact/HDBGTQeHx5NEw2QKd98Ws2; replaces the Day 22 mockup values). Tokens live in
`frontend/src/index.css`:
- Fonts: Inter for text, Source Serif 4 for headings, quotes and letters (self-hosted via `@fontsource`,
  no Google Fonts request); tabular figures for amounts and dates.
- Page (paper) `#FAF8F5`; cards white, soft shadow, 16px radius; lines `#E7E3DC`, input borders `#D9D4CC`.
- Text `#16202E`, muted `#5B6370`. Sidebar navy `#0F1B2D`.
- Accent teal `#0F766E` (hover `#115E59`, tint `#E7F1F0`): actions, selected states, "Contest".
- Chips (text on tint, each at least 4.5:1): likely valid / neutral slate `#EEF1F5/#475569`,
  policyholder blue `#E8EEFC/#1E40AF`, insurer rose `#FDE8EC/#9F1239`, amber `#FEF3E2/#92400E`,
  red `#FDE8E8/#991B1B`, green `#E3F4E8/#14532D`.
- Touch targets at least 44px; visible focus outline. Left nav: Cases, Approvals (badge), Deadlines,
  Rules library, Settings (Agent traces reachable from Settings).

---

## 3. The plan at a glance

| Phase | Day | Build | Result |
|---|---|---|---|
| A. Finish the agent side | 18 | Drafting agent | Complaint to insurer and Ombudsman complaint, every claim cited and checked |
| | 19 | Reply reader + escalation advisor + replay | Paste the insurer's reply, get it read and checked; replay a whole case on the simulated clock |
| | 20 | Whole-flow hardening | End-to-end tests, shared citation module, docs up to date, team eval when quota allows |
| B. API | 21 | FastAPI | Every screen's data available over HTTP, background assessment with live steps |
| C. Frontend | 22 | App shell, Cases list, New case | Can create a case and watch it being assessed |
| | 23 | Case workspace | Decision, evidence, debate, verifier, click any quote to see its source |
| | 24 | Deadlines, events, draft review | Run a case end to end from the browser, approve drafts |
| D. Ship | 25 | Polish + deploy | Password-protected app on Cloud Run |

Gate between phases: all tests pass, `PROGRESS.md` updated, owner has committed.

---

## Phase A: finish the agent side

### Day 18: Drafting agent

**Goal.** When the next action is "send complaint to insurer" or "file with Ombudsman", the system
drafts that letter from the case file. Every factual or legal statement carries a quote that code
checks. Dates and amounts are filled in by code, never written by the model. A human approves it.

**Task 1: housekeeping (15 min).**
- Update `CLAUDE.md`: "Agents" becomes: case manager (routing, code), policy researcher, medical
  evidence agent, policyholder's advocate, insurer's counsel, judge, verifier, drafter (new),
  plus code-only deadline engine. "Stack": Python 3.14 locally, LangGraph, Langfuse, FastAPI and
  React + Vite (Days 21-25), SQLite locally / Postgres later. Add: "Current plan: docs/BUILD_PLAN.md".

**Task 2: shared citation checking.** Create `backend/core/citations.py` with
`verify(citation, case_text, chunks, extra_texts=None) -> dict | None` (move the logic from
`debate._verify`, keep its behaviour: case quotes may join lines with " | ", chunk quotes must be in
that chunk's text, return the cleaned citation or None). `extra_texts` is a dict of named texts
(e.g. `{"insurer_reply": "..."}`) a citation may point to with `{"source": "insurer_reply"}`; Day 19
uses it. Make `debate.py` import it (leave `_verify` as a thin alias so existing tests pass).
Add tests in `tests/test_citations.py`.

**Task 3: the drafter.** Create `backend/agents/drafter.py` and two prompts:
`backend/agents/prompts/drafter_insurer_complaint.md`, `backend/agents/prompts/drafter_ombudsman.md`.
- `draft(kind, case_input, assessment, deadline_status, known_chunks, note=None, chat_fn=chat) -> dict`
  where `kind` is `"insurer_complaint"` or `"ombudsman_complaint"`, `assessment` is the FULL team answer.
  It may also come from the single agent (`--from-run single_agent`), which has no `evidence`,
  `debate` or `verification`: treat those sections as optional and draft from grounds and rules alone.
- The model answers with a tool `submit_draft`: `subject`, and `paragraphs[]` each
  `{"purpose": "facts|grounds|rules|relief|other", "text": "...", "citations": [citation...]}`.
- **Placeholders, not numbers.** The model writes fields in braces; code fills them:
  `{rejection_date}`, `{complaint_date}`, `{admission}`, `{discharge}`, `{stay}`, `{amount_claimed}`,
  `{insurer}`, `{diagnosis}`. Unknown personal details stay as visible blanks that code adds:
  `[POLICYHOLDER NAME]`, `[POLICY NUMBER]`, `[CLAIM NUMBER]`, `[ADDRESS]`, `[PHONE]`, `[EMAIL]`.
  Code fills dates from the events and facts (format "3 January 2025"), amounts as `Rs 48,500`
  (Indian grouping), and `{stay}` from `stay_facts(...)["text"]`.
- **Checks by code** (`check_draft(draft, ...) -> list[str]`):
  1. Every paragraph whose purpose is facts, grounds or rules has at least one citation, and every
     citation passes `citations.verify`.
  2. No digits that look like a date or an amount in the model's text (regex for dd/mm/yyyy,
     "2025", "Rs"/"₹" followed by digits, "lakh"), except inside quotes. Numbers must come from
     placeholders.
  3. Unknown placeholder names are refused.
  4. For `ombudsman_complaint`: the draft states the claim amount and the relief sought, says a
     complaint was first made to the insurer (with the date placeholder), and includes the
     declaration that the matter is not before any court, consumer forum or arbitrator
     (Rule 14(5), `ombudsman-rules-2017:p9:c4`). Before writing the prompt, search `chunks.jsonl`
     for what Rule 14 says a complaint must contain and list those items in the prompt, citing
     the chunk ids you used.
  Problems go back to the model (at most 2 resubmits, like `single_agent.py`). Paragraphs still
  failing after that are dropped and listed in `removed`, never kept unverified.
- Output: `{"kind", "subject", "paragraphs" (filled, with verified citations), "removed",
  "placeholders_left" (the [BLANKS] the user must fill), "text" (the whole letter as plain text,
  rendered by code: date line, To/From blocks, subject, paragraphs, sign-off), "cost_usd"}`.
- Tone and content rules for the prompts: plain, polite, firm; one point per paragraph; quote the
  policy clause and the regulation; name what the insurer failed to show (from the debate and the
  verifier); ask for specific relief (pay the claim / the payable part, with interest where the rules
  allow). If the assessment decision is "accept", the drafter must refuse to draft unless the user
  recorded `decided_to_contest`, and then it states the case honestly without inventing grounds.

**Task 4: put drafting into the lifecycle** (`backend/graph/lifecycle.py`).
- New state fields: `full_assessment: dict` (the whole team answer; `open_case` keeps it when one
  is passed or produced) and `drafts: dict` keyed by kind, each `{..., "status": "draft"|"approved",
  "version": n, "approved_on": date|None}`.
- New node `draft` between `plan` and `wait`: if an action is `send_complaint_to_insurer` and there
  is no `insurer_complaint` draft (or `file_with_ombudsman` and no `ombudsman_complaint`), draft it.
  The drafter function is injectable in `build(assess_fn, draft_fn, checkpointer)` for tests.
- New events in `deadlines.EVENT_KINDS`: `draft_approved` (needs `draft` = kind, and that draft must
  exist), `draft_revision_requested` (needs `draft` and `note`; the next pass re-drafts with the note
  and bumps `version`). Validation goes in `validate_event` or a lifecycle-level check.
- Plan output: when a draft for the next action exists and is not approved, add action
  `approve_draft` ("Review and approve the draft before sending it"). When `complaint_sent` is
  recorded without an approved draft, add a warning (not a refusal: the user may send their own).
- Add `approve_draft(case_id, kind, on=None)` and `request_revision(case_id, kind, note)` helpers.

**Task 5: CLI.** `scripts/case.py`: `draft CASE KIND` (show the draft text and blanks),
`approve CASE KIND`, `revise CASE KIND "note"`. `--from-run` keeps working (the full answer from the
eval report becomes `full_assessment`).

**Tests** (`tests/test_drafter.py`, extend `tests/test_lifecycle.py`), all with fake models:
- a draft with a made-up quote gets sent back, then the fixed one is accepted;
- a paragraph still unverified after 2 resubmits is dropped and listed in `removed`;
- a date or amount typed by the model is refused; placeholders are filled correctly
  (`Rs 1,48,500`, "3 January 2025"); unknown placeholders refused;
- the Ombudsman draft without the court declaration is refused;
- the lifecycle drafts when the action appears, does not re-draft on a re-check, re-drafts after a
  revision request (version 2), and `approve_draft` makes the `approve_draft` action disappear;
- "accept" assessment: no draft until `decided_to_contest`.

**Done when**
- [ ] `python -m pytest tests evals -q` passes (no API calls in tests).
- [ ] `python -m scripts.case --today 2025-01-12 open D18 --eval-case HNR-001 --from-run single_agent`
      then `event D18 rejection_received 2025-01-10` shows a draft waiting for approval
      (this one call uses 1-3 model calls: ask the owner before running it).
- [ ] Every paragraph in that draft shows its citations; no unverified text; blanks listed.
- [ ] `PROGRESS.md` updated.

**Commit:** `git add . ; git commit -m "Day 18: drafting agent with checked citations, approval flow" ; git push`

**Pitfalls.** Do not let the model write dates/amounts "helpfully": the check must catch it. Keep
the rendered letter plain text (the UI shows it; export to .docx can come later). Do not store the
drafted text anywhere tracked by git.

---

### Day 19: Reading the insurer's reply, escalation advice, and replaying a case

**Goal.** The user pastes the insurer's reply letter; an agent reads it and proposes the event to
record (outcome, amount offered, whether the Ombudsman's details were given), with quotes checked
against the letter. The user confirms before anything is recorded. An advisor explains the options
at each stage. A whole case can be replayed on the simulated clock as a test.

**Task 1: reply reader.** `backend/agents/reply_reader.py` + `prompts/reply_reader.md`.
- `read_reply(reply_text, case_input, chat_fn=chat) -> dict` with tool `submit_reading`:
  `outcome` (resolved / partly / rejected / unclear), `amount_offered_inr` (number or null),
  `ombudsman_details_given` (true/false), `reasons[]` (each with a quote), `reply_date_text`
  (as written in the letter), `new_grounds` (reasons the insurer did not give before).
- Every quote checked with `citations.verify(..., extra_texts={"insurer_reply": reply_text})`.
  Unverified reasons dropped. `amount_offered_inr`: code re-reads the number from the quoted text
  (regex on the quote the model gives for it); if they disagree, set `needs_confirmation`.
- Code parses `reply_date_text` into a date when it can (formats: 03/01/2025, 3 Jan 2025,
  3rd January 2025, 2025-01-03); otherwise `needs_confirmation`. Do NOT let the model output the date.
- Output includes `proposed_event` (`{"kind": "insurer_reply", "on", "outcome",
  "ombudsman_details_given", "amount_offered_inr"}`) and `needs_confirmation[]`.
- Lifecycle helper `propose_reply(case_id, reply_text)` returns the reading without recording it;
  the user confirms by calling `record_event` with the (possibly edited) proposed event.
  Store the reply text in state (`documents["insurer_reply"]`) so later drafts can quote it.

**Task 2: escalation advisor.** `backend/agents/advisor.py` + `prompts/advisor.md`.
- `advise(lifecycle_status, full_assessment, reply_reading=None) -> dict`: a short plain-language
  explanation of the options now open (taken from `status["actions"]`, never invented), what each
  involves, and a recommendation with reasons (each reason citing the deadline rule key or a quote).
- It may NOT add actions, change dates or eligibility: code compares its options with
  `status["actions"]` and drops anything else. Example: partial offer of Rs 30,000 on a Rs 48,500
  claim → options "accept the offer" vs "go to the Ombudsman for the rest (Rs 18,500, by code)".
- Called by the lifecycle `plan` node only when the stage changes (not on every check), stored in
  state as `advice`.

**Task 3: scenarios and replay.** `data/scenarios/*.json` (synthetic, no real people), each:
`{"case_input" (or "eval_case"), "assessment_from" (fake/canned), "steps": [{"today", "event" or
"check" or "reply_text", "expect": {"stage", "actions_include", "warnings_include"}}]}`.
`scripts/replay.py SCENARIO` runs it on the simulated clock and prints a timeline. Write 4 scenarios:
1. insurer never replies → Ombudsman after 1 month, deadline warning near the 1-year limit;
2. insurer rejects without Ombudsman details → warning, Ombudsman route, award allowed, insurer pays late → penalty;
3. partial offer accepted → case closes;
4. assessment says "accept" → user decides to contest → drafts appear.

**Tests**: reply reader with fake model (made-up quote dropped; amount mismatch flagged; date
parsed by code; unparseable date → needs_confirmation); advisor cannot add an action;
`tests/test_scenarios.py` runs all 4 scenarios with fakes (no API).

**Done when**: tests pass; `python -m scripts.replay data/scenarios/<name>.json` prints a clean
timeline for each scenario with no model calls (fakes); `PROGRESS.md` updated.

**Commit:** `git commit -m "Day 19: reply reader, escalation advisor, scenario replay"`

---

### Day 20: Whole-flow hardening

**Goal.** Everything built so far works together, is documented, and has an honest score.

**Tasks**
1. **End-to-end test** `tests/test_end_to_end.py`: case input → team (fake models for every agent)
   → lifecycle open → draft → approve → complaint_sent → reply via reply reader → Ombudsman draft →
   approve → filed → award → complied → closed. Assert the stage after each step.
2. **Fakes in one place**: move the fake-model helpers used across tests into `tests/fakes.py`
   (`scripted(...)`, `submit(name, args)`, `empty_findings`), and a `backend/agents/fake.py`
   `canned_assessment(case_input)` that returns a realistic full team answer instantly (used by
   `AGENTS_FAKE=1` from Day 21). Build its content from a real saved team answer in `evals/runs/`
   if one exists, with the case id swapped.
3. **Rule sources**: if the owner has downloaded the IRDAI Master Circular on Protection of
   Policyholders' Interests (5 Sep 2024) into `data/raw/regulations/`, add it to
   `data/documents.json`, run `python -m scripts.ingest` and `python -m scripts.build_index`
   (the index build uses the embedding quota: ask first), find the 14-day grievance text and give
   `deadlines.RULES["insurer_resolve_14_days"]` its chunk_id and exact quote. Otherwise leave it.
4. **Docs**: rewrite `README.md` sections "How it works" (agent team diagram in text, lifecycle,
   deadline engine), "Run a case from the command line", "Run the evals". Keep it short.
5. **Team eval (owner runs it, quota permitting)**: give the owner these commands and record the
   results in `PROGRESS.md` when they paste them:
   `python -m evals.run_eval --system team --set dev` then
   `python -m evals.compare --latest single_agent team --set dev` (and the same with `--set heldout`).
6. **Review items** (ask the owner before changing any test case file): list in `PROGRESS.md`
   which dev cases have inputs that repeat the Ombudsman's reasoning (review item B10) and propose
   cleaned wording; do not edit `data/cases/` without the owner's yes.

**Done when**: all tests pass including the end-to-end one; README updated; `PROGRESS.md` has a
"State at end of Phase A" section listing what works, known weaknesses and eval numbers (or
"pending quota").

**Commit:** `git commit -m "Day 20: end-to-end test, shared fakes, docs"`

---

## Phase B: API

### Day 21: FastAPI backend

**Goal.** Every screen's data is available over HTTP. Assessments run in the background and the
UI can watch each agent step live. UI development never touches the model quota.

**Dependencies** (pinned in `requirements.txt`, already listed: fastapi, uvicorn). Add
`sse-starlette` only if you need it; a plain `StreamingResponse` with `text/event-stream` is enough.

**Task 1: app store** `backend/store.py` (SQLite file `data/app/app.sqlite`, stdlib `sqlite3`, one
connection per call, WAL mode). Tables:
- `cases(id TEXT PRIMARY KEY, created_at, title, case_input JSON, job_status TEXT
  (queued|running|done|failed), job_error TEXT, full_assessment JSON)`
- `progress(case_id, seq INTEGER, at, agent, did, details JSON)`, primary key `(case_id, seq)`.
Functions: `create_case`, `get_case`, `list_cases`, `set_job`, `save_assessment`, `add_progress`,
`get_progress(case_id, after_seq)`. Keep SQL inside this file only (so Postgres can replace it).
Case ids: `CF-0001`, `CF-0002`, ... generated by the store.

**Task 2: live progress from the team.** In `backend/graph/team.py` add
`run_streaming(case_input, on_step)` that uses `graph.stream(..., stream_mode="updates")` and calls
`on_step(log_entry)` for every new `log` entry, then returns the same answer as `run`. Keep `run`
working unchanged (evals use it).

**Task 3: jobs** `backend/api/jobs.py`: a single-worker `ThreadPoolExecutor` (the model pacing is
global; one assessment at a time). `submit_assessment(case_id)`: set running → `run_streaming`
writing progress to the store → save full answer → `lifecycle.open_case(case_id, case_input,
claim_amount_inr, assessment=full_answer)` → set done. Any exception → failed with the message.
If `AGENTS_FAKE=1`, use `backend/agents/fake.py::canned_assessment` and emit fake progress steps
(about 0.5 s apart) so the live view can be built and tested.

**Task 4: routes** (`backend/api/main.py` app, routers in `backend/api/routes/`, request/response
models in `backend/api/schemas.py` with Pydantic). All under `/api`:
| Method and path | Does |
|---|---|
| `GET /api/health` | `{"ok": true, "fake_agents": bool, "today": date}` |
| `POST /api/cases` | body = case input without `id` (validated: dates ISO, admission ≤ discharge, amount ≥ 0, required text fields). Creates case, queues assessment, returns `{"id", "job_status"}` |
| `GET /api/cases` | list: id, title, insurer, created_at, job_status, decision, stage, next deadline (date, what, days_left/late), approvals pending count |
| `GET /api/cases/{id}` | case input, job status/error, full assessment, lifecycle status (if opened), drafts, advice |
| `GET /api/cases/{id}/stream` | SSE: sends progress rows after `Last-Event-ID` / `?after=`, then `event: done` or `event: failed`; heartbeat every 15 s |
| `POST /api/cases/{id}/retry` | re-queue a failed assessment |
| `POST /api/cases/{id}/events` | body = event; returns lifecycle status (refusals come back in `last_error`, HTTP 200) |
| `POST /api/cases/{id}/check` | re-plan on today's date |
| `POST /api/cases/{id}/reply` | body `{"text"}` → reply reading + proposed event (nothing recorded) |
| `GET /api/cases/{id}/drafts/{kind}` | the draft |
| `POST /api/cases/{id}/drafts/{kind}/approve` | approve |
| `POST /api/cases/{id}/drafts/{kind}/revise` | body `{"note"}` |
| `GET /api/sources/{chunk_id}` | `{"chunk_id", "doc_id", "doc_title", "page", "text", "file"}` from `chunks.jsonl` (cached) |
| `GET /api/rules` | deadline rules (`deadlines.RULES`) + grounds/rules vocabulary with descriptions |
| `GET /api/deadlines` | all open/overdue deadlines across cases, soonest first |
| `GET /api/approvals` | drafts waiting for approval across cases |
Errors: 404 for unknown case, 409 for actions on a case still being assessed or closed, 422 for
invalid bodies. CORS for `http://localhost:5173`. A `--today` equivalent: header
`X-Simulated-Today` honoured only when `ALLOW_SIMULATED_TODAY=1` (for demos and tests).

**Task 5: run it.** `uvicorn backend.api.main:app --reload --port 8000`. FastAPI docs at
`/docs` must show every route with example bodies.

**Tests** `tests/test_api.py` with FastAPI `TestClient`, `AGENTS_FAKE=1`, temp SQLite paths
(monkeypatch the store path and `lifecycle.use(build(..., InMemorySaver()))`): create → stream
reaches done → case shows decision and stage; invalid body 422; unknown case 404; event refused
returns `last_error`; sources returns the chunk text; approvals lists a draft; deadlines sorted.

**Done when**: tests pass; with `AGENTS_FAKE=1` the owner can create a case in `/docs`, watch
`/stream` and see the case listed; `PROGRESS.md` documents how to run the API.

**Commit:** `git commit -m "Day 21: FastAPI backend, background assessment with live steps"`

**Pitfalls.** SQLite + threads: open a new connection per call (`check_same_thread=False` only on
the LangGraph saver). Do not put business logic in routes: call `lifecycle`, `deadlines`, `store`.
Never return the raw LangGraph state; map it to the schema.

---

## Phase C: Frontend

General rules for Days 22-24:
- Code in `frontend/` (React + Vite + TypeScript). Components small, one per file, in
  `frontend/src/components/`; pages in `frontend/src/pages/`; API calls only in `frontend/src/api/`.
- Types come from the API: `npx openapi-typescript http://localhost:8000/openapi.json -o
  src/api/schema.d.ts` (re-run after API changes). No hand-copied types that can drift.
- Data fetching with TanStack Query (cache keys: `["cases"]`, `["case", id]`, ...). Invalidate after
  every POST.
- Every screen has loading, empty and error states. Every form field has a `<label>`. Buttons are
  real `<button>`s. Works at 390px wide (phone) and 1280px+.
- Always run the API with `AGENTS_FAKE=1` while building the UI.
- Add `npm run build` and `npm run lint` to the day's "Done when".

### Day 22: App shell, Cases list, New case

**Task 1: setup.** Check `node -v` (needs 20+; if missing, tell the owner to install Node LTS).
`npm create vite@latest frontend -- --template react-ts` (the folder has only `.gitkeep`: remove it
first). Add Tailwind v4 (`@tailwindcss/vite`), `react-router-dom`, `@tanstack/react-query`.
Vite proxy: `/api` → `http://localhost:8000`. Fonts: Inter + Space Grotesk (Google Fonts link in
`index.html`). Tailwind theme with the colours in section 2. `.gitignore`: `frontend/node_modules`,
`frontend/dist`.

**Task 2: shell.** Header (app name "Claim Fighter", shield icon as inline SVG), left nav (Cases,
Approvals with count from `/api/approvals`, Deadlines, Rules library, Agent traces, Settings),
main area. On phones the nav becomes a top menu button. A thin notice bar at the bottom:
"Claim Fighter prepares drafts and tracks deadlines. It is not legal advice; you decide what to send."
Routes: `/cases`, `/cases/new`, `/cases/:id`, `/cases/:id/drafts/:kind`, `/approvals`, `/deadlines`,
`/rules`, `/settings`. Unbuilt pages show a simple "Coming on Day N" placeholder.

**Task 3: Cases list** (`/cases`). Table on desktop, cards on phone: case id, insurer, rejection
reason (shortened), decision chip (Contest = blue, Likely valid = grey, Assessing = amber with a
spinner, Failed = red), stage, next deadline with days left (red when overdue, amber under 30
days). Sort by next deadline. "New case" button. Empty state explains what a case is.

**Task 4: New case** (`/cases/new`). Sections: Insurer and rejection (insurer name, rejection
reason as written in the letter, rejection letter date → becomes the `rejection_received` event),
Hospital stay (admission date, discharge date, hours if known, diagnosis, treatment given, doctor
advised admission: yes / no / not stated), Claim (amount in rupees), Both sides (what the insurer
says, what the patient says). Client-side checks mirror the API (discharge not before admission,
dates not in the future). Do not work out the length of stay in the browser: the case page shows
the value computed by the backend (`backend/rules/stay.py` owns that rule). On submit: POST, then
go to `/cases/:id`.

**Task 5: live assessment view** (first part of `/cases/:id`). While `job_status` is queued or
running: a timeline that fills from `/api/cases/:id/stream` (EventSource), one row per agent step
(agent name with a coloured badge as in the mockup, what it did, time). On `done`, refetch the case.
On `failed`: the error and a Retry button.

**Done when**: with `AGENTS_FAKE=1`, creating a case from the form shows the live steps and then
lands on the (basic) case page; list shows it; `npm run build` and `npm run lint` clean;
`PROGRESS.md` explains `npm install`, `npm run dev`.

**Commit:** `git commit -m "Day 22: frontend shell, cases list, new case form, live assessment"`

### Day 23: Case workspace

**Goal.** The case page shows what the team decided and why, and every quote can be traced to its
exact source.

**Layout** (follow the owner's mockup "Main" screen): header with breadcrumbs, title (rejection
reason), chips (stage, decision, insurer), and primary action button (depends on next action:
"Review draft", "Record insurer's reply", "File with Ombudsman"...). Then four summary cards:
Decision (Contest / Likely valid, with confidence), Amount claimed, Time in hospital (the line
computed by code, from the case text), Next deadline (what and days left). Then two columns.

**Left column**
1. **Decision panel**: summary; grounds as a list (name in plain words from `/api/rules`
   vocabulary, explanation, citation chip); rules relied on (same); verifier verdict badge on each
   (supports = green, partly = amber, does not support = red, with the reason on hover/tap);
   unresolved problems (if any) in an amber box.
2. **Evidence panel** (from `evidence.medical`): three groups "Proven by the records",
   "Only claimed by the insurer", "Only claimed by the policyholder", and "Not in the records at all"
   (missing). Each finding with its quote.
3. **Debate panel**: two columns (phone: tabs) "Policyholder's advocate" P1..P4 and
   "Insurer's counsel" I1..I4, each point with ground, claim, citation; under each, the other side's
   reply or "Conceded" badge; each side's admitted weakness.
4. **What the agents did**: the full `team_log` timeline (same component as the live view), with
   a link "Open trace in Langfuse" when `LANGFUSE_BASE_URL` is set (API returns the URL).

**Right column**: Path to resolution (stage stepper: complaint to insurer, Bima Bharosa
(optional), Ombudsman, award, paid), next actions, warnings (each with a "rule" link), documents
placeholder ("Document upload is coming later"), case facts as entered.

**Citations everywhere**: one `CitationChip` component. Click → side drawer: for a document quote,
fetch `/api/sources/{chunk_id}` and show document title, page, and the passage with the quoted
words highlighted (match with the same normalisation as `backend/core/text.py::norm`: lower-case,
collapse whitespace); for a case quote, show the case facts with the line highlighted. Drawer is
keyboard accessible (Esc closes, focus returns to the chip).

**Done when**: a fake-assessed case shows every panel; every citation opens the right passage
with the words highlighted; phone layout works; build and lint clean.

**Commit:** `git commit -m "Day 23: case workspace with evidence, debate, verifier, source drawer"`

### Day 24: Deadlines, events, draft review

**Task 1: deadlines on the case page**: a timeline of `status.deadlines` (due date, what, who,
status chip: open with days left / met / missed / overdue with days late), each with its rule
(rule text from `/api/rules`; chunk id opens the source drawer; "not in index" shows the
`source_note`). Warnings and assumptions under it. Penalty owed, if any, in red.

**Task 2: record what happened**: a "Record an event" form: event type (plain-language labels for
`EVENT_KINDS`), date (default today), outcome when the type needs it, "the letter gave the
Ombudsman's details" checkbox for insurer replies. Refusals from `last_error` shown inline, nothing
recorded. "Paste the insurer's reply" option: textarea → `/reply` → show the reading (outcome,
amount offered, reasons with quotes, what needs confirming) → user edits the proposed event →
confirm records it. A "Re-check today" button calls `/check`.

**Task 3: draft review** (`/cases/:id/drafts/:kind`, the mockup's "Draft" screen): the letter with
each paragraph's citations as chips (source drawer), blanks like `[POLICY NUMBER]` highlighted for
the user to fill (editable fields that replace the blanks in the text shown and copied; do not send
them to the server unless the owner decides to store them), list of removed (unverified) claims in
a grey box "Left out because no source supports them". Buttons: "Approve" (POST approve, then show
"Approved. Send it yourself, then record 'Complaint sent' with the date."), "Ask for changes"
(note → revise, shows the new version when ready), "Copy letter", "Download .txt". Version number
shown.

**Task 4: cross-case pages**: `/approvals` (drafts waiting, newest first) and `/deadlines` (all
open and overdue deadlines across cases, soonest first, overdue at the top), `/rules` (rules
library: each deadline rule and each ground/rule of the vocabulary with source and quote).

**Done when**: from the browser (fake agents): create a case → draft appears → approve → record
complaint sent → paste a sample reply → confirm → Ombudsman draft → approve → record filed →
award → complied → case shows closed. Build and lint clean.

**Commit:** `git commit -m "Day 24: deadlines, events, reply reading, draft review, approvals"`

---

## Phase D: Ship

### Day 25: Polish and deploy

**Task 1: polish**: go through every page at 390px and 1280px; loading skeletons; empty states;
error messages in plain words; focus outlines; colour contrast at least 4.5:1 for text; page titles.
Settings page: shows model in use, fake mode on/off, simulated date (read-only from `/api/health`).

**Task 2: protect it** (the shared password was replaced by advisor accounts on 31 Dec 2026, see PROGRESS.md): the app will hold personal and health data. Add one shared password (env):
a login page that posts the password, the API sets an http-only, secure, same-site session cookie
(signed with `SESSION_SECRET`), and every `/api` route except `/api/health` and the login requires
it. No password set → the app refuses to start unless `ALLOW_NO_PASSWORD=1` (local dev).

**Task 3: one container**: `Dockerfile`, multi-stage: Node 20 builds `frontend/dist`; Python 3.12
slim (use 3.13 if a pinned package needs it) installs `requirements.txt`, copies `backend/`, `data/documents.json`, `data/processed/`,
the built frontend; FastAPI serves `frontend/dist` at `/` (SPA fallback to `index.html` for
non-`/api` paths). `.dockerignore` excludes `.env`, `.venv`, `data/app/`, `data/raw/`,
`evals/runs/`, `node_modules`, `_to_delete`. Runs with `uvicorn backend.api.main:app --host 0.0.0.0
--port $PORT`. Test locally with Docker if the owner has it.

**Task 4: Cloud Run** (write `docs/DEPLOY.md` with exact commands; the owner runs them):
new GCP project; enable Run, Artifact Registry, Secret Manager; secrets `GEMINI_API_KEY`,
`ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SESSION_SECRET`, Langfuse keys; build with Cloud Build; deploy with
`--min-instances 0 --max-instances 1` (one worker, SQLite single writer, free-tier rate limits),
`--memory 1Gi`. **Storage warning in the doc and on the Settings page**: Cloud Run's disk is wiped
on restart, so cases on the deployed demo are temporary until the Postgres step (backlog). Region
`asia-south1`.

**Done when**: the container builds; the owner can open the Cloud Run URL, log in, create a case
(fake mode for the first check, then one real case with the quota), and see it end to end.
`PROGRESS.md` has "State at end of Day 25".

**Commit:** `git commit -m "Day 25: polish, login, Docker, Cloud Run deploy"`

---

## After Day 25 (backlog, in priority order)
**Launch blocker (audit D1):** before real patients' papers, the model must run on a paid key (or a provider that
does not train on what it is sent). Personal details are already masked and traces hold no case text (21 Dec);
the medical details still reach the provider. See docs/DEPLOY.md, "Privacy".

1. ~~Postgres for the store and LangGraph checkpoints (Cloud SQL; `langgraph-checkpoint-postgres`),
   so deployed cases survive restarts.~~ Code done 17 Dec; creating the database is docs/DEPLOY.md step 7.
2. ~~Document upload + extraction agent (rejection letter, discharge summary, bills → case facts,
   each fact with a quote and page from the uploaded file; the user confirms every fact).~~ Done 17 Dec,
   with scans and photos (printed text; not handwriting).
3. ~~Export drafts to .docx~~ (done 18 Dec); ~~email reminders before deadlines~~ (code done 19 Dec;
   turning it on is docs/DEPLOY.md step 8).
4. Stronger model for the judge (compare on dev and held-out; decide with the cost per case).
   Tooling and free baseline done 20 Dec; trying a stronger model needs a paid key (PROGRESS.md).
5. More held-out insurer-win judgments; clean the dev inputs that leak the answer (review B10).
6. ~~B2B vs B2C decision~~ (31 Dec: advisors, B2B); ~~advisor accounts, in 4 sessions~~ (done 31 Dec, PROGRESS.md).
