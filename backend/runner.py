"""
Runs ONE research job through the team's pipeline (graph.py) and saves the results.

The backend starts this as a separate process for each job:
    python -m backend.runner <job_id>
Everything the agents print goes into data/jobs/<job_id>/log.txt, which the backend reads for live progress.
"""
import contextlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from backend import jobs  # noqa: E402
from backend.report_docx import build_docx  # noqa: E402


def run_job(job_id: str, jobs_dir: Path = None, build_graph=None, max_retries: int = None) -> None:
    jobs_dir = jobs_dir or jobs.JOBS_DIR
    folder = jobs_dir / job_id
    status = jobs.read_status(folder)
    jobs.write_status(folder, {**status, "state": "running", "started": time.time(), "pid": os.getpid()})

    with open(folder / "log.txt", "a", buffering=1) as log, contextlib.redirect_stdout(log):
        try:
            if build_graph is None:
                from graph import build_graph, MAX_RETRIES
                max_retries = MAX_RETRIES
            max_retries = 3 if max_retries is None else max_retries

            app = build_graph()
            initial_state = {
                "question": status["question"],
                "plan": [], "sources": [], "verdict": "", "feedback": "",
                "retry_count": 0, "final_report": "",
            }
            result = app.invoke(initial_state, config={"recursion_limit": 6 + 3 * (max_retries + 1)})

            saved = {
                "question": status["question"],
                "plan": list(result.get("plan", [])),
                "sources": [s for s in result.get("sources", []) if isinstance(s, dict)],
                "verdict": result.get("verdict", ""),
                "feedback": result.get("feedback", ""),
                "retry_count": result.get("retry_count", 0),
                "max_retries": max_retries,
                "final_report": result.get("final_report", ""),
            }
            (folder / "result.json").write_text(json.dumps(saved, indent=2))
            build_docx(saved, folder / "report.docx")
            print("[backend] report saved")
            jobs.write_status(folder, {**jobs.read_status(folder), "state": "done", "finished": time.time()})
        except Exception as e:
            traceback.print_exc()
            jobs.write_status(folder, {**jobs.read_status(folder), "state": "failed", "finished": time.time(),
                                       "error": f"{type(e).__name__}: {e}"[:300]})


if __name__ == "__main__":
    if len(sys.argv) != 2 or not jobs.valid_id(sys.argv[1]):
        sys.exit("usage: python -m backend.runner <job_id>")
    run_job(sys.argv[1])
