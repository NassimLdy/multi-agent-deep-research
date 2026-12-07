# Run 2 of the evaluation: same 5 questions and same graph as evaluate.py, but everything is saved
# (state, source snippets, stdout, LLM calls, per-step details, quotes) in evaluation/run2/.
# Agents are NOT modified: we only wrap their ask() function with a recorder that forwards every call unchanged.
# Never overwrites: every file is opened in "x" mode, so the script stops if a file already exists.
# Run from the project dir with the venv active:  nohup python -u evaluate_run2.py > evaluation/run2/stdout.log 2>&1 &

import contextlib
import csv
import io
import json
import os
import re
import sys
import time

import llm
import agents.search as search_mod
from agents.planner import planner
from agents.verifier import verifier
from agents.synthesizer import synthesizer
from agents.search import search
from graph import build_graph, MAX_RETRIES
from evaluate import QUESTIONS, BASELINE_SYSTEM, count_facts, count_references, cited_numbers

RUN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation", "run2")
RAW_DIR = os.path.join(RUN_DIR, "raw")
REPORT_DIR = os.path.join(RUN_DIR, "reports")
COLUMNS = ["question", "system", "time_s", "retries", "facts", "sources"]

TRACE = []  # every LLM call of the current run: agent, prompt, response, seconds, error


# Create a new file (never overwrite) and write text to it.
def write_new(path: str, text: str):
    with open(path, "x") as f:
        f.write(text)


# Same as ask(), but records the call in TRACE. Arguments, result and exceptions are passed through unchanged.
def make_traced(label: str):
    def traced(*args, **kwargs):
        rec = {"agent": label, "prompt": args[0] if args else kwargs.get("prompt"),
               "options": {k: v for k, v in kwargs.items() if k != "prompt"}}
        start = time.time()
        try:
            rec["response"] = llm.ask(*args, **kwargs)
            return rec["response"]
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"
            raise
        finally:
            rec["seconds"] = round(time.time() - start, 1)
            TRACE.append(rec)
    return traced


# Plug the recorder into each agent's ask function (their code and return values stay the same).
def install_tracing():
    for fn in (planner, verifier, synthesizer):
        assert fn.__defaults__ == (llm.ask,), f"unexpected signature for {fn.__name__}"
        fn.__defaults__ = (make_traced(fn.__name__),)
    search_mod.ask = make_traced("search")


# Write to the terminal/log and to a buffer at the same time.
class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            st.write(s)

    def flush(self):
        for st in self.streams:
            st.flush()


# Multi-agent: the same graph as main.py, run with stream() so we see every step.
def run_multi_agent(question: str) -> dict:
    state = {"question": question, "plan": [], "sources": [], "verdict": "", "feedback": "",
             "retry_count": 0, "final_report": ""}
    steps, seen_urls = [], set()
    start = last = time.time()
    config = {"recursion_limit": 6 + 3 * (MAX_RETRIES + 1)}
    for update in build_graph().stream(dict(state), config=config, stream_mode="updates"):
        for node, out in update.items():
            state.update(out or {})
            now = time.time()
            step = {"node": node, "seconds": round(now - last, 1), "retry_count": state["retry_count"],
                    "verdict": state["verdict"], "feedback": state["feedback"], "n_sources": len(state["sources"])}
            if node == "planner":
                step["plan"] = state["plan"]
            if node == "search":  # which sources are new compared with the previous search step
                urls = [s["url"] for s in state["sources"]]
                step["new_urls"] = [u for u in urls if u not in seen_urls]
                seen_urls = set(urls)
            steps.append(step)
            last = now
    report = state["final_report"]
    return {"time_s": round(time.time() - start, 1), "retries": state["retry_count"],
            "facts": count_facts(report), "sources": count_references(report),
            "report": report, "state": state, "steps": steps}


# Baseline: one search, then ONE Llama call (same prompt as evaluate.py).
def run_baseline(question: str) -> dict:
    traced = make_traced("baseline")
    start = time.time()
    sources = search({"question": question, "plan": [question], "sources": [],
                      "feedback": "", "retry_count": 0})["sources"]
    listing = "\n".join(f"[{i}] {s['title']}\n{s['snippet']}" for i, s in enumerate(sources, 1))
    prompt = (f"Question: {question}\n\nSearch results:\n{listing}\n\n"
              "Write a short research report answering the question using only these results. "
              "Cite the result numbers in square brackets, e.g. [2].")
    body = traced(prompt, system=BASELINE_SYSTEM, timeout=300)
    cited = cited_numbers(body, len(sources))
    refs = [f"[{n}] {sources[n - 1]['title']} - {sources[n - 1]['url']}" for n in cited]
    report = body.strip() + "\n\n## References\n" + ("\n".join(refs) if refs else "No sources were cited.")
    return {"time_s": round(time.time() - start, 1), "retries": "", "facts": "", "sources": len(cited),
            "report": report, "state": {"question": question, "sources": sources, "body": body}}


# Lowercase text with only letters/digits, to compare statements.
def norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


# The verified quote of each fact in a multi-agent report, in a SEPARATE record (agents don't return quotes).
# A fact "- statement [n]" in the report is matched to the claim Llama gave in the synthesizer calls
# (same statement text), which carries the quote. If no claim matches, quote is None: nothing is invented.
def facts_with_quotes(report: str, sources: list[dict], trace: list[dict]) -> list[dict]:
    refs_part = report.split("## References", 1)[-1]
    ref_url = {int(n): u for n, u in re.findall(r"^\[(\d+)\] .* - (\S+)\s*$", refs_part, flags=re.M)}
    by_url = {s["url"]: s for s in sources}

    claims = {}  # normalised statement -> claim given by Llama
    for rec in trace:
        if rec["agent"] != "synthesizer" or "response" not in rec:
            continue
        try:
            items = json.loads(rec["response"]).get("claims") or []
        except (ValueError, AttributeError):
            continue
        for item in items:
            if isinstance(item, dict) and item.get("statement"):
                claims.setdefault(norm(re.sub(r"\[\d+\]", "", str(item["statement"]))), item)

    facts, heading = [], ""
    for line in report.split("## References")[0].splitlines():
        if line.startswith("### "):
            heading = line[4:].strip()
        m = re.match(r"^- (.*) \[(\d+)\]\s*$", line)
        if not m:
            continue
        statement, n = m.group(1).strip(), int(m.group(2))
        url = ref_url.get(n)
        claim = claims.get(norm(statement))
        facts.append({"sub_question": heading, "statement": statement, "cited_n": n, "cited_url": url,
                      "snippet": by_url.get(url, {}).get("snippet"),
                      "quote": claim.get("quote") if claim else None,
                      "llm_claimed_source": claim.get("source") if claim else None})
    return facts


# Planner problems of one run, read from the LLM calls and the stdout log.
def planner_failures(trace: list[dict], log: str) -> dict:
    return {"planner_calls": sum(1 for r in trace if r["agent"] == "planner"),
            "invalid_attempts": re.findall(r"\[planner\] Attempt \d+ failed: (.*)", log),
            "fallback_used": "[orchestrator] planner FAILED" in log or "[orchestrator] empty plan" in log}


def main():
    os.makedirs(RAW_DIR, exist_ok=True)  # the folder may already hold stdout.log from the shell redirect
    os.makedirs(REPORT_DIR, exist_ok=True)
    install_tracing()
    csv_file = open(os.path.join(RUN_DIR, "results.csv"), "x", newline="")
    writer = csv.DictWriter(csv_file, fieldnames=COLUMNS)
    writer.writeheader()
    facts_file = open(os.path.join(RUN_DIR, "facts_quotes.jsonl"), "x")
    planner_file = open(os.path.join(RUN_DIR, "planner_failures.jsonl"), "x")

    for i, question in enumerate(QUESTIONS, 1):
        for system, run in (("multi-agent", run_multi_agent), ("baseline", run_baseline)):
            print(f"\n===== Q{i} / {system} ===== {time.strftime('%H:%M:%S')}\n{question}", flush=True)
            TRACE.clear()
            buf = io.StringIO()
            out = None
            try:
                with contextlib.redirect_stdout(Tee(sys.stdout, buf)):
                    out = run(question)
            except Exception as e:
                print(f"[evaluate_run2] Q{i} {system} crashed: {type(e).__name__}: {e}", flush=True)
            prefix = f"q{i}_{system}"
            write_new(os.path.join(RAW_DIR, f"{prefix}_stdout.log"), buf.getvalue())
            write_new(os.path.join(RAW_DIR, f"{prefix}_llm_trace.json"), json.dumps(TRACE, indent=1))
            if out is None:
                writer.writerow({"question": f"Q{i}", "system": system, **{c: "error" for c in COLUMNS[2:]}})
            else:
                write_new(os.path.join(REPORT_DIR, f"{prefix}.md"), out["report"])
                write_new(os.path.join(RAW_DIR, f"{prefix}_state.json"), json.dumps(out["state"], indent=1))
                if system == "multi-agent":
                    write_new(os.path.join(RAW_DIR, f"{prefix}_steps.json"), json.dumps(out["steps"], indent=1))
                    facts = facts_with_quotes(out["report"], out["state"]["sources"], TRACE)
                    facts_file.write(json.dumps({"question": f"Q{i}", "facts": facts}) + "\n")
                    planner_file.write(json.dumps({"question": f"Q{i}", **planner_failures(TRACE, buf.getvalue())}) + "\n")
                writer.writerow({"question": f"Q{i}", "system": system,
                                 **{c: out[c] for c in COLUMNS[2:]}})
            for f in (csv_file, facts_file, planner_file):
                f.flush()

    write_new(os.path.join(RUN_DIR, "DONE"), time.strftime("%F %T"))
    print("\n[evaluate_run2] finished", flush=True)


if __name__ == "__main__":
    main()
