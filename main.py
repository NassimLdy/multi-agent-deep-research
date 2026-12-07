# Setup (once per terminal on OzSTAR), from /fred/oz522/projects/se-3:
#   source .venv/bin/activate   (also loads the OzSTAR Python 3.12 module)
#   python main.py "your question"

import sys
import time

from graph import build_graph, MAX_RETRIES


# Run the whole system on one question (from the command line) and print the final report.
def main():
    question = sys.argv[1] if len(sys.argv) > 1 else "Does Ice-cream cause tooth ache?"
    app = build_graph()
    initial_state = {
        "question": question,
        "plan": [], "sources": [], "verdict": "", "feedback": "",
        "retry_count": 0, "final_report": "",
    }
    start = time.time()
    result = app.invoke(initial_state, config={"recursion_limit": 6 + 3 * (MAX_RETRIES + 1)})
    print(f"\nTotal time: {time.time() - start:.1f}s | retries used: {result['retry_count']}/{MAX_RETRIES}")
    print("\n" + result["final_report"])


if __name__ == "__main__":
    main()
