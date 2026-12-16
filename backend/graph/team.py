"""The agent team as a LangGraph graph.

    intake -> case_manager -> (research | debate | decide | verify) -> case_manager -> ... -> END

The case manager is the only node that chooses where to go next; every specialist returns to it.
Built so far (Day 11): intake, case manager, decide (the single agent as a stand-in) and verify (code
checks). research and debate are placeholders that pass the case through; Days 12-13 fill them in.

    from backend.graph.team import run
    result = run({"id": "HNR-001", ...})   # same input and output shape as single_agent.run
"""
from langgraph.graph import END, StateGraph

from backend.agents import single_agent
from backend.core.tracing import case_trace, flush, span
from backend.graph.state import CaseFile, entry, new_case_file
from backend.rules.stay import stay_facts

# How many times a decision may be made. 1 for now: the stand-in decider (the single agent) already
# fixes its own validation problems, and re-running it without the verifier's notes would just repeat
# the same answer at double the cost. Day 14 raises this once the decider is given the verifier's notes.
MAX_DECIDE_ROUNDS = 1


# ---------- nodes: each reads the case file and returns only the fields it changes ----------
def intake(cf: CaseFile) -> dict:
    """Code, no model: turn the input into the text agents quote from, and work out the stay."""
    f = cf["case_input"].get("facts", {})
    stay = stay_facts(f.get("admission"), f.get("discharge"), f.get("hours_in_hospital"))
    return {"case_text": single_agent.render_case(cf["case_input"]), "stay": stay,
            "log": entry("intake", "prepared case text", stay=stay["text"])}


def case_manager(cf: CaseFile) -> dict:
    """Decides who works next, from what is (and is not yet) in the case file."""
    if "evidence" not in cf:
        step, why = "research", "no evidence gathered yet"
    elif "arguments" not in cf:
        step, why = "debate", "evidence ready, both sides not argued yet"
    elif "assessment" not in cf:
        step, why = "decide", "arguments ready, no decision yet"
    elif cf.get("problems") is None:
        step, why = "verify", "decision made, not checked yet"
    elif cf["problems"] and cf.get("decide_rounds", 0) < MAX_DECIDE_ROUNDS:
        step, why = "decide", f"verifier found {len(cf['problems'])} problem(s); sending back"
    else:
        step, why = "done", "verified" if not cf["problems"] else "problems remain, no rounds left"
    return {"next_step": step, "log": entry("case_manager", f"-> {step}", why=why)}


def research(cf: CaseFile) -> dict:
    """Day 12: policy researcher + medical evidence agent. Placeholder for now."""
    return {"evidence": {"status": "not built yet"}, "log": entry("research", "skipped (Day 12)")}


def debate(cf: CaseFile) -> dict:
    """Day 13: patient's advocate vs insurer's side. Placeholder for now."""
    return {"arguments": {"status": "not built yet"}, "log": entry("debate", "skipped (Day 13)")}


def decide(cf: CaseFile, decide_fn=None) -> dict:
    """Makes the decision. For now the single agent does it; later it will judge the debate."""
    decide_fn = decide_fn or single_agent.run
    answer = decide_fn(cf["case_input"])
    rounds = cf.get("decide_rounds", 0) + 1
    return {"assessment": answer, "decide_rounds": rounds,
            "cost_usd": cf.get("cost_usd", 0.0) + (answer.get("cost_usd") or 0.0),
            "problems": None,   # cleared: a new decision has to be verified again
            "log": entry("decide", f"decision: {answer.get('decision')}", round=rounds,
                         grounds=[g.get("ground") for g in answer.get("grounds", [])])}


def verify(cf: CaseFile) -> dict:
    """Code checks for now (vocabulary, citations found word for word, decision matches grounds).
    Day 14 adds a model check that each quote actually supports its claim."""
    problems = single_agent.validate(cf["assessment"], cf["case_input"])
    return {"problems": problems,
            "log": entry("verify", "passed" if not problems else f"{len(problems)} problem(s)",
                         problems=problems)}


# ---------- graph ----------
def _traced(name: str, fn, as_type: str = "agent"):
    """Wrap a node so each run of it shows as one step in Langfuse, with what it added to the case file."""
    def node(cf: CaseFile) -> dict:
        with span(name, as_type=as_type, input={"next_step": cf.get("next_step")}) as s:
            out = fn(cf)
            s.update(output={k: v for k, v in out.items() if k not in ("case_text",)})
            return out
    return node


def build(decide_fn=None):
    g = StateGraph(CaseFile)
    g.add_node("intake", _traced("intake", intake, "tool"))
    g.add_node("case_manager", _traced("case_manager", case_manager, "chain"))
    g.add_node("research", _traced("research", research))
    g.add_node("debate", _traced("debate", debate))
    g.add_node("decide", _traced("decide", lambda cf: decide(cf, decide_fn)))
    g.add_node("verify", _traced("verify", verify, "evaluator"))
    g.set_entry_point("intake")
    g.add_edge("intake", "case_manager")
    g.add_conditional_edges("case_manager", lambda cf: cf["next_step"],
                            {"research": "research", "debate": "debate", "decide": "decide",
                             "verify": "verify", "done": END})
    for n in ("research", "debate", "decide", "verify"):
        g.add_edge(n, "case_manager")
    return g.compile()


_GRAPH = None


def run(case_input: dict, decide_fn=None) -> dict:
    """Run the team on one case. Returns the single agent's answer shape plus the team's log."""
    global _GRAPH
    graph = build(decide_fn) if decide_fn else (_GRAPH := _GRAPH or build())
    case_id = case_input.get("id", "case")
    with case_trace(case_id, system="team") as root:
        cf = graph.invoke(new_case_file(case_id, case_input), {"recursion_limit": 30})
        answer = dict(cf.get("assessment") or {"decision": None, "grounds": [], "rules": []})
        answer.update(cost_usd=round(cf.get("cost_usd", 0.0), 5), team_log=cf.get("log", []),
                      unresolved_problems=cf.get("problems") or [])
        root.update(output={"decision": answer.get("decision"), "problems": answer["unresolved_problems"]})
    flush()
    return answer
