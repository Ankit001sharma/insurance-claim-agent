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
- [ ] Full 24-case run on ONE model (free Flash daily quota ran out after ~3 cases)
- Open question: HNR-002 expects 'insurer_gave_no_medical_opinion' but the case input does not clearly show it; review after full run (do not edit the test just to pass)
- [ ] Day 9: first real eval run + failure review
- [ ] Day 10: fix the biggest failure

## Log
- 11 Dec: repo created (github.com/Ankit001sharma/insurance-claim-agent). Source files renamed. Day 6 done.
- 10 Dec: test set verified (26 cases, 24 scored). Scorer built. Baselines: always accept 58.3%, always contest 41.7%, oracle 100%.
- 9 Dec: project set up. Sources downloaded. Ombudsman award lists no longer public; Mediclaim-Book13 (~200 awards, 2010) plus consumer court judgments will supply test cases.

## How to run the tests
- `python -m pytest evals -q` checks the scorer and test data.
- `python -m evals.run_eval --system always_accept` runs a system over all scored cases; reports go to evals/runs/.
- `python -m evals.run_eval --system single_agent --limit 3` tries the agent on 3 cases; `--resume` continues a stopped run.
