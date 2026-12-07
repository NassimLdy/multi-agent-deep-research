# Run 3: two harder questions (narrow topics, weak search results) to trigger the verifier's retry loop.
# Reuses evaluate_run2.py (same tracing, same saved files) and only changes the questions and the output folder.
# Q1 and Q2 below are the two new questions, NOT the Q1/Q2 of run 1 and run 2.
# Run:  mkdir evaluation/run3 && nohup python -u evaluate_run3.py > evaluation/run3/stdout.log 2>&1 &

import os

import evaluate_run2 as r2

r2.QUESTIONS = [
    "What is the effect of capping the number of verification-to-search retries on answer quality "
    "in LangGraph-based multi-agent research systems?",
    "How reliably can Llama 3.1 8B detect contradictions between web search snippets, compared with larger models?",
]
r2.RUN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation", "run3")
r2.RAW_DIR = os.path.join(r2.RUN_DIR, "raw")
r2.REPORT_DIR = os.path.join(r2.RUN_DIR, "reports")

if __name__ == "__main__":
    r2.main()
