# Quality metrics for run 2 (evaluation/run2/), plus a comparison with run 1 (evaluation/results.csv).
# Works only on SAVED files: it never runs the pipeline. The only live call is the Llama judge (llm.py).
# If data for a metric is missing, that metric is skipped with a warning. Nothing is invented.
# Run:  python evaluation_metrics.py        Output: evaluation/run2/metrics.csv, metrics.md, judge_raw.json
# Never overwrites: output files are opened in "x" mode.

import csv
import difflib
import json
import os
import re
import sys

from llm import ask

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation")
# Run folder: evaluation/run2 by default, or the folder given as argument, e.g. python evaluation_metrics.py evaluation/run5
RUN2 = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "run2")
RAW = os.path.join(RUN2, "raw")
COMPARE_RUN1 = os.path.basename(os.path.normpath(RUN2)) == "run2"   # run 1 had other questions: only comparable with run 2
SYSTEMS = ("multi-agent", "baseline")
FUZZY_MIN = 0.85   # share of the quote that must be found in the snippet for a fuzzy match
WARNINGS = []

JUDGE_SYSTEM = ("You are a strict fact-checker. Use ONLY the source text you are given, never outside "
                "knowledge. Reply only with JSON.")


def warn(msg: str):
    print("WARNING:", msg)
    WARNINGS.append(msg)


# Load a JSON file, or None (with a warning) if it is missing.
def load(path: str):
    if not os.path.exists(path):
        warn(f"missing file {os.path.relpath(path, BASE)}")
        return None
    with open(path) as f:
        return json.load(f)


# Lowercase text with only letters/digits, to compare quotes and snippets.
def norm(text: str) -> str:
    return re.sub(r"\W+", " ", str(text).lower()).strip()


# Metric 1: is the quote in the cited source text? "exact" (normalised substring), "fuzzy", or "no".
def quote_match(quote: str, snippet: str) -> str:
    q, s = norm(quote), norm(snippet)
    if q and q in s:
        return "exact"
    if q and s:
        blocks = difflib.SequenceMatcher(None, q, s, autojunk=False).get_matching_blocks()
        if sum(b.size for b in blocks) / len(q) >= FUZZY_MIN:
            return "fuzzy"
    return "no"


# Metric 2: ask the Llama judge if the source text supports the claim. Returns (verdict, raw answer).
def judge(claim: str, snippet: str):
    prompt = (f'Source text:\n"""{snippet}"""\n\nClaim: "{claim}"\n\n'
              "Does the source text state everything the claim says? Answer \"supported\" only if every part "
              "of the claim is in the source text. If any part is missing, added, or different, answer "
              "\"not supported\".\n"
              'Reply with JSON in exactly this shape: {"verdict": "supported" or "not supported"}')
    raw = ask(prompt, system=JUDGE_SYSTEM, json_mode=True, temperature=0)
    try:
        verdict = str(json.loads(raw).get("verdict", "")).lower().strip()
    except ValueError:
        verdict = ""
    if verdict not in ("supported", "not supported"):
        verdict = "unparsed"
    return verdict, raw


# Metric 3: share of the planner's sub-questions that have at least one fact (or a pointer to one) in the report.
def coverage(plan: list, report: str):
    covered = {}
    heading = None
    for line in report.split("## References")[0].splitlines():
        if line.startswith("### "):
            heading = line[4:].strip()
            covered[heading] = False
        elif heading and (re.match(r"^- .* \[\d+\]\s*$", line) or line.startswith("- Already answered above")):
            covered[heading] = True
    answered = sum(1 for q in plan if covered.get(q))
    missing = [q for q in plan if q not in covered]
    if missing:
        warn(f"{len(missing)} planner sub-question(s) not found as headings in the report")
    return answered / len(plan)


# Metric 4: new sources added by each retry (search steps after the first), and how many ended up cited.
def retry_effect(steps: list, report: str):
    cited_urls = set(re.findall(r"^\[\d+\] .* - (\S+)\s*$", report.split("## References")[-1], flags=re.M))
    searches = [s for s in steps if s["node"] == "search"]
    return [(len(s["new_urls"]), sum(1 for u in s["new_urls"] if u in cited_urls)) for s in searches[1:]]


# Metric 5 (counts): Llama problems in one run, from the saved LLM calls and stdout log.
def llama_failures(prefix: str, planner_row):
    trace = load(os.path.join(RAW, f"{prefix}_llm_trace.json")) or []
    log_path = os.path.join(RAW, f"{prefix}_stdout.log")
    log = open(log_path).read() if os.path.exists(log_path) else ""
    out = {"total_calls": len(trace), "call_errors": sum(1 for r in trace if "error" in r),
           "unreadable_replies": len(re.findall(r"could not read Llama's answer", log))}
    if planner_row:
        out["planner_calls"] = planner_row["planner_calls"]
        out["planner_invalid"] = len(planner_row["invalid_attempts"])
        out["planner_fallback"] = int(planner_row["fallback_used"])
    return out


# Sentences of a baseline report that cite sources: (sentence, [valid cited numbers]); plus the uncited count.
def baseline_units(body: str, n_sources: int):
    cited, uncited = [], 0
    for sent in re.split(r"(?<=[.!?])\s+|\n+", body):
        if len(sent.split()) < 6 or sent.lower().startswith("references"):
            continue
        nums = [int(n) for n in re.findall(r"\[(\d+)\]", sent) if 1 <= int(n) <= n_sources]
        if nums:
            cited.append((sent.strip(), sorted(set(nums))))
        else:
            uncited += 1
    return cited, uncited


# A number from a value or a CSV string ("12.5"); None for "", "error", "-" or text.
def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def mean(values):
    values = [v for v in values if isinstance(v, (int, float))]
    return sum(values) / len(values) if values else None


def fmt(v, digits=2):
    return "-" if v is None or v == "" else (f"{v:.{digits}f}" if isinstance(v, float) else str(v))


def main():
    results = {(r["question"], r["system"]): r for r in csv.DictReader(open(os.path.join(RUN2, "results.csv")))}
    run1 = ({(r["question"], r["system"]): r for r in csv.DictReader(open(os.path.join(BASE, "results.csv")))}
            if COMPARE_RUN1 else {})
    facts_by_q = {d["question"]: d["facts"] for d in map(json.loads, open(os.path.join(RUN2, "facts_quotes.jsonl")))}
    planner_by_q = {d["question"]: d for d in map(json.loads, open(os.path.join(RUN2, "planner_failures.jsonl")))}
    judge_raw, rows = [], []

    for q in sorted({k[0] for k in results}):
        for system in SYSTEMS:
            base = results.get((q, system))
            if base is None:
                continue
            prefix = f"{q.lower()}_{system}"
            row = {"question": q, "system": system, **{c: base[c] for c in ("time_s", "retries", "facts", "sources")}}
            if base["time_s"] == "error":
                warn(f"{q} {system}: run crashed, no quality metrics")
                rows.append(row)
                continue
            state = load(os.path.join(RAW, f"{prefix}_state.json")) or {}
            row.update(llama_failures(prefix, planner_by_q.get(q) if system == "multi-agent" else None))

            if system == "multi-agent":
                facts = facts_by_q.get(q) or []
                # 1) citation accuracy from the quotes
                checks = [quote_match(f["quote"], f["snippet"]) for f in facts if f["quote"] and f["snippet"]]
                if len(checks) < len(facts):
                    warn(f"{q}: {len(facts) - len(checks)} fact(s) without quote or snippet, left out of citation accuracy")
                if checks:
                    row["cite_exact"] = checks.count("exact") / len(checks)
                    row["cite_any"] = (checks.count("exact") + checks.count("fuzzy")) / len(checks)
                else:
                    warn(f"{q}: no checkable facts, citation accuracy skipped")
                # 2) judge on each (fact, snippet) pair
                verdicts = []
                for f in facts:
                    if not f["snippet"]:
                        continue
                    v, raw = judge(f["statement"], f["snippet"])
                    judge_raw.append({"question": q, "system": system, "claim": f["statement"],
                                      "source_url": f["cited_url"], "verdict": v, "raw": raw})
                    verdicts.append(v)
                scored = [v for v in verdicts if v != "unparsed"]
                if scored:
                    row["judge_acc"], row["judge_n"] = scored.count("supported") / len(scored), len(scored)
                else:
                    warn(f"{q} multi-agent: no judged facts, judge accuracy skipped")
                # 3) sub-question coverage
                if state.get("plan"):
                    row["coverage"] = coverage(state["plan"], state["final_report"])
                else:
                    warn(f"{q}: no plan saved, coverage skipped")
                # 4) retry effectiveness
                steps = load(os.path.join(RAW, f"{prefix}_steps.json"))
                if steps is not None:
                    effect = retry_effect(steps, state.get("final_report", ""))
                    row["retry_new_sources"] = ";".join(f"{n}({c} cited)" for n, c in effect) if effect else "no retry"
                    row["retry_new_avg"] = mean([n for n, _ in effect])
            else:
                # judge on baseline sentences: supported if ANY cited snippet supports the sentence
                units, uncited = baseline_units(state.get("body", ""), len(state.get("sources", [])))
                verdicts = []
                for sent, nums in units:
                    results_for = []
                    for n in nums:
                        v, raw = judge(sent, state["sources"][n - 1]["snippet"])
                        judge_raw.append({"question": q, "system": system, "claim": sent,
                                          "source_url": state["sources"][n - 1]["url"], "verdict": v, "raw": raw})
                        results_for.append(v)
                    verdicts.append("supported" if "supported" in results_for else
                                    "unparsed" if set(results_for) == {"unparsed"} else "not supported")
                scored = [v for v in verdicts if v != "unparsed"]
                if scored:
                    row["judge_acc"], row["judge_n"] = scored.count("supported") / len(scored), len(scored)
                else:
                    warn(f"{q} baseline: no cited sentence to judge, judge accuracy skipped")
                row["uncited_sentences"] = uncited
            rows.append(row)

    # ----- outputs -----
    cols = ["question", "system", "time_s", "retries", "facts", "sources", "cite_exact", "cite_any", "judge_acc",
            "judge_n", "coverage", "retry_new_sources", "retry_new_avg", "uncited_sentences", "planner_calls",
            "planner_invalid", "planner_fallback", "unreadable_replies", "call_errors", "total_calls"]
    with open(os.path.join(RUN2, "metrics.csv"), "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(RUN2, "judge_raw.json"), "x") as f:
        json.dump(judge_raw, f, indent=1)

    md = [f"# Evaluation metrics, {os.path.basename(os.path.normpath(RUN2))}", ""]
    for system in SYSTEMS:
        sub = [r for r in rows if r["system"] == system]
        md += [f"## {system}", "", "| Q | " + " | ".join(cols[2:]) + " |", "|---|" + "---|" * len(cols[2:])]
        for r in sub:
            md.append(f"| {r['question']} | " + " | ".join(fmt(r.get(c)) for c in cols[2:]) + " |")
        avg = {c: mean([num(r.get(c)) for r in sub]) for c in cols[2:] if c != "retry_new_sources"}
        md.append("| **avg** | " + " | ".join(fmt(avg.get(c)) for c in cols[2:]) + " |")
        md.append("")
    if COMPARE_RUN1:
        md += ["## Run 1 vs run 2", "", "| Q | system | time run1 | time run2 | facts run1 | facts run2 | sources run1 | sources run2 |",
               "|---|---|---|---|---|---|---|---|"]
        for r in rows:
            o = run1.get((r["question"], r["system"]), {})
            md.append(f"| {r['question']} | {r['system']} | {fmt(o.get('time_s'))} | {fmt(r['time_s'])} | "
                      f"{fmt(o.get('facts'))} | {fmt(r['facts'])} | {fmt(o.get('sources'))} | {fmt(r['sources'])} |")
    md += ["", "## Warnings (metrics skipped or incomplete)", ""] + [f"- {w}" for w in WARNINGS or ["none"]]
    with open(os.path.join(RUN2, "metrics.md"), "x") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
