# Progress

Start date: 9 Dec 2026 · Target: about 17 Feb 2027 · 4 hours a day, 5 days a week

## Decisions
- Scope: one rejection reason ("hospitalisation not required") across all insurers.
- Model provider: Gemini to start (free AI Studio tier; Flash = fast, Pro = strong, gemini-embedding-001 for search), behind LiteLLM so it can be switched. Mistral dropped (no free tier, 9 Dec). Week 6: compare Gemini Pro vs Claude Sonnet as the strong model on the 30 cases.
- 9 Dec: Gemini Pro has zero free-tier quota, so Flash is both fast and strong for now. Add billing before the week-6 comparison.
- Free-tier Gemini may use prompts for training: only synthetic patient data and public awards go to it.
- Code: owner's personal GitHub account.
- Hosting: a new, separate Google Cloud project (check billing can be attached early).
- B2B vs B2C: decide by week 6, based on outreach replies. Build a generic case workspace until then.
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

## Log
- 14 Dec: first full run 79.2%. Fixes: required document citations, self-correction loop, stay hours by code.
- 11 Dec: repo created (github.com/Ankit001sharma/insurance-claim-agent). Source files renamed. Day 6 done.
- 10 Dec: test set verified (26 cases, 24 scored). Scorer built. Baselines: always accept 58.3%, always contest 41.7%, oracle 100%.
- 9 Dec: project set up. Sources downloaded. Ombudsman award lists no longer public; Mediclaim-Book13 (~200 awards, 2010) plus consumer court judgments will supply test cases.

## How to run the tests
- `python -m pytest evals -q` checks the scorer and test data.
- `python -m evals.run_eval --system always_accept` runs a system over all scored cases; reports go to evals/runs/.
- `python -m evals.run_eval --system single_agent --limit 3` tries the agent on 3 cases; `--resume` continues a stopped run.
