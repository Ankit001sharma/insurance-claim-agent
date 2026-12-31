# Insurance Claim Agent: rules for every session

## What this is
A multi-agent system that takes a rejected Indian health insurance claim, investigates it,
argues both sides, and manages the case until it closes (insurer complaint, then IRDAI
Bima Bharosa, then the Insurance Ombudsman).

## Current scope (do not widen without the owner agreeing)
- One rejection reason: "hospitalisation not required", across all insurers.
- Test data: real Ombudsman awards plus synthetic patient documents. No real patient data.
- Every complaint is approved by a human and submitted by the user. No auto-submission.

## Agents
Case manager (routing, code), policy researcher, medical evidence agent, policyholder's advocate,
insurer's counsel, judge, verifier, drafter (complaint letters), document reader (proposes facts from
uploaded papers; the user accepts each one), reply reader (proposes the event from the insurer's pasted
reply; the user confirms), escalation advisor (explains the options the deadline engine allows and
recommends one), plus the code-only deadline engine (backend/rules/deadlines.py).

## Non-negotiable rules
1. Every factual claim carries a citation: document id, page and the exact source text.
   The verifier blocks any claim without one.
2. Dates, deadlines, amounts and eligibility are plain Python in backend/rules/, never AI.
3. Never edit a test case in data/cases/ to make a test pass. Fix the system instead.
4. Prompts live in backend/agents/prompts/ as files, under version control.
5. Every rule document records its effective date, so rule changes are easy to update.
6. The system must be able to conclude "this rejection looks valid".
7. Medical evidence agent extracts facts only; it never gives a medical opinion.
8. Secrets live in .env only. Never commit .env or real personal data.

## How we work
- Current plan (Days 18-25): docs/BUILD_PLAN.md. Read the day's section before starting.
- One small task per session, with a clear "done when".
- Run the code after each change; run evals before committing.
- Start each session by reading PROGRESS.md; end it by updating PROGRESS.md.

## Stack
Python 3.14 locally (container: 3.12/3.13), LiteLLM (model switching), Gemini Flash-Lite on the free
tier (Mistral's free API needs a subscription on this account; Claude to be compared in week 6), pypdf,
plain-Python search (BM25 + embeddings), LangGraph (agent team and case lifecycle), Langfuse tracing.
Days 21-25: FastAPI backend, React + Vite + TypeScript frontend. Storage: SQLite locally (data/app/),
Postgres when POSTGRES_URL is set (backend/core/db.py).
Current plan: docs/BUILD_PLAN.md.
Vocabulary of grounds and rules: backend/core/vocab.py (agents and evals both use it).
Test sets: data/cases (dev, used while building), data/heldout_cases (held-out, never tune on it).
Hosting: its own new Google Cloud project (not shared with MecroTech projects).
