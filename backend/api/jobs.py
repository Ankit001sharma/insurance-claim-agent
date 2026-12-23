"""Assessments run in the background, one at a time (the model's rate limit is global).

    submit_assessment("CF-0001")   # queued -> running (steps written to the store) -> done | failed

When it finishes, the case is opened in the lifecycle (deadlines, drafts, advice) with the team's
answer, so the team is not run twice. AGENTS_FAKE=1: canned answer and fake steps, no model calls.
"""
import contextvars
import sys
import time
import traceback
from concurrent.futures import Future, ThreadPoolExecutor

from backend import store
from backend.core.config import flag
from backend.graph import lifecycle

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="assessment")
FAKE_STEP_SECONDS = 0.5      # tests set 0


def submit_assessment(case_id: str) -> Future:
    """Queue the assessment. The worker sees the request's simulated date (contextvars are copied)."""
    store.set_job(case_id, "queued")
    return _pool.submit(contextvars.copy_context().run, run_assessment, case_id)


def _fake_team(case_input: dict, on_step) -> dict:
    from backend.agents.fake import canned_assessment
    answer = canned_assessment(case_input)
    for step in answer["team_log"]:
        time.sleep(FAKE_STEP_SECONDS)
        on_step(step)
    return answer


def run_assessment(case_id: str) -> None:
    case = store.get_case(case_id)
    if case is None:
        return
    try:
        store.clear_progress(case_id)
        store.set_job(case_id, "running")
        case_input = case["case_input"]

        def on_step(step: dict) -> None:
            store.add_progress(case_id, step.get("agent", "?"), step.get("did", ""),
                               {k: v for k, v in step.items() if k not in ("agent", "did")})

        if flag("AGENTS_FAKE"):
            answer = _fake_team(case_input, on_step)
        else:
            from backend.graph.team import run_streaming
            answer = run_streaming(case_input, on_step)
        store.save_assessment(case_id, answer)
        # A run that stopped while opening the case leaves it half open. Nobody can have recorded anything
        # on it (the API refuses until the job is done), so start it again from this answer.
        lifecycle.forget(case_id)
        events = ([{"kind": "rejection_received", "on": case["rejection_date"]}]
                  if case.get("rejection_date") else [])
        lifecycle.open_case(case_id, case_input, (case_input.get("facts") or {}).get("amount_claimed_inr"),
                            events=events, assessment=answer)
        store.add_progress(case_id, "case_manager", "assessment finished; deadlines and next steps worked out")
        store.set_job(case_id, "done")
    except Exception as e:  # noqa: BLE001 - any failure is shown to the user, who can retry
        print(f"[jobs] assessment of {case_id} failed:", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        store.set_job(case_id, "failed", failure_message(e))


def failure_message(e: Exception) -> str:
    """What the user sees: plain words, no provider URLs or error dumps (those go to the server log)."""
    from litellm.exceptions import RateLimitError

    from backend.core.llm import BudgetExceeded
    if isinstance(e, BudgetExceeded):
        return ("The assessment stopped at this case's spending cap (MAX_COST_PER_CASE_USD). "
                "Raise the cap, or retry later.")
    if isinstance(e, RateLimitError):
        if "per day" in str(e).lower():
            return "The model's daily quota is used up. Retry tomorrow."
        return "The model is busy (rate limit). Retry in a few minutes."
    return (f"The assessment failed ({type(e).__name__}). Retry; if it fails again, "
            "the server log has the details.")
