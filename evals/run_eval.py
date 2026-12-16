"""Run a system over the scored test cases and save a report.

    python -m evals.run_eval --system always_accept
    python -m evals.run_eval --system single_agent --limit 3        (try 3 cases first)
    python -m evals.run_eval --system single_agent --resume         (continue an interrupted run)

Each case's answer is saved as soon as it is done, so a stopped run loses nothing.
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


def single_agent(inp: dict) -> dict:
    from backend.agents.single_agent import run as run_agent
    from backend.core.tracing import case_trace, flush
    with case_trace(inp.get("id", "case"), system="single_agent") as root:
        answer = run_agent(inp)
        root.update(output={"decision": answer.get("decision")})
    flush()
    return answer


def team(inp: dict) -> dict:
    from backend.graph.team import run as run_team
    return run_team(inp)


SYSTEMS = {"always_contest": always_contest, "always_accept": always_accept,
           "single_agent": single_agent, "team": team}


MAX_NETWORK_FAILURES = 3
NETWORK_ERRORS = ("apiconnectionerror", "errno 11001", "getaddrinfo", "name resolution",
                  "connection refused", "connecterror", "network is unreachable")


def _is_network_error(error: str) -> bool:
    return any(w in error.lower() for w in NETWORK_ERRORS)


def _oracle(case: dict) -> dict:  # reads the answers: only for testing the scorer itself
    return {"decision": case["expected"]["decision"],
            "grounds": [{"ground": g} for g in case["expected"]["key_grounds"]],
            "rules": case["expected"]["key_rules"]}


def run(system_name: str, limit: int | None = None, resume: bool = False, only: list[str] | None = None,
        which: str = "dev") -> dict:
    cases = load_cases(scored_only=True, which=which)
    if only:
        cases = [c for c in cases if c["id"] in only]
    if limit:
        cases = cases[:limit]

    RUNS_DIR.mkdir(exist_ok=True)
    work_dir = None
    if resume:
        previous = sorted(RUNS_DIR.glob(f"*-{which}-{system_name}.d"))
        work_dir = previous[-1] if previous else None
    if work_dir is None:
        work_dir = RUNS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{which}-{system_name}.d"
        work_dir.mkdir()

    results, scores = [], []
    network_failures = 0          # consecutive cases that failed because the API could not be reached
    for n, case in enumerate(cases, 1):
        saved = work_dir / f"{case['id']}.json"
        previous_result = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else None
        if previous_result and not previous_result.get("error"):
            answer, error = previous_result["answer"], None   # finished earlier: reuse
        else:                                                   # new, or failed earlier: (re)run
            try:
                answer = _oracle(case) if system_name == "oracle" else SYSTEMS[system_name](system_input(case))
                error = None
            except Exception as e:  # one failing case should not stop the run
                answer, error = {"decision": None, "grounds": [], "rules": []}, f"{type(e).__name__}: {e}"
            saved.write_text(json.dumps({"answer": answer, "error": error}, indent=2, ensure_ascii=False),
                             encoding="utf-8")
        s = score_case(case, answer)
        scores.append(s)
        results.append({"case": case["id"], "expected": case["expected"]["decision"], "answer": answer,
                        "error": error, "score": s.__dict__})
        mark = "ok " if s.decision_correct else "XX "
        models = ",".join(m.split("/")[-1] for m in answer.get("models", []))
        print(f"[{n}/{len(cases)}] {mark}{case['id']}: got {answer.get('decision')}, "
              f"expected {case['expected']['decision']}" + (f"  [{models}]" if models else "")
              + (f"  ERROR {error[:80]}" if error else ""))
        network_failures = network_failures + 1 if error and _is_network_error(error) else 0
        if network_failures >= MAX_NETWORK_FAILURES:
            print(f"\nSTOPPED: {network_failures} cases in a row could not reach the API "
                  "(internet down or provider unreachable). Fix the connection, then run again with --resume.")
            break

    summary = summarise(scores)
    summary["errors"] = sum(1 for r in results if r["error"])
    used = sorted({m for r in results for m in r["answer"].get("models", [])})
    summary["models_used"] = used
    if len(used) > 1:
        print("WARNING: more than one model answered in this run; scores mix models.")
    summary["cost_usd"] = round(sum(r["answer"].get("cost_usd", 0) or 0 for r in results), 4)
    report = work_dir.with_suffix(".json")
    summary["set"] = which
    report.write_text(json.dumps({"system": system_name, "set": which, "summary": summary, "results": results},
                                 indent=2, ensure_ascii=False), encoding="utf-8")
    return {"summary": summary, "report": str(report)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="always_accept", choices=[*SYSTEMS, "oracle"])
    ap.add_argument("--limit", type=int, help="only the first N cases")
    ap.add_argument("--only", nargs="*", help="only these case ids, e.g. HNR-001 HNR-007")
    ap.add_argument("--resume", action="store_true", help="continue the latest run of this system")
    ap.add_argument("--set", default="dev", choices=["dev", "heldout"],
                    help="dev = Ombudsman awards used while building; heldout = court judgments, never tuned on")
    a = ap.parse_args()
    result = run(a.system, limit=a.limit, resume=a.resume, only=a.only, which=a.set)
    print(json.dumps(result["summary"], indent=2))
    print("Report:", result["report"])
