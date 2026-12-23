"""Compare two eval reports case by case (e.g. single agent vs team).

    python -m evals.compare evals/runs/A.json evals/runs/B.json
    python -m evals.compare --latest single_agent team --set dev

Both reports are re-scored with the current scorer on the cases present in BOTH, so older reports
get the newer metrics and a run that stopped early is compared fairly. Shows the scores side by
side, which cases each one fixed or broke, and cost.
"""
import argparse
import json
from pathlib import Path

from evals.cases import load_cases
from evals.scorer import score_case, summarise

RUNS_DIR = Path(__file__).resolve().parent / "runs"
METRICS = ("decision_accuracy", "contest_cases_right", "accept_cases_right", "partial_cases_recognised",
           "grounds_recall", "grounds_precision", "rules_recall", "errors", "cost_usd")


def latest(system: str, which: str) -> Path:
    reports = sorted(RUNS_DIR.glob(f"*-{which}-{system}.json"))
    if not reports:
        raise SystemExit(f"No report for system '{system}' on set '{which}' in {RUNS_DIR}")
    return reports[-1]


def compare(path_a: Path, path_b: Path) -> dict:
    a, b = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (path_a, path_b))
    which = a.get("set", "dev")
    if b.get("set", "dev") != which:
        raise SystemExit(f"The reports are from different sets ({which} and {b.get('set', 'dev')}): "
                         "compare runs on the same set.")
    expected = {c["id"]: c for c in load_cases(scored_only=True, which=which)}
    ra = {r["case"]: r for r in a["results"]}
    rb = {r["case"]: r for r in b["results"]}
    # Cases in both reports that still have an expected answer; the rest are listed, not compared.
    common = [c for c in ra if c in rb and c in expected]
    # A judge re-run reads the research of the team run it names; a team run reads its own.
    is_judge = "judge_inputs_from" in a or "judge_inputs_from" in b
    source_a, source_b = (r.get("judge_inputs_from") or Path(p).name for r, p in ((a, path_a), (b, path_b)))

    def rescore(results: dict) -> dict:
        rs = [results[c] for c in common]
        summary = summarise([score_case(expected[r["case"]], r["answer"]) for r in rs])
        summary["errors"] = sum(1 for r in rs if r.get("error"))
        summary["cost_usd"] = round(sum(r["answer"].get("cost_usd", 0) or 0 for r in rs), 4)
        return summary
    rows = []
    for c in common:      # right or wrong by the current scorer, like the summaries (not the reports' old scores)
        ok_a, ok_b = (score_case(expected[c], x[c]["answer"]).decision_correct for x in (ra, rb))
        rows.append({"case": c, "expected": expected[c]["expected"]["decision"],
                     "a": ra[c]["answer"].get("decision"), "b": rb[c]["answer"].get("decision"),
                     "ok_a": ok_a, "ok_b": ok_b,
                     "change": "fixed" if ok_b and not ok_a else "broke" if ok_a and not ok_b
                     else "both right" if ok_a else "both wrong",
                     "grounds_a": [g.get("ground") for g in ra[c]["answer"].get("grounds", [])],
                     "grounds_b": [g.get("ground") for g in rb[c]["answer"].get("grounds", [])]})
    return {"a": {"system": a["system"], "report": str(path_a), "summary": rescore(ra)},
            "b": {"system": b["system"], "report": str(path_b), "summary": rescore(rb)},
            "compared_cases": len(common), "rows": rows,
            "only_in_a": sorted(c for c in ra if c not in common),
            "only_in_b": sorted(c for c in rb if c not in common),
            "same_inputs": not is_judge or source_a == source_b}


def print_comparison(result: dict) -> None:
    a, b = result["a"], result["b"]
    print(f"A = {a['system']}  ({a['report']})\nB = {b['system']}  ({b['report']})")
    print(f"Compared on the {result['compared_cases']} scored cases present in both reports.")
    for side in ("a", "b"):
        if result[f"only_in_{side}"]:
            print(f"Not compared (only in {side.upper()}, or no longer scored): {', '.join(result[f'only_in_{side}'])}")
    if not result["same_inputs"]:
        print("WARNING: the judges did not read the same research and debate (different --from runs), "
              "so the difference is not the judge's alone.")
    print(f"\n{'metric':28} {'A':>12} {'B':>12}")
    for m in METRICS:
        print(f"{m:28} {a['summary'].get(m, '-')!s:>12} {b['summary'].get(m, '-')!s:>12}")
    counts = {}
    for r in result["rows"]:
        counts[r["change"]] = counts.get(r["change"], 0) + 1
    print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    for kind in ("fixed", "broke", "both wrong"):
        for r in [r for r in result["rows"] if r["change"] == kind]:
            print(f"  {kind:10} {r['case']}: expected {r['expected']}, A {r['a']}, B {r['b']}")
            print(f"             A grounds {r['grounds_a']}\n             B grounds {r['grounds_b']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("reports", nargs="*", help="two report files (A then B)")
    ap.add_argument("--latest", nargs=2, metavar=("SYSTEM_A", "SYSTEM_B"),
                    help="use the latest report of each system")
    ap.add_argument("--set", default="dev", choices=["dev", "heldout"])
    args = ap.parse_args()
    if args.latest:
        paths = [latest(s, args.set) for s in args.latest]
    elif len(args.reports) == 2:
        paths = [Path(p) for p in args.reports]
    else:
        raise SystemExit("Give two report files, or --latest SYSTEM_A SYSTEM_B")
    print_comparison(compare(*paths))
