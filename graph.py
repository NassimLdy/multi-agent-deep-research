import time

from langgraph.graph import StateGraph, START, END

from state import State
from agents.planner import planner
from agents.search import search
from agents.verifier import verifier
from agents.synthesizer import synthesizer

MAX_RETRIES = 3


# Fallback used when the planner crashes: one sub-question = the question itself.
def planner_fallback(state: State) -> dict:
    return {"plan": [state["question"]]}


# Fallback used when search crashes: keep whatever sources we already have.
def search_fallback(state: State) -> dict:
    return {"sources": state["sources"]}


# Fallback used when the verifier crashes: accept the sources as they are.
def verifier_fallback(state: State) -> dict:
    return {"verdict": "ok", "feedback": ""}


# Fallback used when the synthesizer crashes: a basic report listing the raw sources.
def synthesizer_fallback(state: State) -> dict:
    lines = [f"Report: {state['question']}", "", "Sources (raw, no synthesis):"]
    lines += [f"- {s.get('title', '?')} ({s.get('url', '?')})" for s in state["sources"]]
    return {"final_report": "\n".join(lines)}


# Wrap an agent: time it, and if it raises, print the error and use the fallback instead of crashing.
def guard(name: str, agent, fallback):
    def node(state: State) -> dict:
        start = time.time()
        try:
            out = agent(state)
        except Exception as e:
            print(f"[orchestrator] {name} FAILED ({type(e).__name__}: {e}), using fallback")
            out = fallback(state)
        print(f"[orchestrator] {name} finished in {time.time() - start:.1f}s")
        return out
    return node


guarded_planner = guard("planner", planner, planner_fallback)
guarded_search = guard("search", search, search_fallback)
guarded_verifier = guard("verifier", verifier, verifier_fallback)
guarded_synthesizer = guard("synthesizer", synthesizer, synthesizer_fallback)


# Planner node: if the plan comes back empty, fall back to the question itself.
def planner_node(state: State) -> dict:
    out = guarded_planner(state)
    if not out.get("plan"):
        print("[orchestrator] empty plan, using the question as the only sub-question")
        out = {**out, "plan": [state["question"]]}
    return out


# Verifier node: the orchestrator (not the verifier) owns the verdict rules and retry_count.
def verifier_node(state: State) -> dict:
    out = guarded_verifier(state)
    verdict = out.get("verdict")
    retries = state["retry_count"]
    if verdict not in ("ok", "retry"):
        verdict = "ok"  # unknown verdict: accept
    elif verdict == "retry" and retries >= MAX_RETRIES:
        print(f"[orchestrator] max retries ({MAX_RETRIES}) reached, forcing verdict 'ok'")
        verdict = "ok"
    elif verdict == "retry":
        retries += 1
    return {"verdict": verdict, "feedback": out.get("feedback", ""), "retry_count": retries}


# Decide where to go after the verifier: back to search on "retry", else on to the synthesizer.
def route_after_verifier(state: State) -> str:
    if state["verdict"] == "retry":
        print(f"[orchestrator] retry {state['retry_count']}/{MAX_RETRIES}: {state['feedback']}")
        return "search"
    return "synthesizer"


# Build the graph: planner -> search -> verifier -> (search | synthesizer) -> END.
def build_graph():
    g = StateGraph(State)
    g.add_node("planner", planner_node)
    g.add_node("search", guarded_search)
    g.add_node("verifier", verifier_node)
    g.add_node("synthesizer", guarded_synthesizer)
    g.add_edge(START, "planner")
    g.add_edge("planner", "search")
    g.add_edge("search", "verifier")
    g.add_conditional_edges("verifier", route_after_verifier, ["search", "synthesizer"])
    g.add_edge("synthesizer", END)
    return g.compile()
