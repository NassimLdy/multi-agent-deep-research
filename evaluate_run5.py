# Run 5: 10 NEW deep-research questions, multi-agent system AND single-agent baseline, real DuckDuckGo search.
# Based on evaluate_run2.py (it does the runs and all the saving), then runs evaluation_metrics.py and
# retry_report.py on the new folder and writes summary.md. DONE is written last, after everything else.
# No agent code is touched. Output folder: evaluation/run5/ (never overwrites: files are created with "x").
# Run:  mkdir evaluation/run5 && nohup python -u evaluate_run5.py > evaluation/run5/stdout.log 2>&1 &

import csv
import json
import os
import subprocess
import sys
import time

import evaluate_run2 as r2
from retry_report import retries_of

PROJECT = os.path.dirname(os.path.abspath(__file__))
RUN_DIR = os.path.join(PROJECT, "evaluation", "run5")

# Not used in runs 1 to 4. Q1..Q10 below are the labels used in all run 5 files.
QUESTIONS = [
    "What are the main differences between retrieval-augmented generation and fine-tuning for adding domain "
    "knowledge to LLMs?",
    "What are the main benefits and risks of intermittent fasting for weight loss?",
    "How does the Model Context Protocol (MCP) work and what problems does it solve for LLM tool use?",
    "What are the main causes of the decline of bee populations and what mitigation strategies exist?",
    "How do solid-state batteries differ from lithium-ion batteries, and what challenges delay their "
    "commercialisation?",
    "What are the main approaches to defending LLM agents against prompt injection?",
    "What is the evidence on the effect of remote work on employee productivity?",
    "How does CRISPR-Cas9 gene editing work and what are its main ethical concerns?",
    "What are the main differences between the Transformer and state-space models such as Mamba for sequence "
    "modelling?",
    "What are the main strategies used to reduce the energy consumption of training large language models?",
]

# Point evaluate_run2 at the new questions and the new folder.
r2.QUESTIONS = QUESTIONS
r2.RUN_DIR = RUN_DIR
r2.RAW_DIR = os.path.join(RUN_DIR, "raw")
r2.REPORT_DIR = os.path.join(RUN_DIR, "reports")

# r2.main() writes DONE when its runs end. We want DONE only after metrics and summary, so skip that one write.
_write_new = r2.write_new
r2.write_new = lambda path, text: None if os.path.basename(path) == "DONE" else _write_new(path, text)


# Run a helper script of the project on the run folder; returns an error text or None.
def run_script(script: str):
    print(f"\n[evaluate_run5] running {script}", flush=True)
    done = subprocess.run([sys.executable, "-u", os.path.join(PROJECT, script), RUN_DIR], cwd=PROJECT)
    return None if done.returncode == 0 else f"{script} exited with code {done.returncode}"


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fmt(v, digits=2):
    v = num(v) if isinstance(v, str) else v
    return "-" if v is None else (f"{v:.{digits}f}" if isinstance(v, float) and v != int(v) else str(int(v)))


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


# Judge rate over ALL judged units of a system (not an average of per-question rates).
def pooled_judge(rows: list):
    judged = sum(num(r["judge_n"]) or 0 for r in rows)
    supported = sum((num(r["judge_acc"]) or 0) * (num(r["judge_n"]) or 0) for r in rows)
    return (supported / judged, int(round(supported)), int(judged)) if judged else (None, 0, 0)


# summary.md: data only (tables and counts). Interpretation is left to the report.
def write_summary(problems: list):
    metrics_path = os.path.join(RUN_DIR, "metrics.csv")
    rows = list(csv.DictReader(open(metrics_path))) if os.path.exists(metrics_path) else []
    ma = {r["question"]: r for r in rows if r["system"] == "multi-agent"}
    bl = {r["question"]: r for r in rows if r["system"] == "baseline"}
    labels = [f"Q{i}" for i in range(1, len(QUESTIONS) + 1)]

    lines = ["# Run 5 summary: 10 new questions, real DuckDuckGo search", "",
             "Data only: tables and counts computed from the saved files. Same metrics and definitions as run 2.", ""]
    lines += ["## Questions", ""] + [f"- Q{i}: {q}" for i, q in enumerate(QUESTIONS, 1)] + [""]

    cols = ["time_s", "retries", "facts", "sources", "cite_exact", "cite_any", "judge_acc", "coverage"]
    lines += ["## Multi-agent", "", "| Q | time (s) | retries | facts | sources | citation exact | citation exact+fuzzy "
              "| judge supported | judge n | coverage |", "|---|---|---|---|---|---|---|---|---|---|"]
    for q in labels:
        r = ma.get(q)
        lines.append(f"| {q} | " + (" | ".join([fmt(r[c]) for c in cols[:7]] + [fmt(r["judge_n"]), fmt(r["coverage"])])
                                     if r else "no result | - | - | - | - | - | - | - | -") + " |")
    mrows = list(ma.values())
    lines.append("| **avg** | " + " | ".join(fmt(mean([num(r[c]) for r in mrows])) for c in cols[:7]) +
                 f" | {fmt(mean([num(r['judge_n']) for r in mrows]))} | {fmt(mean([num(r['coverage']) for r in mrows]))} |")
    rate, sup, judged = pooled_judge(mrows)
    lines += ["", f"Pooled judge rate (all judged facts): {fmt(rate)} ({sup} supported of {judged}).", ""]

    lines += ["## Baseline", "", "| Q | time (s) | sources | judge supported | judge n | uncited sentences |",
              "|---|---|---|---|---|---|"]
    for q in labels:
        r = bl.get(q)
        lines.append(f"| {q} | " + (" | ".join([fmt(r["time_s"]), fmt(r["sources"]), fmt(r["judge_acc"]),
                                                  fmt(r["judge_n"]), fmt(r["uncited_sentences"])])
                                     if r else "no result | - | - | - | -") + " |")
    brows = list(bl.values())
    lines.append("| **avg** | " + " | ".join(fmt(mean([num(r[c]) for r in brows])) for c in
                                             ["time_s", "sources", "judge_acc", "judge_n", "uncited_sentences"]) + " |")
    rate, sup, judged = pooled_judge(brows)
    lines += ["", f"Pooled judge rate (all judged cited sentences): {fmt(rate)} ({sup} supported of {judged}).", ""]

    # Retries, from the saved steps of each multi-agent run
    lines += ["## Retries (multi-agent, real search)", ""]
    all_retries = []
    for i, label in enumerate(labels, 1):
        path = os.path.join(RUN_DIR, "raw", f"q{i}_multi-agent_steps.json")
        if not os.path.exists(path):
            continue
        for k, r in enumerate(retries_of(json.load(open(path))), 1):
            all_retries.append((label, k, r))
    if all_retries:
        lines += [f"{len({a for a, _, _ in all_retries})} of {len(mrows)} questions started at least one retry, "
                  f"{len(all_retries)} retries in total, {sum(r['time_added_s'] for _, _, r in all_retries):.1f} s added, "
                  f"{sum(r['new_sources'] for _, _, r in all_retries)} new sources found.", "",
                  "| Q | Retry | What failed (verifier feedback) | New sources | Time added | Verifier then |",
                  "|---|---|---|---|---|---|"]
        for label, k, r in all_retries:
            lines.append(f"| {label} | {k} | {(r['failed'] or '-')[:200]} | {r['new_sources']} | "
                         f"{r['time_added_s']}s | {r['result']} |")
    else:
        lines.append("No retry started in any of the multi-agent runs.")
    lines += ["", "Full per-retry log: `retry_report.md`.", ""]

    lines += ["## Llama failures (multi-agent)", "", "| Q | planner calls | planner invalid | planner fallback "
              "| unreadable replies | call errors | total calls |", "|---|---|---|---|---|---|---|"]
    for q in labels:
        r = ma.get(q)
        if r:
            lines.append(f"| {q} | " + " | ".join(fmt(r[c]) for c in ["planner_calls", "planner_invalid", "planner_fallback",
                                                                       "unreadable_replies", "call_errors", "total_calls"]) + " |")
    crashed = [f"{r['question']} {r['system']}" for r in rows if r["time_s"] == "error"]
    lines += ["", f"Crashed runs: {', '.join(crashed) if crashed else 'none'}."]
    if problems:
        lines += ["", "## Problems while finishing the run", ""] + [f"- {p}" for p in problems]
    lines += ["", "## Definitions and limits", "",
              "- Source text = the search-engine snippet, not the full page; the quote check and the judge only see the snippet.",
              "- Citation accuracy is high by construction (the synthesizer already checks that the quote is in the source).",
              "- The judge is the same Llama 3.1 8B (strict prompt, temperature 0). Multi-agent units are (fact, source) pairs; "
              "baseline units are cited sentences, supported if any cited snippet supports them; uncited baseline sentences are not judged.",
              "- Coverage is structural: a sub-question counts if its heading has a fact or an \"already answered\" pointer.",
              "- One run per question, live web results, so numbers vary from run to run.", ""]
    _write_new(os.path.join(RUN_DIR, "summary.md"), "\n".join(lines))


def main():
    r2.main()  # runs the 10 questions x 2 systems and saves everything (results, reports, raw, quotes)
    problems = [p for p in (run_script("evaluation_metrics.py"), run_script("retry_report.py")) if p]
    write_summary(problems)
    _write_new(os.path.join(RUN_DIR, "DONE"),
               time.strftime("%F %T") + ("\nproblems: " + "; ".join(problems) if problems else "\n"))
    print("\n[evaluate_run5] finished" + (f" with problems: {problems}" if problems else ""), flush=True)


if __name__ == "__main__":
    main()
