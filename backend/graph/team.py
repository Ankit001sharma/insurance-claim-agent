"""The agent team as a LangGraph graph.

    intake -> case_manager -> (policy_research | medical_evidence | patient_advocate | insurer_counsel
                               | rebuttal | judge | verify) -> case_manager -> ... -> END

The case manager is the only node that chooses where to go next; every specialist returns to it.
Agents: policy researcher and medical evidence agent (Day 12); policyholder's advocate, insurer's
counsel and a rebuttal round (Day 13); the judge (the single agent's loop, reading the briefing and
the debate); verify (code checks, Day 14 extends it).

The judge uses the "strong" model (MODEL_STRONG); every other agent the "fast" one (MODEL_FAST).

    from backend.graph.team import run, rejudge
    result = run({"id": "HNR-001", ...})   # same input and output shape as single_agent.run
    again = rejudge(case_input, result)    # only the judge and verifier again, on the same research and debate
"""
from langgraph.graph import END, StateGraph

from backend.agents import (
    debate,
    medical_evidence,
    policy_researcher,
    single_agent,
    verifier,
)
from backend.core.citations import load_chunks
from backend.core.llm import case_budget
from backend.core.privacy import known_names
from backend.core.tracing import (
    case_trace,
    content_on,
    current_trace_url,
    flush,
    outline,
    span,
)
from backend.graph.briefing import render as render_briefing
from backend.graph.briefing import render_debate
from backend.graph.state import CaseFile, entry, new_case_file
from backend.rules.stay import stay_facts

# How many times the judge may decide: the verifier can send the decision back once, with its notes.
MAX_DECIDE_ROUNDS = 2
REBUTTAL_ROUND = True   # False saves 2 model calls per case
JUDGE_TIER = "strong"   # the model the judge uses: MODEL_STRONG


# ---------- nodes: each reads the case file and returns only the fields it changes ----------
def intake(cf: CaseFile) -> dict:
    """Code, no model: turn the input into the text agents quote from, and work out the stay."""
    f = cf["case_input"].get("facts", {})
    stay = stay_facts(f.get("admission"), f.get("discharge"), f.get("hours_in_hospital"))
    return {"case_text": single_agent.render_case(cf["case_input"]), "stay": stay,
            "log": entry("intake", "prepared case text", stay=stay["text"])}


def case_manager(cf: CaseFile) -> dict:
    """Decides who works next, from what is (and is not yet) in the case file."""
    if "policy_findings" not in cf:
        step, why = "policy_research", "no policy clauses gathered yet"
    elif "medical_findings" not in cf:
        step, why = "medical_evidence", "medical records not reviewed yet"
    elif "patient_case" not in cf:
        step, why = "patient_advocate", "evidence ready, policyholder's case not argued yet"
    elif "insurer_case" not in cf:
        step, why = "insurer_counsel", "insurer's case not argued yet"
    elif "rebuttals" not in cf and REBUTTAL_ROUND:
        step, why = "rebuttal", "both sides argued, not yet answered each other"
    elif "assessment" not in cf:
        step, why = "judge", "debate finished, no decision yet"
    elif cf.get("problems") is None:
        step, why = "verify", "decision made, not checked yet"
    elif cf["problems"] and cf.get("decide_rounds", 0) < MAX_DECIDE_ROUNDS:
        step, why = "judge", f"verifier found {len(cf['problems'])} problem(s); sending back"
    else:
        step, why = "done", "verified" if not cf["problems"] else "problems remain, no rounds left"
    return {"next_step": step, "log": entry("case_manager", f"-> {step}", why=why)}


def policy_research(cf: CaseFile, chat_fn=None, search_fn=None) -> dict:
    """Finds the clauses and regulations for both sides; keeps only quotes found in its search results."""
    kw = {k: v for k, v in (("chat_fn", chat_fn), ("search_fn", search_fn)) if v}
    out = policy_researcher.run(cf["case_text"], **kw)
    return {"policy_findings": out, "cost_usd": cf.get("cost_usd", 0.0) + out["cost_usd"],
            "log": entry("policy_research", f"{len(out['passages'])} passage(s)", searches=out["searches"],
                         rules=[p["rule"] for p in out["passages"]], dropped=out["dropped"])}


def medical_review(cf: CaseFile, chat_fn=None) -> dict:
    """Lists what the case says on each medical point; code marks each as record or claim."""
    out = medical_evidence.run(cf["case_input"], cf["case_text"], cf["stay"], **({"chat_fn": chat_fn} if chat_fn else {}))
    count = {s: sum(f["source"] == s for f in out["findings"]) for s in medical_evidence.SOURCES}
    return {"medical_findings": out, "cost_usd": cf.get("cost_usd", 0.0) + out["cost_usd"],
            "log": entry("medical_evidence", f"{count['record']} proven, "
                         f"{count['insurer_claim'] + count['patient_claim']} only claimed",
                         missing=out["missing"], dropped=out["dropped"])}


def _briefing(cf: CaseFile) -> str:
    return render_briefing(cf.get("medical_findings"), cf.get("policy_findings"))


def _known(cf: CaseFile) -> dict:
    return (cf.get("policy_findings") or {}).get("seen") or {}


def advocate(side: str, chat_fn=None):
    """Node factory: one side's opening argument."""
    key, name = ("patient_case", "patient_advocate") if side == "patient" else ("insurer_case", "insurer_counsel")

    def node(cf: CaseFile) -> dict:
        out = debate.argue(side, cf["case_text"], _briefing(cf), _known(cf), **({"chat_fn": chat_fn} if chat_fn else {}))
        return {key: out, "cost_usd": cf.get("cost_usd", 0.0) + out["cost_usd"],
                "log": entry(name, f"{len(out['points'])} point(s)", dropped=out["dropped"],
                             grounds=[p["ground"] for p in out["points"]])}
    return node


def rebuttal(cf: CaseFile, chat_fn=None) -> dict:
    """Each side answers the other's opening points (or concedes them)."""
    kw = {"chat_fn": chat_fn} if chat_fn else {}
    patient_reply = debate.rebut("patient", cf["case_text"], cf["insurer_case"]["points"], _known(cf), **kw)
    insurer_reply = debate.rebut("insurer", cf["case_text"], cf["patient_case"]["points"], _known(cf), **kw)
    return {"rebuttals": {"patient": patient_reply, "insurer": insurer_reply},
            "cost_usd": cf.get("cost_usd", 0.0) + patient_reply["cost_usd"] + insurer_reply["cost_usd"],
            "log": entry("rebuttal", f"policyholder concedes {patient_reply['concedes']}, "
                                     f"insurer concedes {insurer_reply['concedes']}")}


def decide(cf: CaseFile, decide_fn=None, chat_fn=None, search_fn=None) -> dict:
    """The judge: the single agent's loop, given the research briefing and the debate."""
    rebuttals = cf.get("rebuttals") or {}
    notes = ""
    if cf.get("problems"):   # sent back by the verifier
        prev = cf.get("assessment") or {}
        notes = (f"VERIFIER'S NOTES on your previous answer (decision: {prev.get('decision')}; grounds: "
                 + ", ".join(str(g.get("ground")) for g in prev.get("grounds", [])) + "):\n"
                 + "\n".join(f"- {p}" for p in cf["problems"])
                 + "\nFix these. Keep your decision if it still follows from the evidence; change it if not.")
    briefing = "\n\n".join(t for t in (
        _briefing(cf),
        render_debate(cf.get("patient_case"), cf.get("insurer_case"),
                      rebuttals.get("patient"), rebuttals.get("insurer")), notes) if t)
    if decide_fn:
        answer = decide_fn(cf["case_input"])
    else:
        kw = {k: v for k, v in (("chat_fn", chat_fn), ("search_fn", search_fn)) if v}
        answer = single_agent.run(cf["case_input"], briefing=briefing, known_chunks=_known(cf), tier=JUDGE_TIER, **kw)
    rounds = cf.get("decide_rounds", 0) + 1
    return {"assessment": answer, "decide_rounds": rounds,
            "cost_usd": cf.get("cost_usd", 0.0) + (answer.get("cost_usd") or 0.0),
            "problems": None,   # cleared: a new decision has to be verified again
            "log": entry("judge", f"decision: {answer.get('decision')}", round=rounds,
                         grounds=[g.get("ground") for g in answer.get("grounds", [])])}


def verify(cf: CaseFile, chat_fn=None) -> dict:
    """Code checks (vocabulary, quotes found word for word, decision matches grounds), then the
    verifier agent: does each quote prove its point, and does the decision ignore a record?"""
    code_problems = single_agent.validate(cf["assessment"], cf["case_input"])
    out = verifier.run(cf["assessment"], cf["case_text"], _known(cf), **({"chat_fn": chat_fn} if chat_fn else {}))
    problems = code_problems + out["problems"]
    weak = [f"{c['item']} {c['name']}: {c['verdict']}" for c in out["checks"] if c["verdict"] != "supports"]
    return {"problems": problems, "verification": out,
            "cost_usd": cf.get("cost_usd", 0.0) + out["cost_usd"],
            "log": entry("verify", "passed" if not problems else f"{len(problems)} problem(s)",
                         round=cf.get("decide_rounds"), code_problems=code_problems,
                         not_fully_supported=weak, ignored_records=out["ignored_records"])}


# ---------- graph ----------
def _traced(name: str, fn, as_type: str = "agent"):
    """Wrap a node so each run of it shows as one step in Langfuse, with what it added to the case file."""
    def node(cf: CaseFile) -> dict:
        with span(name, as_type=as_type, input={"next_step": cf.get("next_step")}) as s:
            out = fn(cf)
            shown = {k: v for k, v in out.items() if k != "case_text"}
            if "policy_findings" in shown:   # leave the raw search results out of the trace
                shown["policy_findings"] = {k: v for k, v in shown["policy_findings"].items() if k != "seen"}
            s.update(output=shown if content_on() else outline(shown))
            return out
    return node


def build(decide_fn=None, chat_fn=None, search_fn=None):
    """chat_fn / search_fn / decide_fn replace the real model and search (used by tests)."""
    g = StateGraph(CaseFile)
    g.add_node("intake", _traced("intake", intake, "tool"))
    g.add_node("case_manager", _traced("case_manager", case_manager, "chain"))
    g.add_node("policy_research", _traced("policy_research", lambda cf: policy_research(cf, chat_fn, search_fn)))
    g.add_node("medical_evidence", _traced("medical_evidence", lambda cf: medical_review(cf, chat_fn)))
    g.add_node("patient_advocate", _traced("patient_advocate", advocate("patient", chat_fn)))
    g.add_node("insurer_counsel", _traced("insurer_counsel", advocate("insurer", chat_fn)))
    g.add_node("rebuttal", _traced("rebuttal", lambda cf: rebuttal(cf, chat_fn)))
    g.add_node("judge", _traced("judge", lambda cf: decide(cf, decide_fn, chat_fn, search_fn)))
    g.add_node("verify", _traced("verify", lambda cf: verify(cf, chat_fn), "evaluator"))
    g.set_entry_point("intake")
    g.add_edge("intake", "case_manager")
    g.add_conditional_edges("case_manager", lambda cf: cf["next_step"],
                            {"policy_research": "policy_research", "medical_evidence": "medical_evidence",
                             "patient_advocate": "patient_advocate", "insurer_counsel": "insurer_counsel",
                             "rebuttal": "rebuttal", "judge": "judge",
                             "verify": "verify", "done": END})
    for n in ("policy_research", "medical_evidence", "patient_advocate", "insurer_counsel", "rebuttal",
              "judge", "verify"):
        g.add_edge(n, "case_manager")
    return g.compile()


_GRAPH = None


def _graph(decide_fn=None, chat_fn=None, search_fn=None):
    global _GRAPH
    if decide_fn or chat_fn or search_fn:
        return build(decide_fn, chat_fn, search_fn)
    _GRAPH = _GRAPH or build()
    return _GRAPH


def _answer(cf: dict) -> dict:
    """The final case file -> the single agent's answer shape plus the team's log."""
    answer = dict(cf.get("assessment") or {"decision": None, "grounds": [], "rules": []})
    medical = cf.get("medical_findings") or {}
    problems = list(cf.get("problems") or [])
    if not any("Doctor advised admission: yes" in p for p in problems):    # the verifier may already say it
        problems += single_agent.unanswered_records(answer, (cf.get("case_input") or {}).get("facts") or {})
    answer.update(cost_usd=round(cf.get("cost_usd", 0.0), 5), team_log=cf.get("log", []),
                  verification=cf.get("verification"), judge_rounds=cf.get("decide_rounds"),
                  evidence={"medical": {k: medical.get(k) for k in ("findings", "missing")},
                            "policy": (cf.get("policy_findings") or {}).get("passages", [])},
                  debate={"patient": cf.get("patient_case"), "insurer": cf.get("insurer_case"),
                          "rebuttals": cf.get("rebuttals")},
                  unresolved_problems=problems)
    return answer


def run(case_input: dict, decide_fn=None, chat_fn=None, search_fn=None) -> dict:
    """Run the team on one case. Returns the single agent's answer shape plus the team's log."""
    return run_streaming(case_input, None, decide_fn, chat_fn, search_fn)


def _chunk_ids(value) -> set[str]:
    """Every chunk_id anywhere inside a saved answer's evidence or debate."""
    if isinstance(value, dict):
        found = {value["chunk_id"]} if isinstance(value.get("chunk_id"), str) else set()
        return found.union(*(_chunk_ids(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(_chunk_ids(v) for v in value))
    return set()


def from_saved(case_input: dict, saved: dict) -> CaseFile:
    """A case file with the research and debate of an earlier team answer (run()'s output), ready for the
    judge. The passages the researcher searched are not saved; the ones the team cited are reloaded."""
    evidence, argued = saved.get("evidence") or {}, saved.get("debate") or {}
    if not evidence or not argued.get("patient") or not argued.get("insurer"):
        raise ValueError("This answer has no saved research and debate (not a team answer?).")
    cf = new_case_file(case_input.get("id", "case"), case_input)
    cf.update(policy_findings={"passages": evidence.get("policy") or [],
                               "seen": load_chunks(sorted(_chunk_ids([evidence, argued])))},
              medical_findings={"findings": (evidence.get("medical") or {}).get("findings") or [],
                                "missing": (evidence.get("medical") or {}).get("missing") or []},
              patient_case=argued["patient"], insurer_case=argued["insurer"],
              rebuttals=argued.get("rebuttals") or {})
    return cf


def rejudge(case_input: dict, saved: dict, chat_fn=None, search_fn=None) -> dict:
    """Only the judge and the verifier again, on the research and debate saved in an earlier team answer:
    compares judges (models, prompts) on exactly the same inputs, at a fraction of a full run's calls.
    cost_usd is the judge's and verifier's only."""
    return run_streaming(case_input, None, None, chat_fn, search_fn, start=from_saved(case_input, saved))


def run_streaming(case_input: dict, on_step=None, decide_fn=None, chat_fn=None, search_fn=None,
                  start: CaseFile | None = None) -> dict:
    """Like run, but calls on_step(log_entry) for every step as soon as an agent finishes it
    (the API writes these to the store so the UI can show them live). start: a case file to begin from.
    Every model call of every agent counts towards one cap, MAX_COST_PER_CASE_USD (BudgetExceeded stops the case)."""
    graph = _graph(decide_fn, chat_fn, search_fn)
    case_id = case_input.get("id", "case")
    with case_budget(), known_names(case_input.get("patient_name")), case_trace(case_id, system="team") as root:
        cf = {}
        for mode, chunk in graph.stream(start or new_case_file(case_id, case_input), {"recursion_limit": 30},
                                        stream_mode=["updates", "values"]):
            if mode == "values":
                cf = chunk
            elif on_step:
                for update in chunk.values():
                    for step in (update or {}).get("log") or []:
                        on_step(step)
        answer = _answer(cf)
        answer["trace_url"] = current_trace_url()
        problems = answer["unresolved_problems"]
        root.update(output={"decision": answer.get("decision"),
                            "problems": problems if content_on() else len(problems or [])})
    flush()
    return answer
