# Insurance Claim Agent

AI agents that investigate rejected Indian health insurance claims ("hospitalisation not required"),
decide whether to contest, draft the complaint letters, and track the case through the insurer and the
Insurance Ombudsman. Every argument is backed by a quote from the policy, the regulations or the case
records, and code checks every quote. See CLAUDE.md for the rules, PROGRESS.md for status and results,
docs/BUILD_PLAN.md for the plan.

![A case page: the team's decision "Worth contesting", the claim amount and time in hospital, the tabs for evidence, debate and letters, and the path from the insurer to the Ombudsman](docs/screenshots/case-overview.png)

**Try the sample case:** with the web app running, open `/demo`, or `/welcome` for the front page. Neither
needs a sign-in, and both run only on bundled synthetic data: they never call the API.

- **A team of agents, not one answer.** Policy researcher, medical evidence, an advocate for each side, a
  judge and a verifier work on one shared case file. You can read each side's argument and every step they took.
- **Every claim cited.** Each point carries the document, page and exact words. Code checks every quote, and the
  verifier blocks any claim without one.
- **Can say "this rejection looks valid".** It says so, and why, instead of contesting every case.
- **Dates in code, not AI.** Deadlines, amounts and eligibility come from `backend/rules/`, each tied to its rule
  (Ombudsman Rules 2017, IRDAI circulars) and the rule's effective date.
- **Sees the case through.** It drafts the complaint to the insurer, then to the Ombudsman, reads the insurer's
  reply, and keeps every deadline. You approve every letter and send it yourself.
- **Made for insurance advisors.** Each advisor signs in and sees only their own clients and cases. Every case
  belongs to a client and keeps a record of the client's consent.
- **Start from your papers.** Upload the rejection letter, discharge summary and bill; the facts found are
  proposed with their quotes, and you accept each one.

| The two sides, argued | A letter you approve | A rejection that looks valid |
|---|---|---|
| ![Debate tab: the policyholder's and the insurer's points, each with citations, and the replies as a thread](docs/screenshots/case-debate.png) | ![Draft complaint shown as a letter, with blanks to fill in and Approve, Copy and Download buttons](docs/screenshots/draft.png) | ![A case where the team's decision is "This rejection looks valid"](docs/screenshots/case-looks-valid.png) |

More in [docs/screenshots/](docs/screenshots/), including phone sizes.

## First-time setup (Windows)
1. Install Python 3.12 (3.14 works) and Git.
2. In this folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. Put your Gemini API key in `.env` (free from https://aistudio.google.com/apikey).
4. The search index (`data/processed/`) is in git, so there is nothing to build. Only after adding or changing
   a source PDF, rebuild it and commit both files:
   ```
   python scripts\ingest.py         # PDFs -> citable sections (seconds)
   python scripts\build_index.py    # meaning-search index (about 8 minutes on the free tier)
   ```
5. Check everything: `python scripts\check_setup.py`

## How it works
**1. The team assesses the case** (`backend/graph/team.py`, about 13 model calls):
```
intake -> case manager --> policy researcher   (searches policy + regulations; keeps quotes found in results)
              ^        --> medical evidence     (what the records PROVE vs what each side only CLAIMS)
              |        --> policyholder's advocate  \  each argues one side with cited points,
              |        --> insurer's counsel        /  then each answers the other (rebuttal)
              |        --> judge                (decides contest / accept, with grounds and rules)
              +------- <-- verifier             (does each quote prove its point? sends back once)
```
The case manager is plain code: it routes by what is missing from the shared case file.

**2. The case lifecycle** (`backend/graph/lifecycle.py`) runs for months, pausing between events:
```
assess -> plan -> draft -> advise -> wait (paused, saved in data/app/cases.sqlite) -> plan ...
```
- *plan* is the deadline engine (`backend/rules/deadlines.py`), plain code: stage, deadlines, next
  actions and warnings from the dated events, each tied to a rule (Ombudsman Rules 2017, IRDAI circulars).
- *draft* writes the complaint to the insurer, then to the Ombudsman. The model writes placeholders,
  code fills in dates and amounts, and paragraphs whose quotes don't check out are removed. A human
  approves every letter and sends it; the system never sends anything.
- *advise* explains the open options in plain words. It can't add options or change dates.
- The insurer's reply is read by an agent (`propose_reply`). Its quotes, date and amount are checked
  by code, and the user confirms before anything is recorded.

The model never does dates, deadlines, amounts or eligibility: those are in `backend/rules/`.

## Run a case from the command line
```
python -m scripts.case --today 2025-01-12 open C-1 --eval-case HNR-001 --from-run single_agent --amount 45000
python -m scripts.case --today 2025-01-12 event C-1 rejection_received 2025-01-10   # drafts the complaint
python -m scripts.case draft C-1 insurer_complaint          # the letter, each paragraph's sources, blanks
python -m scripts.case approve C-1 insurer_complaint
python -m scripts.case event C-1 complaint_sent 2025-01-15
python -m scripts.case reply C-1 reply.txt                  # reads the insurer's letter, proposes the event
python -m scripts.case --today 2025-03-01 check C-1         # what is due by then
python -m scripts.case status C-1
```
`--today` sets a simulated date. `--from-run` reuses a decision from an eval report (no model calls for
the assessment). Drafting and advice use 1-3 model calls each.

Replay a whole case on the simulated clock with fake agents (no model calls):
```
python -m scripts.replay data/scenarios
```

## Run the API
```
$env:AGENTS_FAKE = "1"; $env:ALLOW_SIMULATED_TODAY = "1"     # fake agents: no model calls
uvicorn backend.api.main:app --reload --port 8000
```
With `ALLOW_NO_PASSWORD=1` in `.env` (local only) there is no sign-in and every case belongs to a built-in
"local" advisor. Set it to `0` to use accounts: every `/api` route except `/api/health` and `/api/login` then
needs an advisor's email and password (the web app shows a sign-in page). Put `ADMIN_EMAIL`, `ADMIN_PASSWORD`
and `SESSION_SECRET` in `.env` first: the app makes the first admin from them, gives that admin the cases that
are already there, and refuses to start without them. There is no sign-up; add the other advisors yourself:
```
python -m scripts.advisors add asha@example.com --name "Asha Rao" --firm "Rao Insurance"   # asks for a password
python -m scripts.advisors list      # also: edit EMAIL --name/--firm/--licence, disable, enable, reset-password
```
An advisor sees only their own clients, cases, deadlines, drafts and reminders; an admin sees everyone's, and
the list of accounts in Settings, where each advisor can also change their own password. Sign out is at the foot of the sidebar.
Every case belongs to one client and keeps a consent record: who ticked the sentence, when, and its exact words
(`backend/core/consent.py`). Without it the API refuses papers and cases. After `npm run build` in `frontend/`, the API also
serves the web app itself at http://localhost:8000.
Open http://localhost:8000/docs, `POST /api/clients` to add a client, `POST /api/cases` with the example body and
that client's id, then watch
`GET /api/cases/CF-0001/stream` (each agent step as it happens, then `done`) and `GET /api/cases`.
Without `AGENTS_FAKE` the real team runs (13-17 model calls per case). Live cases are stored in
`data/app/` (gitignored), or in Postgres when `POSTGRES_URL` is set in `.env` (see `backend/core/db.py`).
To run the storage tests on Postgres as well, see the top of `tests/test_storage.py`. `X-Simulated-Today: 2025-03-01` sets the date of one request when
`ALLOW_SIMULATED_TODAY=1`.

## Run the web app
Needs Node 20+ (https://nodejs.org). In a second terminal, with the API running (above):
```
cd frontend
npm install          # once
npm run dev          # open http://localhost:5173
```
To try document upload, use the made-up papers in `data/synthetic_docs/` on the New case page. PDFs,
scans and clear photos work; handwriting does not. Scans are read on this machine (`backend/ingest/ocr.py`), not
by a model. With real agents, "Find the facts" is one model call, and the papers'
text goes to the model provider: never upload real medical records on the free tier.

The public pages need no API: `/welcome` is static, and `/demo` answers from `frontend/src/demo/demo.json`,
five synthetic cases made by the real API on fake agents (no model calls, nothing in `data/app`). After changing
the API or the agents' output, remake it and the screenshots:
```
python scripts\make_demo_case.py     # tests/test_demo_bundle.py fails while it is out of date
cd frontend; npm run screenshots     # docs/screenshots/ and the welcome page's pictures (uses Microsoft Edge)
```

After changing the API, regenerate the frontend's types with `python scripts/api_types.py` (no server needed);
CI fails if they are out of date.

## Deploy
One container (`Dockerfile`: builds the web app, then serves it from the API) on Google Cloud Run.
Exact commands: [docs/DEPLOY.md](docs/DEPLOY.md). Cases on the deployed demo are temporary unless you add Postgres (step 7 there).

## Run the evals
```
python -m pytest tests evals -q                                   # all tests (no API calls: tests/conftest.py blocks them)
$env:RUN_LIVE_API=1; python -m pytest -m live tests -q            # only the few tests that call the real API (uses quota)
# GitHub runs the same tests (also on Postgres), ruff and the frontend checks on every push: .github/workflows/tests.yml
python -m evals.run_eval --system single_agent --limit 3          # try on 3 cases
python -m evals.run_eval --system team --set dev                  # dev set (2010 Ombudsman awards)
python -m evals.run_eval --system team --set heldout              # held-out set (court judgments; never tune on it)
python -m evals.run_eval --system team --resume                   # continue a stopped run
python -m evals.compare --latest single_agent team --set dev      # two systems side by side
```
Reports are saved in `evals\runs\`. A team run costs 13-17 calls per case (24 dev cases: 300-400 calls,
so it may need two days on the free tier; `--resume` continues).

## Layout
- `frontend/` the web app (React + Vite + TypeScript); see `frontend/README.md`. `src/demo/` is the public sample
- `backend/api/` the HTTP API (FastAPI): routes, schemas, background jobs; `backend/store.py` its SQLite store
- `backend/agents/` the agents and their prompts (`prompts/*.md`); `fake.py` for runs without a model
- `backend/graph/` the team graph and the case lifecycle
- `backend/rules/` dates, deadlines, amounts, length of stay: plain code
- `backend/core/` model calls, citation checking, clock, vocabulary
- `evals/` test case loader, scorer, runner, comparison
- `data/` source PDFs, test cases (`cases/` dev, `heldout_cases/` held-out), `scenarios/`, search index (`processed/`)
- `scripts/` command-line tools; `tests/` automated tests (fake models in `tests/fakes.py`)
