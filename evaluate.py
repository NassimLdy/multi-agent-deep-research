# Compare the multi-agent system with a single-agent baseline on 5 fixed questions.
# Run from /fred/oz522/projects/se-3 with the venv active:  python evaluate.py
# Output: evaluation/results.csv and one report per run in evaluation/reports/.

import csv
import os
import re
import time

from graph import build_graph, MAX_RETRIES
from agents.search import search
from llm import ask

QUESTIONS = [
    "What are the main differences between static and dynamic orchestration in multi-agent LLM systems?",
    "What are the main differences between static-centralised, dynamic-centralised and dynamic-decentralised "
    "coordination in multi-agent LLM systems?",
    "How do multi-agent systems reduce hallucinations in LLM-based research?",
    "What are the main limits of small open LLMs (around 8B parameters) in agentic workflows?",
    "How is memory used in multi-agent LLM systems?",
]

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation")
REPORT_DIR = os.path.join(OUT_DIR, "reports")
COLUMNS = ["question", "system", "time_s", "retries", "facts", "sources"]

BASELINE_SYSTEM = "You are a research assistant. Use only the search results you are given."


# Multi-agent: the same graph as main.py.
def run_multi_agent(question: str) -> dict:
    state = {"question": question, "plan": [], "sources": [], "verdict": "", "feedback": "",
             "retry_count": 0, "final_report": ""}
    start = time.time()
    result = build_graph().invoke(state, config={"recursion_limit": 6 + 3 * (MAX_RETRIES + 1)})
    report = result["final_report"]
    return {"time_s": round(time.time() - start, 1), "retries": result["retry_count"],
            "facts": count_facts(report), "sources": count_references(report), "report": report}


# Baseline: one search with the question, then ONE Llama call (no planner, no verifier, no retry).
def run_baseline(question: str) -> dict:
    start = time.time()
    sources = search({"question": question, "plan": [question], "sources": [],
                      "feedback": "", "retry_count": 0})["sources"]
    listing = "\n".join(f"[{i}] {s['title']}\n{s['snippet']}" for i, s in enumerate(sources, 1))
    prompt = (f"Question: {question}\n\nSearch results:\n{listing}\n\n"
              "Write a short research report answering the question using only these results. "
              "Cite the result numbers in square brackets, e.g. [2].")
    body = ask(prompt, system=BASELINE_SYSTEM, timeout=300)
    cited = cited_numbers(body, len(sources))
    refs = [f"[{n}] {sources[n - 1]['title']} - {sources[n - 1]['url']}" for n in cited]
    report = body.strip() + "\n\n## References\n" + ("\n".join(refs) if refs else "No sources were cited.")
    return {"time_s": round(time.time() - start, 1), "retries": "", "facts": "",
            "sources": len(cited), "report": report}


# Checked facts in a multi-agent report: bullet lines ending with a citation, e.g. "- fact [2]".
def count_facts(report: str) -> int:
    return len(re.findall(r"^- .*\[\d+\]\s*$", report, flags=re.M))


# Cited sources in a multi-agent report: "[n] ..." lines under "## References".
def count_references(report: str) -> int:
    refs = report.split("## References", 1)[-1]
    return len(re.findall(r"^\[\d+\] ", refs, flags=re.M))


# Distinct valid citation numbers [n] used in a text, in order of first use.
def cited_numbers(text: str, source_count: int) -> list[int]:
    seen = []
    for n in map(int, re.findall(r"\[(\d+)\]", text)):
        if 1 <= n <= source_count and n not in seen:
            seen.append(n)
    return seen


# Average of the numeric values in a column, ignoring errors and blanks.
def average(rows: list[dict], system: str, column: str) -> str:
    values = [r[column] for r in rows if r["system"] == system and isinstance(r[column], (int, float))]
    return f"{sum(values) / len(values):.1f}" if values else "-"


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    rows = []
    # One question at a time, one system at a time (Ollama handles one request at a time).
    for i, question in enumerate(QUESTIONS, 1):
        for system, run in (("multi-agent", run_multi_agent), ("baseline", run_baseline)):
            print(f"\n===== Q{i} / {system} =====\n{question}")
            try:
                out = run(question)
                with open(os.path.join(REPORT_DIR, f"q{i}_{system}.md"), "w") as f:
                    f.write(out.pop("report"))
            except Exception as e:
                print(f"[evaluate] Q{i} {system} crashed: {type(e).__name__}: {e}")
                out = {c: "error" for c in COLUMNS[2:]}
            rows.append({"question": f"Q{i}", "system": system, **out})

    with open(os.path.join(OUT_DIR, "results.csv"), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    # Short comparison table, then the averages
    print(f"\n{'Q':<4}{'system':<13}{'time_s':>8}{'retries':>9}{'facts':>7}{'sources':>9}")
    for r in rows:
        print(f"{r['question']:<4}{r['system']:<13}{r['time_s']!s:>8}{r['retries']!s:>9}"
              f"{r['facts']!s:>7}{r['sources']!s:>9}")
    print()
    for system in ("multi-agent", "baseline"):
        print(f"{system:<13} avg time: {average(rows, system, 'time_s')}s | "
              f"avg sources: {average(rows, system, 'sources')}")
    print(f"\nSaved: {OUT_DIR}/results.csv and {REPORT_DIR}/")


if __name__ == "__main__":
    main()
