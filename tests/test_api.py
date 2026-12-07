"""
Tests for the Research Owl backend. They start the real web server on this machine,
but replace the research pipeline with a quick scripted one, so no Llama or Slurm is needed.

Run from the se-3 folder:   python tests/test_api.py
(or with pytest, if it's installed:   python -m pytest tests/test_api.py)
"""
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))
TOKEN = "test-token-1234567890"
os.environ["RO_TOKEN"] = TOKEN
os.environ["RO_JOBS_DIR"] = tempfile.mkdtemp(prefix="ro-test-jobs-")

import uvicorn  # noqa: E402
from backend import app as backend  # noqa: E402
from backend import jobs, runner  # noqa: E402
from backend.report_docx import open_gaps  # noqa: E402


# ---------- A scripted pipeline in place of graph.py ----------

class ScriptedPipeline:
    def __init__(self, delay=0.0, fail=False):
        self.delay, self.fail = delay, fail

    def invoke(self, state, config=None):
        print("[planner] 2 sub-questions")
        print("[search] 2 sources (feedback: none)")
        time.sleep(self.delay)
        if self.fail:
            raise RuntimeError("search API down")
        print("[verifier] answered by source 1: 'Who created LangGraph?'")
        print("[verifier] not answered: 'When was LangGraph first released?'")
        print("[orchestrator] verifier finished in 0.4s")
        print("[orchestrator] retry 1/3: No source answers: 'When was LangGraph first released?'")
        print("[synthesizer] report written")
        return {**state, "plan": ["Who created LangGraph?", "When was LangGraph first released?"],
                "sources": [{"title": "IBM", "url": "https://www.ibm.com/x", "snippet": "created by LangChain"}],
                "verdict": "ok", "feedback": "", "retry_count": 1,
                "final_report": "Report: What is LangGraph?\n\nLangGraph was made by LangChain.\n- point one"}


pipeline = {"current": ScriptedPipeline()}


def fake_launch(job_id):
    threading.Thread(target=runner.run_job, args=(job_id,),
                     kwargs={"build_graph": lambda: pipeline["current"], "max_retries": 3}, daemon=True).start()


backend.launch_runner = fake_launch


# ---------- Start the server once for all tests ----------

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORT = free_port()
SERVER = uvicorn.Server(uvicorn.Config(backend.app, host="127.0.0.1", port=PORT, log_level="warning"))
threading.Thread(target=SERVER.run, daemon=True).start()
while not SERVER.started:
    time.sleep(0.05)


def call(path, method="GET", body=None, token=TOKEN, raw=False):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=method,
                                 data=None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode()))
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            data = res.read()
            return res.status, (data if raw else json.loads(data or b"null")), res.headers
    except urllib.error.HTTPError as e:
        data = e.read()
        try:
            body = data if raw else json.loads(data or b"null")
        except json.JSONDecodeError:
            body = data   # e.g. a plain "Not Found" page
        return e.code, body, e.headers


def wait_for(job_id, states=("done", "failed"), timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        status, job, _ = call(f"/api/research/{job_id}")
        if job["state"] in states:
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} never reached {states}")


# ---------- Security ----------

def test_api_needs_the_token():
    assert call("/api/health", token=None)[0] == 401
    assert call("/api/health", token="wrong-token-0000000000")[0] == 401


def test_page_loads_without_token_with_security_headers():
    status, html, headers = call("/", token=None, raw=True)
    assert status == 200
    assert b"Research Owl" in html
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_bad_job_ids_are_rejected():
    assert call("/api/research/not-a-job")[0] == 404
    assert call("/api/research/..%2F..%2Fetc")[0] == 404
    assert call("/api/research/abcdefabcdef/report")[0] == 404


# ---------- Submitting research ----------

def test_question_is_checked():
    assert call("/api/research", "POST", {"question": "hi"})[0] == 400
    assert call("/api/research", "POST", {"question": "x" * 501})[0] == 400
    assert call("/api/research", "POST", {"nope": 1})[0] == 400
    assert call("/api/research", "POST", b"not json")[0] == 400


def test_full_job_gives_progress_result_and_word_report():
    pipeline["current"] = ScriptedPipeline()
    status, data, _ = call("/api/research", "POST", {"question": "What is LangGraph?"})
    assert status == 202
    job = wait_for(data["job_id"])
    assert job["state"] == "done"
    agents = [e["agent"] for e in job["events"]]
    assert agents[:3] == ["planner", "search", "verifier"]
    assert job["result"]["retry_count"] == 1
    assert job["result"]["sources"][0]["title"] == "IBM"

    status, docx, headers = call(f"/api/research/{data['job_id']}/report", raw=True)
    assert status == 200
    assert "research-owl-report" in headers["Content-Disposition"]
    with zipfile.ZipFile(__import__("io").BytesIO(docx)) as z:
        text = z.read("word/document.xml").decode()
    assert "What is LangGraph?" in text and "LangGraph was made by LangChain." in text
    assert "1 of 3" in text


def test_only_one_job_at_a_time():
    pipeline["current"] = ScriptedPipeline(delay=1.0)
    first = call("/api/research", "POST", {"question": "First question here"})[1]["job_id"]
    status, data, _ = call("/api/research", "POST", {"question": "Second question here"})
    assert status == 409
    assert data["job_id"] == first
    wait_for(first)


def test_failed_job_reports_the_error():
    pipeline["current"] = ScriptedPipeline(fail=True)
    job_id = call("/api/research", "POST", {"question": "This one will fail"})[1]["job_id"]
    job = wait_for(job_id)
    assert job["state"] == "failed"
    assert "search API down" in job["error"]
    assert job["result"] is None


def test_recent_jobs_are_listed():
    listed = call("/api/research")[1]["jobs"]
    assert listed and all(jobs.valid_id(j["id"]) for j in listed)


def test_health_answers_even_without_llama_or_slurm():
    status, data, _ = call("/api/health")
    assert status == 200
    assert data["backend"] == "ok"
    assert "reachable" in data["llm"] and "state" in data["slurm"]


# ---------- Word report helpers ----------

def test_open_gaps_only_after_retries_run_out():
    feedback = "No source answers: 'When was it released?'; No source answers: 'Who made it?'"
    assert open_gaps({"retry_count": 3, "max_retries": 3, "feedback": feedback}) == \
        ["When was it released?", "Who made it?"]
    assert open_gaps({"retry_count": 1, "max_retries": 3, "feedback": feedback}) == []


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"ok  {test.__name__}")
    print(f"\n{len(tests)} passed")
    SERVER.should_exit = True
