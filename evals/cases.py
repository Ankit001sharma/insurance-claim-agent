"""Load test cases and build the input the system is allowed to see.

The system must never see the outcome, the deciding factor, the amount awarded,
notes, or the expected answer. `system_input()` is the only view it gets.
"""
import json
from pathlib import Path

CASES_DIR = Path(__file__).resolve().parents[1] / "data" / "cases"

VISIBLE_FIELDS = ("id", "rejection_reason_as_written", "facts", "insurer_argument", "complainant_argument")


def load_cases(scored_only: bool = False) -> list[dict]:
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CASES_DIR.glob("HNR-*.json"))]
    if scored_only:
        cases = [c for c in cases if c["expected"]["scored"]]
    return cases


def system_input(case: dict) -> dict:
    """What a real user could give the system: rejection reason, facts, both sides' arguments."""
    view = {k: case[k] for k in VISIBLE_FIELDS}
    view["insurer"] = case["source"]["insurer"]
    return view
