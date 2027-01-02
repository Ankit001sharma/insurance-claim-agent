# Progress

Start date: 9 Dec 2026 · Target: about 17 Feb 2027 · 4 hours a day, 5 days a week

## Decisions
- Scope: one rejection reason ("hospitalisation not required") across all insurers.
- Model provider: Gemini to start (free AI Studio tier; Flash = fast, Pro = strong, gemini-embedding-001 for search), behind LiteLLM so it can be switched. Mistral dropped (no free tier, 9 Dec). Week 6: compare Gemini Pro vs Claude Sonnet as the strong model on the 30 cases.
- 9 Dec: Gemini Pro has zero free-tier quota, so Flash is both fast and strong for now. Add billing before the week-6 comparison.
- Free-tier Gemini may use prompts for training: only synthetic patient data and public awards go to it.
- Code: owner's personal GitHub account.
- Hosting: a new, separate Google Cloud project (check billing can be attached early).
- B2B vs B2C: decide by week 6, based on outreach replies. Build a generic case workspace until then. Decided 31 Dec (next line).
- 31 Dec: we sell to insurance advisors, POSPs and brokers (B2B). Their clients are the policyholders, so the
  person using the app is usually the advisor, not the patient.
- UI reference: the design mockup (case workspace, review and approve, all cases).

## Plan
| Week | Dates | Goal | Done when |
|---|---|---|---|
| 1 | 9-15 Dec | Sources, 30 test cases, scorer | Every case has an expected answer |
| 2-3 | 16-29 Dec | Document reading, search, single agent | Decision accuracy well above the 58% 'always accept' baseline; rules recall at least 0.8; every ground cited |
| 4-5 | 30 Dec-12 Jan | Case manager + policy, medical, regulation agents | Agents share evidence, ask for missing docs |
| 6 | 13-19 Jan | Advocate, insurer, verifier | Team beats single agent on the same cases |
| 7-8 | 20-29 Jan | Memory, deadlines, re-planning, escalation, approval | Simulated case reaches Ombudsman stage |
| 8-9 | 30 Jan-8 Feb | Testing, cost control, fixes | No unsupported citations in test set |
| 10 | 9-16 Feb | Interface, login, hosting | Full case demo online |

## Week 1 tasks
- [x] Day 1: project structure, CLAUDE.md, PROGRESS.md, config, model layer, setup check
- [x] Day 1: owner downloaded rules, Star Comprehensive V.24 policy, Mediclaim-Book13 awards
- [x] Day 1: switched model provider from Mistral to Gemini (config, .env.example, setup check)
- [ ] Day 1: owner adds GEMINI_API_KEY to .env and runs scripts/check_setup.py
- [x] Days 2-3: extracted 26 cases from Mediclaim-Book13 (see data/cases/REVIEW.md)
- [x] Claude verified all 26 cases; owner decided HNR-003 (allowed) and HNR-022 (dismissed)
- [x] Owner spot-checked HNR-007, HNR-019, HNR-025: all match
- [ ] Add 5-10 recent cases (consumer court judgments, post-2016 rules)
- [x] Day 4: expected decision, grounds and rules for each case (fixed vocabulary in evals/vocab.py)
- [x] Day 5: scorer with citation checking (evals/scorer.py), runner (evals/run_eval.py), 5 passing tests

## Week 2 tasks
- [x] Day 6: document reader (backend/ingest/pdf_reader.py, scripts/ingest.py): 669 citable chunks from 5 documents, each with page number; Hindi pages of the Master Circular dropped; award book excluded from search (it is the test set)
- [x] Day 7: search (backend/knowledge/search.py): keyword (BM25) + meaning (Gemini embeddings), fused; 6 retrieval tests pass on keywords alone
- [x] Owner built the embeddings index; all search tests pass
- [x] Day 8: single agent v1 (backend/agents/single_agent.py): chooses its own searches, submits decision + grounds from the fixed list, every citation checked by code (invented quotes flagged); tested with a fake model
- [x] First real run, 3 cases (11 Dec): 3/3 decisions right, grounds recall 0.83, precision 0.61, rules recall 1.0; 7/9 citations verified, cost $0.02
- [x] Fixes from that run: case shown as plain text so facts can be quoted exactly (" | " joins two lines); prompt: citation must prove its ground; each answer records which model produced it; warning when a run mixes models
- [x] Full 24-case run, 14 Dec, Flash-Lite only: decisions 79.2% (baseline 58.3%), grounds recall 0.66, precision 0.57, rules recall 0.69, cost $0.075. Report: evals/runs/20261214-091336-single_agent.json
- [x] Day 9 failure review: (1) zero document citations, 51/51 quotes were from case facts; (2) HNR-015/020 claimed 24h from dates alone; (3) HNR-018/019 ignored doctor's advice and emergency; (4) HNR-014 cannot express a partial win
- [x] Day 10 fixes (general, not tuned to specific cases): rules must cite a search result; code validates answers and sends them back (up to 2 resubmits); length of stay calculated by code (backend/rules/stay.py)
- [x] Re-run 14 Dec (report 20261214-101659): decisions 79.2% (same 5 wrong), grounds recall 0.73 (up from 0.66), precision 0.62, rules recall 0.58 (down: agent now lists only rules it can quote), document citations 0 -> 34 all verified, 11/24 cases self-corrected after a send-back, 0 unresolved, cost $0.14
- [x] Misspelled ground names (e.g. 'stay_net_24_hours') now rejected by validation
- Week 2 target check: decisions well above 58% YES; every ground cited YES; rules recall >= 0.8 NO (0.58)
- [x] Held-out set (data/heldout_cases, 14 Dec): 15 consumer court judgments 2016-2026, 13 patient wins / 2 insurer wins; baselines: always contest 86.7%, always accept 13.3%. Run with --set heldout
- [x] First held-out run (14 Dec, report 20261214-110456): decisions 66.7% (below 'always contest' 86.7%), grounds recall 0.42, rules recall 0.43. Main failure: ignores doctor's advice / insurer's lack of medical opinion (HO-003/005/007, same as dev HNR-018/019). HO-011 is a genuine conflict between 2010 Ombudsman view and 2024 NCDRC view.
- [x] Fix (general principle, seen in 5 cases across both sets): prompt now states burden of proof on insurer for exclusions, doctor's advice, parties' arguments are not evidence, partial payment
- NOTE: the held-out set has now been looked at once to diagnose. Fresh judgments added from here on become the clean final test.
- [ ] Add 4-6 more insurer-win judgments to balance the held-out set
- [ ] Re-run dev and held-out with the new prompt (about 210 calls: may need two days on the free tier)
- Open question: HNR-002 expects 'insurer_gave_no_medical_opinion' but the case input does not clearly show it; review after full run (do not edit the test just to pass)
- [ ] Day 9: first real eval run + failure review
- [ ] Day 10: fix the biggest failure

## Code review (15 Dec)
Session 1 done (bugs, with tests in tests/test_robustness.py):
- [x] A1 budget cap: BudgetExceeded no longer treated as a failed call (it used to try the fallback model and spend more)
- [x] A1b after a rate-limit wait the call is retried (not treated as success)
- [x] A2 --resume re-runs cases that failed (errors were saved and reused before)
- [x] A3 search falls back to keywords if the embedding API fails; query embeddings cached; O(n^2) filter fixed
- [x] A4 malformed model output (strings, missing names) no longer crashes a case
- [x] A5 validation: at least one ground; decision must have a ground on its side
- [x] A6 stay: same-day = under 24h; impossible dates flagged
- [x] B7 leak test covers held-out judgments too
- [x] B8 search index records its embedding model; index from another model is ignored
Session 2 done (cleanup):
- [x] C12 one way to call models: chat(); complete() and EmptyResponse removed; check_setup uses chat()
- [x] C13 unused settings (model_ocr, database_url) and search option (doc_ids) removed; one text helper (backend/core/text.py)
- [x] C14 requirements: versions locked to the tested ones; unused mistralai and pydantic removed
- [x] C15 vocabulary moved to backend/core/vocab.py (application no longer imports from evals/)
- [x] C16 search: vectors normalised once at load; spelling normaliser no longer mangles words like "otherwise"
- [x] C17 .env.example, config defaults, README, CLAUDE.md, scorer docstring, check_setup updated
- [x] C18 duplicate judgments -> _to_delete/duplicate-judgments; 6 unused judgments -> data/raw/heldout/not_used; a personal resume found in data/raw/heldout moved to _to_delete/personal (never committed) To discuss: B9 (2025 Star policy as reference wording for 2010 cases), B10 (some dev inputs echo the Ombudsman's reasoning), B11 (no partial-win metric; errors counted as wrong).

## 15 Dec evening
- Held-out re-run after the burden-of-proof prompt (report 20261215-180351): still 66.7%; 2 fixed (HO-001, HO-005), 2 broke (HO-002, HO-013). No measurable effect; run-to-run randomness of Flash-Lite is as large as the change. HO-007: model states the doctor advised admission and still accepts.
- Dev run of 15 Dec failed completely: internet/DNS down (Errno 11001), not a code bug. Re-run with --resume.
- Fixes: runner stops after 3 cases in a row cannot reach the API; temperature 0 for agent calls (repeatable scores); test for rate-limit retry made compatible with real LiteLLM.
- Conclusion: more prompt tuning on Flash-Lite is not worth it. Next: week 3 multi-agent (debate + verifier), and/or a stronger model for the decision.

## 16 Dec - Day 11: team skeleton
- backend/graph/state.py: the shared case file (CaseFile). Agents only read/write it; the log records who did what.
- backend/graph/team.py: LangGraph graph intake -> case_manager -> research/debate/decide/verify -> case_manager ... -> END.
  Case manager routes by what is missing from the case file. research/debate are placeholders (Days 12-13);
  decide = single agent as stand-in; verify = code checks. MAX_DECIDE_ROUNDS=1 until the decider takes verifier notes.
- backend/core/tracing.py: optional Langfuse tracing (no keys or TRACING=off -> does nothing). Each case = one trace
  (session = case id); each node a step; each model call a generation with tokens and cost.
- evals: --system team. Tests: tests/test_team.py.

## 16 Dec - dev re-run (temperature 0): 83.3% decisions, grounds recall 0.76, precision 0.66, rules recall 0.60,
   30 verified rule citations, 0 errors, $0.14. Baseline for the team. Wrong: HNR-014/018/019 (accepted, should contest), HNR-020.

## 16 Dec - Day 12: researchers
- backend/agents/policy_researcher.py: searches 2-4 times, submits passages tagged rule + which side it helps.
  Code keeps only quotes found word for word in chunks it retrieved.
- backend/agents/medical_evidence.py: one call; lists findings per medical point with a case quote.
  CODE decides the source from where the quote sits: record (Facts lines) / insurer_claim / patient_claim;
  unverifiable quotes dropped. Also lists key records that are missing (doctor's advice, treatment, diagnosis, 24h).
- backend/graph/briefing.py renders both into a briefing; the decider (single agent) reads it and can cite
  the researcher's chunk_ids directly (single_agent.run briefing= / known_chunks=).
- Graph: case_manager routes policy_research -> medical_evidence -> debate (placeholder) -> decide -> verify.
- Tests: tests/test_researchers.py.

## 16 Dec - Day 13: debate
- backend/agents/debate.py: argue(side) - policyholder's advocate / insurer's counsel, 1-4 points each with a
  ground from that side's vocabulary and a citation (case quote or a chunk the policy researcher retrieved);
  code drops points whose quote is not found. Each side also names the other side's best argument.
  rebut(side) - answers the other side's points by number or concedes them; unsupported quotes are flagged.
- Graph: ... medical_evidence -> patient_advocate -> insurer_counsel -> rebuttal -> judge -> verify.
  Judge = single agent loop reading briefing + debate (briefing.render_debate, with a judge note:
  records over claims, insurer proves its exclusion, concessions count, many rejections are valid).
- REBUTTAL_ROUND flag in team.py (False saves 2 calls/case). ~12 model calls per case now.
- Tests: tests/test_debate.py.

## 16 Dec - Day 14: verifier + new scores
- backend/agents/verifier.py: one call. Per ground/rule: supports / partly / does_not_support (is the quote
  PROOF of the point, not just present). Also ignored_records: Facts lines pointing the other way that the
  decision does not deal with (checked by code to be real record lines; both directions).
- verify node = code validate + verifier. Problems go back to the judge as VERIFIER'S NOTES (with its previous
  decision); MAX_DECIDE_ROUNDS=2, so at most one send-back. Final unresolved problems are reported.
- Scorer: contest_cases_right / accept_cases_right (bias check), partial_cases_recognised (contest +
  partly_admissible_expenses on cases where only part should be paid).
- Calls per case: ~13 if verified first time, ~17 with a send-back.

## 16 Dec - Day 15 tool (runs pending: free quota used up)
- evals/compare.py: two reports side by side, re-scored with the current scorer on the cases in BOTH
  (old reports get the bias/partial scores; a run that stopped early is compared fairly). Lists fixed/broke.
  python -m evals.compare --latest single_agent team --set dev
- To do when quota allows: team on dev (full) and held-out; compare with single agent.

## 16 Dec - Week 4, Day 16: deadline engine (code only, no model)
- backend/rules/deadlines.py: assess(events, today, claim_amount) -> stage, deadlines (open/met/missed/overdue,
  days left/late), next actions, warnings, penalty, assumptions. Every deadline names a rule; quoted rules carry
  chunk_id + exact quote, verified by test against chunks.jsonl.
  From our index: Ombudsman Rules 2017 r14(3) (rejected / no reply in 1 month of receipt / not satisfied;
  within 1 year; no-reply year starts 1 month after SENDING), r14(4) condonation, r14(5) not if in court,
  r17(3) Rs 50 lakh cap, r17(4) award in 3 months, r17(6) insurer complies in 30 days; MC Health 2024 para 19
  (reply must name Ombudsman), para 20 (Rs 5000/day penalty).
  NOT in index yet: insurer's 14-day resolution (MC Protection of Policyholders' Interests, 5 Sep 2024) and
  Bima Bharosa -> source_note. TODO: download that circular and add to documents.json.
- backend/core/clock.py: today() with a simulated clock (set_today / SIMULATED_TODAY).
- Week 4 next: Day 17 case lifecycle graph with pause/resume (LangGraph checkpointer, waits for events);
  Day 18 drafting agent (complaint to insurer, Ombudsman complaint) citing the assessment; Day 19 escalation
  agent + replaying a case on the simulated clock; Day 20 tests/eval of the whole flow.

## 16 Dec - Day 17: case lifecycle (pause / resume)
- backend/graph/lifecycle.py: graph assess -> plan -> wait (interrupt) -> plan ... -> END when closed.
  State saved by LangGraph SqliteSaver in data/app/cases.sqlite (gitignored: real cases = personal data),
  thread = case id. API: open_case, record_event (resume), check (re-plan on today's date), status, list_cases.
  Assessment runs once (team) or is reused from an eval report; only a short version is kept.
  An 'accept' assessment advises against contesting until the user records decided_to_contest.
- deadlines.validate_event: refuses unknown kinds, bad/future dates, out-of-order events (reply before
  complaint, award before filing), missing outcomes, duplicates; the reason is shown, nothing recorded.
- scripts/case.py: open / event / check / status / list, --today for the simulated clock,
  --from-run to reuse an eval decision (no model calls).
- requirements: langgraph-checkpoint-sqlite==3.1.3. Tests: tests/test_lifecycle.py (incl. restart from SQLite).

## 17 Dec - Day 18: drafting agent (plan: docs/BUILD_PLAN.md)
- Start of session: 1 test failed because langgraph-checkpoint-sqlite (already pinned in requirements.txt)
  was not installed in .venv. Installed it; 73/73 passed before any change.
- CLAUDE.md: Agents and Stack sections brought up to date; points to docs/BUILD_PLAN.md.
- backend/core/citations.py: verify(citation, case_text, chunks, extra_texts) is the one quote check
  (moved from debate._verify, which is now a thin alias); extra_texts lets a quote point at a named text
  such as {"source": "insurer_reply"} (Day 19). load_chunks(ids) reads chunks from chunks.jsonl.
- backend/core/text.py: format_inr (Rs 1,48,500) and format_date (3 January 2025).
- backend/agents/drafter.py + prompts drafter_insurer_complaint.md, drafter_ombudsman.md:
  draft(kind, case_input, assessment, deadline_status, known_chunks, events, note) -> subject, paragraphs
  (each with verified citations), removed, placeholders_left, problems, text, cost_usd.
  Code checks (check_draft): facts/grounds/rules paragraphs must cite and every citation must verify; words
  in double quotes must exist in the case or a passage; no typed dates/years/amounts outside quotes (a
  law's year like "Rules, 2017" is allowed); only known {placeholders} and [BLANKS]; every letter needs a
  grounds and a relief paragraph; the Ombudsman letter needs {amount_claimed}, {complaint_date} and the
  Rule 14(5) court/consumer forum/arbitrator declaration. Up to 2 resubmits, then failing paragraphs are
  dropped into `removed`; letter-level problems stay listed in `problems` (shown as a warning).
  Rule 14 contents taken from ombudsman-rules-2017:p9:c1 (r14(2)), p9:c2-c4 (r14(3), r14(5)); interest
  from p11:c1 (r17(7)), the only interest rule in the index. Dates and amounts are filled by code; unknown
  values show as blanks ([DATE OF REJECTION LETTER], [AMOUNT CLAIMED]). Letter frame (date, To/From,
  sign-off, enclosures) written by code. "accept" assessment: refuses (no model call) until decided_to_contest.
- Lifecycle: assess -> plan -> draft -> wait. State keeps full_assessment (whole answer, no trace) and drafts
  (status draft/approved, version, approved_on). Insurer complaint drafted once rejection_received is
  recorded and the next action is to send it; Ombudsman complaint when file_with_ombudsman appears.
  Not re-drafted on a re-check; re-drafted (version + 1) after draft_revision_requested with the note.
  approve_draft action shown until approved; sending/filing without an approved draft = warning only.
  A failed drafting call becomes a warning and is retried on the next check. The claim amount given at
  opening (--amount) is passed to the drafter when the facts lack one.
- deadlines: new events draft_approved (draft) and draft_revision_requested (draft, note); both repeatable;
  approving a draft that does not exist or is already approved is refused.
- scripts/case.py: draft CASE KIND (paragraphs with their sources, removed, the letter, blanks to fill),
  approve CASE KIND, revise CASE KIND "note".
- Tests: tests/test_citations.py, tests/test_drafter.py, more in tests/test_lifecycle.py. 106 pass, no API calls.
  A dry run with a scripted fake model on the real HNR-001 single-agent answer, real prompts and real chunks
  showed the whole flow (typed date sent back twice, then dropped and listed).
- Real run by the owner (D18 = HNR-001 from the single-agent report, --amount 45000): draft v1 waiting for
  approval, 6 paragraphs, every one with its sources, nothing removed, no problems, amount filled by code
  (Rs 45,000), blanks listed. Day 18 done.
- Known weakness seen in that letter: the claim is with Oriental but the policy quotes come from the Star
  policy (review item B9: only Star wording is indexed). A real case needs the user's own policy indexed.

## 17 Dec - Day 19: reply reader, escalation advisor, scenario replay
- backend/rules/parse.py: parse_date (03/01/2025 day first, 3 Jan 2025, 3rd January 2025, 2025-01-03,
  January 3, 2025) and parse_amounts (Rs/INR/₹/rupees, "/-", lakh). Plain code.
- backend/agents/reply_reader.py + prompts/reply_reader.md: read_reply(reply_text, case_input) -> outcome,
  amount offered, Ombudsman details, reasons (each quote checked against the letter; others dropped),
  new_grounds, reply date, needs_confirmation, proposed_event. Code re-reads the amount from the words the
  model quotes (the letter wins on a disagreement, flagged); the date is parsed by code from words that must
  be in the letter; "Ombudsman details given" is false if the letter never says "Ombudsman".
- backend/agents/advisor.py + prompts/advisor.md: advise(status, full_assessment, reply_reading). Options only
  from status["actions"] (others dropped, missing ones added in the engine's words); recommendation must be an
  open action; each reason cites a deadline rule key or a checked quote; typed dates/amounts dropped, the
  model uses placeholders ({shortfall}, {amount_offered}, {due_<deadline id>}) filled by code. One resubmit.
- deadlines: "amounts" (claimed, offered, shortfall by code); accept_offer action on a partly reply;
  insurer_reply may carry amount_offered_inr (validated); the "reply does not name the Ombudsman" warning
  stops once the case is filed with the Ombudsman.
- Lifecycle: assess -> plan -> draft -> advise -> wait. propose_reply(case_id, text) reads the reply, keeps
  the letter in documents["insurer_reply"] and the reading in reply_reading, records nothing; the user
  confirms with record_event(proposed_event). Later drafts can quote the reply ({"source": "insurer_reply"}).
  Advice is refreshed when the stage OR the set of open options changes (not on re-checks, not on approving
  a draft): the plan said "stage", but in the accept -> decided_to_contest case the stage stays "rejected"
  while the options change completely. An unapproved or approved-but-not-filed Ombudsman draft written
  before the insurer replied is re-drafted once with the reply (version + 1).
  Fixed (Day 17 bug): closed_by_user now clears the next actions.
- backend/agents/fake.py: canned_assessment(case_input, decision) and fake_chat (answers the drafter and
  advisor from what they were shown). Day 20 will base the canned answer on a real saved team answer.
- data/scenarios/ (synthetic): 1 no reply -> Ombudsman, 1-year warning; 2 rejected without Ombudsman details
  -> award allowed -> paid late, penalty Rs 75,000; 3 partial offer Rs 30,000 of Rs 48,500 (advice says
  Rs 18,500) -> accepted, closed; 4 accept -> decided_to_contest -> drafts appear.
  scripts/replay.py runs them with fakes and prints a timeline; exit code 1 if an expectation fails.
- scripts/case.py: `reply CASE FILE` (reading + the event command to confirm it), event --offered, advice shown.
- Tests: test_reply_reader.py, test_advisor.py, test_scenarios.py (guard: fails if a model is called),
  more in test_lifecycle.py. 141 pass, no API calls.
- Note: the existing D18 case will get its first advice (1 model call) on the next event or check.
- Committed and pushed by the owner (4856343).

## 17 Dec - Day 20: whole-flow hardening
- tests/test_end_to_end.py: case input -> team (every agent's real code, one scripted fake model and a fake
  search) -> open -> insurer complaint drafted -> approved -> sent -> reply read -> Ombudsman complaint ->
  approved -> filed -> award -> complied -> closed, stage asserted after each step. Fails if any real model is
  called (guard on llm.completion).
- Bug found by it: team.run(chat_fn=...) passed the fake to every agent except the judge, which still called
  the real model (tests always used decide_fn, so nobody noticed). Fixed: the judge gets chat_fn/search_fn too.
- tests/fakes.py: always, scripted, sequence, empty_findings, text_only (built on backend/agents/fake.py
  tool_message/always). test_debate, test_verifier, test_team, test_reply_reader, test_advisor, test_drafter
  and scripts/replay.py use them. test_single_agent and test_researchers keep their multi-call helpers.
- backend/agents/fake.py canned_assessment: no saved team answer exists in evals/runs yet, so it is
  synthetic but complete (grounds, a real policy passage if the index is built, medical findings in all three
  groups, debate with rebuttal, verifier check, team log), every quote from the case text. Swap in a real
  team answer once the team eval has run.
- Rule sources: the IRDAI Master Circular on Protection of Policyholders' Interests (5 Sep 2024) is not in
  data/raw/regulations, so insurer_resolve_14_days keeps its source_note. Download it to fix this.
- README: "How it works" (team, lifecycle, deadline engine), "Run a case from the command line", "Run the evals".
- 142 tests pass, scenario replays clean, no API calls.

### Review item B10: dev inputs that repeat the Ombudsman's reasoning (edited 17 Dec, owner approved)
First pass compared visible inputs with deciding_factor; then each was checked against the award text in
data/raw/awards/ombudsman-mediclaim-book13-2010.pdf. Only wording that is the Ombudsman's own finding (not
something a party said or a record showed) was changed. Expected answers were not touched.
Edited:
| Case | Field | Was | Now | Award says |
|---|---|---|---|---|
| HNR-001 | complainant_argument | "...; technology made 24h stay unnecessary" | "...; doctor's certificate says it was not an OPD procedure and that, due to advances in medical technology, 24 hours in hospital were not required" | the technology point is in the doctor's certificate the policyholder relied on: attributed, not removed |
| HNR-005 | treatment_given | "...; only 3 consultations during stay" | "...; 3 doctor consultations recorded during the stay" | "only 3 consultations" is the Ombudsman's finding ("It gets established...") |
| HNR-006 | insurer_argument | "... internal circular (not produced)" | "... internal circular" | the circular not being shown/communicated is what decided the case |
| HNR-022 | treatment_given | "Tests and oral symptomatic medication" | "Tests and medication (whether drips were given is disputed)" | "only oral medication" is the insurer's version; the policyholder said drips. The insurer's version stays in insurer_argument |
| HNR-021, 023 | treatment_given | "(daily clinic visits, not an admission)" | "(daily clinic visits)" | "not an admission" was my extraction note, the point in issue |
| HNR-024 | treatment_given | "(one-hour outpatient sittings, not an admission)" | removed | same |
Kept after reading the award (first-pass proposals withdrawn): HNR-010 (the insurer itself produced the OT
register showing local anaesthesia), HNR-011 (the insurer submitted that enteric fever is commonly treated
orally), HNR-015 (the insurer argued the discharge summary does not mention an accident), HNR-016 (the
policyholder stated all tests were normal), HNR-008 (record facts a user would have).
Effects: dev scores before 17 Dec are not directly comparable for these 7 cases (re-run single_agent on dev
to get a new baseline before comparing with the team). Saved answers that quote the old HNR-001 policyholder
line no longer verify (the drafter skips such quotes).

## State at end of Phase A (17 Dec)
What works (all without API calls in tests; 142 tests at end of Day 20, 4 replayed scenarios, 1 end-to-end test):
- Team assessment: researchers, debate, judge, verifier; every quote checked by code.
- Case lifecycle: pause/resume in SQLite, deadlines and penalties by code, refused events explained.
- Drafter: insurer and Ombudsman complaints with checked citations, values filled in by code, approval and
  revision flow. Real run on HNR-001: clean letter, nothing removed.
- Reply reader (quotes/date/amount checked by code, user confirms) and advisor (only open options).
- Scenario replay on the simulated clock; fake agents for demos and UI work.
Known weaknesses:
- Decision quality is the weak point, not the plumbing: single agent 83.3% on dev (16 Dec), 66.7% on
  held-out (below "always contest" 86.7%). Main failure: doctor's advice / missing insurer medical opinion
  not weighed enough. The team has not been scored yet.
- Only the Star policy wording is indexed; letters for other insurers quote Star's wording (B9).
- The 14-day insurer rule is not in the index (circular not downloaded).
- Dev inputs leak some of the Ombudsman's reasoning (B10 above).
- Free-tier Flash-Lite varies from run to run as much as most prompt changes do.
Eval numbers for the team: PENDING (owner runs them, quota permitting):
  python -m evals.run_eval --system team --set dev
  python -m evals.compare --latest single_agent team --set dev
  python -m evals.run_eval --system team --set heldout
  python -m evals.compare --latest single_agent team --set heldout

## 17 Dec - Day 21: FastAPI backend (Phase B)
Done when: met. 164 tests pass (21 new API tests, all with fake agents; any real model call fails them).
Checked by hand on a real uvicorn server in fake mode: create a case, the stream shows each step about
0.5 s apart and then `done`, the case is listed with decision "contest", stage "rejected", 1 approval.
- `backend/store.py`: SQLite `data/app/app.sqlite` (WAL, one connection per call), tables `cases` and
  `progress`, ids CF-0001... All SQL is in this file. Also stores the rejection date (starts the deadlines).
- `team.run_streaming(case_input, on_step)`: same answer as `run` (which now calls it), plus each log entry
  as soon as the agent finishes.
- `backend/api/jobs.py`: one assessment at a time (single-worker pool). running -> steps -> save ->
  `lifecycle.open_case` with the team's answer (and `rejection_received` if a date was given) -> done;
  any error -> failed with the message; `/retry` clears the old steps and runs again.
- Routes (`backend/api/routes/`, schemas in `backend/api/schemas.py`, mapping in `backend/api/views.py`):
  health, cases (create/list/detail/stream/retry/events/check/reply), drafts (get/approve/revise),
  sources, rules, deadlines, approvals. 404 unknown case, 409 while assessing or closed, 422 bad bodies.
- AGENTS_FAKE=1: canned assessment, fake drafter/advisor, and a keyword-based fake reply reader
  (`backend/agents/fake.py::fake_agents`); the quote/date/amount checks still run on their output.
- X-Simulated-Today (only with ALLOW_SIMULATED_TODAY=1) sets the date for that request and the job it
  queues (`clock.use_today`, a context variable copied into the worker).
- Small additions: `deadlines.as_of` (days left counted again from today for lists, code only),
  `parse.date_text`, `citations.source` (passage + PDF path + effective date).
Notes: GET endpoints never re-plan; `POST /check` does (lists still count days from today via `as_of`).
The first assessment after a server start waits a few seconds while LiteLLM loads.
How to run it (PowerShell):
  $env:AGENTS_FAKE = "1"; $env:ALLOW_SIMULATED_TODAY = "1"
  uvicorn backend.api.main:app --reload --port 8000
  then http://localhost:8000/docs -> POST /api/cases (example body) -> GET /api/cases/CF-0001/stream

## 17 Dec - Day 22: frontend shell, cases list, new case, live assessment
Done when: met. With AGENTS_FAKE=1, a case created through the API (via the Vite proxy) shows each
agent step live on /cases/:id, then the basic case page (decision, amount, time in hospital from the
backend, next deadline, summary, the agents' steps); the list shows it; `npm run build` and
`npm run lint` are clean; 164 Python tests pass. Checked in headless Edge at 1280px and ~500px wide
(Edge will not open narrower); the 390px list fitted in a frame. Please also check 390px in the browser's
device view: on the case and form pages that frame check failed to load (a headless problem, no app errors).
- `frontend/` (Vite 8, React 19, TypeScript 7, Tailwind 4, React Router 7, TanStack Query 5, oxlint).
  Colours/fonts from the mockup in `src/index.css`. API types generated into `src/api/schema.d.ts`
  (`npm run api:types`; openapi-typescript runs through npx because it does not accept TypeScript 7 yet).
- Shell: header, left nav (phones: menu button), approvals badge, "not legal advice" bar; placeholders
  say which day builds each page.
- Cases list: table (desktop) / cards (phone), decision chips, stage, next deadline (red overdue, amber
  under 30 days), sorted by next deadline; polls while a case is assessing.
- New case form: four sections, labels on every field, checks that mirror the API (dates not in the
  future, discharge not before admission, letter not before admission, numbers >= 0); the API's 422
  messages are shown if it still refuses. No length-of-stay arithmetic in the browser.
- Live view: EventSource on /stream (reconnects with Last-Event-ID), refetch on done; failed -> error + Retry.
- API additions for these screens: `rejection_reason` in the list, `stay` (from rules/stay.py) and
  `next_deadline` on the case, typed deadline rows, `GET /api/cases/{id}/progress`.
How to run (two terminals, PowerShell):
  1) $env:AGENTS_FAKE = "1"; uvicorn backend.api.main:app --reload --port 8000
  2) cd frontend; npm install; npm run dev      -> http://localhost:5173

## 17 Dec - Day 23: case workspace (decision, evidence, debate, verifier, source drawer)
Done when: met. Checked in headless Edge driven over the DevTools protocol, at 1280px and 390px (phone):
all 8 citations of a fake-assessed case open the drawer on the right passage with the quoted words
marked, focus moves into the drawer, Esc closes it and focus returns to the chip; no sideways scrolling at
390px; debate tabs work on the phone. The browser's highlighter also marks all 309 citations from the real
team runs that the backend accepts. Build and lint clean; 165 Python tests pass.
- Case page: header (breadcrumbs, title, stage/decision/insurer chips, primary action button from the first
  open action), 4 summary cards, then two columns. Left: decision (grounds and rules in plain words, verifier
  badge per item, unresolved problems), evidence (records / insurer only / policyholder only / missing),
  debate (P1.. / I1.. with the other side's reply or "Conceded", admitted weaknesses; tabs on phones), what
  the agents did (+ Langfuse link). Right: path to resolution, next actions, warnings (rule links),
  documents placeholder, case facts.
- One CitationChip everywhere; drawer fetches /api/sources/{chunk_id} (document, page, in force from) or
  shows the case text, and marks the quote with the same normalisation as backend norm() (incl. " | ").
- API: the full assessment now has typed schemas (all 1,408 saved answers in evals/runs validate; older
  answers that list rules by name are accepted); the case also returns `case_text` (what the agents quoted)
  and `trace_url` (Langfuse link, saved with new team answers when tracing is on); /api/rules is typed and
  lists the medical points.
- Fixed: the page could scroll past the layout (screen-reader text inside <main> escaped it).
Team eval (owner's run, 17 Dec, dev; single_agent baseline is from 15 Dec, before the B10 edits):
  decisions 79.2% (single agent 83.3%), grounds recall 0.55 (0.76), precision 0.50 (0.66), rules recall
  0.58 (0.60), cost $0.34 vs $0.14 for 24 cases. Broke HNR-016; both wrong on HNR-014/018/019/020.
  So the team is not better than the single agent yet. Re-run single_agent on dev for a fair comparison.
  The held-out team run has no report yet (stopped part way?).
Note: during the checks my test API could not start (your own API was on port 8000), so a synthetic test
case CF-0001 ("Star Health: Acute gastroenteritis with dehydration") was created in your local data/app/.

## 17 Dec - Day 24: deadlines, events, reply reading, draft review, approvals
Done when: met. A whole case was taken from rejection to closed, in the browser only (headless Edge over the
DevTools protocol, fake agents, a separate API on port 8765 with its own data folder): new case → live
assessment → insurer complaint draft (citation chips, blanks filled locally) → approved → "complaint sent"
recorded from the suggestion → insurer's reply pasted and read (rejected again, letter date, Ombudsman
details) → confirmed → Ombudsman draft approved → filed → award (allowed) → insurer paid → "This case is
closed", chip "Closed: paid". No page errors. Draft page and case page checked at 390px: no sideways
scrolling. Build and lint clean; 166 Python tests pass (new: the same whole case through the API).
- Case page right column: path, next actions (why, rule link, recommended option from the escalation advisor,
  "Open the draft" or "Record it when done"), deadlines (date, Met/Missed/days left, who acts, what happens if
  missed in red, rule source chip, warnings, assumptions), "What happened" (event history, Re-check today,
  tabs: record an event / paste the insurer's reply), documents, case facts. The primary button links here.
- Reply reading: the reader's answer is shown with every reason quoted from the letter (chip opens the
  pasted letter in the drawer); nothing is recorded until the user checks the proposed event and confirms.
- Draft page: the letter with blanks highlighted and a citation chip per paragraph, removed paragraphs and
  problems listed, Approve / Ask for changes (what to change → new version), Copy and Download .txt. Blank
  fields stay in the browser tab and are never sent. After approval it says what to do and which event to
  record; nothing is ever sent for the user.
- New pages: Approvals (newest first, with draft date), Deadlines (all open cases), Rules library (each rule
  with its source and effective date; links from elsewhere jump to the rule).
- API: typed actions, warnings, drafts, advice and reply reading in the case's lifecycle; the lifecycle
  returns the pasted letters (`letters`) so citations to the insurer's reply open; drafts record
  `drafted_on`. Vite proxy target can be changed with `API_URL` (default http://localhost:8000).
- Fixed: the "Recorded" message did not appear after confirming a reply (the form closed before its
  callback ran; now awaits the result).

## 17 Dec - Day 25: polish, sign-in, Docker, Cloud Run
Done when: partly met. The container builds and works locally (Docker Desktop): sign-in, the web app
served by the API (deep links such as /cases/CF-0001 load), a fake case assessed with its complaint draft
waiting for approval, the search index inside the image, no .env / data/app / data/raw in it, runs as a
non-root user, and refuses to start without a password. **Still to do by the owner:** the Cloud Run
steps in docs/DEPLOY.md (new project, secrets, build, deploy), then open the URL, sign in, one fake case
and one real case. 173 Python tests pass; build and lint clean.
- Sign-in: APP_PASSWORD + SESSION_SECRET (env). POST /api/login sets an http-only, Secure,
  SameSite=Strict cookie holding an expiry and an HMAC-SHA256 signature (standard library only, no new
  package); a new password or secret signs everyone out. Every /api route except health, login and logout
  answers 401 without it; a wrong password waits 1 s. No password → the app will not start unless
  ALLOW_NO_PASSWORD=1. Web app: sign-in page (returns to the page you asked for, only within the app),
  any 401 sends you there, Sign out on Settings. Checked in headless Edge at 1280px and 390px.
- Polish: Settings page (agents fake or real, both models, today as the app sees it, simulated date
  allowed or not, storage, sign-in; warning that cases are temporary when running on Cloud Run); a title
  on every page; skeleton placeholders while loading; plain-words errors (no "port 8000"; 5xx and 404
  explained); every text colour pair measured at 5.4:1 or better; focus outlines were already in place.
- Container: Dockerfile (Node 24 builds the web app (Node 20 reached end of life in April 2026);
  Python 3.12 slim runs the API, which serves frontend/dist with index.html for app routes), .dockerignore,
  and .gcloudignore (without it gcloud would follow .gitignore and leave out data/processed/, the index).
- docs/DEPLOY.md: exact PowerShell commands for a new project in asia-south1: services, Artifact Registry,
  secrets (written without a trailing newline), a service account that can only read them, Cloud Build,
  deploy with min 0 / max 1 instances, 1 GiB, plus `--no-cpu-throttling` (an assessment runs after the
  create request has answered; without it Cloud Run starves it of CPU) and a 1-hour timeout (live view).
- **Your local .env needs `ALLOW_NO_PASSWORD=1`** (or a password and secret), or `uvicorn` will refuse to
  start.

## State at end of Day 25
- Agents: the full team (researcher, medical evidence, both advocates, rebuttal, judge, verifier),
  drafter, reply reader and escalation advisor; every quote checked by code; deadlines in backend/rules/.
- API (FastAPI) and web app (React): new case with live steps, case workspace with sources for every
  citation, deadlines, events, reply reading, draft review and approval, approvals, rules library,
  settings, sign-in. A case can be followed from rejection to closed in the browser.
- Ships as one container for Cloud Run; cases there are temporary until Postgres (backlog item 1).
- Quality: team 79.2% on dev vs single agent 83.3% (old baseline) — not better yet; re-run the baseline,
  finish the held-out team run, then compare a stronger judge (backlog 4).

## 17 Dec - Backlog 1: Postgres storage
Done when: code met; **the owner still has to** deploy (docs/DEPLOY.md 1-6) and decide on Cloud SQL (step 7,
billed every month even when idle).
- POSTGRES_URL set -> the app's records (backend/store.py) and the lifecycle's checkpoints live in Postgres,
  through one small pool (backend/core/db.py); empty -> SQLite in data/app/ as before. Not named DATABASE_URL
  because the local .env has an old, unused DATABASE_URL that would have broken the local app.
- The app creates its tables at start and refuses to start if the database is unreachable (the message never
  shows the password). Settings and /api/health say which storage is used.
- Restarts: an assessment cut off by a restart used to stay "running" for ever; it is now marked failed at
  start and can be retried. Fixed: if the cut came while the case was being opened (first draft), the retry
  left it half open and the app called it closed; the retry now starts that case again.
- Fixed: several first connections to a new SQLite file at once could fail with "database is locked".
- tests/test_storage.py runs the same tests on SQLite and Postgres (Postgres half skipped unless
  TEST_POSTGRES_URL is set); tests/conftest.py keeps every test away from a POSTGRES_URL in .env.
  187 tests pass with Postgres on; frontend build and lint clean; scenario replay clean.
- Checked in the real container, connected to Postgres through a /cloudsql/... socket as on Cloud Run: a case
  survived the app container being destroyed and carried on. Not tried on Cloud SQL itself.
- New packages: langgraph-checkpoint-postgres 3.3.0, psycopg-pool 3.3.4, and meteorjson (Trail of Bits' fork of
  orjson, which LangGraph's Postgres saver now uses because orjson has unfixed security holes).
  TODO: orjson 3.13.0 is still installed through langgraph-sdk and langsmith; upgrade LangGraph deliberately.

## 17 Dec - Backlog 2: document upload
Done when: met for PDFs with text, with fake agents. **Not yet tried with the real model** (owner: one "Find the
facts" on data/synthetic_docs = 1 call). Scans and photos are refused with an explanation (no text recognition).
- New case page: add up to 6 PDFs (10 MB, 30 pages each), say what each is, "Find the facts". Each fact appears
  under its field with the line it comes from; it enters the form only on "Use this". When papers disagree, both
  values are offered. Typing over a value drops its link to the paper.
- backend/ingest/uploads.py: PDF -> text per page; pages without text are reported. The file is never kept, and
  the text only once the case is created (table `uploads` in backend/store.py; not in the agents' case text).
- backend/agents/document_reader.py + prompts/document_reader.md: one call. The model copies words; code checks
  the quote is in that paper and the value in the quote (whole numbers only), finds the page, widens the quote to
  the full printed line, and reads dates, amounts and times (rules/parse.py: parse_amount, parse_time,
  parse_hours). Hours in hospital come from the printed times through rules/stay.py.
  Treatment and "doctor advised admission" are never taken from the insurer's letter: Facts lines count as
  hospital records for the agents. Rejection reason and date come only from it.
- POST /api/documents/read (PDF body) and /facts; POST /api/cases takes documents + fact_sources and checks every
  source again; one that no longer matches its field is left out. Case page: Documents panel opens each paper,
  Case facts show the source of each accepted fact.
- data/synthetic_docs: 3 made-up papers (PDFs printed from source/*.html). Tests: tests/test_documents.py.
- Checked in headless Edge at 1280px and 390px: upload, wrong file refused, accept, source drawer, create, case page.
- The agents still reason from the case facts only; they do not read the papers themselves.

## 17 Dec - Scans and photos
Done when: met for printed text, with fake agents. Handwriting cannot be read; the page says so.
- backend/ingest/ocr.py: RapidOCR on this machine (no model quota, nothing sent anywhere, models inside the
  package). Finds lines on a 1280 px copy and reads them at full size; joins a table's label and value into one
  line on tilted pages; turns sideways and upside-down pages.
- uploads.read_file: PDF, JPG, PNG or WebP. A PDF page with almost no text and a picture is read as a scan (10
  scanned pages a file at most). Pages carry `scanned`; the same quote, date and amount checks apply.
- It can misread a character, so each fact from a scan shows the picture of its line beside "Use this", and the
  drawer shows the whole page with the line outlined. Pictures stay in the browser tab; only text is stored, and
  the case page says it was read from a picture.
- Measured on the made-up papers: the poor scan gives the original's text line for line; a 60-row small-print bill
  had 1 wrong row (a comma read as a dot, which parse_amount refuses). Real hospital papers will be harder.
- In the container: no network needed, about 8 s a page on 1 CPU, peak about 680 MB, image 1.46 GB.
  docs/DEPLOY.md now says --memory 2Gi.
- Found in the browser check and fixed: closing the drawer on a scan blanked the page; the line pictures first
  showed the line above. There are no automated frontend tests, so re-check these by hand after changing them.
- data/synthetic_docs: discharge-summary-scan.pdf and hospital-bill-photo.jpg (made from the same papers).
- First real run (18 Dec, owner, scripts/try_documents.py, Flash-Lite, 1 call, $0.0032) on the letter, the scanned
  summary and the photographed bill: all 12 expected facts, 0 dropped by the checks, dates/hours/amounts right,
  both amounts offered, the insurer's argument found, treatment joined across two printed lines. Diagnosis: only
  the final one (as the prompt asks). Fixed after it: one printed line giving several treatments was shown once
  per treatment.
- LiteLLM warns that temperature will stop working for Gemini 3+ models; llm.chat still sets it (watch for it).

## 18 Dec - Backlog 3a: Word export
Done when: met. "Download for Word (.docx)" on the draft page, only once the letter is approved.
- Made in the browser (frontend/src/lib/wordLetter.ts, npm docx 9.16.2 pinned, loaded only when pressed), so the
  blanks the user fills in still never leave the tab. A4, Times New Roman 12, the letter's blocks as paragraphs,
  subject in bold; blanks still empty are bold and highlighted yellow, and listed under the button.
- Checked in headless Edge: disabled before approval; after approving and filling 2 of 7 blanks the file has A4
  pages, both values, and the 5 others highlighted. Word is not installed on this PC, so the file was checked as
  XML, not opened in Word: owner to open one.
- Next: email reminders before deadlines (backlog 3b). Evals pending.

## 19 Dec - Backlog 3b: email reminders before deadlines
Done when: met in code and tests; not yet sent through real Gmail (owner: DEPLOY.md step 8, or .env + --test).
- Which reminders are due is code only (backend/rules/reminders.py): your own deadline (the Ombudsman's
  one-year limit) at 30, 7 and 1 days (REMINDER_DAYS) and when it passes; the insurer's and the Ombudsman's
  only when they pass, with a line on what that means. A missed day sends only the nearest threshold.
  Closed cases get none.
- Each reminder is sent once: store table `reminders` keyed (case, deadline, due date, kind), claimed before
  sending and released if the email fails, so a scheduler retry or two runs at once cannot double-send and a
  Gmail failure is retried next day. A deadline whose date moves is reminded again.
- One email a run (backend/notify/): plain text through SMTP (Gmail app password by default), case number,
  insurer, deadline, date and a link only, no medical details. The password never appears in errors.
- Started by Cloud Scheduler: POST /api/reminders/run with header X-Reminder-Token (= REMINDER_TOKEN, 32+
  characters); it needs no sign-in. Settings page: setup, problems, what the next check would send, last sent,
  "Send a test email". CLI: python -m scripts.reminders [--dry-run] [--today D] [--test].
- Checked: 21 new tests with a fake SMTP server (plus the claim test on Postgres when TEST_POSTGRES_URL is set);
  in headless Edge at 1280 and 390 px with a fake outbox: the right emails, no repeat, test email, links, no
  page errors, no sideways scroll.
- Review the same day, fixed: an unexpected send error (e.g. a non-ASCII password) left reminders recorded as
  sent, so they never went out; a run on a simulated date (CLI --today, SIMULATED_TODAY) recorded future
  reminders as sent for real (now refused unless ALLOW_SIMULATED_TODAY; --today needs --dry-run); "0 days
  left" on the last day (now "due today"); a bad REMINDER_DAYS blanked the Settings section (now listed with
  the other problems, as is an APP_URL that is not http(s)); the insurer as typed could add lines to the email
  (now one line, 80 characters); the test email can be sent once every 30 seconds (Gmail locks accounts after
  many failed logins); failed runs are logged. Less code: one settings row component, deadline names stored
  with each sent reminder instead of copied into the frontend, one list of deadlines for the page and the
  reminders.
- Older bug found in the review, fixed: a case closed by the user ("I accept the outcome") still showed its
  open deadlines on the Deadlines page and as its next deadline. Closed cases now have none.

## 20 Dec - Backlog 4: stronger model for the judge (done: kept Flash-Lite)
Done when: a stronger judge is compared with the current one on dev and held-out, and kept or dropped on its
score and cost per case. Met so far: tooling and the free dev baseline.
- The judge now uses MODEL_STRONG; every other agent MODEL_FAST. Before, no agent used MODEL_STRONG, so
  changing it did nothing. Both are Flash-Lite in .env, so the app behaves as before.
- evals.run_eval --system judge --from <team report> re-runs only the judge and verifier on the research and
  debate saved by that team run (team.rejudge), so judges are compared on the same inputs. Difference from a full
  run: only the passages the team cited are reloaded, not everything the researcher's searches returned.
  --judge-model sets the judge for one run; use --no-fallbacks so no other model stands in.
- Dev baseline, Flash-Lite judge on the 17 Dec team run's inputs: 83.3% decisions (20/24; contest 8/10, accept
  12/14), grounds recall 0.69, precision 0.60, rules recall 0.58, partial 0/4, $0.198, 0 errors.
  The 17 Dec run itself scored 79.2%. Same model and same research, yet one decision changed (HNR-018), so a
  one-case difference between judges is noise. Wrong both times: HNR-014, 016, 019, 020.
- Held-out, full team (3 cases from 17 Dec, 12 from 20 Dec): 80.0% decisions (12/15; contest 10/13, accept 2/2),
  grounds recall 0.42, precision 0.39, rules recall 0.37, partial 0/2, $0.238, 0 errors. The single agent got
  66.7% (10/15) on 15 Dec; the team fixed HO-007 and HO-013 and broke none. Still below "always contest"
  (86.7%: 13 of the 15 are contest cases). Wrong: HO-002, 003, 011, each a valid complaint it told the user to
  drop. HO-003 was judged by gemini-flash-latest (a fallback on 17 Dec), so this score mixes models.
- Held-out baseline, Flash-Lite judge only, on that team run's inputs: 73.3% (11/15; contest 9/13, accept 2/2),
  grounds recall 0.38, precision 0.36, rules recall 0.37, $0.133, 0 errors. HO-004 changed to wrong; HO-002, 003
  and 011 were wrong again. So the team is at 73-80% here, and its lead over the single agent (66.7%) is
  only 1-2 cases: not proven.
- **To beat: 31 of 39 (dev 20/24, held-out 11/15).** One case per set is noise. A stronger judge should fix
  several of HNR-014, HNR-019, HO-002, 003, 004, 011 (valid complaints told to drop) without losing the dev
  accept cases (12/14).
- Blind test of a stronger judge, part 1 (16 cases), 20 Dec, no API cost: four Claude Opus 5.5 agents (Claude Code) judged 16 saved
  cases from the same judge prompt, briefing and debate. Transcripts show they opened only their own packs.
  Cases: all 8 the baseline got wrong plus 8 it got right, so the score is NOT comparable with 31/39.
  Claude 12/16 (contest 5/8, accept 7/8), Flash-Lite 8/16 (contest 2/8, accept 6/8). Fixed: HNR-016, HNR-019,
  HO-002, HO-004 (three of the four at low confidence). Broke none of the 8. Still wrong: HNR-014, HNR-020,
  HO-003, HO-011. Valid complaints told to drop: 3, was 6. Grounds recall 0.62 (was 0.34), rules recall 0.50
  (was 0.56). All quotes verified. HO-001 and HO-010 fail the "at least one rule" check, as their packs had no
  passages to quote.
  Files: evals/runs/blind-claude-judge-20261220 (not in git; judge_key holds the answers).
- Part 2, the other 23 cases (all right in the baseline), same rules, six agents: 20/23. Broke HO-007 and HO-013
  (valid complaints told to drop) and HNR-022 (contested a valid rejection).
- **All 39: Claude Opus 5.5 32 (82.1%), Flash-Lite 31 (79.5%). No real difference.** Dev 21/24 against 20/24,
  held-out 11/15 against 11/15. 4 fixed, 3 broken. Valid complaints told to drop: 5, was 6. Accept cases 14/16
  both. Grounds recall 0.64 (was 0.57), rules recall 0.55 (was 0.50), partial 1/6 (was 0/6).
  Limits: no search tool, resubmits or verifier round; 3-4 cases per agent; one run; HNR-022's saved briefing has
  old wording. It says nothing direct about Gemini Pro or Claude Sonnet.
- **Decided by the owner, 20 Dec: keep Flash-Lite as the judge; don't pay for a stronger one now.** Both judges
  miss HNR-014, HNR-020, HO-003 and HO-011, so look next at what the judge is given, using dev cases only.
- Found by that test: the 17 Dec dev team run (10:35) used the case wording from before the B10 edits (committed
  11:11). HNR-005, 022, 023 and 024 still carry old wording in its saved research or debate, such as "not an
  admission". Every judge re-run from it sees the same text, so comparing judges is fair, but the dev scores
  (19/24 and 20/24) may be slightly flattered. A fresh dev team run would fix this (uses free quota).
- A stronger judge needs a paid key: free Flash allows about 20 calls a day and Pro none.
- Next: backlog 5, find 8-10 court judgments the insurer won.

## 20 Dec - Backlog 5: more cases the insurer won (in progress)
Done when: 8-10 cases the insurer won, each checked by the owner, are in data/heldout_cases.
- Found 12 recommended and 5 reserve candidates: data/heldout_cases/CANDIDATES.md. 3 are court judgments, 9 are
  Ombudsman awards from 2015-2017. Consumer courts rarely side with the insurer on this ground.
- The Ombudsman council's older award books are still public (our 9 Dec note said the lists were gone).
- Next: the owner ticks the ones to keep and downloads PDFs for rows 1-3; then write HO-016 onwards, without the
  Ombudsman's reasoning in the inputs (the B10 mistake). Old held-out scores won't compare with the larger set.

## 21 Dec - Audit (docs/AUDIT_REPORT.md), batches 1 and 2 fixed
Done when: the owner's approved batches are fixed, each with a test that failed before; ruff count not up; tests pass.
- Phase 1 found 0 critical, 0 high, 8 medium, 3 low/medium, 20 low. No secret in git history, no vulnerable package.
- Batch 1: tests can no longer reach the model, the embedding API or Langfuse (tests/conftest.py). The hybrid
  search tests used to make 6 real embedding calls per run and passed even when the API failed; they now use a
  stored vector and check that meaning search really ran. Tests that need the API are marked `live` and run only
  with RUN_LIVE_API=1. A missing search index is named in the test summary, and stops the run when CI is set.
- Batch 2: one spending cap per case (llm.case_budget, opened by team.run_streaming): before, each agent had its
  own $0.50 cap. The cap is read when a tracker is made, not at import. "Today" is India's date (UTC+05:30), not
  the server's (Cloud Run is UTC: 00:00-05:30 IST was still yesterday). The reminder run uses clock.real_today().
  chat() no longer raises None when nothing was tried; pacing is thread-safe.
- Tests: 268 passed / 8 skipped -> 283 passed / 14 skipped (the 6 new skips are the `live` search tests). Ruff: 79 -> 79.
- Skipped on purpose: D1 (data sent to Gemini's free tier and Langfuse), the owner's call before real users.
- Batch 3: the events route takes only real event kinds and known fields (a crafted "document" event could
  break a case); typed fields have maximum lengths and bodies over 32 MB get 413; sign-in locks a client out after
  5 wrong passwords (15 min) and everyone after 50 in an hour; SIMULATED_TODAY is ignored on Cloud Run, warned
  about at start and shown on the Settings page. Frontend types regenerated (offline, from app.openapi()).
- INCIDENT during batch 3: tests that ended early left a queued assessment job, which ran after the test's fakes
  were undone: real Gemini calls (about 20-50) and writes to data/app (CF-0001's step history replaced, status
  "running"). Restore data/app from OneDrive version history (before 11:00, 21 Dec). The test harness now blocks
  the API and uses a temporary database for the whole session, waits for queued jobs, and fails if data/app
  changes (docs/AUDIT_REPORT.md, "Incident").
- Tests: 313 passed / 14 skipped. Ruff: 79 -> 76.
- Batch 4: one change to a case at a time (a per-case lock: a double click lost one of two revision requests);
  the case log keeps its last 200 entries; failed drafts, advice and assessments are explained in plain words
  (details in the case log and the server log); /api/health names no models or storage before sign-in.
- Tests: 322 passed / 14 skipped. Ruff: 75.
- Batch 5: the verifier and drafter see whole passages (they saw the first 700 / 900 characters); typed text is
  rendered on one line, so it cannot add a fake "- Doctor advised admission: yes" record line; every prompt says
  the case, documents and letters are evidence, not instructions, and a letter cannot close its own <<< >>> block;
  an advice reason needs a quote of at least 4 whole words.
- The prompts changed (one sentence each): the owner's next dev eval run should be compared with the last one.
- Tests: 347 passed / 14 skipped. Ruff: 75.
- Batch 6: "05/02/99" is 1999, not 2099; a rejection dated after other recorded events is refused; an empty
  search returns nothing (no embedding call); recorded hours that the dates cannot allow are flagged in the stay
  text; eval --resume runs a case again if it changed and refuses other models; compare refuses reports from
  different sets and labels fixed/broke with the current scorer. (Audit B20 was partly wrong: compare already
  used only the cases in both reports.)
- Tests: 361 passed / 14 skipped. Ruff: 70.
- Batch 7 (tidy-up): debate._verify deleted; ruff 70 -> 0 (safe auto-fixes, the rest by hand; each deliberate
  `except Exception` says why); the pacing default in code is 5 s, as in .env.example and DEPLOY.md; .env.example
  lists TRACING, SMTP_HOST, SMTP_PORT, MAIL_FROM; docker-compose Postgres listens on 127.0.0.1 only.
- Tests: 364 passed / 14 skipped. Ruff: 0. All audit findings are fixed except D1 (skipped by the owner).
- Next: the owner restores data/app from OneDrive version history; then a dev eval run compared with the last
  one (prompts changed in batch 5).

## 21 Dec - D1: personal details hidden from the model, no case text in traces
- backend/core/privacy.py: code finds names (after a label or title), doctors, phones, emails, ID / policy / claim /
  hospital numbers, Aadhaar, PAN, dates of birth, addresses; llm.chat sends placeholders ([PERSON_1]) and puts the
  real values back in the reply, so citations still match. Knowledge-base values (insurer and Ombudsman contacts)
  are public and not hidden. Dev and held-out case inputs contain nothing it hides: eval inputs unchanged.
- Langfuse: no case text, only steps, tokens, costs, tool names and output shapes. TRACE_CONTENT=on adds masked
  text locally; MASK_PERSONAL_DETAILS=off turns masking off locally; both ignored on Cloud Run.
- New case page: one-line privacy note. DEPLOY.md and BUILD_PLAN.md: launch blocker = a paid model key before real
  patients' papers (the medical details still reach Gemini; the free tier may train on them).
- Tests: 382 passed / 14 skipped (tests/test_privacy.py, 18). Ruff: 0.
- Next: owner's to-dos above; a paid key before real users.

## 23 Dec - Tests on GitHub (CI)
- .github/workflows/tests.yml, on every push and pull request, no secrets: ruff (0.17.8, pinned: no config file,
  so its built-in rules) and the offline tests on Python 3.12 (the container's), with a throwaway Postgres so the
  8 storage tests run too; the frontend's types, lint and build on Node 24.
- The search index (data/processed, 7.5 MB, public sources only) is now committed (owner's choice): CI fails when
  it is missing (audit A6), and building it needs the API. Rebuild and commit it only after a source PDF changes.
- Checked before pushing, in a clean checkout of the last commit with no .env and CI=true: ruff clean,
  382 passed / 14 skipped; with a local throwaway Postgres 390 passed / 6 skipped (the live tests); frontend
  install, types, lint and build pass.
- Next: the owner pushes and checks the first run on GitHub (Actions tab). Done 23 Dec: green.

## 23 Dec - Patient's name hidden everywhere in its case
- New optional field patient_name (new case form, API, case facts panel). The document reader can propose it
  from hospital papers (it sees only [PERSON_1] and quotes that; code puts the real words back).
- privacy.known_names(...): inside a case's team run, drafts, advice and reply reading, the name as typed, in
  Title Case and in CAPITALS, and each part of 3+ letters (not titles such as Mrs) are hidden in every model call,
  with or without a label ("my husband Ramesh"). Not part of the case text; letter headers keep their
  [POLICYHOLDER NAME] blank (the patient may not be the policyholder).
- Tests: 389 passed / 14 skipped (tests/test_privacy.py +7; with known-name masking off, the 4 masking tests
  fail). Ruff 0; frontend types regenerated, tsc and oxlint clean.
- Next: CI check that frontend/src/api/schema.d.ts matches the backend; the owner's to-dos.

## 23 Dec - CI checks the frontend's API types
- scripts/api_types.py makes frontend/src/api/schema.d.ts from the backend code (no server; generator pinned at
  openapi-typescript 7.13.0). `--check` fails when the committed file is out of date; CI runs it in the backend job.
  `npm run api:types` now calls it (it used to need the API running on port 8000).
- Checked: passes now; fails on a copy without the patient_name lines; passes in a clean checkout with no .env.
- Next: the owner's to-dos (restore data/app, dev eval, tick the insurer-win candidates).

## 23 Dec - UI redesign, sessions 0-1: new visual style and its building blocks
- Plan: 8 sessions (style board, foundation, app shell, cases home, case page, new case form, other pages,
  showcase with a public /welcome page, a /demo sample case and README screenshots). Session 0: the owner
  approved the style board "Calm authority" (https://claude.ai/artifact/HDBGTQeHx5NEw2QKd98Ws2); its values
  are in BUILD_PLAN.md section 2 with the effective date.
- Session 1: frontend/src/index.css has the new tokens (same names, so existing classes changed with them;
  new: accent-strong / accent-tint, line-strong, sidebar, chip-rose for the insurer, shadow-card / raised).
  Fonts self-hosted (@fontsource Inter + Source Serif 4, Latin only); the Google Fonts links are gone.
- New shared pieces: lib/ui.ts (buttonClass, CARD, tabPanel), components/ui/Button.tsx (Button,
  ButtonLink), SectionHeader.tsx, Tabs.tsx (arrow keys move between tabs; now used by the debate and
  record panels). Every copy-pasted button style now uses buttonClass / ButtonLink. Cards have a soft
  shadow, not a border; small uppercase labels are gone; Contest is teal; the insurer's counsel is rose.
- Checked: tsc, oxlint, build clean; 389 passed / 14 skipped. Screenshots of cases, case, new case, draft,
  approvals, settings from a throwaway fake-mode API (scratch port 8317, temporary storage, model calls
  blocked; data/app untouched). Headless Edge cannot go below ~500px wide: the 390px check waits for the
  Playwright screenshots (session 7).
- Next: session 2, the app shell (navy sidebar with icons, PageHeader, phone drawer).

## 24 Dec - UI redesign, session 2: the app shell
- Navy sidebar (SideNav.tsx): product mark (Brand.tsx), lucide-react icons, Approvals count badge, Settings
  pinned at the bottom. Agent traces left the nav; Settings has a row linking to it (its page's breadcrumb
  goes back to Settings). New tokens sidebar-text / sidebar-muted / sidebar-accent; `.on-navy` swaps the
  focus outline to the light teal so it shows on navy. Every pair on navy is 5.47:1 or better.
- Header.tsx is now the phone-only top bar (mark plus menu button). PhoneMenu.tsx is the slide-over: a native
  modal <dialog>, so the page behind is inert and Esc closes it; the close button gets focus, the browser
  returns it to the menu button; a backdrop click, a link, or widening past 768px also closes it.
- New components/ui/PageHeader.tsx (breadcrumbs as an <ol> with aria-current, h1, description, details,
  actions that drop under the title on narrow screens), used by every page in the layout. Login keeps its
  own (session 6). NoticeBar: same text, now a quiet line at the foot of the main column. Skip link added.
- Checked: tsc, oxlint, build clean; 389 passed / 14 skipped. A Playwright script in the scratchpad (not in
  the repo; Edge, fake-mode API on 8317, preview on 4317, data/app untouched) took screenshots of 8 pages at
  1280 and a true 390px, and passed 15 checks: no sideways scroll at either width; the drawer opens with
  focus on Close, keeps Tab inside, closes on Esc / link / backdrop / widening, and returns focus to the
  menu button; the skip link comes first; the current link has aria-current.
- Next: session 3, the cases home (Stat cards, filter tabs, clickable rows, empty state).

## 24 Dec - UI redesign, session 3: the cases home
- CasesPage: four overview cards (open cases, drafts to approve, due within 30 days, overdue), counted from
  fields the API returns (stage, approvals_pending, next_deadline status and days left); the browser does
  no date maths. Cards with something in them link to Approvals or Deadlines.
- Filter tabs All / Needs you / Waiting on others / Closed, each with its count; the choice is in the URL
  (?view=needs_you), so it survives reload and can be linked. "Waiting on others" instead of the plan's
  "Waiting on insurer": it also holds cases with the agents or the Ombudsman. Grouping (lib/cases.ts
  caseView, display only): closed stages; failed run, draft to approve, overdue deadline, or stage new /
  rejected / insurer_replied = needs you; everything else waits.
- CaseTable: the whole row opens the case (the link around insurer and case id stays the keyboard way in);
  insurer initials avatar (InsurerAvatar, colour from the name); drafts to approve as an amber chip;
  urgency = a red or amber left edge plus an icon (UrgencyMark), so it is not colour alone. CaseCard (phones)
  has the same parts. urgency() and WARN_DAYS moved to lib/cases.ts; DeadlineText uses them.
- Empty state: "No cases yet" with the three steps (enter the rejection, the agents investigate and may say
  it looks valid, you approve and send) and the New case button. Empty tab: one line saying so.
- New shared pieces: components/ui/Stat.tsx, ui/IconBadge.tsx; tone colours now in lib/ui.ts TONE_CLASS
  (Chip uses it too).
- Checked: tsc, oxlint, build clean; 389 passed / 14 skipped. Scratch fake-mode API (8317, temporary
  folders, data/app untouched) with 0, 1 and 6 synthetic cases (rejected, complaint sent and overdue, at the
  Ombudsman with 27 days left, closed, drafts waiting); Playwright in Edge at 1280 and 390: no sideways
  scroll; each tab shows the right rows and sets the URL; ?view=closed opens on Closed; arrow keys move
  between tabs; clicking a row's reason cell opens the case.
- Next: session 4, the case page (VerdictHero, tabs, sticky right rail).

## 24 Dec - UI redesign, session 4: the case page
- VerdictHero.tsx replaces the four summary cards and the header's decision chip and button: "Worth
  contesting" (teal) or "This rejection looks valid" (slate), confidence, the judge's summary, the primary
  action, then amount, time in hospital and next deadline (all from the API). The header keeps insurer and
  stage chips. DecisionPanel is now "Grounds and rules" (problems first; the summary moved to the hero).
- CaseWorkspace: tabs Overview / Evidence (count) / Debate (count) / Letters & record / Agent activity /
  Case facts. The URL hash is the tab (lib/caseTabs.ts): #evidence etc., and the old section anchors still
  work and scroll to their section: #decision (Overview), #record and #deadlines and #documents (Letters),
  #agents (Activity). No tab state of its own, so Back/Forward and the same link twice behave. Every panel
  stays mounted (hidden when not chosen), so a half-typed event survives a tab switch. PrimaryAction and
  Next actions use router links for #record / #decision. Tabs.tsx has an "underline" variant for this.
- Right column (Path to resolution + Next actions) is sticky from 1280px up; below that it stacks after the
  tabs, and the path shows as a horizontal strip (PathStrip) under the verdict. Changed from the plan's
  1024px: at 1024 the tab column would be 328px wide.
- Debate: each side has its colour and icon (policyholder blue, insurer rose; lib/debate.ts), coloured left
  edge, the other side's reply indented under each point as a thread, "Conceded by ..." as a green banner.
- Evidence: each group with an icon, colour and count; quotes in the serif. Side by side only from 1536px
  (at 1280 the column is ~600px, too narrow for three); stacked below that.
- Agent activity: timeline with each agent's icon on the line (lib/agentIcons.ts). AgentBadge,
  SummaryCards and SummaryCard removed (no longer used).
- Checked: tsc, oxlint, build clean; 389 passed / 14 skipped. Playwright in Edge against the scratch
  fake-mode API (data/app untouched; scratch-only patch so a reason with "evaluation" gets the canned
  "looks valid" answer): every tab renders; 9 citations each open the source drawer and Esc closes it;
  #record, #deadlines, #decision, #debate, #agents land on the right tab with the section in view; "Record
  it when done" works twice; primary actions go to #record, #decision or the draft; arrow keys move tabs;
  rail stays in view while scrolling; 390px: no sideways scroll, #record works, the path strip fits.
- Next: session 5, the new case form (section index, drop zone).

## 24 Dec - UI redesign, session 5: the new case form
- NewCasePage: from 1024px a sticky section index on the left (FormIndex.tsx): Your papers, Patient,
  Insurer and rejection, Hospital stay, Claim, Both sides. Each is ticked when its required fields have
  something in them, shows a red mark when a field in it has an error, and says "Optional" for sections with
  no required field; "N sections to finish" / "Ready to create" on top; each item links to its section.
  Hidden on phones. Sections and fields: lib/caseForm.ts FORM_SECTIONS / sectionState (display only; the
  checks on submit are unchanged).
- PaperUpload is now a drop zone (drag files in, or "Choose files"), with an "or type it in below" divider
  under it. Files of another type are named and left out (PAPER_TYPES in lib/papers.ts, the types
  documents.py accepts). The made-up-papers warning stays.
- Unchanged: field labels, validation, privacy notes and the request sent to the API. Doctor-advised options
  use the stronger input border.
- Checked: tsc, oxlint, build clean; 389 passed / 14 skipped. Playwright in Edge against the scratch
  fake-mode API (data/app untouched), with the synthetic papers in data/synthetic_docs: an empty submit
  focuses the first error and marks 3 sections; typing ticks them to "Ready to create"; index links jump;
  the typed case is created and assessed. Upload: 3 PDFs and a .txt (named and left out), facts found
  (10 fields), "Use this" on each, case created with its papers listed. Drag and drop adds a paper and
  highlights the zone. 390px: index hidden, no sideways scroll, upload and submit work.
- Next: session 6, the remaining pages (draft as a paper letter with a sticky action bar, Approvals,
  Deadlines timeline, Rules, Settings, split-screen login).

## 24 Dec - UI redesign, session 6: the remaining pages
- Draft page: the letter is a sheet of paper (serif, page shadow, centred). A blank still to fill looks
  like a field and takes you to its input (blankId in lib/blanks.ts); filled ones show the value in green.
  "Fill in before sending" sits beside the letter from 1280px (sticky). DraftReviewActions is now one bar
  under the letter, sticky at the bottom of the screen from 768px: status (waiting / approved with the
  "Record it" link), Ask for changes, Copy, Download .txt, Word (.docx), Approve. Same rules as before:
  Word only after approval, nothing sent for the user.
- Deadlines: grouped Overdue / This week (7 days or fewer left, the API's count) / Later, each on a
  timeline with the date large. Approvals: each draft with an icon. Rules: larger cards, two-column word
  lists, source passages in the serif. Settings and reminders: spacing matched to the other cards.
- Login: split screen. Navy brand panel (what the app does and three points: every claim cited, dates and
  amounts by code, you approve and send) and the form on the right; on phones the panel shortens above it.
- Checked: tsc, oxlint, build clean; 389 passed / 14 skipped. Playwright in Edge against the scratch
  fake-mode API (temporary folder, data/app untouched), at 1280 and 390, the Day 24 flow end to end:
  create a case, open the draft, a blank in the letter focuses its field, fill blanks, Copy, .txt download,
  Word disabled until approval, Approve, .docx download, "Record it" opens Letters, record the complaint
  sent, paste the insurer's reply and confirm it, the Ombudsman draft waits in Approvals and is approved,
  record Ombudsman filed, award received (allowed) and complied, and the case shows "Closed: paid". With a
  scratch password set: opening /cases signed out goes to the sign-in page, a wrong password shows the error,
  signing in returns to the cases list. No sideways scroll at 390.
- Next: session 7, the showcase (/welcome, the /demo sample case, Playwright screenshots, README).

## 24 Dec - UI redesign, session 7: the showcase
- `/welcome`: a public front page, static (no API calls). It has a navy hero with a screenshot, "How the agent
  team works" (four steps: investigate, argue both sides, decide, see it through, with each agent's job), the
  three trust points (now shared with the sign-in page: `lib/trust.ts`) plus "it can say the rejection looks
  valid", two screenshots, and links to the sample and to sign-in. `/` now goes to `/welcome` for a visitor
  when a password is set, otherwise to `/cases` (`RootRedirect`, from `/api/health`).
- `/demo`: the real app under the base path /demo, with no network. `api()` has an offline hook
  (`serveOffline`). `src/demo/DemoApp.tsx` (lazy-loaded only on /demo, about 14 kB gzipped) answers each GET
  from `src/demo/demo.json` and refuses every change with "This is a sample case…". A banner says "Sample
  case, synthetic data", made-up people, shown as on 14 Feb 2025, test-agent wording; it links About and Sign
  in. The sign-in page links to the sample too.
- `scripts/make_demo_case.py` makes the bundle with the real API on fake agents (the owner chose the canned
  answer: no model calls, no quota), a temporary store and `X-Simulated-Today: 2025-02-14`. It has five cases:
  - CF-0001 is made the way the New case page makes one: the three papers in `data/synthetic_docs`, read by
    the API, with the facts accepted. Two values the fake reader cuts at a line break are typed in full. The
    complaint draft is waiting for approval.
  - Sahyadri: the insurer did not reply in time, and the Ombudsman draft is ready.
  - Kaveri: "this rejection looks valid". The fake answer is "accept" when the reason says "evaluation only".
  - Ganga: at the Ombudsman.
  - Narmada: closed, paid.

  The insurers are made-up names. Before writing, the bundle is checked: no email, phone, Aadhaar or PAN; each
  paper says "SYNTHETIC TEST DOCUMENT"; the patient's name is the synthetic one. Clock times are fixed, so the
  output is the same on every run. `--check` fails when the bundle is out of date, and
  `tests/test_demo_bundle.py` runs it in its own process.
- `npm run screenshots` (`frontend/scripts/screenshots.mjs`, `@playwright/test`, Edge by default):
  - starts Vite on 127.0.0.1:4317 with the API proxy pointed at a closed port;
  - takes /demo (list, case Overview, Debate, the "looks valid" case, the draft) and /welcome, at 1280 and
    some at 390;
  - writes `docs/screenshots/*.png` and the welcome page's `public/screenshots/*.jpg`;
  - fails if any of these pages calls `/api`.

  README: hero screenshot, "Try the sample case", feature list, three screenshots, how to remake the sample.
- Checked: tsc, oxlint, build clean; ruff clean; 391 passed / 14 skipped (2 new: the bundle is up to date, and the personal-details check catches each kind). Playwright in Edge, with a scratch password
  set on the scratch API (data/app untouched), at 1280 and 390:
  - `/` signed out goes to /welcome, and /welcome makes 0 `/api` calls;
  - "See a sample case" opens /demo/cases/CF-0001 with the banner, and every case tab has content;
  - 54 citations opened their source;
  - Approve is refused with the sample message;
  - /demo, the closed filter, CF-0003, CF-0004, Approvals, Deadlines, Rules, Settings and New case all render;
  - the whole sample made 0 `/api` calls, with no console errors;
  - signing in from the banner opens the real app with no banner, and `/` then goes to /cases.

## 24 Dec - Check after the redesign
- Fixed: the /demo sample's reminders answer depended on this machine's settings (SMTP, REMINDER_TO, APP_URL),
  so setting up email reminders would have made tests/test_demo_bundle.py fail (or the email check refuse the
  bundle). scripts/make_demo_case.py now ignores .env and every app setting on the machine; the bundle is
  unchanged. Checked with made-up SMTP_USER, REMINDER_TO, APP_URL and MASK_PERSONAL_DETAILS=off: still up to date.
- docs/DEPLOY.md: /welcome and /demo are public on purpose (no /api calls); the first check now opens the URL in
  a private window.
- Checked, as CI does, in a clean clone with no .env and CI=true: ruff clean, API types match, 391 passed /
  14 skipped; npm ci, tsc, oxlint, vite build clean. The real server (not Vite) with a password set serves /,
  /welcome, /demo/... and /screenshots/*.jpg to a visitor and still answers 401 on /api/cases.
- Not run here: Python 3.12 (CI's version; only 3.14 is installed) and the Docker build.
- Still open (owner): push and check the Actions run; restore data/app from OneDrive; a dev eval; deploy
  (docs/DEPLOY.md 1-6), Cloud SQL (step 7), reminders (step 8); a paid model key before real patients' papers;
  tick the insurer-win candidates. Code TODOs: ~~add the IRDAI Protection of Policyholders' Interests circular
  to the index~~ (done, below); upgrade LangGraph so orjson 3.13.0 goes away.

## 24 Dec - IRDAI Policyholders' Interests circular in the index
- New source `irdai-mc-ppi-2024`: IRDAI Master Circular on Protection of Policyholders' Interests 2024 (5 Sep
  2024, IRDAI/PP&GR/CIR/MISC/117/9/2024), the English file from irdai.gov.in documentId=5625747.
  - The official file is a 91.4 MB colour scan (SHA-256 in data/SOURCES.md), too big for git. data/raw holds
    a 5.5 MB copy made by the new scripts/shrink_pdf.py: the same 109 pages, page numbers and text layer
    (`--check-against` compares the text of every page), with greyscale pictures at 120 dpi on indexed pages
    and 50 dpi on the rest. Page 33 is still easy to read.
  - Indexed: the cover, Part B (health, pp 21-37) and Section 2 (insurers' duties, pp 50-62); 112 chunks. The
    life and general-insurance parts, illustrations and schedules are left out (skip_pages), so the agents
    do not find, say, the life-insurance copy of the same rule.
- backend/rules/deadlines.py: two rules quote it instead of a source_note. `insurer_resolve_14_days` quotes
  p33:c3 "Insurers should provide resolution to the complaint within 14 days", and `bima_bharosa_optional`
  quotes p33:c2 "...also has the option to register the complaint on-line". That quote stops before the scan's
  OCR slip "IRDAl's". No rule is left with only a source_note.
- Re-ingest: the other 669 chunks keep their ids. One Star policy chunk's text changed by a hyphen
  ("de -clared" -> "de-clared"), from a newer pypdf since the last ingest. The whole index was re-embedded
  (781 chunks; the owner agreed to the quota). The /demo sample was remade and now includes the two passages.
- tests/test_ingest.py: the 14-day sentence is found on page 33, and only the chosen pages are indexed.
- Not done: the complaint letter could cite the 14-day limit (drafter STANDARD_CHUNKS and its prompt). That
  needs a prompt change, the drafter's "no typed numbers" check, and a real-model try; left for a session
  with quota.

## 31 Dec - Welcome page rewritten for advisors
Done when: tsc, oxlint and build clean; `npm run screenshots` remakes the welcome screenshots; /welcome makes 0
/api calls. All done.
- frontend/src/pages/WelcomePage.tsx: "For insurance advisors, POSPs and brokers", headline "Contest your clients'
  rejected health claims", "Starting with rejections for 'hospitalisation not required'". The text speaks to the
  advisor about the client. The "it can say the rejection looks valid" line stays (an honest answer for the client).
- frontend/src/lib/trust.ts: the three trust points are reworded for advisors (also shown on the sign-in page), and
  a new PRIVACY_POINT, "Your clients' papers stay private: names and IDs are hidden from the AI.", is shown on
  /welcome only. No accuracy numbers.
- Privacy line, to check before launch: names, IDs, phones, emails, addresses and dates of birth are hidden
  (backend/core/privacy.py), but the medical details still go to Gemini, and on the free tier Google may use them.
  The line is fully true only once the model runs on a paid key (launch blocker D1).
- Screenshots: only docs/screenshots/welcome.png and welcome-phone.png changed; the sample ones came out identical.
  /demo data and backend unchanged.
- Not changed: the sign-in page's own headline and the README (neither mentions advisors yet).

## 31 Dec - Advisor accounts, session 1 of 4: accounts and sign-in
The plan (4 sessions): 1 accounts and sign-in; 2 case ownership; 3 clients and consent; 4 frontend sign-in and
account pages. (Session 2, below, keeps advisors' cases apart.)
- One shared password is gone (its setting too). Each advisor has an account: store table `advisors` (id, email,
  name, firm, irdai_licence, password hash, role admin/advisor, active, session_version, created_at, last_login_at).
- backend/core/passwords.py: hashlib.scrypt, a random salt per password, cost stored in the hash (32 MB, about
  0.3 s; two at a time, so sign-ins cannot fill the server's memory). 12 to 200 characters.
- backend/api/auth.py: the cookie is advisor id + expiry + HMAC; the session version is part of what is signed, so
  disabling an advisor or resetting a password signs them out at the next request. Every request reads the account.
- POST /api/login takes email + password. Unknown email, disabled account and wrong password: same message, same
  hash work, counted the same way. GET /api/me returns the signed-in advisor, never the hash.
- Lockout: 5 per client address, 5 per email (both 15 minutes), 50 an hour overall. Two gaps closed: attempts sent
  at the same moment are counted before the password is checked (the slow hash would have let them all through),
  and signing in to your own account no longer clears your wrong guesses at other emails. Known cost: someone who
  knows an email can keep that account locked.
- First admin: made at start from ADMIN_EMAIL + ADMIN_PASSWORD when there is no active admin; it gets the cases
  without an owner and those made with sign-in off. Without an admin the app refuses to start (always on Cloud
  Run, where ALLOW_NO_PASSWORD is now ignored). ALLOW_NO_PASSWORD=1 locally: the built-in "local" advisor.
- `cases.owner_advisor_id` exists and new cases fill it in (older databases get the column at start). Nothing
  filters by it yet: session 2.
- scripts/advisors.py: add, list, disable, reset-password. Asks for passwords; prints which database it changes.
  There is no "enable" command: a disabled account stays disabled.
- Moved forward from session 4: the sign-in page has an email box, or nobody could sign in.
- Tests: tests/test_advisors.py is new (SQLite and Postgres); tests/test_auth.py signs in with an account.
  424 passed, 39 skipped (Postgres, which GitHub runs, and live API tests); before: 393 and 14. The sign-in page was
  checked in Edge at 1280 and 390 px.
- Owner, on Cloud Run: new secrets `admin-email` and `admin-password` (docs/DEPLOY.md step 3), and Postgres (step 7)
  before a second advisor gets an account; making accounts on the live database is step 9. On this computer
  nothing changes while `.env` has ALLOW_NO_PASSWORD=1.
- Next: session 2, case ownership in backend/store.py, starting with tests that fail.

## 31 Dec - Advisor accounts, session 2 of 4: case ownership
An advisor sees and changes only their own cases; an admin sees every case. Another advisor's case answers
exactly like a case that does not exist (404, same words).
- tests/test_isolation_advisors.py came first: it calls every route in the app as Ravi against Asha's case.
  Before the change all 10 case routes let him in. A new route is covered by itself, or fails the test until
  somebody says why it is safe (tried with two careless routes: both caught).
- backend/store.py: every function about cases takes the advisor who asks as its first argument, and the SQL
  leaves out other advisors' cases. The account is read again in that SQL, so a disabled advisor sees nothing.
  No advisor (None) is an error, never "everyone". store.SYSTEM (every case) is for the background worker and
  the daily reminder run only; a test checks that no route uses it.
- Events, deadlines, drafts and approvals are kept by the lifecycle, which knows cases by number only. New
  backend/api/owned_lifecycle.py checks the advisor before each call; a test fails if a route goes round it.
- A live progress stream stops when its advisor is disabled. An assessment already queued still finishes.
- GET /api/advisors: the list of accounts, admins only (403 for others).
- Reminders: one email per advisor, to their account's address, about their own cases. REMINDER_TO is only the
  fallback, for cases with no active advisor. A refused address does not stop the others; a wrong mail password
  stops the run after one try. Settings shows an advisor their own address and cases, never REMINDER_TO's.
- Known and accepted: case numbers count up across all advisors, so an advisor can tell roughly how many cases
  the app holds (nothing about them).
- 451 passed, 56 skipped (the Postgres half, which GitHub runs, and live API tests); session 1 had 424 passed.
- Next: session 3, clients and consent.

## 31 Dec - Advisor accounts, session 3 of 4: clients and consent
Every new case belongs to one client and keeps the client's consent. The API refuses a case without either.
- Clients: store table `clients` (random id, owner_advisor_id, name, phone, email, created_at). GET/POST
  /api/clients, GET/PUT /api/clients/{id}. Same rules as cases: another advisor's client answers like one that does
  not exist (404), an admin sees all. A case can only be made for your OWN client, for an admin too, so a case and
  its client never have two owners. Clients made with sign-in off go to the first admin, like their cases.
- Consent: the sentence is in backend/core/consent.py, with a version and an effective date. The case keeps who
  ticked it, the real time (not a simulated date), the version and the exact words. To change the wording, add a
  version; never edit an old one. A page still showing old words is refused. Reading a paper and finding facts
  (/api/documents/read and /facts) need the tick too, not only making the case.
- Privacy: privacy.hide_client hides the client's name (through known_names), phone and email in every model call:
  finding facts, the assessment, letters, advice, reply reading. The phone is found however it is spaced, with or
  without +91. Details are read at each call, so an edited name is hidden from then on. They are never part of the
  case the agents read. Switching the hiding off in any of the three places makes a test fail.
- Web app: the new-case form starts with the client (choose or add) and the tick; papers are locked until both are
  done, and changing the client clears the tick. Cases can be filtered by client; the case page shows the client,
  and its Case facts tab the consent. New Clients page, and a page per client (cases, edit details).
- Cases from before today have no client and no consent, and say so. They still work. Nothing was made up for them.
- /demo has made-up clients (no phone or email) and still makes 0 /api calls. Its consent says "Local user" until
  session 4 adds a made-up advisor. The README and /welcome screenshots are also remade in session 4.
- Limit: a name written in another script (Hindi, say) is not hidden unless it was typed that way.
- 510 passed, 82 skipped (the Postgres half, which GitHub runs, and live API tests); session 2 had 451 passed.
  Checked in Edge at 1280 and 390 px, from adding the first client to filtering the cases.
- Owner: nothing new to set up. The new table and columns are made at the next start.
- Next: session 4, account pages, the two-advisor browser check, demo advisor, screenshots.

## 31 Dec - Advisor accounts, session 4 of 4: sign-in and account pages
Done: two advisors can use one deployment without seeing each other's clients, cases, papers, drafts, deadlines or
reminders (tests/test_isolation_advisors.py checks every route); every new case has a client and a consent record;
there is no shared password.
- Sidebar (and the phone menu): the advisor's name and firm, and Sign out, which moved here from Settings. An
  account with no firm shows its email.
- Settings: "Your account" (name, firm, licence, email) and, for admins only, the list of advisors (role, disabled,
  last sign-in). Read-only: accounts are changed with scripts/advisors.py.
- Signing out: found in the browser check, the next person to sign in was sent to the last advisor's page. They now
  start at their own cases, and the Back button shows the sign-in page.
- /demo: a made-up advisor (Nisha Sample, Sample Insurance Advisors) who also ticked the consents. The script's
  check that the sample patient is a made-up one never ran (it looked in the wrong place); now it does.
- Browser check in Edge at 1280 and 390 px, 74 checks: Asha makes a case; Ravi cannot see it in any list and gets a
  not-found page at its address, its client's and its draft's; the admin sees both. No sideways scroll. /welcome and
  /demo make 0 /api calls.
- Screenshots remade (README and /welcome). 510 passed, 82 skipped; no backend change in this session.
- Owner, to go live with accounts (docs/DEPLOY.md):
  1. New Cloud Run secrets `admin-email` and `admin-password` (step 3). If the app was deployed before 31 Dec, the
     command that swaps them for the old `app-password` is at the end of step 9.
  2. Postgres (step 7) before a second advisor gets an account, or accounts are lost at a restart.
  3. Add each advisor with scripts/advisors.py (step 9), then do the two-account check there.
  4. Before real clients' papers: a paid model key (launch blocker D1). Until then, test papers only.
- Not built, on purpose: payments, self sign-up, letterhead. Also missing: a command to enable a disabled account or
  change an advisor's name or firm, and a way for advisors to change their own password (all three: next section).

## 31 Dec - Advisor accounts: change your password, enable, edit
GitHub ran all four sessions green (b499050), on SQLite and Postgres.
- Settings, Your account: "Change password" (POST /api/me/password). It asks for the current password, under the same
  guessing limits as sign-in, so a browser left signed in cannot be used to guess it. Every other browser is signed
  out; this one stays. If an admin resets or disables the account at the same moment, the admin's change wins.
- scripts/advisors.py: `enable` (their old password works again, old sessions do not) and `edit` (--name, --firm,
  --licence; shown at once, also for someone signed in). These stay on the command line: the list in Settings is
  read-only. Consents already ticked keep the name as it was then.
- An account's email cannot be changed. For a mistyped one: disable it and add the right one before it has cases.
- 522 passed, 94 skipped (Postgres, which GitHub runs, and live API tests). Checked in Edge at 1280 and 390 px.

## 1 Jan - Dev eval after the audit: 83.3% decisions, nothing got worse
Full team, 24 dev cases, Flash-Lite only, no fallbacks, 0 errors. Report: evals/runs/20270101-105849-dev-team.json.

| | 17 Dec team | 1 Jan team |
|---|---|---|
| Decisions right | 19/24 (79.2%) | 20/24 (83.3%) |
| Should contest, right | 7/10 | 7/10 |
| Should accept, right | 12/14 | 13/14 |
| Partial wins recognised | 0/4 | 0/4 |
| Grounds recall / precision | 0.55 / 0.50 | 0.55 / 0.55 |
| Rules recall | 0.58 | 0.60 |

- Answers the open question from the audit: the added prompt sentence, the masking and the new circular in the
  index did not make decisions worse. HNR-016 is now right; one case is within the normal run-to-run change, so
  this is not a proven improvement. The team still only equals the single agent (20/24 on 15 Dec).
- Still wrong: HNR-014, 018 and 019 (valid complaints it said to drop) and HNR-020 (a complaint it said to contest).
  None of the four carried an unresolved problem, so the user would have seen no warning; HNR-014 said "high" confidence.
- HNR-019: the advocate argued the doctor's advice and the emergency symptoms, but the judge's summary does not
  answer either, and the verifier did not flag it. HNR-018: the judge relied on the insurer's "no medicine bills"
  although the record says "treated by orthopaedic surgeon".
- Two bad citations or grounds, both reported as unresolved problems: HNR-015 (a rule quote not found in the policy
  text) and HNR-005 (two empty ground names). Both decisions were right.
- Next: a code check that sends the decision back when it says "accept" without answering recorded doctor's advice
  or an emergency (built the same day, next section).

## 1 Jan - Warning: an "accept" that does not answer the doctor's advice
- If the decision is "accept" and the case records that a doctor advised admission, or that it was an emergency, but
  the answer does not mention it, the user now sees a warning under "Problems the team could not fix":
  `unanswered_records` in backend/agents/single_agent.py, added to the finished answer in backend/graph/team.py.
- The judge is never sent back for it. That was tried first and made things worse (judge and verifier only, real
  Flash-Lite, 3 cases on the saved 1 Jan research, $0.02; report
  20270101-120514-dev-judge-gemini-flash-lite-latest.json):
  - HNR-022: right before, wrong then. The judge said "accept", was sent back for this alone, and changed to
    "contest" instead of giving a reason.
  - HNR-019: still wrong. The judge dealt with the doctor's advice without being asked and still said "accept".
  - HNR-016: still right.
- Kept from that version: the ground "no doctor advised admission" is rejected (and does go back to the judge) when
  the case records that one did. It caught exactly this in HNR-016.
- Limits: only the facts count, so an emergency that only the policyholder claims gives no warning. It works on
  words: it sees that the advice is mentioned, not whether the reason is good. HNR-019 is not fixed.
- No prompt changed. 545 passed, 94 skipped. The warning-only version has not been run with the real model.

## Log
- 14 Dec: first full run 79.2%. Fixes: required document citations, self-correction loop, stay hours by code.
- 11 Dec: repo created (github.com/Ankit001sharma/insurance-claim-agent). Source files renamed. Day 6 done.
- 10 Dec: test set verified (26 cases, 24 scored). Scorer built. Baselines: always accept 58.3%, always contest 41.7%, oracle 100%.
- 9 Dec: project set up. Sources downloaded. Ombudsman award lists no longer public; Mediclaim-Book13 (~200 awards, 2010) plus consumer court judgments will supply test cases.

## How to run the tests
- `python -m pytest tests evals -q` runs every test without API calls (tests/conftest.py blocks them; `live` tests
  run only with RUN_LIVE_API=1).
- `python -m evals.run_eval --system always_accept` runs a system over all scored cases; reports go to evals/runs/.
- `python -m evals.run_eval --system single_agent --limit 3` tries the agent on 3 cases; `--resume` continues a stopped run.
