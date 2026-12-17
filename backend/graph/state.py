"""The shared case file: the one record every agent in the team reads from and writes to.

Agents never talk to each other directly. Each reads what it needs from the case file and adds
its own section; the case manager looks at the file and decides who works next.
"""
import operator
from typing import Annotated, Any, TypedDict


class CaseFile(TypedDict, total=False):
    # --- set once at intake (by code) ---
    case_id: str
    case_input: dict            # what the patient/insurer gave us (facts, arguments, rejection reason)
    case_text: str              # the case as plain text, the only text agents may quote from
    stay: dict                  # length of stay worked out by code (backend/rules/stay.py)

    # --- filled by the specialists ---
    policy_findings: dict       # policy researcher: clauses and regulations for both sides (quotes checked)
    medical_findings: dict      # medical evidence agent: what the records prove vs what is only claimed
    patient_case: dict          # policyholder's advocate: opening points (quotes checked)
    insurer_case: dict          # insurer's counsel: opening points (quotes checked)
    rebuttals: dict             # {"patient": reply to insurer, "insurer": reply to patient}
    assessment: dict            # the decision with grounds, rules and verified citations
    problems: list[str]         # verifier: what is wrong with the assessment (empty = passed)
    verification: dict          # verifier agent's checks: verdict per ground/rule, ignored records

    # --- bookkeeping ---
    next_step: str              # the case manager's choice of who works next
    decide_rounds: int          # how many times the decision has been made (send-backs are limited)
    cost_usd: float
    log: Annotated[list[dict], operator.add]   # who did what, in order; each step appends


def new_case_file(case_id: str, case_input: dict) -> CaseFile:
    return {"case_id": case_id, "case_input": case_input, "decide_rounds": 0, "cost_usd": 0.0, "log": []}


def entry(agent: str, did: str, **details: Any) -> list[dict]:
    """One line for the case file's log (returned as a list so LangGraph appends it)."""
    return [{"agent": agent, "did": did, **details}]
