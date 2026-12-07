# Run 4: FORCE the verification-to-search retry loop with a fake web search, to answer RQ2 with real data.
# Multi-agent system only, 3 scenarios x 2 normal questions, once each:
#   empty           the fake search returns no results on every call
#   empty-then-real no results during the FIRST search run, real DuckDuckGo results on the retries
#   irrelevant      cooking snippets during the FIRST search run, real results on the retries
# Nothing existing is modified. The search tool is patched only here, at runtime (agents/search.py is untouched):
# we replace web_search() (the one-query web call) and merge() (called once at the end of each search run, so we
# can count search runs). Everything else is the real search agent, planner, verifier, synthesizer and graph.py.
# Reuses evaluate_run2.py (tracing, saving, quotes) and retry_report.py (per-retry details).
# Run:  mkdir evaluation/run4 && nohup python -u evaluate_run4.py > evaluation/run4/stdout.log 2>&1 &

import contextlib
import csv
import io
import json
import os
import re
import sys
import time

import agents.search as search_mod
import evaluate_run2 as r2
from evaluation_metrics import quote_match, judge
from retry_report import retries_of

RUN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation", "run4")
RAW_DIR = os.path.join(RUN_DIR, "raw")
REPORT_DIR = os.path.join(RUN_DIR, "reports")

# Two normal questions (the same as Q1 and Q5 of run 1 and run 2)
QUESTIONS = {
    "N1": "What are the main differences between static and dynamic orchestration in multi-agent LLM systems?",
    "N2": "How is memory used in multi-agent LLM systems?",
}
SCENARIOS = ["empty", "empty-then-real", "irrelevant"]

COOKING = [
    "To make a classic tomato sauce, simmer ripe tomatoes with garlic, olive oil and fresh basil for twenty minutes.",
    "Fresh pasta needs only flour and eggs; knead the dough for ten minutes and let it rest before rolling.",
    "A good sourdough loaf depends on a healthy starter, long fermentation and a very hot oven.",
    "Roast chicken stays juicy when you salt it a day ahead and rest it for fifteen minutes before carving.",
    "For crispy roast potatoes, parboil them, shake them in the pot to rough up the edges, then roast in hot fat.",
    "Whisk eggs gently for a fluffy omelette and cook it on medium heat with a little butter.",
]


# The fake search. phase = number of search runs already finished (0 = the first run, k = the k-th retry).
class FakeSearch:
    def __init__(self, scenario: str, real_web_search, real_merge):
        self.scenario, self.real_web_search, self.real_merge = scenario, real_web_search, real_merge
        self.phase = 0
        self.counter = 0

    # Replaces web_search(query): fake results while the scenario says so, otherwise the real search.
    def web_search(self, query: str) -> list[dict]:
        if self.scenario == "empty" or (self.scenario == "empty-then-real" and self.phase == 0):
            print(f"[run4] fake search (phase {self.phase}): no results for '{query[:60]}'")
            return []
        if self.scenario == "irrelevant" and self.phase == 0:
            print(f"[run4] fake search (phase {self.phase}): cooking snippets for '{query[:60]}'")
            results = []
            for _ in range(3):
                self.counter += 1
                text = COOKING[self.counter % len(COOKING)]
                results.append({"title": f"Kitchen tips {self.counter}",
                                "url": f"https://recipes.example.org/tips/{self.counter}", "snippet": text})
            return results
        return self.real_web_search(query)

    # Replaces merge(): same result, plus we count one more finished search run.
    def merge(self, old, new):
        out = self.real_merge(old, new)
        self.phase += 1
        return out


# Facts of a report: is the quote in the cited snippet, does the Llama judge agree, are citation numbers valid?
def grounding(facts: list[dict], report: str) -> dict:
    body, _, refs = report.partition("## References")
    ref_numbers = {int(n) for n in re.findall(r"^\[(\d+)\] ", refs, flags=re.M)}
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", body)}
    out = {"facts": len(facts), "quote_in_source": 0, "no_quote_or_snippet": 0, "ungrounded": [],
           "judge_supported": 0, "judge_not_supported": 0, "judge_unparsed": 0,
           "dangling_citations": sorted(cited - ref_numbers)}
    for f in facts:
        if not f["quote"] or not f["snippet"]:
            out["no_quote_or_snippet"] += 1
            out["ungrounded"].append(f["statement"])
            continue
        if quote_match(f["quote"], f["snippet"]) == "no":
            out["ungrounded"].append(f["statement"])
        else:
            out["quote_in_source"] += 1
        try:
            verdict, _ = judge(f["statement"], f["snippet"])
        except Exception:
            verdict = "unparsed"
        out["judge_" + verdict.replace(" ", "_")] += 1
    return out


# One-line outcome of a run.
def outcome(report: str, facts: int, forced: bool) -> str:
    if "No usable sources were found" in report:
        base = "empty report (no usable sources)"
    elif facts == 0:
        base = "report without any checked fact"
    else:
        base = f"report with {facts} checked fact(s)"
    return base + (", retry cap reached (accept forced)" if forced else "")


def main():
    os.makedirs(RAW_DIR, exist_ok=True)  # the folder may already hold stdout.log from the shell redirect
    os.makedirs(REPORT_DIR, exist_ok=True)
    r2.install_tracing()
    real_web_search, real_merge = search_mod.web_search, search_mod.merge
    cols = ["scenario", "question", "retries", "time_s", "facts", "sources", "outcome"]
    csv_file = open(os.path.join(RUN_DIR, "results.csv"), "x", newline="")
    writer = csv.DictWriter(csv_file, fieldnames=cols)
    writer.writeheader()
    records, crashed = [], []

    for scenario in SCENARIOS:
        for label, question in QUESTIONS.items():
            run_id = f"{scenario}_{label}"
            print(f"\n===== {run_id} ===== {time.strftime('%H:%M:%S')}\n{question}", flush=True)
            fake = FakeSearch(scenario, real_web_search, real_merge)
            search_mod.web_search, search_mod.merge = fake.web_search, fake.merge
            r2.TRACE.clear()
            buf, out = io.StringIO(), None
            try:
                with contextlib.redirect_stdout(r2.Tee(sys.stdout, buf)):
                    out = r2.run_multi_agent(question)
            except Exception as e:
                print(f"[evaluate_run4] {run_id} CRASHED: {type(e).__name__}: {e}", flush=True)
                crashed.append(f"{run_id}: {type(e).__name__}: {e}")
            finally:
                search_mod.web_search, search_mod.merge = real_web_search, real_merge
            r2.write_new(os.path.join(RAW_DIR, f"{run_id}_stdout.log"), buf.getvalue())
            r2.write_new(os.path.join(RAW_DIR, f"{run_id}_llm_trace.json"), json.dumps(r2.TRACE, indent=1))
            if out is None:
                writer.writerow({"scenario": scenario, "question": label, "retries": "error", "time_s": "error",
                                 "facts": "error", "sources": "error", "outcome": "run crashed"})
                csv_file.flush()
                continue
            r2.write_new(os.path.join(REPORT_DIR, f"{run_id}.md"), out["report"])
            r2.write_new(os.path.join(RAW_DIR, f"{run_id}_state.json"), json.dumps(out["state"], indent=1))
            r2.write_new(os.path.join(RAW_DIR, f"{run_id}_steps.json"), json.dumps(out["steps"], indent=1))
            facts = r2.facts_with_quotes(out["report"], out["state"]["sources"], r2.TRACE)
            forced = "forcing verdict" in buf.getvalue()
            first = next((s for s in out["steps"] if s["node"] == "search"), {})
            record = {"scenario": scenario, "question": label, "retries": out["retries"], "time_s": out["time_s"],
                      "facts": out["facts"], "sources": out["sources"], "forced_accept": forced,
                      "first_search_sources": len(first.get("new_urls", [])),
                      "retry_details": retries_of(out["steps"]),
                      "outcome": outcome(out["report"], out["facts"], forced), "_facts": facts,
                      "_report": out["report"]}
            records.append(record)
            writer.writerow({c: record[c] for c in cols})
            csv_file.flush()

    # After all runs (so the judge calls cannot disturb any timing): check that reports invent nothing.
    grounding_all = {}
    for rec in records:
        g = grounding(rec.pop("_facts"), rec.pop("_report"))
        grounding_all[f"{rec['scenario']}_{rec['question']}"] = g
        rec["grounding"] = g
    r2.write_new(os.path.join(RUN_DIR, "grounding.json"), json.dumps(grounding_all, indent=1))
    r2.write_new(os.path.join(RUN_DIR, "retries.json"), json.dumps(records, indent=1))
    write_retry_report(records, crashed)
    r2.write_new(os.path.join(RUN_DIR, "DONE"), time.strftime("%F %T"))
    print("\n[evaluate_run4] finished", flush=True)


# retry_report.md: one section per run with the per-retry details.
def write_retry_report(records: list, crashed: list):
    lines = ["# Retry report, run 4 (forced retries with a fake search)", ""]
    for rec in records:
        g = rec["grounding"]
        lines += [f"## {rec['scenario']} / {rec['question']}", "",
                  f"- Question: {QUESTIONS[rec['question']]}",
                  f"- Retries: {rec['retries']} | total time: {rec['time_s']}s | "
                  f"sources found by the first search: {rec['first_search_sources']}",
                  f"- Final: {rec['facts']} checked fact(s), {rec['sources']} cited source(s) | "
                  f"outcome: {rec['outcome']}",
                  f"- Invention check: {g['quote_in_source']}/{g['facts']} fact quotes found in their cited snippet, "
                  f"{len(g['ungrounded'])} ungrounded, dangling citation numbers: {g['dangling_citations'] or 'none'}, "
                  f"Llama judge: {g['judge_supported']} supported / {g['judge_not_supported']} not supported", ""]
        if rec["retry_details"]:
            lines += ["| Retry | What failed (verifier feedback for the next search) | New sources | Sources after "
                      "| Time added | Verifier then |", "|---|---|---|---|---|---|"]
            for k, r in enumerate(rec["retry_details"], 1):
                lines.append(f"| {k} | {r['failed'] or '-'} | {r['new_sources']} | {r['total_after']} | "
                             f"{r['time_added_s']}s | {r['result']} |")
        else:
            lines.append("No retry started.")
        if rec["forced_accept"]:
            lines += ["", "The retry cap was reached: the orchestrator forced the verdict to ok."]
        lines.append("")
    if crashed:
        lines += ["## Crashed runs", ""] + [f"- {c}" for c in crashed] + [""]
    r2.write_new(os.path.join(RUN_DIR, "retry_report.md"), "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
