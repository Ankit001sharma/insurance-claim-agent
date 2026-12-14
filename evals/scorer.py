"""Score system answers against the expected answers in data/cases/.

A system answer for one case looks like:
{
  "decision": "contest" | "accept",
  "grounds": [
     {"ground": "doctor_advised_admission",            # from evals/vocab.py
      "citation": {"file": "data/raw/policies/x.pdf",  # optional for now
                   "page": 4, "quote": "exact text"}}
  ],
  "rules": ["policy_medical_advice_requirement"]
}
"""
from dataclasses import dataclass, field
from pathlib import Path

from evals.vocab import ALL_GROUNDS, RULES

ROOT = Path(__file__).resolve().parents[1]
_text_cache: dict[str, str] = {}


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def _file_text(rel_path: str) -> str | None:
    if rel_path not in _text_cache:
        path = ROOT / rel_path
        if not path.exists():
            return None
        if path.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            text = " ".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
        else:
            text = path.read_text(encoding="utf-8", errors="ignore")
        _text_cache[rel_path] = _norm(text)
    return _text_cache[rel_path]


def check_citation(citation: dict | None) -> str:
    """Returns 'verified', 'verified_case', 'quote_not_found', 'file_missing', 'no_file' or 'missing'.

    Case citations (quotes from the case facts) are checked by the agent runner against the exact
    case text it was given; their 'verified' flag is set by code, not by the model.
    """
    if not citation or not citation.get("quote"):
        return "missing"
    if citation.get("source") == "case":
        return "verified_case" if citation.get("verified") else "quote_not_found"
    if not citation.get("file"):
        return "no_file"
    text = _file_text(citation["file"])
    if text is None:
        return "file_missing"
    if _norm(citation["quote"]) in text or citation.get("verified"):
        return "verified"   # 'verified' flag = quote found in the extracted chunk of that file
    return "quote_not_found"


@dataclass
class CaseScore:
    case_id: str
    decision_correct: bool
    grounds_recall: float
    grounds_precision: float
    rules_recall: float
    unknown_terms: list = field(default_factory=list)
    citations: dict = field(default_factory=dict)


def score_case(case: dict, answer: dict) -> CaseScore:
    exp = case["expected"]
    got_grounds = [g.get("ground") for g in answer.get("grounds", [])]
    got_rules = [r if isinstance(r, str) else r.get("rule") for r in answer.get("rules", [])]
    unknown = [g for g in got_grounds if g not in ALL_GROUNDS] + [r for r in got_rules if r not in RULES]

    exp_g, got_g = set(exp["key_grounds"]), set(got_grounds)
    exp_r = set(exp["key_rules"])
    cites: dict[str, int] = {}
    for g in answer.get("grounds", []):
        status = check_citation(g.get("citation"))
        cites[status] = cites.get(status, 0) + 1
    for r in answer.get("rules", []):
        if isinstance(r, dict):
            status = "rule_" + check_citation(r.get("citation"))
            cites[status] = cites.get(status, 0) + 1

    return CaseScore(
        case_id=case["id"],
        decision_correct=answer.get("decision") == exp["decision"],
        grounds_recall=len(exp_g & got_g) / len(exp_g) if exp_g else 1.0,
        grounds_precision=len(exp_g & got_g) / len(got_g) if got_g else 0.0,
        rules_recall=len(exp_r & set(got_rules)) / len(exp_r) if exp_r else 1.0,
        unknown_terms=unknown,
        citations=cites,
    )


def summarise(scores: list[CaseScore]) -> dict:
    n = len(scores) or 1
    cites: dict[str, int] = {}
    for s in scores:
        for k, v in s.citations.items():
            cites[k] = cites.get(k, 0) + v
    return {
        "cases": len(scores),
        "decision_accuracy": round(sum(s.decision_correct for s in scores) / n, 3),
        "grounds_recall": round(sum(s.grounds_recall for s in scores) / n, 3),
        "grounds_precision": round(sum(s.grounds_precision for s in scores) / n, 3),
        "rules_recall": round(sum(s.rules_recall for s in scores) / n, 3),
        "cases_with_unknown_terms": sum(bool(s.unknown_terms) for s in scores),
        "citations": cites,
    }
