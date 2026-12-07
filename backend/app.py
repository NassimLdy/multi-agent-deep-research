"""
Research Owl backend: the only thing the browser talks to.

Run from the se-3 folder (login node), listening on this machine only:
    uvicorn backend.app:app --host 127.0.0.1 --port 8000
Then forward port 8000 with VS Code's Ports tab and open http://localhost:8000

Security:
- listens on 127.0.0.1 only, so it's reachable only through your SSH connection
- every /api/ request needs the access token RO_TOKEN (from the environment or ~/.env)
- the browser never talks to a compute node: only this service calls Llama on the GPU node
- questions are length-checked, and only one research job runs at a time
"""
import hmac
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from backend import jobs

PROJECT_DIR = jobs.PROJECT_DIR
FRONTEND_DIR = PROJECT_DIR / "frontend"
MIN_QUESTION, MAX_QUESTION = 5, 500
MAX_JOB_SECONDS = int(os.environ.get("RO_MAX_JOB_SECONDS", 15 * 60))

_processes = {}   # job id -> running process, so finished ones are cleaned up


# ---------- Access token ----------

def load_token() -> str:
    token = os.environ.get("RO_TOKEN", "")
    env_file = Path.home() / ".env"
    if not token and env_file.exists():
        for line in env_file.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "RO_TOKEN":
                token = value.strip().strip('"').strip("'")
    if len(token) < 16:
        sys.exit("RO_TOKEN missing or shorter than 16 characters. Add RO_TOKEN=... to ~/.env (see RUNNING.md).")
    return token


TOKEN = load_token()


class TokenCheck(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/api/"):
            sent = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
            if not hmac.compare_digest(sent.encode(), TOKEN.encode()):
                return JSONResponse({"error": "Missing or wrong access token."}, status_code=401)
        return await call_next(request)


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self'; connect-src 'self'; frame-ancestors 'none'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


# ---------- Research jobs ----------

def launch_runner(job_id: str) -> None:
    log = open(jobs.JOBS_DIR / job_id / "log.txt", "a")
    process = subprocess.Popen([sys.executable, "-m", "backend.runner", job_id], cwd=PROJECT_DIR,
                               stdout=log, stderr=subprocess.STDOUT,
                               env={**os.environ, "PYTHONUNBUFFERED": "1"})
    _processes[job_id] = process


def is_alive(job_id: str, pid) -> bool:
    if job_id in _processes:
        return _processes[job_id].poll() is None
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


# Mark a job failed if its process died or it ran past the time limit.
def check_job(folder: Path) -> dict:
    status = jobs.read_status(folder)
    if status["state"] not in ("queued", "running"):
        return status
    started = status.get("started") or status["created"]
    if time.time() - started > MAX_JOB_SECONDS:
        try:
            os.kill(int(status.get("pid")), signal.SIGTERM)
        except (OSError, TypeError, ValueError):
            pass
        status = {**status, "state": "failed", "error": f"Stopped after {MAX_JOB_SECONDS // 60} minutes."}
        jobs.write_status(folder, status)
    elif status.get("pid") and not is_alive(status["id"], status["pid"]):
        status = jobs.read_status(folder)   # it may have just finished
        if status["state"] in ("queued", "running"):
            status = {**status, "state": "failed", "error": "The research process stopped unexpectedly."}
            jobs.write_status(folder, status)
    return status


def active_job():
    for job in jobs.recent_jobs(limit=20):
        if job["state"] in ("queued", "running"):
            if check_job(jobs.JOBS_DIR / job["id"])["state"] in ("queued", "running"):
                return job["id"]
    return None


async def start_research(request):
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JSONResponse({"error": "Send JSON like {\"question\": \"...\"}."}, status_code=400)
    question = body.get("question") if isinstance(body, dict) else None
    if not isinstance(question, str):
        return JSONResponse({"error": "A question is required."}, status_code=400)
    question = re.sub(r"[\x00-\x1f\x7f]+", " ", question).strip()
    if not MIN_QUESTION <= len(question) <= MAX_QUESTION:
        return JSONResponse({"error": f"Questions must be {MIN_QUESTION} to {MAX_QUESTION} characters."},
                            status_code=400)
    running = active_job()
    if running:
        return JSONResponse({"error": "A research job is already running. Try again when it finishes.",
                             "job_id": running}, status_code=409)

    job_id = jobs.new_job(question)
    launch_runner(job_id)
    return JSONResponse({"job_id": job_id}, status_code=202)


def job_folder(request):
    job_id = request.path_params["job_id"]
    folder = jobs.JOBS_DIR / job_id
    if not jobs.valid_id(job_id) or not (folder / "status.json").exists():
        return None
    return folder


def get_research(request):
    folder = job_folder(request)
    if folder is None:
        return JSONResponse({"error": "No research job with that ID."}, status_code=404)
    status = check_job(folder)
    return JSONResponse({
        "id": status["id"],
        "question": status["question"],
        "state": status["state"],
        "error": status.get("error"),
        "created": status.get("created"),
        "finished": status.get("finished"),
        "events": jobs.read_events(folder),
        "result": jobs.read_result(folder) if status["state"] == "done" else None,
    })


def download_report(request):
    folder = job_folder(request)
    if folder is None or not (folder / "report.docx").exists():
        return JSONResponse({"error": "No report for that job yet."}, status_code=404)
    return FileResponse(folder / "report.docx", filename=f"research-owl-report-{folder.name}.docx",
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def list_research(request):
    return JSONResponse({"jobs": jobs.recent_jobs()})


# ---------- System management ----------

def llm_status() -> dict:
    try:
        from llm import get_url, OLLAMA_MODEL
    except Exception:
        return {"reachable": False, "model": None}
    try:
        with urllib.request.urlopen(f"{get_url()}/api/tags", timeout=3) as response:
            names = [m.get("name", "") for m in json.load(response).get("models", [])]
        return {"reachable": True, "model": OLLAMA_MODEL, "model_ready": any(n.startswith(OLLAMA_MODEL) for n in names)}
    except Exception:
        return {"reachable": False, "model": OLLAMA_MODEL}


def slurm_status() -> dict:
    try:
        out = subprocess.run(["squeue", "--account=oz522", "--name=ollama", "--noheader", "--format=%i %T %N"],
                             capture_output=True, text=True, timeout=10)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return {"state": "unknown"}
    rows = [line.split() for line in out.stdout.splitlines() if line.strip()]
    if not rows:
        return {"state": "none"}
    job_id, state, node = (rows[0] + ["", "", ""])[:3]
    return {"state": state.lower(), "job_id": job_id, "node": node or None}


def health(request):
    return JSONResponse({"backend": "ok", "llm": llm_status(), "slurm": slurm_status()})


def start_llm(request):
    current = slurm_status()
    if current["state"] not in ("none",):
        return JSONResponse({"error": f"Not starting: the Llama job is '{current['state']}'."}, status_code=409)
    try:
        out = subprocess.run(["sbatch", "ollama_serve.sbatch"], cwd=PROJECT_DIR,
                             capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return JSONResponse({"error": "Could not reach Slurm."}, status_code=502)
    if out.returncode != 0:
        return JSONResponse({"error": out.stderr.strip()[:300] or "sbatch failed."}, status_code=502)
    return JSONResponse({"submitted": out.stdout.strip()}, status_code=202)


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/llm/start", start_llm, methods=["POST"]),
    Route("/api/research", start_research, methods=["POST"]),
    Route("/api/research", list_research, methods=["GET"]),
    Route("/api/research/{job_id}", get_research, methods=["GET"]),
    Route("/api/research/{job_id}/report", download_report, methods=["GET"]),
    Mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend"),
]

jobs.JOBS_DIR.mkdir(parents=True, exist_ok=True)
app = Starlette(routes=routes, middleware=[Middleware(SecurityHeaders), Middleware(TokenCheck)])
