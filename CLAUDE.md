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
Case manager, Policy, Medical evidence, Regulation, Advocate, Insurer (devil's advocate), Verifier.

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
- One small task per session, with a clear "done when".
- Run the code after each change; run evals before committing.
- Start each session by reading PROGRESS.md; end it by updating PROGRESS.md.

## Stack
Python 3.12, FastAPI, LangGraph, Postgres + pgvector (Docker), LiteLLM (model switching),
Gemini models to start (Mistral dropped its free tier; Claude to be compared in week 6), Langfuse tracing, Next.js frontend (weeks 9-10).
Hosting: its own new Google Cloud project (not shared with MecroTech projects).
