from typing import TypedDict


# Shared state passed between all agents. Each agent reads it and returns only the fields it updates.
class State(TypedDict):
    question: str        # original research question from the user
    plan: list[str]      # sub-questions produced by the planner
    sources: list[dict]  # sources found by search: {"title", "url", "snippet"}
    verdict: str         # verifier decision: "ok" or "retry"
    feedback: str        # verifier note telling search what was missing
    retry_count: int     # how many times we looped back to search
    final_report: str    # report written by the synthesizer
