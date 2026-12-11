"""Run a system over all scored test cases and save a report.

    python -m evals.run_eval --system always_contest
    python -m evals.run_eval --system oracle      (sanity check: must score 100%)

Real systems get added to SYSTEMS as they are built (single agent in week 2-3, the team later).
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from evals.cases import load_cases, system_input
from evals.scorer import score_case, summarise

RUNS_DIR = Path(__file__).resolve().parent / "runs"


def always_contest(inp: dict) -> dict:
    return {"decision": "contest", "grounds": [], "rules": []}


def always_accept(inp: dict) -> dict:
    return {"decision": "accept", "grounds": [], "rules": []}


SYSTEMS = {"always_contest": always_contest, "always_accept": always_accept}


def run(system_name: str) -> dict:
    cases = load_cases(scored_only=True)
    if system_name == "oracle":  # reads the answers: only for testing the scorer itself
        answer_for = lambda c: {"decision": c["expected"]["decision"],
                                "grounds": [{"ground": g} for g in c["expected"]["key_grounds"]],
                                "rules": c["expected"]["key_rules"]}
    else:
        system = SYSTEMS[system_name]
        answer_for = lambda c: system(system_input(c))

    results, scores = [], []
    for case in cases:
        try:
            answer = answer_for(case)
            error = None
        except Exception as e:  # one failing case should not stop the run
            answer, error = {"decision": None, "grounds": [], "rules": []}, str(e)
        s = score_case(case, answer)
        scores.append(s)
        results.append({"case": case["id"], "answer": answer, "error": error, "score": s.__dict__})

    summary = summarise(scores)
    RUNS_DIR.mkdir(exist_ok=True)
    out = RUNS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{system_name}.json"
    out.write_text(json.dumps({"system": system_name, "summary": summary, "results": results}, indent=2))
    return {"summary": summary, "report": str(out)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="always_contest", choices=[*SYSTEMS, "oracle"])
    result = run(ap.parse_args().system)
    print(json.dumps(result["summary"], indent=2))
    print("Report:", result["report"])
