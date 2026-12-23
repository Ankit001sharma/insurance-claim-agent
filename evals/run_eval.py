"""Run a system over the scored test cases and save a report.

    python -m evals.run_eval --system always_accept
    python -m evals.run_eval --system single_agent --limit 3        (try 3 cases first)
    python -m evals.run_eval --system single_agent --resume         (continue an interrupted run)

Comparing judges (the team's deciding model): re-run only the judge and verifier on the research and
debate saved by an earlier team run, so both judges read exactly the same inputs:
    python -m evals.run_eval --system judge --from evals/runs/20261217-103515-dev-team.json --no-fallbacks
    python -m evals.run_eval --system judge --from evals/runs/20261217-103515-dev-team.json --no-fallbacks \
        --judge-model gemini/gemini-flash-latest
    python -m evals.compare --latest judge-gemini-flash-lite-latest judge-gemini-flash-latest
--judge-model sets MODEL_STRONG for this run only; the report is named after it (judge-<model>).
--no-fallbacks: a model that fails is an error, not quietly replaced by MODEL_FALLBACKS.

Each case's answer is saved as soon as it is done, so a stopped run loses nothing.
"""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from backend.core import config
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


def judge_from(team_report: Path):
    """A system that re-runs only the team's judge (and verifier) on each case's saved team answer."""
    work_dir = Path(team_report).with_suffix(".d")
    if not work_dir.is_dir():
        raise SystemExit(f"No saved answers at {work_dir} (give the .json report of a team run).")

    def judge(inp: dict) -> dict:
        from backend.graph.team import rejudge
        saved = work_dir / f"{inp['id']}.json"
        if not saved.exists():
            raise ValueError(f"the team run has no answer for {inp['id']}")
        earlier = json.loads(saved.read_text(encoding="utf-8"))
        if earlier.get("error"):
            raise ValueError(f"the team run failed on {inp['id']}: {earlier['error'][:80]}")
        return rejudge(inp, earlier["answer"])
    return judge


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


def _fingerprint(case: dict) -> str:
    """Of what the system reads for this case: a saved answer is reused only if this is unchanged."""
    text = json.dumps(system_input(case), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _models() -> dict:
    s = config.settings
    return {"fast": s.model_fast, "strong": s.model_strong, "fallbacks": list(s.fallback_models)}


def run(system_name: str, limit: int | None = None, resume: bool = False, only: list[str] | None = None,
        which: str = "dev", system_fn=None, extra: dict | None = None) -> dict:
    """system_fn: the system to run (default SYSTEMS[system_name]); system_name then only names the report.
    extra: added to the report (e.g. which run the judge's inputs came from)."""
    system_fn = system_fn or SYSTEMS.get(system_name)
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
    about = work_dir / "about.txt"        # what this run was started with: a resumed run must match it
    if about.exists():
        started = json.loads(about.read_text(encoding="utf-8"))
        models = started.pop("models", None)          # runs from before 21 Dec 2026 did not record them
        if started != (extra or {}):
            raise SystemExit(f"Cannot resume {work_dir.name}: it was started with {started}. "
                             "Run again without --resume.")
        if models is not None and models != _models():
            raise SystemExit(f"Cannot resume {work_dir.name}: it was started with the models {models}, now "
                             f"{_models()}; the scores would mix models. Run again without --resume.")
    about.write_text(json.dumps({**(extra or {}), "models": _models()}), encoding="utf-8")

    results, scores = [], []
    network_failures = 0          # consecutive cases that failed because the API could not be reached
    for n, case in enumerate(cases, 1):
        saved = work_dir / f"{case['id']}.json"
        previous_result = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else None
        fingerprint = _fingerprint(case)
        changed = bool(previous_result) and previous_result.get("input_hash") not in (None, fingerprint)
        if changed:
            print(f"    {case['id']} changed since its saved answer: running it again")
        if previous_result and not previous_result.get("error") and not changed:
            answer, error = previous_result["answer"], None   # finished earlier: reuse
        else:                                                   # new, changed, or failed earlier: (re)run
            try:
                answer = _oracle(case) if system_name == "oracle" else system_fn(system_input(case))
                error = None
            except Exception as e:  # noqa: BLE001 - one failing case should not stop the run
                answer, error = {"decision": None, "grounds": [], "rules": []}, f"{type(e).__name__}: {e}"
            saved.write_text(json.dumps({"answer": answer, "error": error, "input_hash": fingerprint},
                                        indent=2, ensure_ascii=False),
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
    current = config.settings
    summary["models_configured"] = {"fast": current.model_fast, "strong": current.model_strong,
                                    "fallbacks": list(current.fallback_models)}
    report = work_dir.with_suffix(".json")
    summary["set"] = which
    report.write_text(json.dumps({"system": system_name, "set": which, **(extra or {}), "summary": summary,
                                  "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"summary": summary, "report": str(report)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="always_accept", choices=[*SYSTEMS, "judge", "oracle"])
    ap.add_argument("--from", dest="from_run", type=Path,
                    help="with --system judge: the team run (.json report) whose research and debate to reuse")
    ap.add_argument("--judge-model", help="MODEL_STRONG for this run only, e.g. gemini/gemini-flash-latest")
    ap.add_argument("--no-fallbacks", action="store_true", help="a failing model is an error, not replaced")
    ap.add_argument("--limit", type=int, help="only the first N cases")
    ap.add_argument("--only", nargs="*", help="only these case ids, e.g. HNR-001 HNR-007")
    ap.add_argument("--resume", action="store_true", help="continue the latest run of this system")
    ap.add_argument("--set", default="dev", choices=["dev", "heldout"],
                    help="dev = Ombudsman awards used while building; heldout = court judgments, never tuned on")
    a = ap.parse_args()
    if a.judge_model:
        config.use_models(model_strong=a.judge_model)
    if a.no_fallbacks:
        config.use_models(fallback_models=())
    name, fn, extra = a.system, None, {}
    if a.system == "judge":
        if not a.from_run:
            ap.error("--system judge needs --from <team run report>")
        name = "judge-" + config.settings.model_strong.split("/")[-1]
        fn, extra = judge_from(a.from_run), {"judge_inputs_from": a.from_run.name}
    elif a.from_run:
        ap.error("--from is only for --system judge")
    result = run(name, limit=a.limit, resume=a.resume, only=a.only, which=a.set, system_fn=fn, extra=extra)
    print(json.dumps(result["summary"], indent=2))
    print("Report:", result["report"])
